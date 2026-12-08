"""Guard financial measure, filing selection, source nils and export integrity."""
import copy
import json
import io
import zipfile
from decimal import Decimal
from pathlib import Path

import pytest
from pipeline import config
from pipeline import transmission_accounts as accounts

SNAPSHOT = json.loads((config.TRANSMISSION_DIR/'plant_additions.json').read_text())


def filing(**changes):
    row = {'year':2025,'cid':'C000001','company':'Example Utility','report_id':'1',
           'accepted_at':'2026-04-01T00:00:00Z','submission_type':'O',
           'additions_usd':{'Total':'100.25','StationEquipment':'90.25'},'footnoted_accounts':[]}
    row.update(changes)
    return accounts.Filing.model_validate(row)


def test_select_whole_latest_filing_without_filling_omitted_facts():
    old = filing()
    new = filing(report_id='2',accepted_at='2026-05-01T00:00:00Z',submission_type='R',
                 additions_usd={'Total':None,'PolesAndFixtures':'20'})
    assert accounts.latest_filings([new,old]) == [new]
    summary = accounts.summarize([old,new])[0]
    assert summary['missing_totals'] == 1 and summary['respondents'] == 0
    assert summary['billion_nominal_usd'] is None
    assert summary['total_usd'] == '0'  # count exposes an empty aggregate, not a zero observation


def test_equal_timestamp_revisions_are_ambiguous():
    with pytest.raises(ValueError,match='Tied'):
        accounts.latest_filings([filing(),filing(report_id='2')])
    with pytest.raises(ValueError,match='Duplicate'):
        accounts.latest_filings([filing(),filing()])


def test_cents_negative_adjustments_and_missing_components_survive():
    f = filing(additions_usd={'Total':'100.25','StationEquipment':'101.25','PolesAndFixtures':'-1','UndergroundConduit':None})
    row = accounts.summarize([f])[0]
    assert row['total_usd'] == '100.25' and row['component_difference_usd'] == '0.00'
    assert row['components_usd']['PolesAndFixtures'] == '-1'
    assert row['component_reporters']['UndergroundConduit'] == 0
    assert not row['reconciliation_gaps']


@pytest.mark.parametrize('change',[{'additions_usd':{'unknown':'1'}},{'additions_usd':{'Total':'NaN'}},
                                  {'additions_usd':{'Total':'0.001'}},{'footnoted_accounts':['absent']},
                                  {'accepted_at':'2026-04-01T00:00:00'}])
def test_reject_invalid_filing(change):
    with pytest.raises(ValueError):filing(**change)


def test_source_snapshot_reconciles_with_disclosed_gaps(tmp_path):
    filings = accounts.validate_snapshot(SNAPSHOT)
    assert len(filings) == 2638
    rows = accounts.summarize(filings)
    assert [r['year'] for r in rows] == list(range(2011,2026))
    assert sum(r['missing_totals'] for r in rows) == 6
    assert rows[-1]['total_usd'] == '35596312732'
    assert rows[-1]['respondents'] == 190
    assert rows[-1]['component_difference_usd'] == '26460'
    assert any(g['cid']=='C001315' and g['difference_usd']=='26461' for g in rows[-1]['reconciliation_gaps'])
    assert rows[-3]['total_usd'] == '27126376149.25'
    payload = accounts.bake(tmp_path)
    assert payload == json.loads((config.SITE_DATA_DIR/'transmission.json').read_text())['plant_additions']
    assert (tmp_path/'transmission_accounts.csv').read_bytes() == (config.SITE_DATA_DIR/'transmission_accounts.csv').read_bytes()


@pytest.mark.parametrize('change',['count','source','hash','missing_fact'])
def test_reject_corrupt_snapshot(change):
    data=copy.deepcopy(SNAPSHOT)
    if change=='count':data['receipt']['row_count']-=1
    if change=='source':data['receipt']['source_url']='https://example.com'
    if change=='hash':data['receipt']['export_sha256']='bad'
    if change=='missing_fact':data['filings'][0]['additions_usd'].popitem()
    with pytest.raises(ValueError):accounts.validate_snapshot(data)


