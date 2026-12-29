"""Structure extracted report text into AuditReport (findings + recommendations).

FERC DAA audit reports share an Executive Summary with consistent subsections:
  C. Summary of Noncompliance Findings  -> numbered "N. Title - verbatim summary"
  D. Summary of Other Matter            -> same shape (non-noncompliance items)
  E. Recommendations                    -> numbered recs grouped under each title

That summary is the most consistent, quotable source, so v1 parses it (rather
than the longer, more variable detailed sections). Metadata comes from the
cover page. Findings/recommendations text is kept verbatim — never paraphrased.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from pathlib import Path
from typing import Optional

from pipeline import config, forms
from pipeline.models import AuditReport, Finding, ListingEntry, Recommendation, ReportText, SourceSeed

logger = logging.getLogger(__name__)

# The government issuer of every FERC audit in this collection. Set explicitly so
# each record names its source (parity with the state collections, which carry
# their commission name) rather than leaving AuditReport.source defaulted to "".
FERC_AUDIT_SOURCE = "FERC Office of Enforcement, Division of Audits & Accounting"

_DOCKET_FULL_RE = re.compile(r"Docket No\.?\s*([A-Z]{2}\d{2}-\d+-\d+)")
_DATE_LINE_RE = re.compile(r"(?m)^\s*([A-Z][a-z]+ \d{1,2}, \d{4})\s*$")
_AUDIT_PERIOD_RE = re.compile(r"audit covered the period\s+(.+?)\.", re.S)


def _clean(text: str, docket_full: Optional[str]) -> str:
    """Drop running headers/footers so numbered items aren't split by page breaks."""
    out = []
    text = _ELIBRARY_STAMP_RE.sub(" ", text)
    for line in text.splitlines():
        s = line.strip()
        if docket_full and "Docket No." in line and docket_full in line:
            continue
        if re.fullmatch(r"\d{1,3}", s):  # standalone page number (not "1." items)
            continue
        out.append(line)
    return "\n".join(out)


def _section(full: str, start: str, ends: list[str]) -> Optional[str]:
    """Return the body after a non-TOC `start` header, up to the earliest `end`."""
    for m in re.finditer(re.escape(start), full):
        if full[m.end() : m.end() + 50].count(".") >= 4:  # dotted leader => TOC
            continue
        rest = full[m.end() :]
        positions = [rest.find(e) for e in ends if rest.find(e) != -1]
        end = m.end() + min(positions) if positions else len(full)
        return re.sub(r"\n\s*[A-Z]\.\s*(?:(?:Summary|List) of\s*)?\Z", "", full[m.end() : end])
    return None


def _section_any(full: str, starts: list[str], ends: list[str]) -> Optional[str]:
    """Try several header phrasings; return the first that matches (FERC varies them)."""
    for start in starts:
        sec = _section(full, start, ends)
        if sec is not None:
            return sec
    return None


def _recommendations_section(full: str) -> Optional[str]:
    """Find the Exec-Summary Recommendations body, regardless of its letter prefix.

    The subsection is "E. Recommendations" or "D. Recommendations" depending on
    whether the report has an "Other Matter" section. Anchor on the standard
    intro ("Audit staff('s) recommendations ...") and exclude the later
    "...Implementation of Recommendations" heading and TOC lines.
    """
    for m in re.finditer(r"(?<!Implementation of )Recommendations(?: and Corrective Actions Taken)?\s*\n", full):
        lookahead = full[m.end() : m.end() + 100]
        if not re.search(r"(?:Audit staff|DAA)(?:['’]?s?\s+recommendations\b|\s+recommends\b)", lookahead, re.I):
            continue
        rest = full[m.end() :]
        ends = [
            "Compliance and Implementation", "Compliance with Implementation",
            "Implementation of Recommendations", "II. Background", "II.Background",
        ]
        positions = [rest.find(e) for e in ends if rest.find(e) != -1]
        end = m.end() + min(positions) if positions else len(full)
        return re.sub(r"\n\s*[A-Z]\.\s*\Z", "", full[m.end() : end])
    return None


def _follows_gap(number: int, last: int, later: list[int]) -> bool:
    """Whether a number one or two ahead continues the list because the expected one was lost.

    If the expected number still comes later, this one opened a wrapped line instead.
    """
    return last + 1 < number <= last + 3 and last + 1 not in later


def _numbered_blocks(section: str) -> list[tuple[int, str]]:
    """(number, body) items whose numbers run 1, 2, 3… through the section.

    A line that starts with a year or an account ("2018. As the…", "60. This…") is a
    wrapped sentence, so its text stays with the item it interrupts. A number the text
    layer dropped leaves a short gap, which is followed and reported.
    """
    found = list(re.finditer(r"(?m)^\s*(\d+)\.\s+", section))
    numbers = [int(m.group(1)) for m in found]
    start = numbers.index(1) if 1 in numbers else 0
    marks: list[re.Match[str]] = []
    last = 0
    for i, (m, number) in enumerate(zip(found, numbers)):
        if i >= start and (not marks or number == last + 1 or _follows_gap(number, last, numbers[i + 1:])):
            if marks and number != last + 1:
                logger.warning("numbered item %d is missing before %d; review before publishing", last + 1, number)
            marks.append(m)
            last = number
    ends = [m.start() for m in marks[1:]] + [len(section)]
    return [(int(m.group(1)), section[m.end() : end]) for m, end in zip(marks, ends)]


