"""Source-layout regression, publication safety and output parity."""
import copy
import csv
import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from pipeline import config, transmission as tx

FIX = Path(__file__).parent / 'fixtures' / 'transmission'
SERIES = json.loads((config.TRANSMISSION_DIR / 'series.json').read_text())


@pytest.mark.parametrize('year,total,high', [(2010,1440.3,112), (2012,1566,170.1), (2023,251.4,0), (2024,369.9,125), (2025,782.9,1.8)])
def test_source_layouts(monkeypatch,year,total,high):
    fixture=json.loads((FIX/f'{year}.json').read_text())
    page=SimpleNamespace(extract_text=lambda:fixture['text'],extract_words=lambda:fixture['words'])
    monkeypatch.setattr(tx.pdfplumber,'open',lambda _:nullcontext(SimpleNamespace(pages=[page])))
    r=tx.parse_miles(b'',year,f'ferc-{year}')
    assert r.total==total
    assert r.bands['≥500 kV']==high
    # Catch reading last year's cumulative or the monthly column instead.
    assert r.bands==next(r['bands'] for r in SERIES['observations'] if r['year']==year and r['report_year']==year)
    with pytest.raises(ValueError,match='reporting year'):
        tx.parse_miles(b'',year+1,f'ferc-{year}')
    if year > 2010:
        prior = tx.parse_miles(b'',year,f'ferc-{year}',prior=True)
        held = next(r for r in SERIES['observations'] if r['year']==year-1 and r['report_year']==year)
        assert prior.total == held['total']
        assert prior.bands == held['bands']


def test_svg_digitization_and_format_change():
    content=(FIX/'eia-capex.svg').read_bytes()
    rows=tx.parse_spending(content)
    assert len(rows)==21 and rows[-1].billion_2023_usd==27.7
    assert all(r.approximate for r in rows)
    assert [r.model_dump() for r in rows]==SERIES['spending']
    for old,new in [(b'2023 U.S. dollars',b'2025 U.S. dollars'),(b'#5D9732',b'#123456'),(b'131.5 183.5 131.5 904.5',b'131.5 100 131.5 904.5')]:
        with pytest.raises(ValueError):tx.parse_spending(content.replace(old,new))


@pytest.mark.parametrize('mutation', ['missing_year','duplicate_year','wrong_total','wrong_band','missing_receipt','wrong_url','exact_spending','wrong_year','missing_last_year','missing_observation','stale_selection'])
def test_reject_corruption(mutation):
    d=copy.deepcopy(SERIES)
    if mutation=='missing_year':d['miles'].pop(3)
    if mutation=='duplicate_year':d['miles'].append(d['miles'][0])
    if mutation=='wrong_total':d['miles'][0]['total']+=100
    if mutation=='wrong_band':d['miles'][0]['source_bands']['500 kV']+=1
    if mutation=='missing_receipt':d['receipts'].pop()
    if mutation=='wrong_url':d['receipts'][0]['url']='https://example.com/a.pdf'
    if mutation=='exact_spending':d['spending'][0]['approximate']=False
    if mutation=='wrong_year':d['miles'][0]['year']=2009
    if mutation=='missing_last_year':d['miles'].pop()
    if mutation=='missing_observation':d['observations'].pop(0)
    if mutation=='stale_selection':d['miles'][0]=d['observations'][0]
    with pytest.raises(ValueError):tx.validate_series(d)


@pytest.mark.parametrize('url',['http://www.ferc.gov/a.pdf','https://ferc.gov.example.com/a','https://example.com/a.pdf','https://user@www.ferc.gov/a'])
def test_official_sources_only(url):
    with pytest.raises(ValueError):tx.official(url)


def test_bake_parity_and_evidence(tmp_path):
    reports=json.loads((config.SITE_DATA_DIR/'reports.json').read_text())
    tx.bake(tmp_path,reports)
    for name in ['transmission.json','transmission.csv']:
        assert (tmp_path/name).read_bytes()==(config.SITE_DATA_DIR/name).read_bytes()
    data=json.loads((tmp_path/'transmission.json').read_text())
    for e in data['evidence']:
        report=next(r for r in reports if r['id']==e['id'])
        assert any(x['quote']==e['quote'] and x['pdf_page']==e['pdf_page'] for x in report['topic_evidence']['excerpts'])
    rows=list(csv.DictReader((tmp_path/'transmission.csv').open()))
    assert all(not r['approx_capex_billion_2023_usd'] for r in rows if int(r['year'])>2023)
    assert rows[2]['total_miles']=='2374.6'
    js=(config.DOCS_DIR/'js/transmission.mjs').read_text()
    assert f"const bands = {tx.BANDS};" in js


def test_failed_refresh_preserves_publication(monkeypatch,tmp_path):
    original=(config.TRANSMISSION_DIR/'series.json').read_bytes()
    (tmp_path/'series.json').write_bytes(original)
    monkeypatch.setattr(config,'TRANSMISSION_DIR',tmp_path)
    monkeypatch.setattr(tx,'sources',lambda:[{'id':'broken','url':'https://www.ferc.gov/example.pdf'}])
    def fail(*args):raise ValueError('changed layout')
    monkeypatch.setattr(tx,'fetch',fail)
    with pytest.raises(ValueError,match='published series unchanged'):tx.refresh()
    assert (tmp_path/'series.json').read_bytes()==original
    assert json.loads((tmp_path/'ingest_log.jsonl').read_text())['doc_id']=='broken'


def test_cache_hash_and_identity(monkeypatch,tmp_path):
    monkeypatch.setattr(config,'TRANSMISSION_CACHE',tmp_path)
    receipt=SERIES['receipts'][0]
    (tmp_path/'ferc-2010.json').write_text(json.dumps(receipt))
    (tmp_path/receipt['sha256']).write_bytes(b'corrupt')
    with pytest.raises(ValueError,match='hash mismatch'):tx.fetch(tx.sources()[0])
