"""Regression tests for quotations that picked up page furniture or were split."""
from __future__ import annotations

import json
import re
from datetime import date

import pytest

from pipeline import amounts, config, quote_repairs, structure
from pipeline.models import AuditReport, Finding, Recommendation
from pipeline.quote_repairs import ReviewedEdit

STAMP = "Document Accession #: 20150604-3045 Filed Date: 06/04/2015"


def _report(findings: list[Finding]) -> AuditReport:
    return AuditReport(
        id="2015-06-04_example-power-co_fa14-10", company="Example Power Co", company_raw="Example Power Co (FA14-10)",
        docket="FA14-10", issued_date=date(2015, 6, 4), captured_at=date(2026, 6, 1), audit_type="financial",
        source_page_url="https://www.ferc.gov/audits", pdf_download_url="https://elibrary.ferc.gov/example",
        page_count=30, findings=findings, finding_count=len(findings))


def _rec(number: int, text: str) -> Recommendation:
    return Recommendation(number=number, text=text)


def test_page_stamps_section_letters_and_headings_leave_the_quote() -> None:
    report = _report([
        Finding(index=1, title="Accounting for Legal Expenses",
                summary=f"The company overstated {STAMP} Example Power Co its expenses. C. Summary of"),
        Finding(index=2, title="Allocation of Overhead Costs", recommendations=[
            _rec(1, "Refund the amounts. Accounting for Legal Expenses")])])
    fixed, log = quote_repairs.repair(report, [])
    assert fixed.findings[0].summary == "The company overstated its expenses."
    assert fixed.findings[1].recommendations[0].text == "Refund the amounts."
    assert {e["rule"] for e in log} == {"remove_page_furniture"}


def test_account_number_that_split_a_sentence_is_put_back() -> None:
    report = _report([Finding(index=1, title="Outside Services", recommendations=[
        _rec(1, "Record the expense in Account"), _rec(923, "Further, correct prior years."), _rec(2, "Train staff.")])])
    fixed, _ = quote_repairs.repair(report, [])
    assert [(r.number, r.text) for r in fixed.findings[0].recommendations] == [
        (1, "Record the expense in Account 923. Further, correct prior years."), (2, "Train staff.")]


def test_moved_recommendations_follow_their_heading_once() -> None:
    report = _report([
        Finding(index=1, title="AFUDC Rate", recommendations=[
            _rec(1, "Explain the revisions. Accounting for Lobbying Expenses"), _rec(2, "Reclassify lobbying costs.")]),
        Finding(index=2, title="Accounting for Lobbying Costs")])
    edit = ReviewedEdit(id=report.id, action="move_recommendations", finding=1, field="recommendation:1",
                        old="Accounting for Lobbying Expenses", numbers=[2], to_finding=2, reason="heading was swallowed")
    fixed, _ = quote_repairs.repair(report, [edit])
    assert [[r.number for r in f.recommendations] for f in fixed.findings] == [[1], [2]]
    assert fixed.findings[0].recommendations[0].text == "Explain the revisions."
    again, log = quote_repairs.repair(fixed, [edit])
    assert (again, log) == (fixed, [])


def test_reviewed_edit_refuses_text_it_was_not_written_for() -> None:
    report = _report([Finding(index=1, title="AFUDC Rate", summary="A different sentence.")])
    edit = ReviewedEdit(id=report.id, action="clear_summary", finding=1, old="issue similar to", reason="company letter")
    with pytest.raises(ValueError, match="does not start with the reviewed text"):
        quote_repairs.repair(report, [edit])


def test_summary_cut_mid_word_is_marked() -> None:
    cut = ("word " * 200)[:598] + "wo"
    marked = quote_repairs.mark_cut(cut)
    assert marked.endswith(" word […]") and len(marked) < 610
    complete = "x" * 598 + "."
    assert quote_repairs.mark_cut(complete) == complete
    assert structure.cut_quote("one two three", limit=9) == "one two […]"


def test_cut_is_marked_when_a_footnote_was_also_removed() -> None:
    text = ("word " * 114 + "accounts.16 In overbillin")[:600].ljust(599, "n")
    report = _report([Finding(index=1, title="Charitable Contributions", summary=text)])
    edit = ReviewedEdit(id=report.id, action="replace", finding=1, field="summary", old="accounts.16 In", new="accounts. In",
                        reason="footnote marker")
    fixed, _ = quote_repairs.repair(report, [edit])
    assert (fixed.findings[0].summary or "").endswith("accounts. In […]")


def test_edit_written_for_another_heading_is_refused() -> None:
    report = _report([Finding(index=1, title="AFUDC Rate", summary="One sentence.")])
    for action in ("other_matter", "set_recommendations"):
        edit = ReviewedEdit(id=report.id, action=action, finding=1, title="Lobbying Costs", reason="listed under this heading")
        with pytest.raises(ValueError, match="heading is 'AFUDC Rate'"):
            quote_repairs.repair(report, [edit])
    gone = ReviewedEdit(id=report.id, action="replace", finding=1, field="summary", old=" 6 See note.", new="", reason="footnote text")
    with pytest.raises(ValueError, match="old text not found"):
        quote_repairs.repair(report, [gone])


def test_parser_follows_a_gap_but_not_a_wrapped_number() -> None:
    blocks = structure._numbered_blocks("2018. As noted.\n1. Alpha\n2. Beta\n4. Delta\n5. Eps\n")
    assert [(n, b.strip()) for n, b in blocks] == [(1, "Alpha"), (2, "Beta"), (4, "Delta"), (5, "Eps")]
    wrapped = structure._numbered_blocks("1. Alpha on FERC Form No.\n3. More\n2. Beta\n3. Gamma\n")
    assert [n for n, _ in wrapped] == [1, 2, 3]
    recs = structure._parse_recommendations("Rates\n1. A.\n2. B.\n4. D.\n5. E.\n", ["Rates"])
    assert [(r["number"], r["text"]) for r in recs] == [(1, "A."), (2, "B."), (4, "D."), (5, "E.")]