def _parse_numbered_findings(section: Optional[str]) -> list[tuple[int, str, Optional[str]]]:
    if not section:
        return []
    items: list[tuple[int, str, Optional[str]]] = []
    for number, raw in _numbered_blocks(section):
        body = re.sub(r"\s+", " ", raw).strip()
        parts = re.split(r"\s[–—-]\s", body, maxsplit=1)  # en/em/hyphen dash
        if len(parts) == 2:
            title, summary = parts[0].strip(), parts[1].strip()
        else:
            title, summary = body, None
        items.append((number, title, summary))
    return items


_OTHER_MATTER_HEADING_RE = re.compile(r"^Other Matters?(?:\s*[:–—-].*)?$")


_ABBREVIATED_HEADINGS = {
    "Posting of ATC/TTC on Interconnection Paths":
        "Posting of Available Transfer Capability (ATC)/Total Transfer Capability (TTC) on Interconnection Paths",
    "Use of DNRs to Make Firm Off-System Sales":
        "Use of Designated Network Resource (DNR) to Make Firm Off-System Sales",
}


def _heading_at(lines: list[str], i: int, headings: dict[str, str]) -> tuple[Optional[str], int]:
    """The finding heading starting at lines[i] and how many lines it spans.

    A long heading wraps onto a second or third line. Matching only the first line
    lost every recommendation under it, so a wrapped heading must match in full.
    """
    folded = {heading.casefold(): heading for heading in headings}
    line = lines[i].casefold()
    for key, heading in folded.items():
        if line.startswith(key):
            return heading, 1
    for span in (2, 3):
        block = " ".join(lines[i : i + span]).casefold()
        if len(lines) >= i + span and block in folded:
            return folded[block], span
    return None, 0


_HEADING_STOPWORDS = {"and", "for", "the", "from", "with", "used", "use", "accounting", "reporting"}


def _heading_words(text: str) -> set[str]:
    expanded = re.sub(r"\bCWIP\b", "Construction Work Progress", text)
    return {w[:6].casefold() for w in re.findall(r"[A-Za-z]{3,}", expanded)} - {w[:6] for w in _HEADING_STOPWORDS}


def _reworded_heading(lines: list[str], i: int, last_number: int, titles: list[str]) -> tuple[Optional[str], int]:
    """A heading FERC worded differently from the finding's title, and its line count.

    "Accounting for Lobbying Expenses" can head the recommendations of "Accounting for
    Lobbying Costs". It counts only when it is an unpunctuated line directly before the
    next recommendation number and shares most of its words with one title.
    """
    for span in (1, 2, 3):
        after = " ".join(lines[i + span : i + span + 2])
        if not re.match(rf"(?:(?:DAA|Audit staff) recommends[^.]*:\s*)?{last_number + 1}\.\s*\S", after):
            continue
        block = " ".join(lines[i : i + span])
        words = _heading_words(block)
        if not words or not block[0].isupper() or re.search(r"[.;:,]$", block):
            return None, 0
        scored = sorted(((len(words & _heading_words(t)) / len(words), t) for t in titles), reverse=True)
        if scored and scored[0][0] >= 0.5 and (len(scored) == 1 or scored[0][0] > scored[1][0]):
            return scored[0][1], span
        return None, 0
    return None, 0


def _parse_recommendations(
    section: Optional[str], finding_titles: list[str]
) -> list[dict]:
    """Parse E. Recommendations into [{number, group, text}], grouped by finding title."""
    if not section:
        return []
    recs: list[dict] = []
    group: Optional[str] = None
    current: Optional[dict] = None
    headings = {title: title for title in finding_titles}
    for title in finding_titles:
        # Summary headings sometimes add an acronym absent from the matching
        # recommendations heading (e.g. AFUDC / ADIT / O&M in FA25-3).
        without_acronym = re.sub(r"\s+\([^()]+\)$", "", title)
        headings.setdefault(without_acronym, title)
    # FA25-3 names its first finding "Zero Emission Credits and Renewable Energy
    # Certificates", but its own recommendation index calls that topic
    # "Accounting for Prepayments". Preserve both source wordings and link this
    # documented alias only when the exact finding exists; an exact title wins.
    credit_title = "Zero Emission Credits and Renewable Energy Certificates"
    if credit_title in finding_titles:
        headings.setdefault("Accounting for Prepayments", credit_title)
    # Cleco FA18-3 shortens "Other Accounting Misclassifications" in its
    # recommendation index; the boundary must not bleed into the prior topic.
    if "Other Accounting Misclassifications" in finding_titles:
        headings.setdefault("Accounting Misclassifications", "Other Accounting Misclassifications")
    # El Paso PA19-3 abbreviates two finding titles in its recommendation index (PDF p. 8).
    for short, title in _ABBREVIATED_HEADINGS.items():
        if title in finding_titles:
            headings.setdefault(short, title)
    lines = [line for raw in section.splitlines() if (line := raw.strip())]
    # PyMuPDF puts a list number on its own line ("4." / "Refund the amounts…").
    joined: list[str] = []
    for line in lines:
        if joined and re.fullmatch(r"\d{1,3}\.", joined[-1]):
            joined[-1] += " " + line
        else:
            joined.append(line)
    lines = joined
    last_number = 0
    restart_allowed = False
    skip = 0
    opening = [int(m.group(1)) if (m := re.match(r"(\d+)\.\s*\S", line)) else 0 for line in lines]
    for i, line in enumerate(lines):
        if skip:
            skip -= 1
            continue
        if _OTHER_MATTER_HEADING_RE.match(line):
            if current:
                recs.append(current)
                current = None
            # "Other Matter – Use of Transmission Service Numbers" names its own topic.
            topic = re.sub(r"^Other Matters?\s*[:–—-]?\s*", "", line)
            group = headings.get(topic)
            restart_allowed = True  # a report may number its suggestions from 1 again
            continue
        # A wrapped sentence can start a line with "923." or "2017.", so a number
        # opens a recommendation only when it continues the report's own sequence.
        m = re.match(r"^(\d+)\.\s*(?=\S)(.*)", line)
        number = int(m.group(1)) if m else None
        is_numbered = number is not None and (
            number == last_number + 1 or (not recs and current is None) or (restart_allowed and number == 1)
            or _follows_gap(number, last_number, opening[i + 1:])
        )
        if is_numbered and last_number and number > last_number + 1:
            logger.warning("recommendation %d is missing before %d; review before publishing", last_number + 1, number)
        if not is_numbered:
            heading, used = _heading_at(lines, i, headings)
            if heading is not None:
                if current:
                    recs.append(current)
                    current = None
                group = headings[heading]
                skip = used - 1
                continue
            if current and re.search(r"[.!?][”\"’')]*$", current["text"]):
                reworded, used = _reworded_heading(lines, i, last_number, finding_titles)
                if reworded is not None:
                    recs.append(current)
                    current, group, skip = None, reworded, used - 1
                    continue
        if is_numbered:
            if current:
                recs.append(current)
            current = {"number": number, "group": group, "text": m.group(2)}
            last_number = number
            restart_allowed = False
        elif current:
            current["text"] += " " + line
    if current:
        recs.append(current)
    for r in recs:
        r["text"] = re.sub(r"\s+", " ", r["text"]).strip()
    return recs


