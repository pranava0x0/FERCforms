"""State discovery must preserve source identity and require reviewed bytes."""
import json
from pathlib import Path

import fitz
import pytest

from pipeline import discover_state_portals as portals
from pipeline.sources import SourceSeed


def test_state_selectors_exclude_docx_and_collapse_repeated_oregon_links():
    ga = '''<a href="https://services.psc.ga.gov/api/v1/External/Public/Get/Document/DownloadFile/1/2">Order.docx</a>
    <a href="https://services.psc.ga.gov/api/v1/External/Public/Get/Document/DownloadFile/1/3">1.pdf</a>'''
    assert len(portals.document_links(ga, 'https://psc.ga.gov/', 'GA')) == 1
    ore = '<a href="orders.asp?OrderNumber=24-447">24-447</a><a href="orders.asp?OrderNumber=24-447"></a>'
    assert len(portals.document_links(ore, 'https://apps.puc.state.or.us/edockets/docket.asp', 'OR')) == 1
    with pytest.raises(ValueError, match='Unexpected'):
        portals.document_links('<a href="https://evil.gov/auditsearch/Reports/x.pdf">Audit</a>', 'https://ohioauditor.gov/', 'OH')


def test_redirect_cannot_escape_state(tmp_path, monkeypatch):
    from tests.test_discover_ca import Session, Response
    from pipeline import discover_ca
    monkeypatch.setattr(discover_ca.time, 'sleep', lambda _: None)
    session = Session(Response({'Location': 'https://example.gov/a.pdf'}, [], True))
    with pytest.raises(ValueError, match='Unexpected'):
        portals.download(session, 'https://psc.ga.gov/a.pdf', tmp_path/'a.pdf', 100, lambda u: portals.validate('GA', u))
    assert session.urls == ['https://psc.ga.gov/a.pdf']


def test_reviewed_ingestion_is_idempotent_and_refuses_mutation(tmp_path, monkeypatch):
    data = tmp_path/'data'
    raw = data/'raw'
    processed = data/'processed'
    raw.mkdir(parents=True)
    for key, value in [('DATA_DIR', data), ('RAW_DIR', raw), ('PROCESSED_DIR', processed)]:
        monkeypatch.setattr(portals.config, key, value)
    pdf = raw/'source.pdf'
    with fitz.open() as doc:
        page = doc.new_page()
        page.insert_text((72,72), 'Utility review source caption for fixture ' * 3)
        doc.save(pdf)
    seed = SourceSeed(id='or-case', company='PacifiCorp', collection='state_rate_case', jurisdiction='OR',
                      source='Oregon PUC', doc_type='Order', pdf_url='https://apps.puc.state.or.us/orders/test.pdf',
                      source_page_url='https://apps.puc.state.or.us/edockets/test', captured_at='2026-09-24',
                      source_note='Caption reviewed.', parse=False, fetch=True).model_dump(mode='json')
    record = {'url':seed['pdf_url'], 'source_page_url':seed['source_page_url'], 'cache_path':'data/raw/source.pdf',
              'pdf_sha256':portals.digest(pdf), 'page_count':1, 'reviewed_metadata':seed.copy()}
    seeds, receipt = tmp_path/'seed.json', tmp_path/'receipt.json'
    portals.write_json(seeds,[seed]); portals.write_json(receipt,{'jurisdiction':'OR','candidates':[record]})
    portals.ingest(seeds,receipt)
    report = processed/'or-case'/'report.json'
    before = report.read_bytes()
    portals.ingest(seeds,receipt)
    assert report.read_bytes() == before
    seed['company']='Wrong utility'
    portals.write_json(seeds,[seed])
    with pytest.raises(ValueError, match='reviewed metadata'):
        portals.ingest(seeds,receipt)
    assert report.read_bytes() == before
    portals.write_json(seeds,[record['reviewed_metadata']])
    pdf.write_bytes(b'changed')
    with pytest.raises(ValueError, match='hash differs'):
        portals.ingest(seeds,receipt)


def test_sc_orders_table_excludes_compliance_and_proposed_filings():
    html='''<table><tr><td>2025-757 Final Order</td><td><a href="/Attachments/Order/57f7c237-b3d5-49ed-8535-ea2fdbee50d5">PDF</a></td></tr>
    <tr><td>Compliance with 2025-757</td><td><a href="/Attachments/Matter/5dfc0e6b-0234-41be-82f6-231b6637a47d">Cover sheet</a></td></tr></table>'''
    rows=portals.document_links(html,'https://dms.psc.sc.gov/Web/Dockets/Detail/119377','SC')
    assert len(rows)==1 and '2025-757 Final Order' in rows[0]['label']
    with pytest.raises(ValueError):portals.validate('SC','https://example.gov/Attachments/Order/a')


def test_va_returned_names_only_and_sensitive_versions_excluded():
    docs=[dict(Document_Name='Final Order',FileName='8fy601!.PDF',Date_Filed='2026-11-24',DocID=1),
          dict(Document_Name='Confidential testimony',FileName='private.PDF',Date_Filed='2026-11-24',DocID=2)]
    rows=portals.va_links(docs,'https://www.scc.virginia.gov/DocketSearchAPI/breeze/CaseDetails/GetDocuments')
    assert len(rows)==1 and rows[0]['url'].endswith('8fy601%21.PDF')
    docs[0]['FileName']='../../unrelated.PDF'
    with pytest.raises(ValueError):portals.va_links(docs,'https://www.scc.virginia.gov/')


def test_va_requires_exact_case_identity(monkeypatch):
    monkeypatch.setattr(portals,'fetch_index',lambda *args: ('[{"Case_Number":"PUR-2025-00001","MATTER_NO":1}]','url'))
    with pytest.raises(ValueError,match='identity'):portals.va_index(None,'PUR-2026-00131',{})
    with pytest.raises(ValueError,match='exact PUR'):portals.va_index(None,"PUR-2026-00131' or 1 eq 1",{})
