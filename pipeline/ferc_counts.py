"""Compare held FERC audits with the counts FERC states in its own yearly reports.

FERC's Office of Enforcement prints, for each completed audit, how many findings and
recommendations it made. `data/ferc_stated_counts.json` keeps those numbers with their
report, page and capture date. This module puts them beside what the library holds, so
a partly captured audit is labeled as partly captured.

    python -m pipeline.ferc_counts            # list gaps
    python -m pipeline.ferc_counts --ids      # only the record ids to extract again
"""
from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from pipeline import config
from pipeline.models import AuditReport
from pipeline.publication import publishable_reports

STATED_PATH = config.DATA_DIR / "ferc_stated_counts.json"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class YearSource(_Strict):
    title: str
    url: str
    captured_at: date
    page_offset: int  # physical PDF page = printed page + offset
    totals_page: int
    audits: Optional[int] = None
    findings: Optional[int] = None
    recommendations: Optional[int] = None
    refunds_and_recoveries: Optional[str] = None
    refunds: Optional[str] = None
    prevented: Optional[str] = None
    note: Optional[str] = None


class StatedCount(_Strict):
    fy: int
    docket: str = Field(pattern=r"^(?:FA|PA)\d{2}-\d+$")
    findings: Optional[int] = Field(default=None, ge=0)
    other_matters: Optional[int] = Field(default=None, ge=1)
    recommendations: Optional[int] = Field(default=None, ge=0)
    printed_page: int = Field(ge=1)
    # Only on audits the library does not hold.
    company: Optional[str] = None
    issued_date: Optional[date] = None
    quote: Optional[str] = None
    accession_number: Optional[str] = Field(default=None, pattern=r"^\d{8}-\d{4}$")


class GroupCount(_Strict):
    fy: int
    dockets: list[str]
    findings: int
    recommendations: int
    printed_page: int
    note: str


class FindingDescription(_Strict):
    """How a yearly report describes one finding, for findings whose own text is not held."""

    fy: int
    docket: str
    finding: int = Field(ge=1)
    printed_page: int = Field(ge=1)
    quote: str


class NewIssuance(_Strict):
    docket: str
    company: str
    issued_date: date
    accession_number: str
    source_url: str
    found_at: date
    note: str


class StatedCounts(_Strict):
    note: str
    sources: dict[str, YearSource]
    audits: list[StatedCount]
    group_counts: list[GroupCount]
    issued_since_last_report: list[NewIssuance]
    finding_descriptions: list[FindingDescription] = []


def load_stated(path: Path = STATED_PATH) -> StatedCounts:
    return StatedCounts.model_validate_json(path.read_bytes())


def elibrary_url(accession: str) -> str:
    return f"https://elibrary.ferc.gov/eLibrary/filelist?accession_number={accession}&optimized=false"


def _source(stated: StatedCounts, fy: int, printed_page: int) -> dict[str, Any]:
    source = stated.sources[str(fy)]
    page = printed_page + source.page_offset
    # ferc.gov/media pages wrap the PDF in a viewer, so a page anchor has no effect there.
    url = f"{source.url}#page={page}" if source.url.split("?")[0].lower().endswith(".pdf") else source.url
    return {"title": source.title, "url": url, "pdf_page": page, "captured_at": source.captured_at.isoformat()}


def stated_by_docket(stated: StatedCounts) -> dict[str, dict[str, Any]]:
    """Docket -> FERC's counts and where it prints them."""
    out: dict[str, dict[str, Any]] = {}
    for audit in stated.audits:
        if audit.findings is None and audit.recommendations is None:
            continue
        out[audit.docket] = {
            "findings": audit.findings, "other_matters": audit.other_matters or 0,
            "recommendations": audit.recommendations, "shared_by": [],
            "source": _source(stated, audit.fy, audit.printed_page)}
    for item in stated.finding_descriptions:
        out[item.docket].setdefault("descriptions", {})[item.finding] = {
            "quote": item.quote, "source": _source(stated, item.fy, item.printed_page)}
    for group in stated.group_counts:
        for docket in group.dockets:
            out[docket] = {
                "findings": group.findings, "other_matters": 0, "recommendations": group.recommendations,
                "shared_by": group.dockets, "source": _source(stated, group.fy, group.printed_page)}
    return out


def not_held(stated: StatedCounts, held: set[str]) -> list[dict[str, Any]]:
    """Completed audits FERC reports that the library has no record for, newest first."""
    rows = [
        {"docket": n.docket, "company": n.company, "issued_date": n.issued_date.isoformat(), "findings": None,
         "recommendations": None, "source": {"title": "FERC eLibrary", "url": n.source_url, "pdf_page": None,
                                             "captured_at": n.found_at.isoformat()},
         "elibrary_url": n.source_url, "note": n.note}
        for n in stated.issued_since_last_report if n.docket not in held]
    rows += [
        {"docket": a.docket, "company": a.company, "issued_date": a.issued_date.isoformat() if a.issued_date else None,
         "findings": a.findings, "recommendations": a.recommendations,
         "source": _source(stated, a.fy, a.printed_page),
         "elibrary_url": elibrary_url(a.accession_number) if a.accession_number else None, "note": a.quote}
        for a in stated.audits if a.docket not in held]
    return sorted(rows, key=lambda r: r["issued_date"] or "", reverse=True)


class Gap(_Strict):
    id: str
    docket: str
    findings_held: int
    findings_stated: Optional[int]
    recommendations_held: int
    recommendations_stated: Optional[int]


def gaps(reports: list[AuditReport], stated: StatedCounts) -> list[Gap]:
    """Held audits with fewer findings or recommendations than FERC states."""
    by_docket = stated_by_docket(stated)
    out: list[Gap] = []
    for r in reports:
        count = by_docket.get(r.docket or "") if r.collection == "ferc_audit" else None
        if not count or count["shared_by"]:
            continue
        recs = sum(len(f.recommendations) for f in r.findings)
        if r.finding_count < (count["findings"] or 0) or recs < (count["recommendations"] or 0):
            out.append(Gap(id=r.id, docket=r.docket or "", findings_held=r.finding_count, findings_stated=count["findings"],
                           recommendations_held=recs, recommendations_stated=count["recommendations"]))
    # FERC gives the four Southern Company audits one count, so compare them together.
    for group in stated.group_counts:
        members = [r for r in reports if r.docket in group.dockets]
        recs = sum(len(f.recommendations) for r in members for f in r.findings)
        if recs < group.recommendations:
            out += [Gap(id=r.id, docket=r.docket or "", findings_held=r.finding_count, findings_stated=None,
                        recommendations_held=sum(len(f.recommendations) for f in r.findings), recommendations_stated=None)
                    for r in members]
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", action="store_true", help="print only the record ids, for fetch, extract and structure --ids")
    args = parser.parse_args()
    stated = load_stated()
    reports = [r for r in publishable_reports(config.PROCESSED_DIR) if r.collection == "ferc_audit"]
    found = gaps(reports, stated)
    if args.ids:
        print("\n".join(g.id for g in found))
        return
    for g in found:
        print(f"{g.docket:9} findings {g.findings_held}/{g.findings_stated or '?'}  "
              f"recommendations {g.recommendations_held}/{g.recommendations_stated or '?'}  {g.id}")
    missing = not_held(stated, {r.docket or "" for r in reports})
    print(f"\n{len(found)} of {len(reports)} held audits are partly captured. {len(missing)} completed audits are not held:")
    for row in missing:
        print(f"{row['docket']:9} {row['issued_date']}  {row['company']}")


if __name__ == "__main__":
    main()