def _metadata(page1: str, full: str) -> dict:
    docket_full = (m.group(1) if (m := _DOCKET_FULL_RE.search(page1)) else None)
    period = (m.group(1).strip() if (m := _AUDIT_PERIOD_RE.search(full)) else None)
    if period:
        period = re.sub(r"\s+", " ", period)
    return {
        "docket_full": docket_full,
        "audit_period": period,
        "forms": forms.detect_forms(full),
        "industry": forms.primary_industry(full),
    }


# --- TOC-based extraction (most reports expose findings only via the Table of
# Contents "Findings and Recommendations" subsection, not an exec-summary list) ---
_TOC_FR_RE = re.compile(r"Findings and Recommendations\s*\.{2,}\s*\d+")
_TOC_OM_RE = re.compile(r"Other Matter[s]?\s*\.{2,}\s*\d+")
_TOC_END_RE = re.compile(r"(?m)^\s*(?:[IVX]{1,4}\.\s|Other Matter|Appendix|Acronyms)")
_TOC_ITEM_RE = re.compile(r"(\d+)\.\s+(.+?)\s*(?:\.{3,}|\(cid:9\))\s*\d+")  # dotted leaders or tab chars (cid:9)


def _toc_titles(full: str, start_re) -> list[str]:
    """Titles from a TOC subsection's numbered, dotted-leader entries."""
    m = start_re.search(full)
    if not m:
        return []
    rest = full[m.end():]
    end = _TOC_END_RE.search(rest)
    block = re.sub(r"\s+", " ", rest[: end.start() if end else 1600])
    return [t.strip() for _n, t in _TOC_ITEM_RE.findall(block)]


# A body summary is an excerpt. The marker shows a reader where the quotation stops.
SUMMARY_LIMIT = 600
CUT_MARKER = " […]"
# The audited company's response is bound into the same PDF, after the report.
_COMPANY_VOICE_RE = re.compile(r"\b(?:[Ww]e (?:believe|are|have|respectfully)|[Oo]ur (?:understanding|response|position))\b")


def cut_quote(text: str, limit: int = SUMMARY_LIMIT) -> str:
    """Shorten a quotation at a word boundary and mark the cut."""
    text = text.strip()
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip() + CUT_MARKER


def _body_summary(full: str, title: str, docket_full: Optional[str]) -> Optional[str]:
    """Best-effort verbatim opening paragraph of a finding's body section."""
    pat = re.compile(r"\s+".join(re.escape(w) for w in title.split()))
    best = None
    for m in pat.finditer(full):
        if "\n" not in full[max(0, m.start() - 6): m.start()]:
            continue  # mid-sentence mention/citation, not a heading -> skip
        if full[m.end(): m.end() + 60].count(".") >= 4:  # dotted TOC leader -> skip
            continue
        if _COMPANY_VOICE_RE.search(full[m.end(): m.end() + 1200]):  # the company's reply, not FERC's text
            continue
        best = m  # latest line-start, non-TOC occurrence = the body heading
    if best is None:
        return None
    chunk = _clean(full[best.end(): best.end() + 1200], docket_full)
    chunk = re.split(r"Pertinent Guidance|Recommendation|Background", chunk)[0]
    chunk = re.sub(r"\s+", " ", chunk).strip()
    chunk = re.sub(r"^[\s:.–—-]+", "", chunk)  # strip leading dash/colon
    return cut_quote(chunk) or None


