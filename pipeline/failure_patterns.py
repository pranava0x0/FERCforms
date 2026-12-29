"""Count recurring FERC audit failure patterns for the private preflight checker.

Reads held, Git-indexed FERC audit reports and counts how often each existing
topic, corrective-action type and not-yet-covered subject appears in their
noncompliance findings. Plain counts only: never a score, ranking of utilities,
prediction or compliance verdict. Example titles are verbatim finding titles.

Use `python -m pipeline.failure_patterns` to regenerate
`data/audit_failure_patterns.json` and `docs/audit-failure-patterns.md`.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from pipeline import config
from pipeline.models import AuditReport, Finding
from pipeline.patterns import THEME_RULES, _themes_for, finding_theme_text
from pipeline.publication import add_publication_args, publishable_reports

logger = logging.getLogger(__name__)
PATTERNS_PATH = config.DATA_DIR / "audit_failure_patterns.json"
DOC_PATH = config.ROOT / "docs" / "audit-failure-patterns.md"
MAX_EXAMPLES = 5

# Corrective actions FERC audit staff asked for, matched in each finding's own
# verbatim recommendations. Patterns were checked against corpus samples; a
# finding counts once per action however many recommendations repeat it.
REMEDY_RULES: list[tuple[str, str]] = [
    ("Write or strengthen policies and procedures", r"\b(?:polic(?:y|ies)|procedures?)\b"),
    ("Train staff", r"\btrain(?:ing|ed)?\b"),
    ("Analyze or pay refunds", r"\brefund"),
    ("Make correcting or reclassifying entries", r"\bcorrecting (?:accounting )?entr|\breclassif|\bjournal entr"),
    ("Revise and refile forms or filings", r"\b(?:re-?fil|re-?submit|restat)\w*|\b(?:revised|corrected|amended) (?:FERC )?(?:Form|filings?|EQR|reports?)\b"),
    ("Recalculate amounts or rates", r"\brecalculat|\brecomput"),
    ("Retain or preserve records", r"\bretention\b|\bretain\b|\bpreserv"),
]

# Recurring subjects that no explorer theme names. The third value is the
# checker-only topic (pipeline.preflight_catalog.PREFLIGHT_ONLY_RULES) that now
# covers the subject, or None. A match here never produces a review question by
# itself; questions still need verified catalog evidence.
UNCOVERED_RULES: list[tuple[str, str, str | None]] = [
    ("Income taxes and accumulated deferred income taxes", r"\bincome tax|\bdeferred (?:income )?tax|\bADIT\b|\btax receivable|\binvestment tax credit",
     "Income taxes & deferred income taxes"),
    ("Merger and acquisition costs", r"\bmerger|\bacquisition (?:premium|adjustment|costs?)|\btransaction[- ]related costs?", "Merger & acquisition costs"),
    ("Regulatory assets and liabilities", r"\bregulatory (?:assets?|liabilit)", "Regulatory assets & liabilities"),
    ("Asset retirement obligations and decommissioning", r"\basset retirement obligation|\bdecommissioning", "Asset retirement obligations & decommissioning"),
    ("Records retention", r"\b(?:retention|preservation|destruction|loss) of records|\brecords? retention|\be-?mail retention", None),
    ("Revenue credits", r"\brevenue credits?\b", None),
]


class Example(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    findings: int = Field(ge=1)
    report_ids: list[str] = Field(min_length=1)


class PatternCount(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str
    findings: int = Field(ge=0)
    audits: int = Field(ge=0)
    first_year: int | None = None
    last_year: int | None = None
    findings_without_existing_topic: int | None = None
    checker_topic: str | None = None
    examples: list[Example] = Field(default_factory=list)


class FailurePatterns(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = 1
    scope: str
    audit_reports: int
    audits_with_findings: int
    findings: int
    findings_without_topic: int
    findings_with_recommendations: int
    topics: list[PatternCount]
    remedies: list[PatternCount]
    uncovered: list[PatternCount]


def _title(finding: Finding) -> str:
    return re.sub(r"\s+", " ", finding.title).strip()


def _count(label: str, hits: list[tuple[AuditReport, Finding]], *, untagged: int | None = None) -> PatternCount:
    years = sorted(r.issued_date.year for r, _ in hits if r.issued_date)
    titles: Counter[str] = Counter()
    reports: dict[str, set[str]] = defaultdict(set)
    for r, f in hits:
        titles[_title(f)] += 1
        reports[_title(f)].add(r.id)
    # Most frequent titles first; ties alphabetically so output is stable.
    examples = [Example(title=t, findings=n, report_ids=sorted(reports[t]))
                for t, n in sorted(titles.items(), key=lambda x: (-x[1], x[0]))[:MAX_EXAMPLES]]
    return PatternCount(label=label, findings=len(hits), audits=len({r.id for r, _ in hits}),
                        first_year=years[0] if years else None, last_year=years[-1] if years else None,
                        findings_without_existing_topic=untagged, examples=examples)


def mine(reports: list[AuditReport]) -> FailurePatterns:
    audits = [r for r in reports if r.collection == "ferc_audit"]
    findings = [(r, f) for r in audits for f in r.findings if not f.is_other_matter]
    by_theme: dict[str, list[tuple[AuditReport, Finding]]] = defaultdict(list)
    untagged: set[tuple[str, int]] = set()
    for r, f in findings:
        themes = _themes_for(finding_theme_text(f, include_recs=False))
        if not themes:
            untagged.add((r.id, f.index))
        for theme in themes:
            by_theme[theme].append((r, f))
    topics = [_count(theme, by_theme[theme]) for theme, _ in THEME_RULES if by_theme.get(theme)]
    topics.sort(key=lambda p: (-p.findings, p.label))
    remedies = []
    for label, pattern in REMEDY_RULES:
        rx = re.compile(pattern, re.I)
        remedies.append(_count(label, [(r, f) for r, f in findings if any(rx.search(rec.text) for rec in f.recommendations)]))
    remedies.sort(key=lambda p: (-p.findings, p.label))
    uncovered = []
    for label, pattern, topic in UNCOVERED_RULES:
        rx = re.compile(pattern, re.I)
        hits = [(r, f) for r, f in findings if rx.search(finding_theme_text(f, include_recs=False))]
        count = _count(label, hits, untagged=sum((r.id, f.index) in untagged for r, f in hits))
        uncovered.append(count.model_copy(update={"checker_topic": topic}))
    uncovered.sort(key=lambda p: (-p.findings, p.label))
    return FailurePatterns(
        scope="Held, Git-indexed FERC audit reports. Noncompliance findings only; other matters are excluded. "
              "Topic matches use the explorer's keyword rules on finding titles and summaries; actions use the finding's own recommendations.",
        audit_reports=len(audits), audits_with_findings=len({r.id for r, _ in findings}),
        findings=len(findings), findings_without_topic=len(untagged),
        findings_with_recommendations=sum(bool(f.recommendations) for _, f in findings),
        topics=topics, remedies=remedies, uncovered=uncovered)


def _pct(part: int, whole: int) -> str:
    return f"{round(100 * part / whole)}%" if whole else "0%"


def render_markdown(p: FailurePatterns) -> str:
    def years(c: PatternCount) -> str:
        if not c.first_year:
            return "unknown"
        return str(c.first_year) if c.first_year == c.last_year else f"{c.first_year}–{c.last_year}"

    def examples(c: PatternCount) -> str:
        return "; ".join(f"{e.title} ({e.findings})" for e in c.examples[:3])

    lines = [
        "# Recurring FERC audit failure patterns",
        "",
        "Generated by `python -m pipeline.failure_patterns` from held FERC audit reports. Do not edit by hand.",
        "",
        f"{p.findings} noncompliance findings in {p.audits_with_findings} of {p.audit_reports} held FERC audit reports. "
        "Counts show how often a subject or corrective action appears in this corpus. They are not scores, risk estimates "
        "or predictions, and a utility's absence from a count says nothing about its compliance. A finding can match several topics.",
        "",
        "## What audit staff most often found",
        "",
        "| Topic | Findings | Audits | Years | Most common finding titles (count) |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    lines += [f"| {c.label} | {c.findings} | {c.audits} | {years(c)} | {examples(c)} |" for c in p.topics]
    lines += [
        "",
        f"{p.findings_without_topic} findings ({_pct(p.findings_without_topic, p.findings)}) match no existing topic.",
        "",
        "## What audit staff asked utilities to fix",
        "",
        f"Matched in each finding's own recommendations. The share is of the {p.findings_with_recommendations} findings whose "
        f"recommendations have been captured; the other {p.findings - p.findings_with_recommendations} are left out, because "
        "their recommendations are not held yet, not because FERC made none.",
        "",
        "| Corrective action | Findings | Share | Audits |",
        "| --- | ---: | ---: | ---: |",
    ]
    lines += [f"| {c.label} | {c.findings} | {_pct(c.findings, p.findings_with_recommendations)} | {c.audits} |" for c in p.remedies]
    lines += [
        "",
        "## Recurring subjects without an explorer topic",
        "",
        "These subjects recur but no explorer topic above names them. Some are covered by a checker-only topic; "
        "a draft passage on the others gets a question only when it also matches another topic.",
        "",
        "| Subject | Findings | Audits | Not matched by any explorer topic | Checker topic | Most common finding titles (count) |",
        "| --- | ---: | ---: | ---: | --- | --- |",
    ]
    lines += [f"| {c.label} | {c.findings} | {c.audits} | {c.findings_without_existing_topic} | {c.checker_topic or 'None yet'} | {examples(c)} |"
              for c in p.uncovered]
    return "\n".join(lines) + "\n"


def load_patterns(path: Path = PATTERNS_PATH) -> FailurePatterns:
    return FailurePatterns.model_validate_json(path.read_bytes())


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=PATTERNS_PATH)
    parser.add_argument("--doc", type=Path, default=DOC_PATH)
    add_publication_args(parser)
    args = parser.parse_args()
    patterns = mine(publishable_reports(config.PROCESSED_DIR, exclude_untracked=args.exclude_untracked))
    args.out.write_text(json.dumps(json.loads(patterns.model_dump_json()), indent=2) + "\n", encoding="utf-8")
    args.doc.write_text(render_markdown(patterns), encoding="utf-8")
    logger.info("%d findings in %d audits -> %s, %s", patterns.findings, patterns.audits_with_findings, args.out, args.doc)


if __name__ == "__main__":
    main()
