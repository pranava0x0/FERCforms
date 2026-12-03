"""Source-topic evidence stays page-verifiable and separate from findings."""
from __future__ import annotations

from datetime import date
from pathlib import Path
import json
import sys

import fitz
import pytest

from pipeline import build, evidence, llmstxt, patterns
from pipeline.models import AuditReport


def _fixture(tmp_path: Path) -> tuple[AuditReport, Path]:
    path = tmp_path / "reference.pdf"
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 40), "FINAL ORDER")
        page.insert_textbox(fitz.Rect(40, 100, 550, 300),
            "The applicant proposed a cost allocation method for large customers. "
            "Staff recommended additional review of the minimum demand requirements "
            "and their relationship to service costs before the next proceeding.", fontsize=11)
        page = pdf.new_page()
        page.insert_text((40, 40), "Depreciation .............. 12")
        pdf.save(path)
    report = AuditReport(
        id="ref", company="Utility", company_raw="Utility", collection="state_rate_case",
        jurisdiction="VA", source="Commission", source_page_url="https://example.gov/case",
        pdf_download_url="https://example.gov/order.pdf", captured_at=date(2026, 11, 28),
        page_count=2, structured=False,
    )
    return report, path


def test_whole_source_block_caption_page_and_keyword(tmp_path: Path) -> None:
    report, path = _fixture(tmp_path)
    item = evidence.build_evidence(report, path)
    evidence.verify_pdf(item, report, path)
    assert item.document_label == "FINAL ORDER"
    assert item.page_count == 2
    assert len(item.excerpts) == 1
    excerpt = item.excerpts[0]
    assert excerpt.theme == "Cost of service & rates"
    assert excerpt.pdf_page == 1
    assert excerpt.quote.startswith("The applicant")
    assert excerpt.quote.endswith("proceeding.")
    assert "Staff recommended" in excerpt.quote
    assert "Depreciation" not in [e.theme for e in item.excerpts]


@pytest.mark.parametrize("change", ["source", "page", "quote", "keyword", "hash", "caption"])
def test_source_verification_rejects_tampered_evidence(tmp_path: Path, change: str) -> None:
    report, path = _fixture(tmp_path)
    item = evidence.build_evidence(report, path)
    if change == "source":
        item.source_url = "https://other.gov/other.pdf"
    elif change == "page":
        item.excerpts[0].pdf_page = 2
    elif change == "quote":
        item.excerpts[0].quote += " An invented finding about cost allocation."
    elif change == "keyword":
        item.excerpts[0].keyword = "not a canonical keyword"
    elif change == "hash":
        item.pdf_sha256 = "0" * 64
    else:
        item.document_label = "ORDER DENYING APPLICATION"
    with pytest.raises(ValueError):
        evidence.verify_pdf(item, report, path)


def test_topics_do_not_create_findings_recommendations_or_harm(tmp_path: Path) -> None:
    report, path = _fixture(tmp_path)
    item = evidence.build_evidence(report, path)
    items = {report.id: item}
    summary = patterns.summarize([report], items)
    stat = next(t for t in summary.themes if t.theme == "Cost of service & rates")
    assert stat.evidence_count == 1 and stat.evidence_report_count == 1
    assert summary.finding_count == summary.recommendation_count == 0
    baked = build.bake_report_dicts([report], items)[0]
    assert baked["findings"] == [] and baked["cost_to_customers"] is False
    assert baked["topic_evidence"]["excerpts"][0]["pdf_page"] == 1
    assert "Cost of service & rates" in baked["themes"]
    full = llmstxt.build_full([report], summary, {}, evidence=items)
    ctx = llmstxt.build_ctx([report], summary, {}, evidence=items)
    assert item.excerpts[0].quote in full
    assert "PDF p. 1" in ctx and "topics do not imply adoption" in ctx
    assert "State Rate Cases (Reference)" in ctx


def test_keyword_boundaries_and_reference_only_terms() -> None:
    assert not evidence.keyword_present("tariff", "antixtariffx")
    assert evidence.keyword_present("capitaliz", "capitalization")
    assert "cost allocation" not in dict(patterns.THEME_RULES)["Cost of service & rates"]
    assert "cost allocation" in evidence.EVIDENCE_RULES["Cost of service & rates"]


