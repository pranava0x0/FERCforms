"""Extract per-page text from downloaded report PDFs and HTML documents.

For PDFs: pdfplumber is the primary extractor; PyMuPDF (fitz) is the fallback for
pages it mishandles. A page that clears neither text threshold is flagged image-only
(scanned) for a future OCR pass — v1 does not OCR (see BACKLOG.md). Per-page
errors are logged and skipped, never fatal.

For HTML documents (e.g., CPUC decisions): BeautifulSoup extracts text from the
entire document as a single "page".
"""
from __future__ import annotations

import argparse
import json
import logging
import warnings
from pathlib import Path
from typing import Optional

import pdfplumber
from bs4 import BeautifulSoup

from pipeline import config
from pipeline.models import ListingEntry, PageText, ReportText

logger = logging.getLogger(__name__)

# pdfplumber/pdfminer are chatty about recoverable PDF quirks; quiet the noise.
logging.getLogger("pdfminer").setLevel(logging.ERROR)
warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")


def _pymupdf_page_text(pdf_path: Path, page_index: int) -> str:
    """Fallback extractor for a single page (0-based index)."""
    import fitz  # PyMuPDF

    with fitz.open(pdf_path) as doc:
        return doc[page_index].get_text("text") or ""


def pymupdf_pages(pdf_path: Path) -> list[PageText]:
    """Extract every page via PyMuPDF (fitz) only.

    pdfplumber (the default `extract_pages`) interleaves multi-column tables —
    e.g. PA Exhibit I-2 puts each rec's label/columns row *inside* its wrapped
    text. PyMuPDF linearizes those tables cleanly (label, then text lines, then
    the trailing columns), which is what the PA M&O findings parser expects. Used
    for `parse=True` source seeds; page counts match pdfplumber for text PDFs.
    """
    import fitz  # PyMuPDF

    pages: list[PageText] = []
    with fitz.open(pdf_path) as doc:
        for i in range(doc.page_count):
            text = doc[i].get_text("text") or ""
            stripped = text.strip()
            image_only = len(stripped) < config.MIN_TEXT_CHARS_PER_PAGE
            pages.append(
                PageText(
                    page=i + 1,
                    char_count=len(stripped),
                    is_image_only=image_only,
                    extractor="pymupdf" if not image_only else "none",
                    text=text,
                )
            )
    return pages


def extract_pages(pdf_path: Path) -> list[PageText]:
    pages: list[PageText] = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text, extractor = "", "none"
            try:
                # Pin the layout choices used by the original corpus instead of
                # inheriting changing library defaults. Requirements pins the
                # extractor version; these parameters pin its reading policy.
                text = page.extract_text(layout=False, x_tolerance=3, y_tolerance=3) or ""
                extractor = "pdfplumber"
            except Exception as exc:  # noqa: BLE001 — never let one page abort
                logger.warning("pdfplumber failed on %s p%d: %s", pdf_path.name, i + 1, exc)

            if len(text.strip()) < config.MIN_TEXT_CHARS_PER_PAGE:
                try:
                    alt = _pymupdf_page_text(pdf_path, i)
                    if len(alt.strip()) > len(text.strip()):
                        text, extractor = alt, "pymupdf"
                except Exception as exc:  # noqa: BLE001
                    logger.warning("pymupdf failed on %s p%d: %s", pdf_path.name, i + 1, exc)

            stripped = text.strip()
            image_only = len(stripped) < config.MIN_TEXT_CHARS_PER_PAGE
            pages.append(
                PageText(
                    page=i + 1,
                    char_count=len(stripped),
                    is_image_only=image_only,
                    extractor=extractor if not image_only else "none",
                    text=text,
                )
            )
    return pages


def extract_html(html_path: Path) -> list[PageText]:
    """Extract text from an HTML document, treating the entire document as one page."""
    html_content = html_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html_content, "html.parser")

    # Remove script and style tags
    for tag in soup(["script", "style"]):
        tag.decompose()

    # Get text and clean up whitespace
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)

    stripped = text.strip()
    char_count = len(stripped)
    pages = [
        PageText(
            page=1,
            char_count=char_count,
            is_image_only=False,
            extractor="beautifulsoup" if char_count > 0 else "none",
            text=text,
        )
    ]
    return pages


def extract_report(entry: ListingEntry, raw_dir: Path, out_dir: Path) -> ReportText:
    # Try ID first (seed documents), then accession_number (FERC audits)
    pdf_path = raw_dir / f"{entry.id}.pdf"
    if not pdf_path.exists():
        pdf_path = raw_dir / f"{entry.accession_number}.pdf"
    if not pdf_path.exists():
        raise FileNotFoundError(f"missing PDF for {entry.id} / {entry.accession_number}")

    pages = extract_pages(pdf_path)
    scanned = [p.page for p in pages if p.is_image_only]
    report = ReportText(
        id=entry.id,
        accession_number=entry.accession_number,
        page_count=len(pages),
        scanned_pages=scanned,
        ocr_used=False,
        pages=pages,
    )

    report_dir = out_dir / entry.id
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "text.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    logger.info(
        "extracted %s: %d pages, %d image-only", entry.id, report.page_count, len(scanned)
    )
    return report


def load_listing(path: Path) -> list[ListingEntry]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return [ListingEntry.model_validate(d) for d in data]


