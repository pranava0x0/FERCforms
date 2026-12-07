"""Tests for the report structurer (pipeline/structure.py)."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from pipeline import config, structure
from pipeline.models import ListingEntry, PageText, ReportText

_COVER = """FEDERAL ENERGY REGULATORY COMMISSION
Office of Enforcement
Docket No. PA99-1-000
March 5, 2024
Dear Ms. Smith:
The Division of Audits and Accounting has completed an audit.
The audit covered the period January 1, 2021 to December 31, 2022.
The audit evaluated compliance with the FERC Form No. 1 reporting requirements.
"""

_BODY = """Some Company Docket No. PA99-1-000
C. Summary of Noncompliance Findings
Audit staff identified two areas of noncompliance, summarized below:
1. Alpha Topic – The company recorded wrong thing A that
continued onto a second line.
2. Beta Topic – The company misclassified thing B.
D. Recommendations
Audit staff's recommendations to remedy the audit report findings are listed below.
Alpha Topic
1. Fix thing A properly and consistently.
2. Train staff on A.
Beta Topic
3. Reclassify thing B.
E. Compliance and Implementation of Recommendations
Submit a plan within 30 days.
"""


def _report_text() -> ReportText:
    return ReportText(
        id="2024-03-05_some-company_pa99-1",
        accession_number="20240305-0001",
        page_count=2,
        scanned_pages=[],
        ocr_used=False,
        pages=[
            PageText(page=1, char_count=len(_COVER), is_image_only=False, extractor="pdfplumber", text=_COVER),
            PageText(page=2, char_count=len(_BODY), is_image_only=False, extractor="pdfplumber", text=_BODY),
        ],
    )


def _entry() -> ListingEntry:
    return ListingEntry(
        id="2024-03-05_some-company_pa99-1",
        company="Some Company",
        company_raw="Some Company (PA99-1)",
        docket="PA99-1",
        accession_number="20240305-0001",
        issued_date=date(2024, 3, 5),
        source_page_url="https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20240305-0001",
        pdf_download_url="https://elibrary.ferc.gov/eLibraryWebAPI/api/File/DownloadPDF?accesssionNumber=20240305-0001",
        captured_at=date(2026, 2, 3),
    )


def test_metadata_extraction():
    meta = structure._metadata(_COVER, _COVER + _BODY)
    assert meta["docket_full"] == "PA99-1-000"
    assert meta["audit_period"] == "January 1, 2021 to December 31, 2022"
    assert meta["forms"] == ["1"]
    assert meta["industry"] == "electric"


def test_parse_numbered_findings_splits_title_and_summary():
    section = (
        "intro line:\n"
        "1. Alpha Topic – did A across\ntwo lines.\n"
        "2. Beta Topic – did B.\n"
    )
    items = structure._parse_numbered_findings(section)
    assert [(n, t) for n, t, _ in items] == [(1, "Alpha Topic"), (2, "Beta Topic")]
    assert items[0][2] == "did A across two lines."  # whitespace collapsed


def test_parse_recommendations_groups_by_title():
    section = (
        "Audit staff's recommendations are listed below.\n"
        "Alpha Topic\n1. Fix A.\n2. Train on A.\nBeta Topic\n3. Reclassify B.\n"
    )
    recs = structure._parse_recommendations(section, ["Alpha Topic", "Beta Topic"])
    assert [r["number"] for r in recs] == [1, 2, 3]
    assert recs[0]["group"] == "Alpha Topic"
    assert recs[2]["group"] == "Beta Topic"


def test_clean_strips_headers_and_page_numbers():
    raw = "Some Co Docket No. PA99-1-000\nReal content line\n7\n1. A numbered item"
    cleaned = structure._clean(raw, "PA99-1-000")
    assert "Docket No." not in cleaned
    assert "Real content line" in cleaned
    assert "\n7\n" not in f"\n{cleaned}\n"
    assert "1. A numbered item" in cleaned  # numbered items survive


def test_recommendations_section_is_letter_agnostic():
    # "D. Recommendations" (no Other Matter) must be found just like "E.".
    assert structure._recommendations_section(_BODY) is not None
    assert "Fix thing A" in structure._recommendations_section(_BODY)


def test_recommendations_accept_daa_intro_and_source_heading_alias() -> None:
    title = "Zero Emission Credits and Renewable Energy Certificates"
    full = (
        "D. Recommendations\n"
        "DAA’s recommendations to remedy the audit findings are listed below.\n"
        "Accounting for Prepayments\n"
        "1. Record REC and ZEC costs in the appropriate accounts.\n"
        "Allowance for Funds Used During Construction\n"
        "2. Correct the AFUDC rate calculation.\n"
        "E. Compliance and Implementation of Recommendations\n"
        "This material is outside the recommendation index.\n"
    )
    section = structure._recommendations_section(full)
    recs = structure._parse_recommendations(section, [title, "Allowance for Funds Used During Construction (AFUDC)"])
    assert [rec["group"] for rec in recs] == [title, "Allowance for Funds Used During Construction (AFUDC)"]
    assert "outside the recommendation" not in recs[-1]["text"]


def test_recommendation_alias_never_overrides_an_exact_finding_heading() -> None:
    titles = ["Accounting for Prepayments", "Zero Emission Credits and Renewable Energy Certificates"]
    recs = structure._parse_recommendations("Accounting for Prepayments\n1. Record prepaid costs correctly.\n", titles)
    assert recs[0]["group"] == "Accounting for Prepayments"


def test_cleco_shortened_heading_starts_a_new_recommendation_group() -> None:
    recs = structure._parse_recommendations(
        "Electric Plant Held for Future Use\n48. Refund recovered costs.\n"
        "Accounting Misclassifications\n49. Correct the expense accounts.\n",
        ["Electric Plant Held for Future Use", "Other Accounting Misclassifications"],
    )
    assert recs[0]["text"] == "Refund recovered costs."
    assert recs[1]["group"] == "Other Accounting Misclassifications"


def test_section_boundary_never_appends_the_next_header_letter() -> None:
    full = "C. Summary of Compliance Findings\n1. Topic – Actual quotation.\nD. Recommendations\nDAA’s recommendations are listed below.\nTopic\n1. Correct the error.\nE. Compliance and Implementation\n"
    section = structure._section(full, "Summary of Compliance Findings", ["Recommendations"])
    assert structure._parse_numbered_findings(section)[0][2] == "Actual quotation."
    recs = structure._parse_recommendations(structure._recommendations_section(full), ["Topic"])
    assert recs[0]["text"] == "Correct the error."


def test_footnote_reading_view_preserves_full_extraction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import fitz
    from pipeline import extract

    entry = _entry()
    pdf_path = tmp_path / f"{entry.accession_number}.pdf"
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((72, 100), "A finding continues on the next page after this")
        page.draw_line((72, 600), (216, 600), width=0.7)
        page.insert_text((72, 630), "3 Unrelated footnote must stay in full extracted text.")
        pdf.save(pdf_path)
    pages = extract.extract_pages(pdf_path)
    text = _report_text().model_copy(update={"pages": pages, "page_count": 1})
    monkeypatch.setattr(config, "RAW_DIR", tmp_path)
    view = structure._summary_text(entry, text)
    assert "A finding continues" in view
    assert "Unrelated footnote" not in view
    assert "Unrelated footnote" in text.pages[0].text


def test_structure_report_end_to_end():
    report = structure.structure_report(_entry(), _report_text())
    assert report.finding_count == 2
    assert [f.title for f in report.findings] == ["Alpha Topic", "Beta Topic"]
    assert report.findings[0].summary.startswith("The company recorded wrong thing A")
    # recommendations linked to the right finding
    assert [r.number for r in report.findings[0].recommendations] == [1, 2]
    assert [r.number for r in report.findings[1].recommendations] == [3]
    assert report.industry == "electric"
    assert report.audit_type == "non-financial"  # PA docket
    assert report.docket_full == "PA99-1-000"


_TOC_COVER = """FEDERAL ENERGY REGULATORY COMMISSION
Docket No. FA00-0-000
March 5, 2024
The audit covered the period January 1, 2021 to December 31, 2022.
compliance with the FERC Form No. 1 reporting requirements and the Federal Power Act.
"""

# A report with NO exec-summary "Summary of Noncompliance Findings" list — findings
# are only in the TOC + body. This is the format that regressed to 0 findings.
_TOC_BODY = (
    "Some Electric Co Docket No. FA00-0-000\n"
    "IV. Findings and Recommendations ................................. 10\n"
    "1. Accounting for Lobbying Costs ................................. 10\n"
    "2. Depreciation Rates ........................................... 14\n"
    "V. Company Response ............................................. 20\n"
    "\n"
    "IV. Findings and Recommendations\n"
    "1. Accounting for Lobbying Costs\n"
    "The company improperly recorded lobbying costs in Account 426 that overstated recoverable expenses.\n"
    "Pertinent Guidance\n"
    "18 C.F.R. Part 101.\n"
    "2. Depreciation Rates\n"
    "The company used unapproved depreciation rates for several plant accounts.\n"
    "Pertinent Guidance\n"
)


def test_structure_report_toc_fallback():
    """Reports without an exec-summary findings list parse via the TOC (regression)."""
    entry = ListingEntry(
        id="2024-03-05_some-electric-co_fa00-0",
        company="Some Electric Co",
        company_raw="Some Electric Co (FA00-0)",
        docket="FA00-0",
        accession_number="20240305-0000",
        issued_date=date(2024, 3, 5),
        source_page_url="https://elibrary.ferc.gov/eLibrary/filelist?accession_number=20240305-0000",
        pdf_download_url="https://elibrary.ferc.gov/eLibraryWebAPI/api/File/DownloadPDF?accesssionNumber=20240305-0000",
        captured_at=date(2026, 2, 3),
    )
    text = ReportText(
        id=entry.id,
        accession_number=entry.accession_number,
        page_count=2,
        scanned_pages=[],
        ocr_used=False,
        pages=[
            PageText(page=1, char_count=len(_TOC_COVER), is_image_only=False, extractor="pdfplumber", text=_TOC_COVER),
            PageText(page=2, char_count=len(_TOC_BODY), is_image_only=False, extractor="pdfplumber", text=_TOC_BODY),
        ],
    )
    report = structure.structure_report(entry, text)
    assert report.finding_count == 2
    assert [f.title for f in report.findings] == ["Accounting for Lobbying Costs", "Depreciation Rates"]
    assert report.findings[0].summary.startswith("The company improperly recorded lobbying costs")
    assert report.audit_type == "financial"


@pytest.mark.parametrize(
    "numbered_text",
    [
        "The preceding bullet ends with a year:\n2018.\n• Revenue Credits – incorrectly recorded revenue.\n",
        "1. Partial Topic – only one of two findings survived extraction.\n",
        "2. Wrong Start – a fragment.\n3. Wrong Continuation – another fragment.\n",
    ],
)
def test_incomplete_exec_summary_cannot_override_complete_toc(numbered_text: str) -> None:
    """A wrapped year or partial list must not collapse the complete TOC parse.

    Cleco FA18-3's bulleted summary contains a line-ending ``2018.`` which the
    generic numbered-list regex treated as item 2018, overriding its 12-item TOC.
    This fixture also covers a sequence-shaped but incomplete executive summary.
    """
    body = (
        "C. Summary of Noncompliance Findings\n"
        "Audit staff identified two areas of noncompliance.\n"
        + numbered_text
        + "D. Recommendations\nAudit staff recommends corrective action.\n"
        + _TOC_BODY
    )
    text = _report_text().model_copy(update={
        "pages": [
            PageText(page=1, char_count=len(_COVER), is_image_only=False, extractor="pdfplumber", text=_COVER),
            PageText(page=2, char_count=len(body), is_image_only=False, extractor="pdfplumber", text=body),
        ],
    })
    report = structure.structure_report(_entry(), text)
    assert report.finding_count == 2
    assert [finding.title for finding in report.findings] == [
        "Accounting for Lobbying Costs", "Depreciation Rates",
    ]


def test_structure_cli_preserves_existing_reports_and_limits_only_pending(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An append-only refresh keeps reviewed bytes, even with old text present."""
    existing = _entry().model_copy(update={"id": "z-existing"})
    pending = _entry().model_copy(update={"id": "a-pending"})
    reviewed = b'{"reviewed": "preserve findings and amount citations exactly"}\n'
    for entry in (existing, pending):
        folder = tmp_path / entry.id
        folder.mkdir()
        (folder / "text.json").write_text(
            _report_text().model_copy(update={"id": entry.id}).model_dump_json(), encoding="utf-8",
        )
    (tmp_path / existing.id / "report.json").write_bytes(reviewed)
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(structure, "load_listing", lambda _path: {e.id: e for e in (existing, pending)})
    monkeypatch.setattr("sys.argv", ["structure", "--limit", "1"])

    structure.main()

    assert (tmp_path / existing.id / "report.json").read_bytes() == reviewed
    generated = json.loads((tmp_path / pending.id / "report.json").read_text())
    assert generated["finding_count"] == 2


