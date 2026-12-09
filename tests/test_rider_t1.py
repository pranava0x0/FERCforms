"""The reviewed table fails closed on structure, source drift and arithmetic."""
from pathlib import Path
from types import SimpleNamespace
import json
import hashlib
import pytest
from pipeline import rider_t1
from pipeline.caseprep import Receipt

ROOT=Path(__file__).resolve().parents[1]
TEXT=(ROOT/'tests/fixtures/rider_t1/page10.txt').read_text()


def test_cached_original_reproduces_published_artifact():
    path=ROOT/'data/raw'/f'{rider_t1.REPORT_ID}.pdf'
    if not path.exists():
        pytest.skip('Optional pinned public PDF cache absent; run pipeline.rider_t1 --live')
    actual=rider_t1.build(rider_t1.sources())
    assert actual==json.loads((ROOT/'docs/data/rider_t1_allocation.json').read_text())


def test_reproduces_source_rows_preserves_printed_differences_and_baked_outputs():
    table=rider_t1.parse_table(TEXT)
    assert len(table['rows'])==7
    assert table['rows'][4]['allocated_revenue_usd']=='459189985'
    assert table['printed_totals']['allocated_revenue_usd']=='1538974037'
    assert table['class_sum_minus_printed_total']=={'allocation_factor':'0.00000001','allocated_revenue_usd':'1','forecast_kwh':'-1'}
    baked=json.loads((ROOT/'docs/data/rider_t1_allocation.json').read_text())
    assert all(baked[k]==v for k,v in table.items())
    assert rider_t1.render(baked)==(ROOT/'docs/rider-t1-workpaper.md').read_text()
    assert baked['forecast_period_end']=='2027-08-31' and baked['filed_at']=='2026-08-11'
    assert 'Not actual plant additions' in baked['scope']
    receipt=next(r for r in json.loads((ROOT/'data/case_document_receipts.json').read_text()) if r['report_id']==baked['report_id'])
    assert baked['pdf_sha256']==receipt['pdf_sha256'] and baked['source_url']==receipt['source_url']


@pytest.mark.parametrize('old,new',[
    ('08/31/2027','08/31/2028'), ('260820018','260820019'),
    ('A.  RES','A.  DATACENTER'), ('B. GS-1','A. GS-1'),
    ('0.41937093','0.51937093'), ('$.02243316','$.02243318'),
    ('$645,400,970','$645,401,970'), ('28,769,954,343','28,769,955,343'),
    ('1.00000000','1.00000001'), ('87,579,976,754','87,579,976,760'),
    ('$1538974037','€1538974037'),
])
def test_rejects_unrecognized_or_inconsistent_values(old,new):
    assert old in TEXT
    with pytest.raises(ValueError):rider_t1.parse_table(TEXT.replace(old,new))


def test_rejects_missing_extra_and_reordered_classes():
    lines=TEXT.splitlines();idx=next(i for i,l in enumerate(lines) if l.startswith('A.'))
    for modified in [lines[:idx]+lines[idx+1:],lines[:idx]+[lines[idx]]+lines[idx:]]:
        with pytest.raises(ValueError):rider_t1.parse_table('\n'.join(modified))
    lines[idx],lines[idx+1]=lines[idx+1],lines[idx]
    with pytest.raises(ValueError):rider_t1.parse_table('\n'.join(lines))


def test_failed_live_check_preserves_source_and_published_output(tmp_path,monkeypatch):
    raw=tmp_path/'raw';raw.mkdir();out=tmp_path/'docs/data';out.mkdir(parents=True)
    held=raw/'test.pdf';held.write_bytes(b'held original')
    public=out/'rider_t1_allocation.json';public.write_text('previous reviewed output')
    rec=Receipt(report_id='test',source_url='https://www.scc.virginia.gov/docketsearch/DOCS/test.PDF',
        pdf_sha256=hashlib.sha256(held.read_bytes()).hexdigest(),page_count=1,readable_pages=1,
        scanned_pages=[],extractor='test',verified_at='2026-12-09')
    monkeypatch.setattr(rider_t1.config,'RAW_DIR',raw);monkeypatch.setattr(rider_t1.config,'DATA_DIR',tmp_path)
    monkeypatch.setattr(rider_t1.config,'SITE_DATA_DIR',out)
    monkeypatch.setattr(rider_t1,'sources',lambda:[(SimpleNamespace(id='test'),rec)])
    def changed(session,url,dest,*args):
        dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b'changed source')
    monkeypatch.setattr(rider_t1,'download',changed)
    monkeypatch.setattr('sys.argv',['rider_t1','--live'])
    with pytest.raises(ValueError,match='no new output'):rider_t1.main()
    assert held.read_bytes()==b'held original' and public.read_text()=='previous reviewed output'
    assert not list(raw.rglob('*.live.pdf'))
    receipt=json.loads((tmp_path/'sources/rider-t1-verification.json').read_text())
    assert 'hash changed' in receipt['failures'][0]['error']
    assert json.loads((tmp_path/'ingest_manifest.jsonl').read_text())['status']=='failed'


def test_staff_receipt_and_anticipated_agreement_do_not_become_approval():
    annotations=json.loads((ROOT/'data/case_annotations.json').read_text())
    staff=next(a for a in annotations if a['id']=='ll-va-t1-staff-receipt')
    assert staff['statement_role']=='procedural' and staff['outcome']=='not_captured'
    timeline=json.loads((ROOT/'docs/data/large_load.json').read_text())
    event=next(e for e in timeline['events'] if e['id']=='ll-va-coordination-status')
    assert event['passage']['statement_role']=='reported_position' and event['adoption'] is None
    assert event['outcome']=='not_captured' and event['effective_date'] is None
    assert 'potential agreements' in event['passage']['quote']