# --- Zero-finding recovery (ADDITIVE: only runs when the primary path finds none) ---
#
# A corpus audit found 26/120 reports parse to 0 findings. ~half are genuinely clean
# small-entity letters (correctly 0); the rest are a parser-coverage gap across the
# evolving FERC report formats 2014-2023:
#   - multi-column Executive-Summary lists that pdfplumber scrambles out of reading
#     order (PyMuPDF linearizes them — the caller re-extracts before calling here),
#   - the "Summary of Audit Findings" header wording the primary path didn't list,
#   - bulleted (•) Exec-Summary lists vs the numbered ones the primary path handles,
#   - legacy body "IV. Finding(s) and Recommendations" sections (incl. (cid:9)/tab
#     leaders) for reports whose Exec Summary only points to the body.
#
# THE VALIDATION GATE: every FERC audit states its own count ("Audit staff identified
# N areas of noncompliance"). A recovered list is accepted ONLY if its finding count
# equals that stated N — so a partial/garbled parse is rejected (the report stays 0)
# rather than emitting wrong "verbatim" text, honoring the project's quote discipline.
# This whole path is gated on the primary parse yielding 0 real findings, so the
# validated reports never reach it and their output is unchanged by construction.

_NUM_WORDS = {
    "no": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
}
# Authoritative-count phrasings, most specific first. The audit's own sentence stating
# how many noncompliance findings it raised — the gate the recovered parse must match.
# FERC varies the wording across years ("N areas of noncompliance" / "N findings of
# noncompliance" / "audit staff's N compliance findings" / "N findings and M recs").
_STATED_COUNT_RES = [
    re.compile(r"identified\s+(\w+)\s+(?:areas?|findings?)\s+of\s+non-?compliance", re.I),
    re.compile(r"found\s+(\w+)\s+(?:areas?|findings?)\s+of\s+non-?compliance", re.I),
    re.compile(r"contains\s+(\w+)\s+findings?\s+of\s+non-?compliance", re.I),
    re.compile(r"staff['’]?s?\s+(\w+)\s+compliance\s+findings?\b", re.I),  # straight or curly apostrophe
    re.compile(r"\b(\w+)\s+findings?\s+and\s+\d+\s+recommendations?", re.I),
]
# Singular phrasing ("audit staff's compliance finding is summarized") => exactly one.
_SINGLE_FINDING_RE = re.compile(r"compliance finding is summarized", re.I)


def _word_to_int(w: str) -> Optional[int]:
    w = w.lower().strip()
    if w.isdigit():
        return int(w)
    return _NUM_WORDS.get(w)


def _stated_finding_count(full: str) -> Optional[int]:
    """The number of noncompliance findings the report states it raised, or None.

    Returns 0 when the report explicitly says it found none (so a genuinely-clean
    audit is distinguishable from one we simply failed to parse)."""
    flat = re.sub(r"\s+", " ", full)
    for rx in _STATED_COUNT_RES:
        m = rx.search(flat)
        if m and (n := _word_to_int(m.group(1))) is not None:
            return n
    if _SINGLE_FINDING_RE.search(flat):
        return 1
    if re.search(r"\b(?:no|zero)\s+(?:findings?|areas?\s+of\s+non-?compliance)\b", flat, re.I):
        return 0
    if re.search(r"did not identify any (?:findings?|areas? of non-?compliance)", flat, re.I):
        return 0
    return None


# Exec-Summary findings-list headers (a superset of the primary path's, adding the
# "Summary of Audit Findings" wording used by FY2016-2018 reports).
_RECOVERY_FINDING_HEADERS = [
    "Summary of Noncompliance Findings",
    "Summary of Findings of Noncompliance",
    "Summary of Compliance Findings",
    "Summary of Audit Findings",
    "Summary of Findings",
]
# Where the findings list ends (the recommendations list / next section).
_RECOVERY_END_ANCHORS = [
    "Summary of Recommendations",
    "recommendations to remedy",
    "Summary of Other Matter",
    "II. Background",
    "Compliance and Implementation",
]


def _is_toc_tail(tail: str) -> bool:
    """A TOC entry's text is followed by a leader (dots or tab) and a page number."""
    return tail.count(".") >= 4 or bool(re.match(r"\s*(?:\(cid:9\)|\t)\s*\d", tail))


def _split_title_summary(body: str) -> tuple[str, Optional[str]]:
    body = re.sub(r"\s+", " ", body).strip()
    parts = re.split(r"\s[–—-]\s", body, maxsplit=1)  # "Title – summary"
    if len(parts) == 2:
        return parts[0].strip(), (parts[1].strip() or None)
    return body, None


def _parse_listed_specs(block: Optional[str]) -> list[tuple[str, Optional[str], bool]]:
    """Parse a numbered OR bulleted 'Title – summary' Exec-Summary list -> specs."""
    if not block:
        return []
    numbered = list(re.finditer(r"(?ms)^\s*(\d+)\.\s+(.+?)(?=^\s*\d+\.\s|\Z)", block))
    raw: list[str] = []
    if numbered and [int(m.group(1)) for m in numbered] == list(range(1, len(numbered) + 1)):
        raw = [m.group(2) for m in numbered]
    if not raw:  # an incidental wrapped year must not suppress the real bullets
        raw = [m.group(1) for m in re.finditer(r"(?ms)^\s*[•▪●]\s+(.+?)(?=^\s*[•▪●]\s|\Z)", block)]
    specs: list[tuple[str, Optional[str], bool]] = []
    for body in raw:
        title, summary = _split_title_summary(body)
        if 3 <= len(title) <= 140:  # drop page-number noise / stray fragments
            specs.append((title, summary, False))
    return specs


def _exec_summary_specs(full: str) -> list[tuple[str, Optional[str], bool]]:
    """Recover findings from the Exec-Summary list (non-TOC header occurrence)."""
    for header in _RECOVERY_FINDING_HEADERS:
        for m in re.finditer(re.escape(header), full):
            if _is_toc_tail(full[m.end(): m.end() + 60]):
                continue  # this is the Table-of-Contents pointer, not the body list
            rest = full[m.end():]
            ends = [rest.find(e) for e in _RECOVERY_END_ANCHORS if rest.find(e) > 0]
            block = rest[: min(ends)] if ends else rest[:4000]
            specs = _parse_listed_specs(block)
            if specs:
                return specs
    return []


