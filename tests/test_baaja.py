"""Legal source checks reject changed bytes, wrong physical pages and unreviewed input."""
import copy
import json
from pathlib import Path
import fitz
import pytest
from pipeline import baaja


def synthetic():
    with fitz.open() as doc:
        doc.new_page().insert_text((72,72),'Caption only on page one.')
        doc.new_page().insert_text((72,72),'A precise public source passage on page two.')
        raw=doc.tobytes()
    row={'version':1,'reviewed_at':'2026-12-08','scope':'Synthetic test',
         'sources':[{'id':'test','url':'https://www.govinfo.gov/example.pdf','kind':'pdf','title':'Synthetic','version':'Test','sha256':baaja.sha(raw)}],
         'excerpts':[{'id':'quote','source':'test','section':'Example','page':2,'quote':'A precise public source passage on page two.'}],
         'ideas':[{'title':'Example','priority':'High','citations':['quote'],'held':'Held','missing':'Missing','gate':'Check'}]}
    return row,raw


def test_exact_physical_page_and_hash_required():
    row,raw=synthetic();baaja.validate_bytes(baaja.Assessment.model_validate(row),{'test':raw})
    row['excerpts'][0]['page']=1
    with pytest.raises(ValueError,match='physical page'):
        baaja.validate_bytes(baaja.Assessment.model_validate(row),{'test':raw})
    row['excerpts'][0]['page']=2
    with pytest.raises(ValueError,match='bytes changed'):
        baaja.validate_bytes(baaja.Assessment.model_validate(row),{'test':raw+b'changed'})


def test_failed_live_refresh_preserves_receipts_and_publication(tmp_path,monkeypatch):
    row,raw=synthetic();root=tmp_path/'canonical';root.mkdir();cache=tmp_path/'cache';cache.mkdir()
    (root/'assessment.json').write_text(json.dumps(row))
    receipts={'test':{'url':row['sources'][0]['url'],'sha256':baaja.sha(raw),'bytes':len(raw),'captured_at':'2026-12-01'}}
    (root/'receipts.json').write_text(json.dumps(receipts));(cache/baaja.sha(raw)).write_bytes(raw)
    monkeypatch.setattr(baaja,'ROOT',root);monkeypatch.setattr(baaja,'CACHE',cache)
    monkeypatch.setattr(baaja,'download',lambda source:raw+b'changed')
    with pytest.raises(ValueError,match='hash changed'):baaja.run('validate',live=True)
    assert json.loads((root/'receipts.json').read_text())==receipts
    assert (cache/baaja.sha(raw)).read_bytes()==raw
    event=json.loads((root/'ingest_log.jsonl').read_text())
    assert event['status']=='failed' and event['resume']


def test_unapproved_source_and_unknown_citations_fail(tmp_path,monkeypatch):
    row,_=synthetic();monkeypatch.setattr(baaja,'ROOT',tmp_path)
    row['sources'][0]['url']='https://www.govinfo.gov.attacker.example/f.pdf'
    (tmp_path/'assessment.json').write_text(json.dumps(row))
    with pytest.raises(ValueError,match='official roster'):baaja.model()
    row['sources'][0]['url']='https://www.govinfo.gov/example.pdf';row['ideas'][0]['citations']=['absent']
    (tmp_path/'assessment.json').write_text(json.dumps(row))
    with pytest.raises(ValueError,match='Unknown idea citation'):baaja.model()


def test_published_assessment_matches_reviewed_records():
    data=baaja.model();receipts=json.loads((baaja.ROOT/'receipts.json').read_text())
    assert baaja.render(data,receipts)==(baaja.config.DOCS_DIR/'baaja-tool-assessment.md').read_text()
    assert all(receipts[s.id]['sha256']==s.sha256 and receipts[s.id]['url']==s.url for s in data.sources)


def test_held_originals_validate_when_cached():
    data=baaja.model()
    if not all((baaja.CACHE/s.sha256).exists() for s in data.sources):
        pytest.skip('Optional official-source byte cache not present')
    baaja.validate_bytes(data,{s.id:(baaja.CACHE/s.sha256).read_bytes() for s in data.sources})