def test_raw_period_unit_and_duplicate_guards():
    rows=json.loads((Path(__file__).parent/'fixtures/transmission/plant-facts.json').read_text())
    parsed=accounts.parse_facts(rows)
    assert parsed
    for key,value in [('Unit_Local_Name','kWh'),('Form_Type','3Q'),('Report_Period','Q1'),
                      ('Dimension_Local_Name','ByStateAxis'),('Period_End','2025-04-01T00:00:00Z'),
                      ('Fact_Numerical_Value','99999999')]:
        bad=copy.deepcopy(rows);bad[0][key]=value
        with pytest.raises(ValueError):accounts.parse_facts(bad)
    with pytest.raises(ValueError,match='duplicate fact'):
        accounts.parse_facts(rows+rows[:1])


def test_export_sparse_cells_dates_and_layout_rejection():
    columns=['Accepted_Timestamp','Period_Start','Period_End','Period_Instant','Fact_Value']
    header=''.join(f'<c r="{chr(65+i)}1" t="str"><v>{v}</v></c>' for i,v in enumerate(columns))
    xml='<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData><row r="1">'+header+'</row><row r="2"><c r="A2"><v>46023</v></c><c r="B2"><v>45658</v></c><c r="C2"><v>46023</v></c><c r="E2"><v>100.25</v></c></row></sheetData></worksheet>'
    def pack(text):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w') as z:z.writestr('xl/worksheets/sheet1.xml',text)
        return stream.getvalue()
    row=accounts.read_export(pack(xml),columns)[0]
    assert row['Period_Start']=='2025-01-01T00:00:00Z'
    assert row['Period_End']=='2026-01-01T00:00:00Z'
    assert row['Period_Instant'] is None and row['Fact_Value']=='100.25'
    for bad in [xml.replace('Fact_Value','Changed'),xml.replace('<v>100.25</v>','<f>1+1</f><v>2</v>'),xml.replace('r="2"','r="3"')]:
        with pytest.raises(ValueError):accounts.read_export(pack(bad),columns)


def test_explorer_pairs_population_preserves_nils_negatives_and_whole_revisions():
    rows = [filing(additions_usd={'Total':'100','StationEquipment':'-10'}),
            filing(cid='C000002',report_id='2',additions_usd={'Total':'900'}),
            filing(cid='C000003',report_id='3',additions_usd={'Total':None,'StationEquipment':'30'}),
            filing(cid='C000004',report_id='4',additions_usd={'Total':'0','StationEquipment':'0'})]
    overview, utilities = accounts.explorer_data(rows)
    year = overview['years'][0]
    assert year['total_reporters'] == 3 and year['missing_totals'] == 1
    assert year['accounts']['StationEquipment'] == {'additions_usd':'-10','matched_total_usd':'100','reporters':2}
    assert year['accounts']['UndergroundConduit'] == {'additions_usd':None,'matched_total_usd':None,'reporters':0}
    assert utilities['C000003'][0]['additions_usd']['StationEquipment'] == '30'
    assert utilities['C000003'][0]['component_difference_usd'] is None
    assert utilities['C000001'][0]['component_difference_usd'] == '110'
    revised = filing(report_id='5',accepted_at='2026-07-01T00:00:00Z',additions_usd={'Total':'100'})
    overview, utilities = accounts.explorer_data([rows[0],revised])
    assert overview['years'][0]['accounts']['StationEquipment']['additions_usd'] is None
    assert utilities['C000001'][0]['report_id'] == '5'


def test_explorer_baked_outputs_match_validated_snapshot():
    overview, utilities = accounts.explorer_data(accounts.validate_snapshot(SNAPSHOT))
    public = json.loads((config.SITE_DATA_DIR/'transmission_explorer.json').read_text())
    assert {k:public[k] for k in overview} == overview
    raw = (config.SITE_DATA_DIR/'transmission_utilities.json').read_bytes()
    assert public['utilities_sha256'] == accounts.digest(raw)
    assert json.loads(raw) == utilities
    assert public['source']['export_sha256'] == SNAPSHOT['receipt']['export_sha256']