_BODY_FINDINGS_HEAD_RE = re.compile(r"(?m)^\s*(?:IV|V)\.\s*\n?\s*Finding[s]?\s+and\s+Recommendations\b")
_BODY_SECTION_END_RE = re.compile(r"(?m)^\s*(?:V|VI|VII)\.\s*\n?\s*(?:Other Matter|Company Response|[A-Z][a-z]+ Response|Appendix)")


def _body_section_specs(full: str) -> list[tuple[str, Optional[str], bool]]:
    """Recover findings from the body 'IV. Finding(s) and Recommendations' section.

    Each finding is 'N. Title' (number then title on the same or next line, possibly
    with a (cid:9)/tab artifact) followed by the finding body and a 'Pertinent
    Guidance' block. The body section also contains numbered *recommendations*, which
    share the number space — so we keep a numbered item only when (a) it continues the
    1, 2, 3, … finding sequence AND (b) its span contains 'Pertinent Guidance' (every
    finding cites guidance; a recommendation never does). That discriminator cleanly
    separates findings from the recommendations interleaved with them.
    """
    heads = list(_BODY_FINDINGS_HEAD_RE.finditer(full))
    if not heads:
        return []
    start = heads[-1].end()  # the body section, not the TOC entry
    rest = full[start:]
    endm = _BODY_SECTION_END_RE.search(rest)
    # No fixed length cap: a findings section can run tens of thousands of chars
    # (PacifiCorp FA16-4's spans ~100 KB). The sequential-number + Pertinent-Guidance
    # gate stops on its own once the finding sequence ends, and the caller's
    # stated-count check rejects any over-read, so reading to the next section (or to
    # end-of-text) is safe.
    block = rest[: endm.start()] if endm else rest
    if re.match(r"\s*A\.\s*Conclusion", block):  # "A. Conclusion" => genuinely no findings
        return []
    nums = list(re.finditer(r"(?m)^[ \t]*(\d+)\.[ \t]*(.*)$", block))
    specs: list[tuple[str, Optional[str], bool]] = []
    expected = 1
    for i, m in enumerate(nums):
        if int(m.group(1)) != expected:
            continue  # keep only the 1,2,3,… sequence (skips restarting rec lists)
        nxt = nums[i + 1].start() if i + 1 < len(nums) else len(block)
        span = block[m.end():nxt]
        if "Pertinent Guidance" not in span:
            continue  # a recommendation, not a finding — don't advance `expected`
        # Title: the rest of the number's line, else the next non-empty line.
        title = re.sub(r"^(?:\(cid:9\)|\t|\s)+", "", m.group(2)).strip()
        body = span
        if not title:
            nl = re.search(r"\n([^\n]+)", span)
            if nl:
                title = re.sub(r"^(?:\(cid:9\)|\t|\s)+", "", nl.group(1)).strip()
                body = span[nl.end():]
        title = re.sub(r"\s+", " ", title).strip()
        summary = cut_quote(re.sub(r"\s+", " ", re.split(r"Pertinent Guidance", body)[0])) or None
        if 3 <= len(title) <= 140:
            specs.append((title, summary, False))
            expected += 1
    return specs


# Commission ORDERS that review a contested audit summarize the audit's findings as an
# inline enumerated list ("six areas of noncompliance: (1) …; (2) …; and (6) …"), not
# the audit-report template's sections. Titles only (the order's prose is the body).
_INLINE_LIST_RE = re.compile(
    r"(\w+)\s+areas?\s+of\s+non-?compliance:\s*(\(1\).+?)(?:\.\s+[A-Z]|\Z)", re.S
)


def _inline_list_specs(full: str) -> list[tuple[str, Optional[str], bool]]:
    """Recover findings from an inline '(1) …; (2) …' enumerated list."""
    flat = re.sub(r"\s+", " ", full)
    m = _INLINE_LIST_RE.search(flat)
    if not m:
        return []
    specs: list[tuple[str, Optional[str], bool]] = []
    # Split on the "(n)" markers; titles may themselves contain "(AFUDC)"/"(CWIP)".
    for seg in re.split(r"\(\d+\)\s*", m.group(2)):
        title = seg.strip().strip(";. ")
        title = re.sub(r"\s*;?\s*and$", "", title).strip()   # trailing "; and" connector
        title = re.sub(r"^and\s+", "", title).strip(";. ")    # leading "and"
        if 3 <= len(title) <= 140:
            specs.append((title, None, False))
    return specs


def recover_zero_finding_specs(full: str) -> list[tuple[str, Optional[str], bool]]:
    """Best-effort findings recovery, validated against the report's stated count.

    `full` should be PyMuPDF-linearized text (cleaner for multi-column layouts).
    Returns [] unless a parse exactly matches the stated noncompliance count — the
    gate that prevents shipping a partial/garbled finding list.
    """
    stated = _stated_finding_count(full)
    if not stated:  # None (unknown) or 0 (genuinely clean) -> nothing to recover
        return []
    for parse in (_exec_summary_specs, _body_section_specs, _inline_list_specs):
        specs = parse(full)
        if sum(1 for _t, _s, om in specs if not om) == stated:
            return specs
    return []


