"""Discover completed FERC audits without confusing commencement notices with reports.

The official eLibrary SPA uses ``resultsPerPage`` and 1-based ``curPage``.
Its date filter is ``dateSearches`` (not ``fromDate``/``toDate``). Paginate to
the reported total, detecting repeated/truncated pages rather than calling a
ten-hit relevance sample complete. Results are candidates for PDF verification;
this command never changes the audit listing or fabricates document URLs.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests

from pipeline import config, fetch

logger = logging.getLogger(__name__)
_AUDIT_DOCKET = re.compile(r"^(?:FA|PA)\d{2}-\d+(?:-\d+)?$", re.I)
_FINAL_REPORT = re.compile(
    r"\b(?:issuing|approving|releasing|transmitting)\b.*\baudit report\b|\bfinal audit report\b",
    re.I,
)


def completed_audit(hit: dict[str, Any], since: date, until: date) -> bool:
    """A completed-audit candidate strictly after ``since``, through ``until``."""
    try:
        issued = datetime.strptime(hit.get("issuedDate", ""), "%m/%d/%Y").date()
    except (ValueError, TypeError):
        return False
    description = hit.get("description") or ""
    # FA25-5 (Dec. 22, 2026) is described as a commencement letter, but its only
    # file is "Northern Indiana Final Audit Report.pdf". The file name decides.
    files = " | ".join(f"{t.get('fileName') or ''} {t.get('fileDesc') or ''}" for t in hit.get("transmittals") or []).replace("_", " ")
    final_file = bool(re.search(r"\bfinal (?:audit )?report\b", files, re.I)) and not re.search(r"\bdraft\b", files, re.I)
    return (
        since < issued <= until
        and hit.get("category") == "Issuance"
        and any(_AUDIT_DOCKET.fullmatch(docket) for docket in hit.get("docketNumbers", []))
        and (final_file or (
            bool(_FINAL_REPORT.search(description))
            and not re.search(r"\b(?:commencing|initiating|has (?:commenced|initiated)|draft)\b", description, re.I)))
    )


def search_all(
    session: requests.Session, since: date, until: date, *, max_pages: int = 20,
) -> tuple[list[dict[str, Any]], list[dict[str, int]]]:
    """Read every reported result or fail loudly on incomplete pagination."""
    hits: dict[str, dict[str, Any]] = {}
    pages: list[dict[str, int]] = []
    expected: int | None = None
    body: dict[str, Any] = {
        "searchText": "audit",
        "searchFullText": False,
        "categories": ["Issuance"],
        "dateSearches": [{
            "dateType": "issued_date",
            "startDate": (since + timedelta(days=1)).strftime("%Y/%m/%d"),
            "endDate": until.strftime("%Y/%m/%d"),
        }],
        "resultsPerPage": 100,
        "sortBy": "date",
    }
    for page in range(1, max_pages + 1):
        time.sleep(config.REQUEST_DELAY_SECONDS)
        response = session.post(
            config.ELIBRARY_ORIGIN + "/eLibraryWebAPI/api/Search/AdvancedSearch",
            json={**body, "curPage": page}, timeout=40,
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data", payload)
        if not isinstance(data, dict) or data.get("success") is not True:
            raise ValueError(f"eLibrary search failed on page {page}: {data}")
        batch = data.get("searchHits")
        if not isinstance(batch, list):
            raise ValueError(f"eLibrary search page {page} omitted searchHits")
        total = int(data["totalHits"])
        if expected is not None and total != expected:
            raise ValueError(f"eLibrary total changed during pagination ({expected} → {total}); retry")
        expected = total
        previous_count = len(hits)
        for hit in batch:
            accession = hit.get("acesssionNumber")
            if not accession:
                raise ValueError(f"eLibrary page {page} contains a result without an accession")
            hits[accession] = hit
        pages.append({"page": page, "returned": len(batch), "total": total, "unique_seen": len(hits)})
        logger.info("search page %d: %d returned, %d/%d unique", page, len(batch), len(hits), total)
        if len(hits) > total:
            raise ValueError(f"eLibrary returned {len(hits)} unique results but reported only {total}; retry")
        if len(hits) == total:
            return list(hits.values()), pages
        if len(hits) == previous_count:
            raise ValueError(f"eLibrary repeated or empty page {page} before all {total} results were read")
    raise ValueError(f"Search incomplete after {max_pages} pages: {len(hits)}/{expected} results")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description="Discover completed FERC audits for PDF verification")
    parser.add_argument("--since", type=date.fromisoformat, required=True, help="exclusive lower issue date")
    parser.add_argument("--until", type=date.fromisoformat, default=date.today())
    parser.add_argument("--out", type=Path, required=True, help="write the discovery evidence JSON")
    parser.add_argument("--max-pages", type=int, default=20)
    args = parser.parse_args()
    if args.since >= args.until or args.max_pages < 1:
        parser.error("--since must precede --until and --max-pages must be positive")
    session = fetch.make_session()
    listing = fetch.load_listing(config.LISTING_PATH)
    newest = max(listing, key=lambda entry: entry.issued_date or date.min)
    fetch._warm(session, newest.accession_number)
    hits, pages = search_all(session, args.since, args.until, max_pages=args.max_pages)
    candidates = [hit for hit in hits if completed_audit(hit, args.since, args.until)]
    candidates.sort(key=lambda hit: (hit["issuedDate"][-4:], hit["issuedDate"][:5]), reverse=True)
    payload = {
        "captured_at": date.today().isoformat(), "source": config.ELIBRARY_ORIGIN,
        "since_exclusive": args.since.isoformat(), "until_inclusive": args.until.isoformat(),
        "search_text": "audit", "complete_for_query": True,
        "pages": pages, "candidates_requiring_pdf_verification": candidates,
        "scope_note": "Complete for this date-bounded search query; cross-check the official /audits listing. No PDF content is verified by this command.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    logger.info("%d candidate(s) among %d unique hits; wrote %s", len(candidates), len(hits), args.out)


if __name__ == "__main__":
    main()