def load_from_reports(path: Path) -> list[ListingEntry]:
    """Load all documents from reports.json (including seed documents).

    Unlike load_listing(), this includes all documents (FERC + state audits +
    rate cases), not just the ones from the audit listing page. This ensures
    that seed documents get extracted too.

    Issue: extract only processed documents from listing.json, so seed documents
    (rate cases, state audits) never got queued for text extraction. This function
    fixes that by loading from reports.json which includes everything.
    """
    # listing.json is at data/listing.json, so reports.json is also at data/reports.json
    reports_path = path.parent / "reports.json"
    logger.debug(f"looking for reports.json at {reports_path} (exists: {reports_path.exists()})")
    if not reports_path.exists():
        logger.warning("reports.json not found at %s; falling back to listing.json only", reports_path)
        return load_listing(path)

    try:
        data = json.loads(reports_path.read_text(encoding="utf-8"))
        # Convert report dicts to ListingEntry (only required fields)
        entries = []
        for d in data:
            try:
                entries.append(ListingEntry.model_validate(d))
            except Exception as e:
                logger.debug("skipping report %s: %s", d.get("id"), e)
        logger.info("loaded %d documents from reports.json (includes seeds)", len(entries))
        return entries
    except Exception as e:
        logger.warning("failed to load reports.json: %s; falling back to listing.json", e)
        return load_listing(path)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    ap = argparse.ArgumentParser(description="Extract per-page text from report PDFs")
    ap.add_argument("--listing", type=Path, default=config.LISTING_PATH)
    ap.add_argument("--limit", type=int, default=None, help="only the N most-recent reports")
    ap.add_argument("--ids", nargs="+", help="restrict processing to these report ids")
    ap.add_argument(
        "--overwrite", action="store_true",
        help="replace existing text for explicitly selected --ids only",
    )
    ap.add_argument(
        "--electric-only",
        action="store_true",
        help="restrict to Form 1 / electric reports (uses classification.json)",
    )
    args = ap.parse_args()
    if args.overwrite and not args.ids:
        ap.error("--overwrite requires --ids so cached text cannot be replaced in bulk")

    # Load from reports.json to include seed documents (state audits, rate cases)
    # Falls back to listing.json if reports.json doesn't exist
    entries = load_from_reports(args.listing)
    entry_by_id = {e.id: e for e in entries}

    # Also include seed documents from processed directory (added by sources.py)
    # These have report.json but aren't in listing.json
    for report_path in sorted(config.PROCESSED_DIR.glob("*/report.json")):
        rid = report_path.parent.name
        if rid not in entry_by_id:
            # Create minimal entry for seed documents
            report_data = json.loads(report_path.read_text(encoding="utf-8"))
            entry_by_id[rid] = ListingEntry(
                id=rid,
                company=report_data.get("company", ""),
                company_raw=report_data.get("company_raw", ""),
                accession_number=rid,
                source_page_url=report_data.get("source_page_url", ""),
                pdf_download_url=report_data.get("pdf_download_url", ""),
                captured_at=report_data.get("captured_at"),
                source_note=report_data.get("source_note", ""),
            )

    entries = sorted(entry_by_id.values(), key=lambda entry: entry.id, reverse=True)
    if args.ids:
        unknown = sorted(set(args.ids) - set(entry_by_id))
        if unknown:
            ap.error(f"unknown report ids: {', '.join(unknown)}")
        selected_ids = set(args.ids)
        entries = [entry for entry in entries if entry.id in selected_ids]

    if args.electric_only:
        classification_path = config.PROCESSED_DIR / "classification.json"
        if not classification_path.exists():
            logger.error("classification.json missing — run `python -m pipeline.classify` first")
            return
        classification = json.loads(classification_path.read_text(encoding="utf-8"))
        electric = {rid for rid, c in classification.items() if c.get("industry") == "electric"}
        entries = [e for e in entries if e.id in electric]

    # Filter to only documents that have PDF files and don't already have text.json
    # Do this BEFORE applying limit so --limit N gets N documents that actually need work
    entries_to_extract = []
    for entry in entries:
        pdf_path = config.RAW_DIR / f"{entry.id}.pdf"
        if not pdf_path.exists():
            pdf_path = config.RAW_DIR / f"{entry.accession_number}.pdf"

        text_path = config.PROCESSED_DIR / entry.id / "text.json"

        if not pdf_path.exists():
            logger.debug("skipping %s: no PDF in raw/", entry.id)
            continue

        if text_path.exists() and not args.overwrite:
            logger.debug("skipping %s: text.json already exists", entry.id)
            continue

        entries_to_extract.append(entry)

    # Apply limit to documents that need extraction (not the full list)
    if args.limit is not None:
        entries_to_extract = entries_to_extract[: args.limit]

    logger.info(
        "extracting %d/%d documents (skipped %d with missing PDFs or existing text.json)",
        len(entries_to_extract),
        len(entries),
        len(entries) - len(entries_to_extract),
    )

    ok = 0
    for entry in entries_to_extract:
        try:
            extract_report(entry, config.RAW_DIR, config.PROCESSED_DIR)
            ok += 1
        except (FileNotFoundError, Exception) as exc:  # noqa: BLE001
            logger.error("extract failed for %s: %s", entry.id, exc)
    logger.info("extracted %d/%d reports", ok, len(entries_to_extract))


if __name__ == "__main__":
    main()