def _pymupdf_full(entry: ListingEntry) -> Optional[str]:
    """Re-extract the report PDF with PyMuPDF (linearizes multi-column text the
    primary pdfplumber pass scrambles). Returns None if the raw PDF isn't present
    (e.g. a clean checkout), so the recovery path is a no-op rather than an error."""
    from pipeline.extract import pymupdf_pages  # local import: avoids a module cycle

    for name in (f"{entry.id}.pdf", f"{entry.accession_number}.pdf"):
        pdf_path = config.RAW_DIR / name
        if pdf_path.exists():
            try:
                text = "\n".join(p.text for p in pymupdf_pages(pdf_path))
                # Strip eLibrary's per-page footer stamp so it can't bleed into a
                # finding's verbatim summary (e.g. "...within 2 Document Accession
                # #: 20180914-3005 Filed Date: 09/14/2018").
                return _ELIBRARY_STAMP_RE.sub(" ", text)
            except Exception as exc:  # noqa: BLE001 — recovery is best-effort
                logger.warning("pymupdf re-extract failed for %s: %s", entry.id, exc)
                return None
    return None


# eLibrary stamps every downloaded page with this footer; remove it before parsing.
_ELIBRARY_STAMP_RE = re.compile(
    r"Document Accession #:\s*\S+\s+Filed D\s?ate:\s*\d{2}/\d{2}/\d{4}(?:\s*PDF/A non-compatible)?")


def _summary_text(entry: ListingEntry, text: ReportText) -> str:
    """Keep ruled footnotes out of FERC executive-summary prose.

    Some reports continue a finding onto the next page. A short left-aligned
    footnote separator marks intervening footnotes (including carried footnotes
    from a previous page). Use that explicit page geometry for the summary
    reading view while retaining every character in the stored full extraction.
    """
    import fitz
    import pdfplumber

    pdf_path = next((
        config.RAW_DIR / name
        for name in (f"{entry.id}.pdf", f"{entry.accession_number}.pdf")
        if (config.RAW_DIR / name).exists()
    ), None)
    originals = [page.text for page in text.pages]
    if pdf_path is None:
        return "\n".join(originals)
    try:
        with fitz.open(pdf_path) as pdf:
            cutoffs = {}
            for i, page in enumerate(pdf):
                separators = [
                    drawing["rect"].y0 for drawing in page.get_drawings()
                    if 130 <= drawing["rect"].width <= 160
                    and drawing["rect"].height <= 2
                    and 60 <= drawing["rect"].x0 <= 85
                    and drawing["rect"].y0 > page.rect.height * 0.45
                ]
                if separators:
                    cutoffs[i] = min(separators)
        if cutoffs:
            with pdfplumber.open(pdf_path) as pdf:
                for i, cutoff in cutoffs.items():
                    if i >= len(originals):
                        continue
                    page = pdf.pages[i]
                    originals[i] = page.crop((0, 0, page.width, cutoff)).extract_text(
                        layout=False, x_tolerance=3, y_tolerance=3,
                    ) or ""
    except Exception as exc:  # noqa: BLE001 — a missing reading view cannot abort metadata extraction
        logger.warning("footnote geometry unavailable for %s: %s", entry.id, exc)
        return "\n".join(page.text for page in text.pages)
    return "\n".join(originals)


