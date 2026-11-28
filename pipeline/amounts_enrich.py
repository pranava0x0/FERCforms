"""Enrich committed FERC audit findings with a cited headline dollar figure.

Usage:
    python -m pipeline.amounts_enrich --ids <id1> <id2> ...
    python -m pipeline.amounts_enrich --all --missing

For each report id: ensures its PDF is fetched (cached, idempotent — reuses
pipeline.fetch), extracts per-page text (reuses pipeline.extract), then for
every finding ALREADY committed for that report, finds the first dollar
figure already present in its OWN summary/recommendations text (see
pipeline/amounts.py — never new text from an unvetted wider span) and locates
which source-PDF page carries it.

A finding's amount_usd/amount_usd_quote/amount_usd_page are set ONLY as a
unit, and ONLY when a page citation is actually found — "has a citation" is a
hard requirement here, not best-effort. A dollar figure with no locatable page
citation is left uncited (all three fields None) rather than shipped partial;
`pipeline.verify_amounts` re-checks every citation this script writes.

Every other field on the report is left untouched (title/summary/recommend-
ations/finding_count/structured are never touched by this script).
"""
from __future__ import annotations

import argparse
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from requests import Session

from pipeline import amounts, config, fetch
from pipeline.models import AuditReport, ListingEntry

logger = logging.getLogger(__name__)


def enrich_report(
    report_id: str,
    listing_by_id: dict[str, ListingEntry],
    session: Session,
    *,
    missing_only: bool = False,
) -> dict[str, int | str]:
    """Enrich one committed report's findings in place. Returns a summary dict."""
    report_path = config.PROCESSED_DIR / report_id / "report.json"
    data = json.loads(report_path.read_text(encoding="utf-8"))
    report = AuditReport.model_validate(data)

    text = amounts.fetch_and_extract(listing_by_id[report_id], session)

    cited = 0
    uncited_mention = 0
    no_mention = 0
    changed = 0
    for finding, original in zip(report.findings, data["findings"]):
        if missing_only and finding.amount_usd is not None:
            continue
        mention = amounts.find_primary_dollar_mention(finding)
        if mention is None:
            no_mention += 1
            continue
        page = amounts.locate_page(mention, text.pages)
        if page is None:
            uncited_mention += 1
            logger.warning(
                "%s finding %d: dollar mention %r found but no page citation — left uncited",
                report_id, finding.index, mention.raw,
            )
            continue
        updates = {
            "amount_usd": mention.amount_usd,
            "amount_usd_quote": mention.quote,
            "amount_usd_page": page,
        }
        if any(original.get(key) != value for key, value in updates.items()):
            original.update(updates)
            changed += 1
        cited += 1

    if changed:
        # Validate the result, but retain the original dictionary. Model dumping
        # can add default fields/reformat dates unrelated to this enrichment.
        AuditReport.model_validate(data)
        report_path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    logger.info(
        "%s: %d finding(s) cited, %d mention(s) uncited (no page match), %d with no dollar figure",
        report_id, cited, uncited_mention, no_mention,
    )
    return {"id": report_id, "cited": cited, "changed": changed, "uncited_mention": uncited_mention, "no_mention": no_mention}


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="Enrich FERC audit findings with a cited dollar figure")
    selection = ap.add_mutually_exclusive_group(required=True)
    selection.add_argument("--ids", nargs="+", help="report ids to enrich")
    selection.add_argument("--all", action="store_true", help="all listed FERC reports with dollar mentions")
    ap.add_argument("--missing", action="store_true", help="only enrich findings that have no cited amount")
    ap.add_argument("--listing", type=Path, default=config.LISTING_PATH)
    args = ap.parse_args()

    listing = fetch.load_listing(args.listing)
    listing_by_id = {e.id: e for e in listing}
    ids = args.ids or list(listing_by_id)
    missing = [i for i in ids if i not in listing_by_id]
    if missing:
        raise SystemExit(f"not in listing.json (FERC audits only): {missing}")

    session = fetch.make_session()
    results = []
    failures: list[tuple[str, str]] = []
    for i in ids:
        try:
            path = config.PROCESSED_DIR / i / "report.json"
            if not path.exists() and args.all:
                continue
            report = AuditReport.model_validate_json(path.read_text(encoding="utf-8"))
            if not any(
                (not args.missing or finding.amount_usd is None)
                and amounts.find_primary_dollar_mention(finding) is not None
                for finding in report.findings
            ):
                continue
            results.append(enrich_report(i, listing_by_id, session, missing_only=args.missing))
        except Exception as exc:  # noqa: BLE001 — never let one report's fetch/extract failure abort the batch
            failures.append((i, str(exc)))
            logger.error("FAILED %s: %s", i, exc)
            with (config.DATA_DIR / "ingest_log.jsonl").open("a", encoding="utf-8") as log:
                log.write(json.dumps({
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "doc_id": i,
                    "status": "failed",
                    "error": str(exc),
                    "reason": "Cited-amount enrichment could not read or verify its source",
                    "retryable": isinstance(exc, fetch.FetchError),
                    "url": listing_by_id[i].pdf_download_url,
                    "next_steps": "Inspect the failure and rerun pipeline.amounts_enrich --ids for this report",
                }) + "\n")

    total_cited = sum(r["cited"] for r in results)
    total_uncited = sum(r["uncited_mention"] for r in results)
    logger.info(
        "done: %d report(s) ok, %d failed, %d finding(s) cited, %d mention(s) uncited",
        len(results), len(failures), total_cited, total_uncited,
    )
    for report_id, error in failures:
        logger.error("  %s: %s", report_id, error)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