def test_curated_excerpts_survive_regeneration_and_source_drift_fails(tmp_path: Path) -> None:
    report, path = _fixture(tmp_path)
    automatic = evidence.build_evidence(report, path)
    curated = automatic.model_copy(deep=True)
    curated.excerpts[0].quote = "Staff recommended additional review of the minimum demand requirements and their relationship to service costs before the next proceeding."
    curated.excerpts[0].keyword = "minimum demand"
    merged = evidence.merge_curated(automatic, curated)
    evidence.verify_pdf(merged, report, path)
    assert merged.excerpts == curated.excerpts
    curated.pdf_sha256 = "0" * 64
    with pytest.raises(ValueError, match="curated source mismatch"):
        evidence.merge_curated(automatic, curated)


def test_committed_sidecars_validate_without_raw_cache() -> None:
    from pipeline import config
    reports = patterns.load_reports(config.PROCESSED_DIR)
    items = evidence.load_evidence(config.PROCESSED_DIR, reports)
    by_id = {r.id: r for r in reports}
    for item in items.values():
        assert not by_id[item.id].structured
        assert item.excerpts
        evidence.validate_evidence(item, by_id[item.id])


def test_regeneration_removes_stale_topic_after_source_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report, pdf = _fixture(tmp_path)
    data = tmp_path / "data"
    processed = data / "processed"
    report_dir = processed / report.id
    report_dir.mkdir(parents=True)
    raw = data / "raw"
    raw.mkdir()
    cached = raw / f"{report.id}.pdf"
    cached.write_bytes(pdf.read_bytes())
    (report_dir / "report.json").write_text(report.model_dump_json())
    monkeypatch.setattr(evidence.config, "DATA_DIR", data)
    monkeypatch.setattr(evidence.config, "RAW_DIR", raw)
    monkeypatch.setattr(evidence.config, "PROCESSED_DIR", processed)
    monkeypatch.setattr(evidence, "publishable_reports", lambda path, **_: patterns.load_reports(path))
    monkeypatch.setattr(sys, "argv", ["evidence", "--ids", report.id])
    assert evidence.main() == 0
    sidecar = report_dir / "evidence.json"
    assert sidecar.exists()
    cached.unlink()
    with fitz.open() as doc:
        doc.new_page().insert_text((40, 40), "An unrelated document.")
        doc.save(cached)
    with pytest.raises(ValueError, match="cached PDF changed"):
        evidence.load_evidence(processed, [report])
    assert evidence.main() == 0
    assert not sidecar.exists()


def test_standalone_llms_cli_keeps_topic_evidence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    report, pdf = _fixture(tmp_path)
    item = evidence.build_evidence(report, pdf)
    monkeypatch.setattr(llmstxt, "publishable_reports", lambda _path, **_: [report])
    monkeypatch.setattr(evidence, "load_evidence", lambda _path, _reports: {report.id: item})
    monkeypatch.setattr(sys, "argv", ["llmstxt", "--out", str(tmp_path)])
    llmstxt.main()
    assert item.excerpts[0].quote in (tmp_path / "llms-full.txt").read_text()
    assert "PDF p. 1" in (tmp_path / "llms-ctx.txt").read_text()
    assert "1 topic excerpt(s)" in (tmp_path / "llms.txt").read_text()


def test_reviewed_state_paragraphs_reach_published_evidence() -> None:
    from pipeline import config
    from pipeline.models import DocumentEvidence
    reports = patterns.load_reports(config.PROCESSED_DIR)
    sidecars = evidence.load_evidence(config.PROCESSED_DIR, reports)
    rows = json.loads((config.DATA_DIR / "topic_evidence_curated.json").read_text())
    assert rows
    for row in rows:
        curated = DocumentEvidence.model_validate(row)
        assert curated.id in sidecars
        published = sidecars[curated.id]
        assert curated.pdf_sha256 == published.pdf_sha256
        assert all(excerpt in published.excerpts for excerpt in curated.excerpts)