def structure_report(entry: ListingEntry, text: ReportText) -> AuditReport:
    """Parse a FERC audit report (Division of Audits and Accounting format).

    State and legal records are seed documents and are re-parsed by
    ``pipeline.sources.parse_seed_document``; one without a seed has no parser here.
    """
    existing_report_path = config.PROCESSED_DIR / entry.id / "report.json"
    if existing_report_path.exists():
        existing = json.loads(existing_report_path.read_text(encoding="utf-8"))
        collection = existing.get("collection") if isinstance(existing, dict) else None
        if collection not in (None, "ferc_audit"):
            raise ValueError(f"{entry.id}: {collection} record has no seed; restore its seed to re-parse it")

    # FERC audit extraction (original)
    page1 = text.pages[0].text if text.pages else ""
    full_raw = "\n".join(p.text for p in text.pages)
    meta = _metadata(page1, full_raw)
    full = _clean(_summary_text(entry, text), meta["docket_full"])

    # Findings: prefer the exec-summary "Summary of [Noncompliance] Findings" list
    # (title + inline verbatim summary). Most reports lack it, so fall back to the
    # TOC "Findings and Recommendations" subsection + body-paragraph summaries.
    # Reports whose section is just "A. Conclusion" legitimately have 0 findings.
    #
    # COVERAGE GAP (audited 2026-05-31, mostly closed 2026-06-23): 26/120 reports
    # parsed to 0 findings. The recovery pass below (recover_zero_finding_specs)
    # closed 14 of them (+67 findings) — multi-column Exec-Summary scrambles, the
    # "Summary of Audit Findings" variant, bulleted lists, legacy body sections, and
    # order-style inline lists — leaving 12 that genuinely have none (they state so).
    # That recovery is ADDITIVE: it runs ONLY when this primary path finds 0 real
    # findings, so the validated reports never enter it and cannot regress. Don't
    # globally swap the extractor or loosen the headers here: a naive change regressed
    # the validated path before (Cleco, MISO). A year at the end of a wrapped line
    # ("2018.") can look like a numbered finding. Validate the sequence and stated
    # count before allowing an executive-summary parse to override the TOC.
    es_block = _section_any(
        full,
        [
            "Summary of Noncompliance Findings",
            "Summary of Findings of Noncompliance",
            "Summary of Compliance Findings",  # FY2014-2018 backfill reports use this wording
            "Summary of Findings",
        ],
        ["Summary of Other Matter", "Recommendations", "II. Background"],
    )
    # Some reports list other matters inside the findings section, numbering on from
    # the last finding. They are not noncompliance, so they are parsed separately.
    es_other_block = None
    if es_block and (split := re.search(r"(?m)^\s*(?:[A-Z]\.\s*)?Other Matters?:?\s*$", es_block)):
        es_block, es_other_block = es_block[: split.start()], es_block[split.end() :]
    es_items = _parse_numbered_findings(es_block)
    stated_count = _stated_finding_count(full_raw)
    if es_items and (
        [number for number, _title, _summary in es_items] != list(range(1, len(es_items) + 1))
        or (stated_count is not None and len(es_items) != stated_count)
    ):
        logger.warning(
            "%s: rejected incomplete executive-summary list (%d parsed, %s stated); trying count-gated bullets, then TOC",
            entry.id, len(es_items), stated_count,
        )
        bulleted = _parse_listed_specs(es_block)
        es_items = [
            (i, title, summary) for i, (title, summary, _other) in enumerate(bulleted, 1)
        ] if stated_count is not None and len(bulleted) == stated_count else []
    if es_items:
        specs = [(t, s, False) for _n, t, s in es_items]
        om_block = _section(full, "Summary of Other Matter", ["Recommendations", "II. Background"])
        specs += [(t, s, True) for _n, t, s in _parse_numbered_findings(om_block or es_other_block)]
    else:
        dk = meta["docket_full"]
        specs = [(t, _body_summary(full_raw, t, dk), False) for t in _toc_titles(full_raw, _TOC_FR_RE)]
        specs += [(t, _body_summary(full_raw, t, dk), True) for t in _toc_titles(full_raw, _TOC_OM_RE)]

    # ADDITIVE zero-finding recovery: when the primary path found no noncompliance
    # findings, the report may be a format-gap case (multi-column scramble, a header
    # variant, or a body-only list). Re-parse PyMuPDF-linearized text, gated on the
    # report's own stated count (see recover_zero_finding_specs). Reports that already
    # parsed to >=1 finding never enter this branch, so their output is unchanged.
    if not any(not om for _t, _s, om in specs):
        pm_full = _pymupdf_full(entry)
        if pm_full:
            recovered = recover_zero_finding_specs(pm_full)
            if recovered:
                # Strip the running page header ("<Company> Docket No. <full>") that
                # can bleed into a summary spanning a page break, so quotes stay clean.
                hdr = re.compile(
                    r"\s*" + re.escape(entry.company) + r"\s*Docket No\.\s*[A-Z]{2}\d{2}-\d+-\d+\s*",
                    re.I,
                ) if entry.company else None
                specs = [
                    (t, (hdr.sub(" ", s).strip() if s and hdr else s), om)
                    for t, s, om in recovered
                ]
                full = _clean(pm_full, meta["docket_full"])  # cleaner text for the recs parse too
                logger.info("%s: recovered %d finding(s) (was 0)", entry.id, len(recovered))

    titles = [t for t, _s, _o in specs]
    parsed_recs = _parse_recommendations(_recommendations_section(full), titles)
    unplaced = [r["number"] for r in parsed_recs if r["group"] not in titles]
    if unplaced:
        # Never lose these silently: they are staff recommendations the source states.
        logger.warning("%s: recommendations %s match no finding heading; review before publishing", entry.id, unplaced)

    findings: list[Finding] = []
    for idx, (title, summary, is_other) in enumerate(specs, 1):
        recs = [
            Recommendation(number=r["number"], text=r["text"])
            for r in parsed_recs
            if r["group"] == title
        ]
        findings.append(
            Finding(index=idx, title=title, summary=summary, is_other_matter=is_other, recommendations=recs)
        )

    return AuditReport(
        source=FERC_AUDIT_SOURCE,
        id=entry.id,
        company=entry.company,
        company_raw=entry.company_raw,
        docket=entry.docket,
        docket_full=meta["docket_full"],
        issued_date=entry.issued_date,
        source_page_url=entry.source_page_url,
        pdf_download_url=entry.pdf_download_url,
        captured_at=entry.captured_at,
        source_note=entry.source_note,
        archived_via=entry.archived_via,
        page_count=text.page_count,
        scanned_pages=text.scanned_pages,
        ocr_used=text.ocr_used,
        audit_period=meta["audit_period"],
        industry=meta["industry"],
        audit_type=forms.audit_type_from_docket(entry.docket),
        functions=forms.detect_functions(full_raw),
        forms=meta["forms"],
        finding_count=sum(1 for f in findings if not f.is_other_matter),
        findings=findings,
    )


def load_listing(path: Path) -> dict[str, ListingEntry]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {d["id"]: ListingEntry.model_validate(d) for d in data}


def _load_seeds_by_id() -> dict[str, SourceSeed]:
    """Every committed seed, keyed by id (validated, official-source checked)."""
    from pipeline.sources import load_seed

    seeds: dict[str, SourceSeed] = {}
    for path in sorted(config.SEEDS_DIR.glob("*.json")):
        for seed in load_seed(path):
            seeds[seed.id] = seed
    return seeds


