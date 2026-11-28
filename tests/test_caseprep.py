"""Case-brief sources fail closed; role labels never follow the document type."""
from __future__ import annotations

import hashlib
import json
from datetime import date
from pathlib import Path

import fitz
import pytest

from pipeline import caseprep, config
from pipeline.models import AuditReport
from pipeline.patterns import load_reports


def fixture(tmp_path: Path) -> tuple[list[AuditReport], Path, Path]:
    quote = "The Company requests approval of a cost allocation method for its proposed tariff."
    pdf_path = tmp_path / "reference.pdf"
    with fitz.open() as pdf:
        pdf.new_page().insert_text((30, 50), quote, fontsize=9)
        pdf.new_page().insert_text((30, 50), "A different page.")
        pdf.save(pdf_path)
    report = AuditReport(id="reference", company="Utility", company_raw="Utility", jurisdiction="VA",
        collection="state_rate_case", source="Commission", doc_type="final order", structured=False, page_count=2,
        docket="PUR-2025-00001", issued_date=date(2025,1,1), captured_at=date(2026,11,28),
        source_page_url="https://example.gov/case", pdf_download_url="https://example.gov/source.pdf")
    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    a = dict(id="request-1",report_id=report.id,theme="Cost of service & rates",quote=quote,pdf_page=1,
        speaker="Company (request recited in order)",statement_role="request",outcome="not_captured",
        attribution_quote=quote,attribution_page=1,source_url=report.pdf_download_url,pdf_sha256=sha,captured_at="2026-11-28")
    receipt = dict(report_id=report.id,source_url=report.pdf_download_url,pdf_sha256=sha,page_count=2,
        readable_pages=2,scanned_pages=[],extractor="test",verified_at="2026-11-28")
    ap,rp=tmp_path/"annotations.json",tmp_path/"receipts.json"
    ap.write_text(json.dumps([a]));rp.write_text(json.dumps([receipt]))
    return [report],ap,rp


def test_final_order_does_not_promote_company_request(tmp_path: Path) -> None:
    reports,ap,rp=fixture(tmp_path)
    index=caseprep.build_index(reports,ap,rp,tmp_path)
    passage=index["documents"][0]["passages"][0]
    assert passage["statement_role"]=="request"
    assert passage["outcome"]=="not_captured"
    assert not reports[0].findings and not reports[0].structured


@pytest.mark.parametrize("change",["quote","page","attribution","hash","source","role","proposed","duplicate","inventory"])
def test_invalid_sources_and_role_promotion_fail(tmp_path: Path,change: str) -> None:
    reports,ap,rp=fixture(tmp_path);a=json.loads(ap.read_text());r=json.loads(rp.read_text())
    if change=="quote":a[0]["quote"]+=" Invented statement."
    elif change=="page":a[0]["pdf_page"]=2
    elif change=="attribution":a[0]["attribution_quote"]="The Commission approves this tariff."
    elif change=="hash":a[0]["pdf_sha256"]="0"*64
    elif change=="source":a[0]["source_url"]="https://example.gov/other.pdf"
    elif change=="role":a[0]["outcome"]="approved"
    elif change=="proposed":
        reports[0].doc_type="joint proposed order";a[0]["statement_role"]="determination";a[0]["outcome"]="approved"
    elif change=="duplicate":a.append(a[0])
    else:r=[]
    ap.write_text(json.dumps(a));rp.write_text(json.dumps(r))
    with pytest.raises(ValueError):caseprep.build_index(reports,ap,rp,tmp_path)


def test_snapshot_build_and_strict_cache_verification_are_distinct(tmp_path: Path) -> None:
    reports,ap,rp=fixture(tmp_path)
    (tmp_path/"reference.pdf").unlink()
    assert caseprep.build_index(reports,ap,rp)["documents"]
    with pytest.raises(ValueError,match="cache missing"):caseprep.build_index(reports,ap,rp,tmp_path)


def test_receipt_rejects_inconsistent_and_duplicate_scanned_pages() -> None:
    base=dict(report_id="x",source_url="https://example.gov/a.pdf",pdf_sha256="0"*64,page_count=2,
        readable_pages=0,scanned_pages=[1,1],extractor="test",verified_at="2026-11-28")
    with pytest.raises(ValueError):caseprep.Receipt.model_validate(base)


def test_even_unannotated_documents_require_official_sources(tmp_path: Path) -> None:
    reports,ap,rp=fixture(tmp_path)
    ap.write_text("[]")
    reports[0].pdf_download_url="https://example.com/unofficial.pdf"
    rows=json.loads(rp.read_text());rows[0]["source_url"]=reports[0].pdf_download_url
    rp.write_text(json.dumps(rows))
    with pytest.raises(ValueError,match="official HTTPS document source"):
        caseprep.build_index(reports,ap,rp)


def test_duplicate_document_id_cannot_inflate_coverage(tmp_path: Path) -> None:
    reports,ap,rp=fixture(tmp_path)
    with pytest.raises(ValueError,match="duplicate pilot report"):
        caseprep.build_index(reports+reports,ap,rp)


def test_committed_pilot_inventory_and_annotations_match_bake() -> None:
    index=caseprep.build_index(load_reports(config.PROCESSED_DIR),config.DATA_DIR/"case_annotations.json",config.DATA_DIR/"case_document_receipts.json")
    docs=index["documents"];passages=[a for d in docs for a in d["passages"]]
    assert len(passages)>=30
    assert len({(d["jurisdiction"],d["docket"]) for d in docs if d["passages"]})>=10
    assert {d["jurisdiction"] for d in docs}=={"VA","SC"}
    assert len({d["doc_type"] for d in docs if d["passages"]})>=3
    assert any(a["statement_role"]=="request" for a in passages)
    assert any(a["statement_role"]=="determination" for a in passages)
    for d in docs:
        if "proposed order" in d["doc_type"]:
            assert all(a["outcome"]=="not_captured" for a in d["passages"])
    assert index==json.loads((config.SITE_DATA_DIR/"case_preparation.json").read_text())
