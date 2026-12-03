"""Validate and bake the source-checked VA/SC case-preparation pilot.

Annotations are explicit source readings, never inferred from document type.
Normal builds use committed verification receipts; --verify checks cached PDFs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
from datetime import date
from pathlib import Path
from typing import Literal, Optional

import fitz
from pydantic import BaseModel, ConfigDict, Field, model_validator

from pipeline.publication import publishable_reports
from pipeline import config
from pipeline.evidence import normalize, pdf_for
from pipeline.models import AuditReport
from pipeline.patterns import THEME_RULES
from pipeline.sources import is_official_gov

logger = logging.getLogger(__name__)
ROLES = {
    "request": "Request / proposal",
    "recommendation": "Recommendation",
    "agreement": "Party agreement",
    "determination": "Commission determination",
    "procedural": "Procedural direction",
    "reported_position": "Reported position — adoption not captured",
}
OUTCOMES = {
    "not_captured": "No commission outcome annotated",
    "approved": "Approved in the quoted passage",
    "adopted": "Adopted in the quoted passage",
    "not_adopted": "Not adopted in the quoted passage",
    "conditions_required": "Conditions required in the quoted passage",
    "deferred": "Deferred in the quoted passage",
    "continued": "Continued in the quoted passage",
    "prudence_determined": "Prudence determined for the stated review period",
    "eligibility_determined": "Financing eligibility determined in the quoted passage",
}


class Annotation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]+$")
    report_id: str
    theme: str
    quote: str = Field(min_length=40, max_length=3000)
    pdf_page: int = Field(ge=1)
    speaker: str = Field(min_length=3)
    statement_role: Literal["request", "recommendation", "agreement", "determination", "procedural", "reported_position"]
    outcome: Literal["not_captured", "approved", "adopted", "not_adopted", "conditions_required", "deferred", "continued", "prudence_determined", "eligibility_determined"]
    attribution_quote: str = Field(min_length=15, max_length=3000)
    attribution_page: int = Field(ge=1)
    source_url: str
    pdf_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    captured_at: date

    @model_validator(mode="after")
    def outcome_needs_commission_passage(self) -> Annotation:
        if self.outcome != "not_captured" and self.statement_role not in {"determination", "procedural"}:
            raise ValueError("a party/examiner position cannot establish a commission outcome")
        return self


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid")

    report_id: str
    source_url: str
    pdf_sha256: Optional[str] = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    page_count: int = Field(ge=0)
    readable_pages: int = Field(ge=0)
    scanned_pages: list[int]
    extractor: str
    verified_at: date

    @model_validator(mode="after")
    def pages_are_consistent(self) -> Receipt:
        if self.readable_pages + len(self.scanned_pages) != self.page_count:
            raise ValueError("readable and scanned page counts must cover the PDF")
        if len(set(self.scanned_pages)) != len(self.scanned_pages) or any(p < 1 or p > self.page_count for p in self.scanned_pages):
            raise ValueError("invalid scanned page list")
        if not self.pdf_sha256 and self.page_count:
            raise ValueError("page counts require a verified PDF hash")
        return self


def verify_quote(pdf: fitz.Document, text: str, page_number: int) -> None:
    if page_number > len(pdf):
        raise ValueError(f"PDF page out of range: {page_number}")
    page = pdf[page_number - 1]
    readings = [page.get_text("text"), page.get_text("text", sort=True)]
    readings.extend(b[4] for b in page.get_text("blocks") if b[6] == 0)
    if not any(normalize(text) in normalize(reading) for reading in readings):
        raise ValueError(f"quotation not found on PDF page {page_number}")


def build_index(reports: list[AuditReport], annotation_path: Path, receipt_path: Path,
                raw_dir: Path | None = None) -> dict:
    rows = [r for r in reports if r.jurisdiction in {"VA", "SC"}]
    by_id = {r.id: r for r in rows}
    if len(rows) != len(by_id):
        raise ValueError("duplicate pilot report identity")
    annotations = [Annotation.model_validate(a) for a in json.loads(annotation_path.read_text())]
    receipts = [Receipt.model_validate(r) for r in json.loads(receipt_path.read_text())]
    receipt_map = {r.report_id: r for r in receipts}
    if len(receipt_map) != len(receipts) or set(receipt_map) != set(by_id):
        raise ValueError("pilot receipt inventory differs from held VA/SC documents")
    if len({a.id for a in annotations}) != len(annotations):
        raise ValueError("duplicate annotation id")
    themes = {t for t, _ in THEME_RULES}
    for a in annotations:
        if a.report_id not in by_id or a.theme not in themes:
            raise ValueError(f"{a.id}: unknown report/theme")
        r, receipt = by_id[a.report_id], receipt_map[a.report_id]
        if a.source_url != r.pdf_download_url or a.pdf_sha256 != receipt.pdf_sha256:
            raise ValueError(f"{a.id}: source identity/hash mismatch")
        if not is_official_gov(a.source_url) or not a.source_url.startswith("https://"):
            raise ValueError(f"{a.id}: official HTTPS source required")
        if max(a.pdf_page, a.attribution_page) > receipt.page_count:
            raise ValueError(f"{a.id}: page exceeds verified PDF")
        if any(p in receipt.scanned_pages for p in (a.pdf_page, a.attribution_page)):
            raise ValueError(f"{a.id}: text quote on an unreadable page")
        if "proposed order" in r.doc_type.lower() and a.outcome != "not_captured":
            raise ValueError(f"{a.id}: proposed order cannot establish an outcome")
    documents = []
    for r in sorted(rows, key=lambda r: (r.issued_date or date.min, r.id)):
        receipt = receipt_map[r.id]
        if receipt.source_url != r.pdf_download_url:
            raise ValueError(f"{r.id}: receipt source differs")
        if not is_official_gov(receipt.source_url) or not receipt.source_url.startswith("https://"):
            raise ValueError(f"{r.id}: official HTTPS document source required")
        passages = [a for a in annotations if a.report_id == r.id]
        path = pdf_for(r, raw_dir or config.RAW_DIR)
        if receipt.pdf_sha256 and (raw_dir is not None or path is not None):
            if path is None:
                raise ValueError(f"{r.id}: verified PDF cache missing")
            if hashlib.sha256(path.read_bytes()).hexdigest() != receipt.pdf_sha256:
                raise ValueError(f"{r.id}: verified PDF hash changed")
            with fitz.open(path) as pdf:
                if len(pdf) != receipt.page_count:
                    raise ValueError(f"{r.id}: PDF page count changed")
                for a in passages:
                    try:
                        verify_quote(pdf, a.quote, a.pdf_page)
                        verify_quote(pdf, a.attribution_quote, a.attribution_page)
                    except ValueError as exc:
                        raise ValueError(f"{a.id}: {exc}") from exc
        documents.append({
            "id": r.id, "company": r.company, "jurisdiction": r.jurisdiction,
            "docket": r.docket, "issued_date": r.issued_date.isoformat() if r.issued_date else None,
            "doc_type": r.doc_type, "source": r.source, "source_url": r.pdf_download_url,
            "source_page_url": r.source_page_url, "captured_at": r.captured_at.isoformat(),
            "receipt": json.loads(receipt.model_dump_json()),
            "passages": [json.loads(a.model_dump_json()) for a in passages],
        })
    payload = {"schema_version": 1, "roles": ROLES, "outcomes": OUTCOMES,
               "themes": sorted({a.theme for a in annotations}), "documents": documents}
    payload["corpus_version"] = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return payload


def bake(out_dir: Path, reports: list[AuditReport]) -> dict:
    payload = build_index(reports, config.DATA_DIR / "case_annotations.json", config.DATA_DIR / "case_document_receipts.json")
    (out_dir / "case_preparation.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return payload


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--exclude-untracked", action="store_true",
                        help="publish without processed records missing from the Git index (default: stop)")
    args = parser.parse_args()
    reports = publishable_reports(config.PROCESSED_DIR, exclude_untracked=args.exclude_untracked)
    payload = build_index(reports, config.DATA_DIR / "case_annotations.json", config.DATA_DIR / "case_document_receipts.json",
                          config.RAW_DIR if args.verify else None)
    if not args.verify:
        bake(config.SITE_DATA_DIR, reports)
    logger.info("%s %d pilot documents / %d source-linked annotations", "verified" if args.verify else "baked",
                len(payload["documents"]), sum(len(d["passages"]) for d in payload["documents"]))


if __name__ == "__main__":
    main()
