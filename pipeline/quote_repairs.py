"""Repair FERC audit quotations that picked up page furniture or were split in two.

The parser that produced the earliest records let running headers, eLibrary page
stamps, the next section's letter and footnotes into quoted text, and read a wrapped
line such as "923. Further, …" as recommendation 923. `pipeline.structure` no longer
does this. This stage applies the same corrections to committed records without
re-extracting them, so reviewed findings and page-cited amounts survive.

Two kinds of change, both listed in the receipt. Rule changes carry before/after
hashes; a reviewed edit carries its reason and source:

* rules: only remove text that is not part of the quoted sentence, or rejoin a
  sentence with the number that was cut out of it. No rule writes new wording.
* reviewed edits (``data/reviewed_quote_edits.json``): one exact old/new pair each,
  with the reason and, where the PDF was read, its URL and page.

`python -m pipeline.quote_repairs` reports what would change; `--apply` writes it.
A record already in the receipt is skipped: its edits were written against the old
extraction. `--redo` with `--ids` runs one again after its record is restored.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from pipeline import config
from pipeline.amounts import find_primary_dollar_mention
from pipeline.models import AuditReport, Finding, Recommendation
from pipeline.publication import publishable_reports
from pipeline.structure import CUT_MARKER, SUMMARY_LIMIT

logger = logging.getLogger(__name__)
EDITS_PATH = config.DATA_DIR / "reviewed_quote_edits.json"
RECEIPT_PATH = config.DATA_DIR / "sources" / "quote-repairs.json"

_STAMP = re.compile(
    r"\s*Document Accession #:\s*\S+\s+Filed D\s?ate:\s*\d{2}/\d{2}/\d{4}(?:\s*PDF/A non-compatible)?")
# The next section's letter, sometimes with a printed page number before it. Only
# after a finished sentence, so "Form No. 1 … Exhibit D." is untouched mid-sentence.
_NEXT_SECTION = re.compile(
    r"(?<=[.!?”\")])(?:\s+\d{1,2})?\s+[B-G]\.(?:\s+(?:(?:Summary|List) of|Other Matters?|"
    r"(?:Compliance (?:and|with) )?Implementation of Recommendations\b.*))?\s*$", re.S)
_OTHER_MATTER_INTRO = re.compile(
    r"\s+D\. Other Matters? Audit staff identified (?:one|two|\w+) other matters?, which (?:is|are) summarized below\."
    r".*?discussion of (?:this|these) other matters?\.\s*$", re.S)
_TRAILING_OTHER_MATTER = re.compile(
    r"\s+(?:The )?Other Matters?(?::|\s[–—-]\s[^.]{3,90}|:\s[^.]{3,60}Audit staff suggests that \w+ consider:"
    r"|\s+DAA recommends that \w+ consider:|\s+Cost Allocation)?\s*$")


class ReviewedEdit(BaseModel):
    """One exact correction to one field of one record."""

    model_config = ConfigDict(extra="forbid")

    id: str
    action: Literal["replace", "other_matter", "add_other_matter", "set_recommendations", "merge_into_previous",
                    "set_title", "clear_summary", "move_recommendations", "insert_finding", "remove_finding"]
    finding: int = Field(ge=1)
    field: Optional[str] = None  # "summary", "amount_usd_quote" or "recommendation:<number>"
    old: Optional[str] = None
    new: Optional[str] = None
    recommendations: Optional[list[Recommendation]] = None
    title: Optional[str] = None  # other_matter, set_recommendations: the heading the edit was written for
    numbers: Optional[list[int]] = None  # move_recommendations, insert_finding
    summary: Optional[str] = None  # insert_finding
    to_finding: Optional[int] = Field(default=None, ge=1)
    joiner: str = " "
    reason: str = Field(min_length=10)
    source_url: Optional[str] = None
    pdf_page: Optional[int] = Field(default=None, ge=1)


# Applied once the rules have rejoined split recommendations and removed page furniture.
_AFTER_RULES = {"move_recommendations", "insert_finding"}


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# FERC prints the audited subsidiary, not the listed parent, on these reports' pages.
_PAGE_HEADERS = {"FA16-3": ["Black Hills Power, Inc."]}


def _header_names(report: AuditReport) -> list[str]:
    """Names FERC prints at the top of this report's pages, longest first."""
    names = {report.company, re.sub(r"\s*\([A-Z]{2}\d{2}-\d+\)$|^[A-Z]{2}\d{2}-\d+\s+", "", report.company_raw).strip()}
    names |= {re.sub(r",?\s+(?:Inc|LLC|L\.L\.C|L\.P|LP)\.?$", "", n) for n in names}
    names |= set(_PAGE_HEADERS.get(report.docket or "", []))
    return sorted((n for n in names if len(n) > 4), key=len, reverse=True)


