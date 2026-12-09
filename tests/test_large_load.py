"""Cross-source adoption/date links and published chronology must remain honest."""
import copy
import json
from pathlib import Path

import pytest
from pipeline import large_load, caseprep, config
from pipeline.patterns import load_reports

ROOT=Path(__file__).resolve().parents[1]

def inputs():
    return (json.loads((ROOT/'docs/data/case_preparation.json').read_text()),
            json.loads((ROOT/'data/large_load_terms.json').read_text()))

def test_baked_timeline_and_source_inventory():
    index,terms=inputs()
    actual=large_load.build(index,ROOT/'data/large_load_terms.json')
    assert actual==json.loads((ROOT/'docs/data/large_load.json').read_text())
    assert len(actual['events'])==24
    assert len({e['report_id'] for e in actual['events']})==11
    assert [e['issued_date'] for e in actual['events']]==sorted(e['issued_date'] for e in actual['events'])
    apco=next(e for e in actual['events'] if e['id']=='ll-apco-minimum-demand')
    assert apco['passage']['statement_role']=='recommendation'
    assert apco['passage']['outcome']=='not_captured'
    assert apco['adoption']['pdf_page']==9 and apco['outcome']=='adopted'
    assert apco['effective_date'] is None
    reduction=next(e for e in actual['events'] if e['id']=='ll-dominion-capacity-reduction')
    assert 'agrees to assume the associated capacity.' in reduction['passage']['quote']
    assert reduction['passage']['quote'].endswith('month notice.')
    sc=next(e for e in actual['events'] if e['id']=='ll-sc-workshop-schedule')
    assert sc['passage']['statement_role']=='procedural'
    assert sc['categories']==['process']
    assert all(e['effective_date']=='2027-01-01' for e in actual['events'] if e['effective_date'])

@pytest.mark.parametrize('mutation',['unknown','cross_document','false_adoption','request_adoption','date_missing','date_wrong','date_unapproved','duplicate','category'])
def test_invalid_links_fail_closed(tmp_path,mutation):
    index,terms=inputs();t=next(t for t in terms if t['annotation_id']=='ll-apco-minimum-demand')
    if mutation=='unknown':t['context_ids']=['invented']
    elif mutation=='cross_document':t['context_ids']=['ll-dominion-gs5-eligibility']
    elif mutation=='false_adoption':t['adoption_id']='ll-apco-contract'
    elif mutation=='request_adoption':
        next(a for d in index['documents'] for a in d['passages'] if a['id']==t['annotation_id'])['statement_role']='request'
    elif mutation=='date_missing':t['effective_date']='2027-01-01'
    elif mutation=='date_wrong':
        d=next(x for x in terms if x['annotation_id']=='ll-dominion-contract');d['effective_date']='2028-01-01'
    elif mutation=='date_unapproved':
        d=next(x for x in terms if x['annotation_id']=='ll-dominion-contract')
        a=next(a for doc in index['documents'] for a in doc['passages'] if a['id']==d['annotation_id']);a['outcome']='not_captured'
    elif mutation=='duplicate':terms.append(copy.deepcopy(t))
    else:t['categories']=['invented']
    path=tmp_path/'terms.json';path.write_text(json.dumps(terms))
    with pytest.raises(ValueError):large_load.build(index,path)

def test_new_sc_orders_remain_metadata_only_and_unique():
    from pipeline.sources import load_seed
    seeds=load_seed(ROOT/'data/seeds/sc_psc_large_load.json')
    reports={r.id:r for r in load_reports(config.PROCESSED_DIR)}
    urls=[s.pdf_url for p in config.SEEDS_DIR.glob('*.json') for s in load_seed(p)]
    assert len(seeds)==3
    for s in seeds:
        assert urls.count(s.pdf_url)==1
        assert not reports[s.id].structured and not reports[s.id].findings
        assert reports[s.id].page_count>0


def test_live_changed_source_fails_with_durable_log_and_removes_temporary_pdf(tmp_path,monkeypatch):
    data={'events':[{'report_id':'x','jurisdiction':'SC','passage':{'source_url':'https://dms.psc.sc.gov/Attachments/Order/x','pdf_sha256':'0'*64}}]}
    monkeypatch.setattr(config,'DATA_DIR',tmp_path);monkeypatch.setattr(config,'RAW_DIR',tmp_path/'raw')
    def changed(session,url,path,*args):
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'changed source');return url
    monkeypatch.setattr(large_load,'download',changed)
    with pytest.raises(ValueError,match='live source checks failed'):large_load.verify_live(data)
    receipt=json.loads((tmp_path/'sources/large-load-verification.json').read_text())
    assert receipt['failures'][0]['retryable'] is False
    assert 'hash changed' in receipt['failures'][0]['error']
    assert (tmp_path/'ingest_log.jsonl').exists()
    assert not list((tmp_path/'raw/large_load').glob('*.pdf'))


def test_va_application_terms_are_requests_with_no_effective_date():
    index,_=inputs()
    events=large_load.build(index,ROOT/'data/large_load_terms.json')['events']
    proposed=[e for e in events if e['id'].startswith('ll-va-proposed-')]
    assert len(proposed)==6
    for e in proposed:
        assert e['passage']['statement_role']=='request'
        assert e['outcome']=='not_captured' and e['adoption'] is None
        assert e['effective_date'] is None and e['effective_basis'] is None
        assert e['issued_date']=='2026-10-29'
        assert any('This Filing Effective XX-XX-XX.' in a['quote'] for a in e['context'])
    ciac=next(e for e in proposed if e['id']=='ll-va-proposed-ciac')
    assert 'minus the Transmission Revenue Credit' in ciac['passage']['quote']
    assert any('CIAC is not required' in a['quote'] for a in ciac['context'])
    process=next(e for e in events if e['id']=='ll-va-direct-connect-docket')
    assert process['passage']['statement_role']=='procedural' and process['outcome']=='continued'


def test_new_va_sources_are_metadata_only_with_unique_provenance():
    from pipeline.sources import load_seed
    seeds=load_seed(ROOT/'data/seeds/va_scc_large_load_expansion.json')
    reports={r.id:r for r in load_reports(config.PROCESSED_DIR)}
    urls=[s.pdf_url for p in config.SEEDS_DIR.glob('*.json') for s in load_seed(p)]
    assert len(seeds)==2
    for seed in seeds:
        assert urls.count(seed.pdf_url)==1
        report=reports[seed.id]
        assert not report.structured and not report.findings
        assert report.page_count in {2,27}
        assert seed.captured_at.isoformat()=='2026-12-09'
