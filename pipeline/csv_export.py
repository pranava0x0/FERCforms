"""Export findings and recommendations to CSV for analysis."""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Optional

from pipeline import config
from pipeline.publication import publishable_reports

logger = logging.getLogger(__name__)


def export_findings_csv(output_path: Optional[Path] = None, exclude_untracked: bool = False) -> Path:
    """Export all findings and recommendations to a CSV file.

    One row per recommendation (findings may have multiple recs).
    Columns: report_id, company, collection, jurisdiction, doc_type, finding_title,
             rec_number, rec_text, source_page_url, captured_at

    Args:
        output_path: where to write the CSV. Defaults to docs/data/findings.csv

    Returns:
        Path to the written CSV file.
    """
    if output_path is None:
        output_path = config.SITE_DATA_DIR / "findings.csv"

    output_path.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "report_id",
        "company",
        "collection",
        "jurisdiction",
        "doc_type",
        "industry",
        "finding_index",
        "finding_title",
        "finding_summary",
        "rec_number",
        "rec_text",
        "source_page_url",
        "captured_at",
    ]

    # Same approved inventory as the site build (on-disk id order). Load it before
    # opening the output so a rejected publication leaves the existing CSV intact.
    reports = publishable_reports(config.PROCESSED_DIR, exclude_untracked=exclude_untracked)
    count = 0
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()

        for report in reports:
            if not report.findings:
                continue

            for finding in report.findings:
                # If no recommendations, write one row per finding
                if not finding.recommendations:
                    writer.writerow(
                        {
                            "report_id": report.id,
                            "company": report.company or "",
                            "collection": report.collection,
                            "jurisdiction": report.jurisdiction,
                            "doc_type": report.doc_type or "",
                            "industry": report.industry or "",
                            "finding_index": finding.index,
                            "finding_title": finding.title or "",
                            "finding_summary": finding.summary or "",
                            "rec_number": "",
                            "rec_text": "",
                            "source_page_url": report.source_page_url or "",
                            "captured_at": report.captured_at or "",
                        }
                    )
                    count += 1
                else:
                    # Write one row per recommendation
                    for rec in finding.recommendations:
                        writer.writerow(
                            {
                                "report_id": report.id,
                                "company": report.company or "",
                                "collection": report.collection,
                                "jurisdiction": report.jurisdiction,
                                "doc_type": report.doc_type or "",
                                "industry": report.industry or "",
                                "finding_index": finding.index,
                                "finding_title": finding.title or "",
                                "finding_summary": finding.summary or "",
                                "rec_number": rec.number or "",
                                "rec_text": rec.text or "",
                                "source_page_url": report.source_page_url or "",
                                "captured_at": report.captured_at or "",
                            }
                        )
                        count += 1

    logger.info("exported %d recommendations to %s", count, output_path)
    return output_path


if __name__ == "__main__":
    import argparse

    logging.basicConfig(level=logging.INFO)
    ap = argparse.ArgumentParser(description="Export published findings to docs/data/findings.csv")
    ap.add_argument("--exclude-untracked", action="store_true",
                    help="export without processed records missing from the Git index (default: stop)")
    output = export_findings_csv(exclude_untracked=ap.parse_args().exclude_untracked)
    print(f"✓ Exported to {output}")