def clean_quote(text: str, report: AuditReport, headings: list[str]) -> str:
    """Remove page furniture from one quotation. Never adds or reorders words."""
    names = "|".join(re.escape(n) for n in _header_names(report))
    header = rf"(?:{names})[,.]?(?:\s+(?:Inc|LLC|L\.L\.C|L\.P|LP)\.?)?"
    out = re.sub(_STAMP.pattern + rf"(?:\s+{header}(?=\s|$))?", " ", text)
    out = re.sub(rf"\s*{header}\s+Docket No\.\s*(?:FA|PA)\d{{2}}-\d+-\d{{3}}(?=\s|$)", " ", out)
    out = re.sub(r"\s{2,}", " ", out).strip()
    for _ in range(3):  # a stamp can hide a heading, which can hide a section letter
        before = out
        out = _OTHER_MATTER_INTRO.sub("", out)
        out = _NEXT_SECTION.sub("", out)
        out = _TRAILING_OTHER_MATTER.sub("", out)
        for heading in headings:
            if len(heading) > 12 and re.search(rf"[.!?]\s+{re.escape(heading)}$", out, re.I):
                out = out[: -len(heading)].rstrip()
        out = out.strip()
        if out == before:
            break
    return out


def mark_cut(summary: str, original_length: Optional[int] = None) -> str:
    """Mark a summary the old parser cut at 600 characters, often mid-word.

    ``original_length`` is the length before any text was taken out of it: a cut
    summary that also held a footnote is shorter than the limit once it is cleaned.
    """
    length = len(summary) if original_length is None else original_length
    if not SUMMARY_LIMIT - 2 <= length <= SUMMARY_LIMIT or summary.endswith(CUT_MARKER) or re.search(r"[.!?][”\"')]*$", summary):
        return summary
    return summary.rsplit(" ", 1)[0].rstrip() + CUT_MARKER


def rejoin_split_recommendations(finding: Finding, previous_number: int) -> tuple[list[Recommendation], int, list[int]]:
    """Put a sentence that began with an account, page or year back where it was cut.

    A number that breaks the report's own 1, 2, 3… sequence is not a recommendation;
    its text continues the one before it ("…expense in Account" + "923. Further, …").
    """
    kept: list[Recommendation] = []
    rejoined: list[int] = []
    for rec in finding.recommendations:
        in_sequence = rec.number == previous_number + 1 or not previous_number
        if kept and not in_sequence and rec.number != 1 and (rec.number > previous_number + 1 or rec.number < previous_number):
            kept[-1] = kept[-1].model_copy(update={"text": f"{kept[-1].text} {rec.number}. {rec.text}"})
            rejoined.append(rec.number)
            continue
        if kept and rec.number == 1 and re.search(r"\b(?:No\.|Form|Account|Page|Item)$", kept[-1].text):
            kept[-1] = kept[-1].model_copy(update={"text": f"{kept[-1].text} 1. {rec.text}"})
            rejoined.append(1)
            continue
        kept.append(rec)
        previous_number = rec.number
    return kept, previous_number, rejoined


def reread_amount(finding: Finding) -> list[dict[str, Any]]:
    """Quote the whole sentence around a cited amount.

    The first version ended a sentence at "Form No." or "C.F.R." and quoted a
    fragment. The amount and its page stay as reviewed; a figure that is a dollar
    threshold rather than an amount at issue is dropped.
    """
    before = (finding.amount_usd, finding.amount_usd_quote)
    mention = find_primary_dollar_mention(finding)
    if mention is None:
        finding.amount_usd = finding.amount_usd_quote = finding.amount_usd_page = None
    elif abs(mention.amount_usd - (finding.amount_usd or 0)) < 0.01:
        finding.amount_usd, finding.amount_usd_quote = mention.amount_usd, mention.quote
    if (finding.amount_usd, finding.amount_usd_quote) == before:
        return []
    return [{"rule": "reread_amount_sentence", "finding": finding.index, "amount_before": before[0],
             "amount_after": finding.amount_usd}]