def test_structure_cli_overwrite_requires_target_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["structure", "--overwrite"])
    with pytest.raises(SystemExit) as error:
        structure.main()
    assert error.value.code == 2


def test_structure_cli_overwrites_only_selected_report(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    selected = _entry().model_copy(update={"id": "selected"})
    other = _entry().model_copy(update={"id": "other"})
    reviewed = b'{"collection": "ferc_audit"}\n'
    for entry in (selected, other):
        folder = tmp_path / entry.id
        folder.mkdir()
        (folder / "report.json").write_bytes(reviewed)
        (folder / "text.json").write_text(
            _report_text().model_copy(update={"id": entry.id}).model_dump_json(), encoding="utf-8",
        )
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(structure, "load_listing", lambda _path: {e.id: e for e in (selected, other)})
    monkeypatch.setattr("sys.argv", ["structure", "--ids", selected.id, "--overwrite"])

    structure.main()

    assert json.loads((tmp_path / selected.id / "report.json").read_text())["finding_count"] == 2
    assert (tmp_path / other.id / "report.json").read_bytes() == reviewed


@pytest.mark.parametrize(
    "rid, audit_type, min_findings, min_recs",
    [
        # The two in-scope electric reports (Form 1). Header phrasing differs
        # between them, so this guards the multi-header parsing.
        ("2025-09-18_pacific-gas-and-electric-company_fa23-8", "financial", 8, 30),
        ("2025-09-08_talen-energy_pa22-7", "non-financial", 3, 6),
    ],
)
def test_real_reports_regression(rid, audit_type, min_findings, min_recs):
    text_path = config.PROCESSED_DIR / rid / "text.json"
    if not text_path.exists():
        pytest.skip(f"{rid} not extracted locally (run: extract --electric-only --limit 2)")
    listing = json.loads(config.LISTING_PATH.read_text())
    entry = next(ListingEntry.model_validate(d) for d in listing if d["id"] == rid)
    text = ReportText.model_validate_json(text_path.read_text(encoding="utf-8"))
    report = structure.structure_report(entry, text)
    assert report.industry == "electric"
    assert report.audit_type == audit_type
    assert report.finding_count >= min_findings
    assert sum(len(f.recommendations) for f in report.findings) >= min_recs
    assert all(f.title for f in report.findings)  # every finding has a title


# --- Zero-finding recovery (pipeline/structure.py recover_zero_finding_specs) -------
# Synthetic fixtures, one per real FERC report format the recovery handles. These run
# in any checkout (no PDF needed) and lock the parsing logic; the snapshot test below
# guards the real reports when their text.json is present.

def test_stated_finding_count_phrasings():
    f = structure._stated_finding_count
    assert f("Audit staff identified two areas of noncompliance.") == 2
    assert f("Audit staff identified two findings of noncompliance.") == 2
    assert f("Audit staff found three areas of non-compliance.") == 3
    assert f("The enclosed audit report contains one finding of noncompliance.") == 1
    assert f("Audit staff's five compliance findings are detailed below.") == 5
    assert f("Audit staff's compliance finding is summarized below.") == 1  # singular => 1
    assert f("SDG&E accepts the 11 findings and 55 recommendations.") == 11
    assert f("The audit identified no findings of noncompliance.") == 0
    assert f("A report that never states a count.") is None


def test_recover_exec_summary_numbered():
    """Modern Exec-Summary 'N. Title – summary' list (e.g. National Grid FA16-2)."""
    text = (
        "C. Summary of Compliance Findings\n"
        "Below is a summary of audit staff's findings. Audit staff identified two "
        "areas of noncompliance.\n"
        "1. Depreciation Expense – The company used improper composite depreciation\nrates.\n"
        "2. Cost Allocation Methodologies – The company did not follow its documented\nmethods.\n"
        "D. Summary of Recommendations\n"
        "Audit staff's recommendations to remedy the findings are summarized below.\n"
        "1. Recalculate depreciation.\n"
    )
    specs = structure.recover_zero_finding_specs(text)
    assert [t for t, _s, _o in specs] == ["Depreciation Expense", "Cost Allocation Methodologies"]
    assert specs[0][1].startswith("The company used improper composite depreciation")


def test_recover_exec_summary_bulleted():
    """Bulleted '• Title – summary' Exec-Summary list (e.g. WEC FA21-2)."""
    text = (
        "C. Summary of Compliance Findings\n"
        "Audit staff's compliance findings are summarized below. Audit staff found "
        "three areas of noncompliance:\n"
        "• Merger-Related Capital Expenditures – improperly accounted for capital costs.\n"
        "• Accounting for Reserves – overstated reserve balances.\n"
        "• Misclassification of Administrative Costs – booked to the wrong account.\n"
        "D. Summary of Recommendations\n"
    )
    specs = structure.recover_zero_finding_specs(text)
    assert len(specs) == 3
    assert specs[0][0] == "Merger-Related Capital Expenditures"


def test_bulleted_summary_with_wrapped_year_recovers_complete_list() -> None:
    text = (
        "C. Summary of Noncompliance Findings\n"
        "Audit staff identified two areas of noncompliance.\n"
        "• Merger Costs – The company overbilled customers through\n2018.\n"
        "• Revenue Credits – The company omitted rental revenues.\n"
        "D. Summary of Recommendations and Corrective Actions Taken\n"
        "Below is a summary of audit staff’s recommendations to remedy the findings.\n"
        "Merger Costs\n1. Refund improperly recovered costs.\n"
        "Revenue Credits\n2. Correct transmission rental credits.\n"
        "E. Compliance and Implementation of Recommendations\n"
    )
    report_text = _report_text().model_copy(update={"pages": [
        PageText(page=1, char_count=len(text), is_image_only=False, extractor="pdfplumber", text=text),
    ], "page_count": 1})
    report = structure.structure_report(_entry(), report_text)
    assert report.finding_count == 2
    assert [finding.title for finding in report.findings] == ["Merger Costs", "Revenue Credits"]
    assert report.findings[0].summary == "The company overbilled customers through 2018."
    assert sum(len(finding.recommendations) for finding in report.findings) == 2


def test_recover_body_section_separates_findings_from_recs():
    """Body 'IV. Finding(s) and Recommendations': only the numbered items that carry a
    'Pertinent Guidance' block are findings — the interleaved numbered recommendations
    (which never cite guidance) are excluded (e.g. Entergy FA15-13, Kinder Morgan)."""
    text = (
        "The enclosed audit report contains two findings of noncompliance.\n"
        "IV. Findings and Recommendations\n"
        "1.\nMerger-Related Costs\n"
        "The company recorded merger costs in O&M accounts rather than Account 426.5.\n"
        "Pertinent Guidance\n"
        "Under Commission precedent, merger costs are nonoperational.\n"
        "Recommendation\n"
        "1. Reclassify the costs to Account 426.5.\n"
        "2. File a refund report.\n"
        "2.\nDepreciation Rates\n"
        "The company applied unapproved depreciation rates to plant accounts.\n"
        "Pertinent Guidance\n"
        "18 C.F.R. Part 101 governs depreciation.\n"
        "Recommendation\n"
        "1. Recompute depreciation.\n"
    )
    specs = structure.recover_zero_finding_specs(text)
    assert [t for t, _s, _o in specs] == ["Merger-Related Costs", "Depreciation Rates"]
    assert specs[0][1].startswith("The company recorded merger costs")


def test_recover_inline_list_order_format():
    """A Commission order summarizing an audit's findings inline (Dominion FA15-16)."""
    text = (
        "The Audit Report identified three areas of noncompliance: "
        "(1) Calculation of Allowance for Funds Used During Construction (AFUDC); "
        "(2) Allocation of Overhead Costs to Construction Work In Progress (CWIP); "
        "and (3) Accounting for Lobbying Expenses. The Audit Report made recommendations."
    )
    specs = structure.recover_zero_finding_specs(text)
    assert [t for t, _s, _o in specs] == [
        "Calculation of Allowance for Funds Used During Construction (AFUDC)",
        "Allocation of Overhead Costs to Construction Work In Progress (CWIP)",
        "Accounting for Lobbying Expenses",
    ]


def test_recover_gate_rejects_count_mismatch():
    """The stated-count gate rejects a partial parse rather than emit wrong findings."""
    text = (
        "Audit staff identified three areas of noncompliance.\n"
        "C. Summary of Compliance Findings\n"
        "1. Only One Topic – we could only parse this one.\n"
        "D. Summary of Recommendations\n"
    )
    assert structure.recover_zero_finding_specs(text) == []  # 1 parsed != 3 stated


def test_recover_returns_empty_when_genuinely_clean():
    """A report that states it found nothing recovers nothing (stays 0 — correct)."""
    assert structure.recover_zero_finding_specs("The audit identified no areas of noncompliance.") == []
    assert structure.recover_zero_finding_specs("A report with no count statement at all.") == []


_SNAPSHOT_PATH = __import__("pathlib").Path(__file__).parent / "fixtures" / "structure_snapshot_validated.json"


def test_committed_ferc_finding_counts_match_snapshot():
    """No-regression guard: every FERC audit's committed report.json finding_count must
    equal the snapshot. The snapshot is the per-report count of record — regenerate it
    deliberately (from docs/data/reports.json) only when a parser change is intended, so
    an *accidental* change to a committed report.json (e.g. a careless full re-structure,
    which can drift validated reports via PDF-extraction nondeterminism) fails loudly.
    Covers both the 94 long-validated reports and the 14 recovered 2026-06-23."""
    snapshot = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
    baked = {r["id"]: r for r in json.loads((config.SITE_DATA_DIR / "reports.json").read_text(encoding="utf-8"))}
    drift = []
    for rid, expected in snapshot.items():
        got = baked.get(rid, {}).get("finding_count")
        if got != expected:
            drift.append(f"{rid}: snapshot {expected} != baked {got}")
    assert not drift, "FERC finding-count drift vs snapshot:\n" + "\n".join(drift)


def test_recovered_reports_have_expected_findings():
    """The 14 reports recovered 2026-06-23 (were 0) now carry their stated finding count.
    Reads the committed/baked corpus, so it runs in any checkout (no PDF needed)."""
    expected = {
        "2014-10-24_cargill_fa14-6": 1,
        "2015-06-04_kinder-morgan_fa14-10": 4,
        "2016-04-19_entergy-services-inc_fa15-13": 1,
        "2016-10-14_dynegy-inc_pa15-3": 1,
        "2017-08-29_pacificorp_fa16-4": 9,
        "2018-04-18_midcontinent-independent-system-operator-inc_pa16-5": 1,
        "2018-06-11_idaho-power-company_pa17-7": 10,
        "2018-08-24_kansas-city-power-light-company_pa17-4": 2,
        "2018-09-14_california-independent-system-operator-corporati_pa17-3": 5,
        "2019-11-15_national-grid-usa_fa16-2": 7,
        "2020-07-02_midamerican-energy-company_fa19-2": 1,
        "2020-07-30_san-diego-gas-electric-company_fa19-3": 11,
        "2020-12-17_dominion-energy-transmission-inc_fa15-16": 6,
        "2023-02-10_wec-business-services-llc_fa21-2": 8,
    }
    baked = {r["id"]: r for r in json.loads((config.SITE_DATA_DIR / "reports.json").read_text(encoding="utf-8"))}
    for rid, n in expected.items():
        rpt = baked.get(rid)
        assert rpt is not None, f"{rid} missing from baked corpus"
        assert rpt["finding_count"] == n, f"{rid}: expected {n} findings, got {rpt['finding_count']}"
        assert all(f["title"] for f in rpt["findings"]), f"{rid}: a finding has no title"


def test_reviewed_cleco_recovery_keeps_all_twelve_topics_and_fifty_nine_recs() -> None:
    path = config.PROCESSED_DIR / "2019-09-27_cleco-power-llc_fa18-3" / "report.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    assert report["finding_count"] == 12
    assert not any(finding["is_other_matter"] for finding in report["findings"])
    assert [len(finding["recommendations"]) for finding in report["findings"]] == [9, 4, 5, 4, 5, 5, 5, 5, 6, 5, 4, 2]
    recommendations = [rec for finding in report["findings"] for rec in finding["recommendations"]]
    assert [rec["number"] for rec in recommendations] == list(range(1, 60))
    assert report["findings"][9]["title"] == "Other Accounting Misclassifications"
    assert all("Accounting Misclassifications" not in rec["text"] for rec in report["findings"][8]["recommendations"])


@pytest.mark.parametrize(
    "structure_fn",
    [structure.structure_regulatory_order, structure.structure_state_rate_case],
)
def test_metadata_only_structurers_handle_existing_structured_key(structure_fn):
    """Regression (2026-07-06 code review): both functions build their return value
    via `AuditReport(**{k: v for k, v in existing_report.items() if k not in (...)},
    ..., structured=False)`. Every committed report.json already has a `structured`
    key, so if that key isn't excluded from the spread, this raises `TypeError: got
    multiple values for keyword argument 'structured'` on every re-run against an
    already-processed record — silently caught only by the outer per-record
    try/except in pipeline.structure's main(), so a whole collection would fail to
    re-structure without a loud error. Assert it doesn't."""
    existing_report = {
        "collection": "state_rate_case",
        "jurisdiction": "CA",
        "source": "State Regulatory Commission",
        "doc_type": "rate case order",
        "id": "2024-03-05_some-company_pa99-1",
        "company": "Some Company",
        "company_raw": "Some Company (PA99-1)",
        "docket": "PA99-1",
        "docket_full": None,
        "issued_date": "2024-03-05",
        "source_page_url": "https://example.gov/order.pdf",
        "pdf_download_url": "https://example.gov/order.pdf",
        "captured_at": "2026-02-03",
        "source_note": "",
        "archived_via": None,
        "page_count": 2,
        "scanned_pages": [],
        "ocr_used": False,
        "audit_period": None,
        "industry": "electric",
        "audit_type": None,
        "functions": [],
        "forms": [],
        "finding_count": 3,  # a stale nonzero value the spread must not resurrect
        "findings": [{"index": 1, "title": "Stale Finding", "summary": None, "recommendations": []}],
        "structured": True,  # the collision-prone key
    }
    report = structure_fn(_entry(), _report_text(), existing_report)
    assert report.structured is False
    assert report.findings == []
    assert report.finding_count == 0


@pytest.mark.parametrize(
    "rid, findings, other, recs, industry, forms",
    [
        ("2026-09-18_niagara-mohawk-power-corporation_fa25-3", 7, 0, 35, "electric", ["1", "3-Q"]),
        ("2026-08-06_atlantic-city-electric-company_fa25-4", 5, 0, 22, "electric", ["1", "3-Q"]),
        ("2026-07-21_houston-pipe-line-company-lp_pa24-7", 3, 1, 16, "gas", ["549D"]),
    ],
)
def test_september_refresh_matches_signed_transmittals(
    rid: str, findings: int, other: int, recs: int, industry: str, forms: list[str]
) -> None:
    """Source-stated counts on PDF page 1; no local PDF/cache dependency.

    Also guard curated quote hashes and printed-page citations against the
    independent refresh receipt. Whole-corpus re-structure must not erase these.
    """
    import hashlib

    report = json.loads((config.PROCESSED_DIR / rid / "report.json").read_text())
    receipts = json.loads((config.DATA_DIR / "sources/refresh-verification-20260924.json").read_text())
    receipt = next(r for r in receipts if r["id"] == rid)
    assert report["finding_count"] == findings
    assert sum(not f["is_other_matter"] for f in report["findings"]) == findings
    assert sum(f["is_other_matter"] for f in report["findings"]) == other
    recommendations = [r for f in report["findings"] for r in f["recommendations"]]
    assert [r["number"] for r in recommendations] == list(range(1, recs + 1))
    assert report["industry"] == industry
    assert report["forms"] == forms
    assert receipt["stated_recommendations"] == recs
    assert len(receipt["quotes"]) == findings + other + recs
    for citation in receipt["quotes"]:
        finding = report["findings"][citation["finding"] - 1]
        if citation["field"] == "summary":
            quote = finding["summary"]
        else:
            rec = next(r for r in finding["recommendations"] if r["number"] == citation["number"])
            quote = rec["text"]
            assert rec["source_page"] == citation["printed_page_start"]
            assert rec["source_page"] == citation["pdf_page_start"] - 4
        assert hashlib.sha256(quote.encode()).hexdigest() == citation["quote_sha256"]
        assert "Document Accession" not in quote


def _seed_record(tmp_path: Path, rid: str, *, parse: bool) -> bytes:
    from pipeline.models import SourceSeed

    seeds = tmp_path / "seeds"
    seeds.mkdir(exist_ok=True)
    seed = SourceSeed(
        id=rid, collection="state_audit", jurisdiction="PA", source="pa_puc",
        company="X", doc_type="Management & Operations Audit", issued_date=date(2024, 1, 1),
        source_page_url="https://www.puc.pa.gov/x", pdf_url=f"https://www.puc.pa.gov/pcdocs/{rid}.pdf",
        captured_at=date(2026, 12, 7), parse=parse,
    )
    (seeds / f"{rid}.json").write_text(json.dumps([seed.model_dump(mode="json")]), encoding="utf-8")
    processed = tmp_path / "processed" / rid
    processed.mkdir(parents=True)
    (processed / "text.json").write_text(
        _report_text().model_copy(update={"id": rid}).model_dump_json(), encoding="utf-8")
    reviewed = json.dumps({"id": rid, "collection": "state_audit", "finding_count": 9}).encode()
    (processed / "report.json").write_bytes(reviewed)
    return reviewed


def test_structure_reparses_seed_records_with_the_ingestion_dispatch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """BACKLOG P0: `structure --ids X --overwrite` on a state seed record must use the
    same parser ingestion used (sources.parse_seed_document), not structure.py's
    separate collection/doc_type parsers."""
    from pipeline import sources

    _seed_record(tmp_path, "pa-audit", parse=True)
    monkeypatch.setattr(config, "SEEDS_DIR", tmp_path / "seeds")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(structure, "load_listing", lambda _path: {})
    calls = []

    def fake_dispatch(seed, pages, scanned):
        calls.append(seed.id)
        return sources.structure_seed(seed, page_count=len(pages), scanned_pages=scanned)

    monkeypatch.setattr(sources, "parse_seed_document", fake_dispatch)
    monkeypatch.setattr(structure, "structure_report",
                        lambda *a: pytest.fail("seed record routed to the FERC/collection parsers"))
    monkeypatch.setattr("sys.argv", ["structure", "--ids", "pa-audit", "--overwrite"])
    structure.main()
    assert calls == ["pa-audit"]


@pytest.mark.parametrize("parse", [True, False])
def test_structure_leaves_seed_record_unchanged_when_parser_finds_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, parse: bool,
) -> None:
    from pipeline import sources

    reviewed = _seed_record(tmp_path, "pa-empty", parse=parse)
    monkeypatch.setattr(config, "SEEDS_DIR", tmp_path / "seeds")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(structure, "load_listing", lambda _path: {})
    monkeypatch.setattr(sources, "parse_seed_document", lambda *a: None)
    monkeypatch.setattr("sys.argv", ["structure", "--ids", "pa-empty", "--overwrite"])
    structure.main()
    assert (tmp_path / "processed" / "pa-empty" / "report.json").read_bytes() == reviewed


def test_structure_refuses_seed_whose_url_no_longer_matches_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A changed seed URL with the old document's cached text must not be re-parsed:
    the parser copies the seed URL, so old quotations would be credited to the new PDF."""
    from pipeline import sources

    _seed_record(tmp_path, "pa-moved", parse=True)
    report = tmp_path / "processed" / "pa-moved" / "report.json"
    prior = json.loads(report.read_text())
    prior["pdf_download_url"] = "https://www.puc.pa.gov/pcdocs/OLD.pdf"
    report.write_text(json.dumps(prior), encoding="utf-8")
    before = report.read_bytes()
    monkeypatch.setattr(config, "SEEDS_DIR", tmp_path / "seeds")
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(structure, "load_listing", lambda _path: {})
    monkeypatch.setattr(sources, "parse_seed_document",
                        lambda *a: pytest.fail("parsed stale text under a changed seed URL"))
    monkeypatch.setattr("sys.argv", ["structure", "--ids", "pa-moved", "--overwrite"])
    structure.main()
    assert report.read_bytes() == before
