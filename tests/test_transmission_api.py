"""Independent API checks: wrong measures, missing pages, revisions and nils."""
import copy
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pipeline import config, transmission_eia as eia, transmission_verify as verify

EIA = json.loads((config.TRANSMISSION_DIR/'eia_deflator.json').read_text())


def test_eia_annual_values_reconcile_with_all_quarters():
    values = eia.validate(EIA)
    assert len(values)==15
    assert values[2023]==Decimal('122.452')
    real=eia.adjusted([{'year':2023,'total_usd':'100.25','respondents':1},
                       {'year':2025,'total_usd':'0','respondents':0}])
    assert real['years'][0]['additions_2023_usd']=='100.25'
    assert real['years'][1]['additions_2023_usd'] is None


@pytest.mark.parametrize('mutation',['unit','series','missing','duplicate','unordered','nan','zero','quarter','count','query','hash'])
def test_eia_rejects_bad_numeric_responses(mutation):
    d=copy.deepcopy(EIA); r=d['annual']['response']; rows=r['data']
    if mutation=='unit':rows[0]['unit']='Dollars'
    elif mutation=='series':rows[0]['seriesId']='GDPDIUS_PCT'
    elif mutation=='missing':rows.pop()
    elif mutation=='duplicate':rows[-1]=rows[-2]
    elif mutation=='unordered':rows.reverse()
    elif mutation=='nan':rows[0]['value']='NaN'
    elif mutation=='zero':rows[0]['value']='0'
    elif mutation=='quarter':d['quarterly']['response']['data'][0]['value']='999'
    elif mutation=='count':r['total']='100'
    elif mutation=='query':d['annual']['query']['start']='2000'
    for f in ('annual','quarterly'):d[f]['sha256']=eia.digest(d[f]['response'])
    if mutation=='hash':d['annual']['sha256']='0'*64
    with pytest.raises(ValueError):eia.validate(d)


def test_all_api_columns_compared_and_duplicate_pages_fail():
    rows=json.loads((Path(__file__).parent/'fixtures/transmission/plant-facts.json').read_text())
    api=copy.deepcopy(rows)
    api[0]['Fiscal_Year']=int(api[0]['Fiscal_Year'])
    api[0]['Fact_Numerical_Value']=Decimal(api[0]['Fact_Numerical_Value'])
    api[0]['Fact_Value']=str(Decimal(api[0]['Fact_Value']).quantize(Decimal('0.00')))
    api[0]['Accepted_Timestamp']=api[0]['Accepted_Timestamp'].replace('Z','.000Z')
    verify.compare_rows(rows,api)
    for column in rows[0]:
        bad=copy.deepcopy(api)
        # Every source column, including metadata outside published filings, matters.
        bad[0][column]=None if bad[0][column] is not None else 'unexpected'
        with pytest.raises((ValueError,TypeError,AttributeError)):verify.compare_rows(rows,bad)
    for bad in [api[:-1],api+api[:1]]:
        with pytest.raises(ValueError):verify.compare_rows(rows,bad)


def test_api_validation_binds_to_exact_canonical_values():
    snapshot=json.loads((config.TRANSMISSION_DIR/'plant_additions.json').read_text())
    report=json.loads((config.TRANSMISSION_DIR/'form1_validation.json').read_text())
    verify.validate_report(snapshot,report)
    facts=snapshot['filings'][0]['additions_usd']
    facts[next(iter(facts))]='1'
    with pytest.raises(ValueError):verify.validate_report(snapshot,report)


def test_eia_failure_keeps_prior_snapshot_and_suppresses_key(monkeypatch,tmp_path):
    monkeypatch.setattr(config,'TRANSMISSION_DIR',tmp_path)
    target=tmp_path/'eia_deflator.json';target.write_text(json.dumps(EIA))
    (tmp_path/'plant_additions.json').write_text(json.dumps({'filings':[{'year':2011},{'year':2025}]}))
    monkeypatch.setattr(eia.time,'sleep',lambda _:None)
    def fail(*args,**kwargs):
        raise eia.requests.RequestException('secret api_key=SHOULD_NOT_APPEAR')
    monkeypatch.setattr(eia.requests,'get',fail)
    before=target.read_bytes()
    with pytest.raises(ValueError,match='suppressed') as error:eia.refresh(force=True)
    assert 'SHOULD_NOT_APPEAR' not in str(error.value)
    assert target.read_bytes()==before


def test_api_capture_resumes_and_duplicate_response_preserves_last_report(monkeypatch,tmp_path):
    a=verify.a
    template=json.loads((Path(__file__).parent/'fixtures/transmission/plant-facts.json').read_text())[0]
    rows=[]
    for n in range(205):
        row=copy.deepcopy(template);row['CID']=f'C{n+1:06}'
        props=json.loads(row['Properties']);props['cid']=row['CID'];row['Properties']=json.dumps(props)
        rows.append(row)
    receipt=copy.deepcopy(json.loads((config.TRANSMISSION_DIR/'plant_additions.json').read_text())['receipt'])
    receipt.update(row_count=len(rows),export_sha256=a.digest(b'export'))
    snapshot={'version':1,'receipt':receipt,'filings':verify.canonical(a.parse_facts(rows))}
    monkeypatch.setattr(config,'TRANSMISSION_DIR',tmp_path)
    monkeypatch.setattr(config,'TRANSMISSION_CACHE',tmp_path/'raw')
    cache=tmp_path/'raw/accounts';cache.mkdir(parents=True)
    (cache/receipt['export_sha256']).write_bytes(b'export')
    (tmp_path/'plant_additions.json').write_text(json.dumps(snapshot))
    monkeypatch.setattr(a,'read_export',lambda *_:copy.deepcopy(rows))
    monkeypatch.setattr(a,'metadata',lambda _: {'metadata':{'data_last_updated':receipt['source_updated_at']}})
    requests=[];duplicate=[False]
    def response(session,url,payload=None):
        if payload is None:return b'metadata'
        requests.append(payload)
        assert [s['colId'] for s in payload['sortModel']]==['Fiscal_Year','CID','Report_Id','Element_Local_Name']
        start=payload['startRow'];assert payload['endRow']==start+100
        result=copy.deepcopy(rows[start:start+100])
        if duplicate[0]:result[-1]=rows[0]
        return json.dumps({'totalCount':len(rows),'rowData':result}).encode()
    monkeypatch.setattr(a,'request',response)
    verify.verify()
    target=tmp_path/'form1_validation.json'
    verify.validate_report(snapshot,json.loads(target.read_text()))
    verify.verify()
    assert sorted(r['startRow'] for r in requests)==[0,100,200]  # cached replay makes no additional requests
    before=target.read_bytes();duplicate[0]=True
    with pytest.raises(ValueError,match='Duplicate'):verify.verify(force=True)
    assert target.read_bytes()==before