def _move_recommendations(report: AuditReport, edit: ReviewedEdit) -> bool:
    """Give recommendations to the finding FERC lists them under.

    The next finding's heading was read into the recommendation above it (``field``
    names it and ``old`` is the heading), or was missed, so the recommendations
    after it stayed with the wrong finding.
    """
    source = next(f for f in report.findings if f.index == edit.finding)
    target = next(f for f in report.findings if f.index == edit.to_finding)
    if not edit.numbers or target is source:
        raise ValueError(f"{edit.id} finding {edit.finding}: name the recommendations and a different finding")
    moving = [r for r in source.recommendations if r.number in edit.numbers]
    if not moving and set(edit.numbers) <= {r.number for r in target.recommendations}:
        return False
    if [r.number for r in moving] != edit.numbers:
        raise ValueError(f"{edit.id} finding {edit.finding}: recommendations {edit.numbers} are not where the edit expects")
    if edit.field and edit.old:
        number = int(edit.field.split(":")[1])
        last = next(r for r in source.recommendations if r.number == number)
        if not last.text.endswith(edit.old):
            raise ValueError(f"{edit.id} finding {edit.finding}: recommendation {number} does not end with the heading")
        last.text = last.text.removesuffix(edit.old).rstrip()
    source.recommendations = [r for r in source.recommendations if r not in moving]
    target.recommendations = sorted(target.recommendations + moving, key=lambda r: r.number)
    return True


def _apply_edit(report: AuditReport, edit: ReviewedEdit) -> bool:
    """Apply one reviewed edit. Returns False when it is already in place."""
    finding = next((f for f in report.findings if f.index == edit.finding), None)
    if edit.action == "merge_into_previous":
        if finding is None or finding.title != edit.old:
            return False  # already merged
        prev = next(f for f in report.findings if f.index == edit.finding - 1)
        assert edit.new is not None
        prev.summary = f"{prev.summary}{edit.joiner}{edit.new}"
        report.findings.remove(finding)
        for i, f in enumerate(report.findings, 1):
            f.index = i
        return True
    if edit.action == "remove_finding":
        if finding is None or finding.title != edit.old:
            return False
        report.findings.remove(finding)
        for i, f in enumerate(report.findings, 1):
            f.index = i
        return True
    if edit.action == "add_other_matter":
        if any(f.title == edit.new for f in report.findings):
            return False
        report.findings.append(Finding(
            index=len(report.findings) + 1, title=edit.new or "", summary=edit.old, is_other_matter=True,
            recommendations=[r.model_copy() for r in edit.recommendations or []]))
        return True
    if finding is None:
        raise ValueError(f"{edit.id}: no finding {edit.finding}")
    if edit.action == "move_recommendations":
        return _move_recommendations(report, edit)
    if edit.action == "insert_finding":
        if any(f.title == edit.new for f in report.findings):
            return False
        for f in report.findings:
            f.index += f.index > edit.finding
        report.findings.insert(report.findings.index(finding) + 1, Finding(index=edit.finding + 1, title=edit.new or "",
                                                                             summary=edit.summary))
        if edit.numbers:
            _move_recommendations(report, edit.model_copy(update={"to_finding": edit.finding + 1}))
        return True
    if edit.action == "clear_summary":
        if finding.summary is None:
            return False
        if not edit.old or not finding.summary.startswith(edit.old):
            raise ValueError(f"{edit.id} finding {edit.finding}: summary does not start with the reviewed text")
        finding.summary = None
        return True
    if edit.action in ("other_matter", "set_recommendations") and finding.title != edit.title:
        raise ValueError(f"{edit.id} finding {edit.finding}: heading is {finding.title!r}, not {edit.title!r}")
    if edit.action == "other_matter":
        changed = not finding.is_other_matter
        finding.is_other_matter = True
        return changed
    if edit.action == "set_title":
        if finding.title == edit.new:
            return False
        if finding.title != edit.old:
            raise ValueError(f"{edit.id} finding {edit.finding}: title is neither the old nor the new text")
        finding.title = edit.new or finding.title
        return True
    if edit.action == "set_recommendations":
        wanted = edit.recommendations or []
        changed = finding.recommendations != wanted
        finding.recommendations = [r.model_copy() for r in wanted]
        return changed
    if edit.old is None or edit.new is None or edit.field is None:
        raise ValueError(f"{edit.id}: replace needs field, old and new")
    if edit.field in ("summary", "amount_usd_quote"):
        target: Any = finding
        attr = edit.field
    else:
        number = int(edit.field.split(":")[1])
        target, attr = next(r for r in finding.recommendations if r.number == number), "text"
    value = getattr(target, attr) or ""
    if edit.old not in value:
        if not edit.new or edit.new not in value:
            raise ValueError(f"{edit.id} finding {edit.finding} {edit.field}: old text not found")
        return False
    if value.count(edit.old) != 1:
        raise ValueError(f"{edit.id} finding {edit.finding} {edit.field}: old text is not unique")
    setattr(target, attr, value.replace(edit.old, edit.new))
    return True


