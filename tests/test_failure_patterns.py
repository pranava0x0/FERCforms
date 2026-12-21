"""Recurring audit-failure patterns: plain counts and their use in the private checker."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from pipeline import failure_patterns, preflight
from pipeline.models import AuditReport, Finding, Recommendation
from pipeline.preflight import read_draft, review, validate_packet, Scope
from pipeline.preflight_catalog import Catalog, digest, load_catalog


def _report(rid: str, issued: str, findings: list[Finding], collection: str = "ferc_audit") -> AuditReport:
    return AuditReport(id=rid, company_raw=rid, company=rid, source_page_url="https://www.ferc.gov/audits",
                       pdf_download_url=f"https://www.ferc.gov/{rid}.pdf", issued_date=date.fromisoformat(issued),
                       captured_at=date(2026, 12, 19), page_count=3,
                       collection=collection, findings=findings)


def test_mine_counts_findings_audits_remedies_and_uncovered_subjects() -> None:
    reports = [
        _report("a", "2018-01-02", [
            Finding(index=1, title="Accounting for Lobbying Expenses", summary="Lobbying costs were recorded above the line.",
                    recommendations=[Recommendation(number=1, text="Strengthen procedures and train staff.")]),
            Finding(index=2, title="Income Tax Receivables", summary="Receivables were misstated.",
                    recommendations=[Recommendation(number=2, text="Refile the affected FERC Form No. 1 pages.")]),
            Finding(index=3, title="Accounting for Lobbying Expenses", summary="Lobbying again.", is_other_matter=True),
        ]),
        _report("b", "2024-05-06", [
            Finding(index=1, title="Accounting  for Lobbying Expenses", summary="Lobbying dues were charged to operations.",
                    recommendations=[Recommendation(number=1, text="Submit a refund analysis.")]),
        ]),
        _report("c", "2024-05-06", [Finding(index=1, title="Lobbying", summary="State audit lobbying.")], collection="state_audit"),
    ]
    mined = failure_patterns.mine(reports)
    assert (mined.audit_reports, mined.audits_with_findings, mined.findings, mined.findings_without_topic) == (2, 2, 3, 1)
    lobbying = next(t for t in mined.topics if t.label.startswith("Below-the-line"))
    assert (lobbying.findings, lobbying.audits, lobbying.first_year, lobbying.last_year) == (2, 2, 2018, 2024)
    # Whitespace variants of one verbatim title are one example, with both reports cited.
    assert lobbying.examples[0].title == "Accounting for Lobbying Expenses" and lobbying.examples[0].report_ids == ["a", "b"]
    remedies = {r.label: r.findings for r in mined.remedies}
    assert remedies["Write or strengthen policies and procedures"] == 1 and remedies["Train staff"] == 1
    assert remedies["Analyze or pay refunds"] == 1 and remedies["Revise and refile forms or filings"] == 1
    taxes = next(u for u in mined.uncovered if u.label.startswith("Income taxes"))
    assert (taxes.findings, taxes.findings_without_existing_topic) == (1, 1)


def test_rendered_patterns_are_counts_not_scores() -> None:
    text = failure_patterns.render_markdown(failure_patterns.load_patterns())
    assert "not scores, risk estimates or predictions" in text
    assert "Do not edit by hand" in text
    for word in ("score:", "risk score", "compliance rating", "worst"):
        assert word not in text.lower()


def test_committed_patterns_match_the_held_corpus() -> None:
    from pipeline.publication import publishable_reports
    regenerated = failure_patterns.mine(publishable_reports(exclude_untracked=True))
    assert failure_patterns.load_patterns() == regenerated, "run python -m pipeline.failure_patterns"
    assert failure_patterns.DOC_PATH.read_text(encoding="utf-8") == failure_patterns.render_markdown(regenerated)


def test_every_catalog_topic_has_a_pattern_specific_question() -> None:
    catalog = load_catalog()
    assert set(catalog.rules) == set(preflight.QUESTIONS)
    assert len(set(preflight.QUESTIONS.values())) == len(preflight.QUESTIONS)
    for question in preflight.QUESTIONS.values():
        assert question.endswith("?") or question.endswith(".")
        assert not any(word in question.lower() for word in ("violat", "noncompliant", "will be found", "likely"))


@pytest.fixture
def audit_catalog() -> Catalog:
    documents, evidence = [], []
    for i, issued in enumerate(["2019-03-01", "2022-06-01", "2025-09-01"]):
        documents.append({"id": f"audit-{i}", "jurisdiction": "FERC", "collection": "ferc_audit", "company": f"Utility {i}",
            "docket": f"FA{i}", "issued_date": issued, "date_receipt": None, "doc_type": "FERC audit report", "forms": ["1"],
            "form_receipt": None, "source_url": f"https://www.ferc.gov/audit-{i}.pdf", "source_page_url": "https://www.ferc.gov/audits",
            "pdf_sha256": "b"*64, "page_count": 9, "low_text_pages": [], "evidence_count": 3, "omitted_fields": 0,
            "coverage_note": "verified fixture"})
        for index, kind in ((1, "Audit finding excerpt"), (1, "Audit recommendation"), (2, "Audit finding excerpt")):
            evidence.append({"id": f"e-{i}-{index}-{kind[6:9]}", "document_id": f"audit-{i}", "theme": "Depreciation", "kind": kind,
                "quote": f"The company applied depreciation rates that the Commission had not approved, finding {index}.",
                "pdf_page": 4, "speaker": "Not separately annotated", "statement_role": "Source excerpt", "outcome": "No outcome annotated",
                "attribution_quote": None, "attribution_page": None, "finding_index": index,
                "recommendation_number": 1 if kind == "Audit recommendation" else None})
    payload = {"schema_version": 1, "verified_at": "2026-12-19", "extractor": "fixture",
               "rules": {"Depreciation": ["depreciation"]}, "documents": documents, "evidence": evidence}
    return Catalog.model_validate({**payload, "corpus_version": digest(payload)})


def test_packet_audit_history_respects_cutoff_and_cannot_be_edited(tmp_path: Path, audit_catalog: Catalog) -> None:
    path = tmp_path / "private.txt"
    path.write_text("The proposed depreciation expense uses the rates described in the attached study for this filing period.")
    draft = read_draft(path)
    packet = review(draft, Scope(jurisdiction="FERC", form="1", as_of=date(2026, 1, 1)), audit_catalog)
    assert [h.model_dump(mode="json") for h in packet.audit_history] == [{"theme": "Depreciation", "findings": 6, "audits": 3,
        "first_issued": "2019-03-01", "last_issued": "2025-09-01"}]
    earlier = review(draft, Scope(jurisdiction="FERC", form="1", as_of=date(2023, 1, 1)), audit_catalog)
    assert (earlier.audit_history[0].findings, earlier.audit_history[0].audits) == (4, 2)
    assert review(draft, Scope(jurisdiction="FERC", form="2", as_of=date(2026, 1, 1)), audit_catalog).audit_history == []
    data = packet.model_dump(mode="json")
    data["audit_history"][0]["findings"] = 1
    with pytest.raises(ValueError, match="audit history"):
        validate_packet(data, audit_catalog)
    assert validate_packet(packet.model_dump(mode="json"), audit_catalog).audit_history == packet.audit_history


def test_checker_only_topics_extend_rules_without_changing_explorer_themes() -> None:
    from pipeline.evidence import EVIDENCE_RULES
    from pipeline.patterns import THEME_RULES
    from pipeline.preflight_catalog import PREFLIGHT_ONLY_RULES, PREFLIGHT_RULES, literal_topic_terms
    assert not set(PREFLIGHT_ONLY_RULES) & ({t for t, _ in THEME_RULES} | set(EVIDENCE_RULES))
    assert {k: PREFLIGHT_RULES[k] for k in EVIDENCE_RULES} == EVIDENCE_RULES
    assert {topic for _, _, topic in failure_patterns.UNCOVERED_RULES if topic} == set(PREFLIGHT_ONLY_RULES)
    text = "The Company recorded merger costs and excess accumulated deferred income taxes as a regulatory asset."
    assert set(literal_topic_terms(text, PREFLIGHT_ONLY_RULES)) == {
        "Merger & acquisition costs", "Income taxes & deferred income taxes", "Regulatory assets & liabilities"}
    assert not literal_topic_terms("Additional radiation monitoring is described.", PREFLIGHT_ONLY_RULES)