def test_parser_keeps_wrapped_account_numbers_inside_the_recommendation() -> None:
    section = "Outside Services\n1. Record the expense in Account\n923. Further, correct prior years.\n2.\nTrain staff.\n"
    recs = structure._parse_recommendations(section, ["Outside Services"])
    assert [(r["number"], r["text"]) for r in recs] == [
        (1, "Record the expense in Account 923. Further, correct prior years."), (2, "Train staff.")]


@pytest.mark.parametrize(("heading", "title"), [
    ("Accounting for Lobbying Expenses", "Accounting for Lobbying Costs"),
    ("Fuel Retainage Quantities", "Fuel Retention Quantities"),
    ("Allocation of Overhead Costs to CWIP", "Allocation of Overhead Costs to Construction Work in Progress (CWIP)"),
    ("Narrative Explanation for ATC Unavailability",
     "Narrative Explanation for Available Transfer Capability (ATC) Unavailability"),
])
def test_parser_follows_a_reworded_heading(heading: str, title: str) -> None:
    section = f"Depreciation Rates\nDAA recommends that Example:\n1. Revise the rates.\n{heading}\nDAA recommends that Example:\n2. Train staff.\n"
    recs = structure._parse_recommendations(section, ["Depreciation Rates", title])
    assert [(r["number"], r["group"]) for r in recs] == [(1, "Depreciation Rates"), (2, title)]
    assert recs[0]["text"] == "Revise the rates."


def test_company_reply_is_not_quoted_as_the_finding() -> None:
    full = ("Preface\n\nIncome Tax Receivables\nThe company included receivables in working capital. Pertinent Guidance\n"
            "Text. " + "The company replied. " * 80 + "\n\nIncome Tax Receivables\nWe believe that there is significant risk that the IRS would disagree.\n")
    assert structure._body_summary(full, "Income Tax Receivables", None) == (
        "The company included receivables in working capital.")


@pytest.mark.parametrize(("text", "quote"), [
    ("It overstated expenses by $70 million in its 2015 Form No. 6. More text.",
     "It overstated expenses by $70 million in its 2015 Form No. 6."),
    ("The $212,550 was paid by Plains Pipeline, L.P. and Marketing, L.P.",
     "The $212,550 was paid by Plains Pipeline, L.P. and Marketing, L.P."),
    ("It bought $10 million of property, as required by 18 C.F.R. Part 352, Instruction 3-11. Next.",
     "It bought $10 million of property, as required by 18 C.F.R. Part 352, Instruction 3-11."),
    ("It overstated Form No. 2 by about $740,000 for the period.", "It overstated Form No. 2 by about $740,000 for the period."),
])
def test_amount_quote_is_the_whole_sentence(text: str, quote: str) -> None:
    mention = amounts.find_dollar_mention(text)
    assert mention is not None and mention.quote == quote


def test_dollar_threshold_is_not_an_amount_cited() -> None:
    assert amounts.find_dollar_mention("Procedures should have no dollar threshold (i.e., $100,000).") is None
    assert amounts.parse_dollar_amount("$16.4 million") == 16_400_000.0


def _ferc_records() -> list[dict]:
    records = json.loads((config.SITE_DATA_DIR / "findings_ferc_audit.json").read_text(encoding="utf-8"))
    assert len(records) > 100
    return [{"id": k, **v} for k, v in records.items()]


def test_published_ferc_quotes_hold_no_page_furniture() -> None:
    bad = []
    for record in _ferc_records():
        for f in record["findings"]:
            quotes = [f["title"], f["summary"] or "", f["amount_usd_quote"] or ""] + [r["text"] for r in f["recommendations"]]
            for quote in quotes:
                if re.search(r"\d(?:F| ) and billed|[a-z]{4}\d\d\b|Document Accession|Filed D ?ate:|\s[B-F]\.$|(?:Summary|List) of(?: Recommendations)?$|DAA recommends that", quote):
                    bad.append(f"{record['id']} finding {f['index']}: …{quote[-80:]}")
    assert not bad, "\n".join(bad)


def test_published_ferc_quotes_end_a_sentence_or_show_the_cut() -> None:
    open_ended = [
        f"{record['id']} finding {f['index']}: …{quote[-60:]}"
        for record in _ferc_records() for f in record["findings"]
        for quote, open_end in [(f["summary"] or "", r"[a-z,]$"), *(
            (r["text"], r"(?:,|\b(?:a|an|and|by|for|in|its|of|or|the|to|with))$") for r in f["recommendations"])]
        if re.search(open_end, quote)
    ]
    assert not open_ended, "\n".join(open_ended)


def test_published_ferc_recommendations_run_in_sequence() -> None:
    """FERC numbers recommendations 1, 2, 3… through a report; a stray number is a split sentence."""
    bad = []
    for record in _ferc_records():
        numbers = [r["number"] for f in record["findings"] if not f["is_other_matter"] for r in f["recommendations"]]
        if numbers != sorted(set(numbers)) or (numbers and numbers[-1] - numbers[0] != len(numbers) - 1):
            bad.append(f"{record['id']}: {numbers}")
    assert not bad, "\n".join(bad)


def test_reviewed_edits_name_published_records_and_receipt_covers_them() -> None:
    receipt = json.loads(quote_repairs.RECEIPT_PATH.read_text(encoding="utf-8"))
    ids = {r["id"] for r in _ferc_records()}
    assert set(quote_repairs.load_edits()) <= ids
    assert set(quote_repairs.load_edits()) <= set(receipt) <= ids