def repair(report: AuditReport, edits: list[ReviewedEdit]) -> tuple[AuditReport, list[dict[str, Any]]]:
    """A corrected copy of a FERC audit record and one log entry per change."""
    fixed = report.model_copy(deep=True)
    log: list[dict[str, Any]] = []
    lengths = {f.title: len(f.summary or "") for f in report.findings}

    def apply_reviewed(after_rules: bool) -> None:
        for edit in edits:
            if (edit.action in _AFTER_RULES) == after_rules and _apply_edit(fixed, edit):
                log.append({"rule": f"reviewed:{edit.action}", "finding": edit.finding, "field": edit.field,
                            "reason": edit.reason, "source_url": edit.source_url, "pdf_page": edit.pdf_page})

    apply_reviewed(after_rules=False)
    headings = [f.title for f in fixed.findings]
    last = 0
    for finding in fixed.findings:
        finding.recommendations, last, rejoined = rejoin_split_recommendations(finding, last)
        log += [{"rule": "rejoin_split_recommendation", "finding": finding.index, "number": n} for n in rejoined]
        if finding.summary:
            cleaned = mark_cut(clean_quote(finding.summary, fixed, headings), lengths.get(finding.title))
            if cleaned != finding.summary:
                log.append({"rule": "remove_page_furniture", "finding": finding.index, "field": "summary",
                            "before_sha256": _sha(finding.summary), "after_sha256": _sha(cleaned),
                            "removed_characters": len(finding.summary) - len(cleaned)})
                finding.summary = cleaned or None
        for rec in finding.recommendations:
            cleaned = clean_quote(rec.text, fixed, headings)
            if cleaned != rec.text:
                log.append({"rule": "remove_page_furniture", "finding": finding.index, "field": f"recommendation:{rec.number}",
                            "before_sha256": _sha(rec.text), "after_sha256": _sha(cleaned),
                            "removed_characters": len(rec.text) - len(cleaned)})
                rec.text = cleaned
        if finding.amount_usd_quote:
            finding.amount_usd_quote = clean_quote(finding.amount_usd_quote, fixed, headings)
            log += reread_amount(finding)
    apply_reviewed(after_rules=True)
    fixed.finding_count = sum(not f.is_other_matter for f in fixed.findings)
    return AuditReport.model_validate(fixed.model_dump()), log


def load_edits(path: Path = EDITS_PATH) -> dict[str, list[ReviewedEdit]]:
    grouped: dict[str, list[ReviewedEdit]] = {}
    for raw in json.loads(path.read_text(encoding="utf-8")):
        edit = ReviewedEdit.model_validate(raw)
        grouped.setdefault(edit.id, []).append(edit)
    return grouped


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="write corrected report.json files and the receipt")
    parser.add_argument("--ids", nargs="+", help="limit to these record ids")
    parser.add_argument("--show", action="store_true", help="print each before/after tail")
    parser.add_argument("--redo", action="store_true", help="include records already in the receipt")
    args = parser.parse_args()
    if args.redo and not args.ids:
        parser.error("--redo needs --ids")
    edits = load_edits()
    receipt = json.loads(RECEIPT_PATH.read_text(encoding="utf-8")) if RECEIPT_PATH.exists() else {}
    changed = 0
    for report in publishable_reports(config.PROCESSED_DIR):
        if report.collection != "ferc_audit" or (args.ids and report.id not in args.ids):
            continue
        if report.id in receipt and not args.redo:
            continue
        fixed, log = repair(report, edits.get(report.id, []))
        if not log:
            continue
        changed += 1
        logger.info("%s: %d change(s)", report.id, len(log))
        if args.show:
            for entry in log:
                logger.info("   %s", entry)
        if args.apply:
            path = config.PROCESSED_DIR / report.id / "report.json"
            path.write_text(fixed.model_dump_json(indent=2), encoding="utf-8")
            receipt[report.id] = log
    if args.apply and changed:
        RECEIPT_PATH.write_text(json.dumps(dict(sorted(receipt.items())), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("%d record(s) %s", changed, "corrected" if args.apply else "would change")


if __name__ == "__main__":
    main()