def _restructure_seed(seed: SourceSeed, text: ReportText, prior: dict) -> Optional[AuditReport]:
    """Re-parse a seed document with ingestion's own dispatch, or leave it unchanged.

    A metadata-only seed, or a parse that finds nothing, never replaces the existing
    record: that would silently discard reviewed findings. Nor does a seed whose source
    no longer matches the record and its cached text (the parser copies the seed URL, so
    old quotations would be attributed to the new document); re-ingest it instead.
    """
    from pipeline.sources import parse_seed_document

    prior_url = prior.get("pdf_download_url")
    if prior_url and prior_url != seed.pdf_url:
        logger.error(
            "%s: seed URL (%s) differs from the record and its cached text (%s); "
            "record left unchanged — re-ingest with pipeline.sources", seed.id, seed.pdf_url, prior_url,
        )
        return None
    prior_pages = prior.get("page_count") or 0
    if prior_pages and text.page_count and prior_pages != text.page_count:
        logger.error(
            "%s: cached text has %d pages but the record has %d; record left unchanged",
            seed.id, text.page_count, prior_pages,
        )
        return None
    if not seed.parse:
        logger.warning("%s: metadata-only seed (parse=false); record left unchanged", seed.id)
        return None
    report = parse_seed_document(seed, text.pages, text.scanned_pages)
    if report is None:
        logger.warning("%s: seed parser found no findings; record left unchanged", seed.id)
    return report


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="Structure extracted report text into findings")
    ap.add_argument("--listing", type=Path, default=config.LISTING_PATH)
    ap.add_argument("--limit", type=int, default=None, help="only the N most-recent reports")
    ap.add_argument("--ids", nargs="+", help="restrict processing to these report ids")
    ap.add_argument(
        "--overwrite", action="store_true",
        help="replace existing reports for explicitly selected --ids only",
    )
    ap.add_argument(
        "--electric-only",
        action="store_true",
        help="restrict to Form 1 / electric reports (uses classification.json)",
    )
    args = ap.parse_args()
    if args.overwrite and not args.ids:
        ap.error("--overwrite requires --ids so validated reports cannot be replaced in bulk")

    listing = load_listing(args.listing)
    listing_ids = set(listing.keys())

    # Also include seed documents from processed directory (state audits, rate cases, etc.)
    # These have text.json but aren't in listing.json
    all_ids = set(listing_ids)
    for text_path in config.PROCESSED_DIR.glob("*/text.json"):
        rid = text_path.parent.name
        if rid not in listing_ids:
            all_ids.add(rid)

    ids = sorted(all_ids, reverse=True)  # Sort for consistent processing
    if args.ids:
        unknown = sorted(set(args.ids) - all_ids)
        if unknown:
            ap.error(f"unknown report ids: {', '.join(unknown)}")
        ids = [rid for rid in ids if rid in set(args.ids)]

    if args.electric_only:
        classification_path = config.PROCESSED_DIR / "classification.json"
        if not classification_path.exists():
            logger.error("classification.json missing — run `python -m pipeline.classify` first")
            return
        classification = json.loads(classification_path.read_text(encoding="utf-8"))
        electric = {rid for rid, c in classification.items() if c.get("industry") == "electric"}
        ids = [rid for rid in ids if rid in electric]

    # A normal pipeline refresh is append-only. Reprocessing an existing report
    # can erase reviewed findings and cited amounts even when its source is the
    # same PDF; it must be a deliberately targeted operation.
    ids = [
        rid for rid in ids
        if (config.PROCESSED_DIR / rid / "text.json").exists()
        and (args.overwrite or not (config.PROCESSED_DIR / rid / "report.json").exists())
    ]
    if args.limit is not None:
        ids = ids[: args.limit]
    # Seeds are needed only for state/legal records (ids outside the FERC listing),
    # so a FERC-only run never depends on the seed files.
    seeds = _load_seeds_by_id() if any(rid not in listing_ids for rid in ids) else {}

    ok = 0
    for rid in ids:
        text_path = config.PROCESSED_DIR / rid / "text.json"
        if not text_path.exists():
            logger.warning("no extracted text for %s (run extract first)", rid)
            continue
        try:
            text = ReportText.model_validate_json(text_path.read_text(encoding="utf-8"))
            # For seed documents not in listing, load from their report.json
            entry = listing.get(rid)
            if not entry:
                report_path = config.PROCESSED_DIR / rid / "report.json"
                if report_path.exists():
                    report_json = json.loads(report_path.read_text(encoding="utf-8"))
                    # Create entry from report fields
                    entry = ListingEntry(
                        id=rid,
                        company=report_json.get("company", ""),
                        company_raw=report_json.get("company_raw", ""),
                        accession_number=rid,
                        docket=report_json.get("docket"),
                        source_page_url=report_json.get("source_page_url", ""),
                        pdf_download_url=report_json.get("pdf_download_url", ""),
                        captured_at=report_json.get("captured_at", "2026-06-07"),
                        source_note=report_json.get("source_note", ""),
                    )
                else:
                    continue
            seed = seeds.get(rid)
            if seed is not None:
                # State/legal seed documents use the same parser ingestion used.
                report_path = config.PROCESSED_DIR / rid / "report.json"
                prior = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {}
                report = _restructure_seed(seed, text, prior if isinstance(prior, dict) else {})
                if report is None:
                    continue
            else:
                report = structure_report(entry, text)
            (config.PROCESSED_DIR / rid / "report.json").write_text(
                report.model_dump_json(indent=2), encoding="utf-8"
            )
            logger.info(
                "structured %s: %d findings, %d recs",
                rid,
                report.finding_count,
                sum(len(f.recommendations) for f in report.findings),
            )
            ok += 1
        except Exception as exc:  # noqa: BLE001 — one report never aborts the batch
            logger.error("structure failed for %s: %s", rid, exc)
    logger.info("structured %d report(s)", ok)


if __name__ == "__main__":
    main()
