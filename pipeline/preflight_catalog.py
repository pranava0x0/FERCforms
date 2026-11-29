"""Build an offline preflight catalog from held, page-verified public sources.

This stage never reads private filings or downloads documents. Unavailable or
unlocatable source text is accounted for rather than promoted to evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
from datetime import date
from pathlib import Path
from typing import Literal, Optional

import fitz
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from pipeline import config
from pipeline.caseprep import Annotation, OUTCOMES, ROLES, verify_quote
from pipeline.evidence import EVIDENCE_RULES, normalize, pdf_for
from pipeline.models import AuditReport, DocumentEvidence
from pipeline.patterns import load_reports
from pipeline.sources import is_official_gov

logger = logging.getLogger(__name__)
CATALOG_PATH = config.DATA_DIR / "preflight_catalog.json"
KNOWN_FORMS = {"1", "2", "2-A", "3-Q", "6", "6-Q", "60", "61", "65", "552", "549D", "501-G", "580", "714"}


def literal_topic_terms(text: str, rules: dict[str, list[str]]) -> dict[str, list[str]]:
    low = normalize(text).lower()
    result = {}
    for theme, terms in rules.items():
        matches = [term for term in terms if re.search(r"(?<!\w)" + re.escape(term.lower()), low)]
        if matches:
            result[theme] = matches
    return result


def substantive_reference(quote: str) -> bool:
    return not re.search(r"\b(?:curriculum vitae|expert witness testimony|professional experience|educational background|testified before|list of cases)\b", quote, re.I)


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class CatalogDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-zA-Z0-9_-]+$")
    jurisdiction: str
    collection: str
    company: str
    docket: Optional[str] = None
    issued_date: Optional[date] = None
    doc_type: str
    forms: list[str]
    source_url: str
    source_page_url: str
    pdf_sha256: Optional[str] = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    page_count: int = Field(ge=0)
    low_text_pages: list[int]
    evidence_count: int = Field(ge=0)
    omitted_fields: int = Field(ge=0)
    coverage_note: str

    @field_validator("source_url", "source_page_url")
    @classmethod
    def official_source(cls, value: str) -> str:
        if not value.startswith("https://") or not is_official_gov(value):
            raise ValueError("official HTTPS source required")
        return value

    @model_validator(mode="after")
    def consistent_receipt(self) -> CatalogDocument:
        if len(set(self.low_text_pages)) != len(self.low_text_pages) or any(p < 1 or p > self.page_count for p in self.low_text_pages):
            raise ValueError("invalid low-text page inventory")
        if bool(self.pdf_sha256) != bool(self.page_count):
            raise ValueError("source hash and page count must be recorded together")
        return self


class SourceEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    document_id: str
    theme: str
    kind: Literal["Reviewed position/outcome", "Document topic excerpt", "Audit other matter", "Audit finding excerpt", "Audit recommendation"]
    quote: str = Field(min_length=40, max_length=3000)
    pdf_page: int = Field(ge=1)
    speaker: str
    statement_role: str
    outcome: str
    attribution_quote: Optional[str] = None
    attribution_page: Optional[int] = Field(default=None, ge=1)
    finding_index: Optional[int] = None
    recommendation_number: Optional[int] = None

    @model_validator(mode="after")
    def keep_roles_distinct(self) -> SourceEvidence:
        if self.kind == "Reviewed position/outcome":
            if self.statement_role not in ROLES.values() or self.outcome not in OUTCOMES.values() or not self.attribution_quote or not self.attribution_page:
                raise ValueError("reviewed positions require controlled labels and an attribution citation")
            if self.outcome != OUTCOMES["not_captured"] and self.statement_role not in {ROLES["determination"], ROLES["procedural"]}:
                raise ValueError("party positions cannot establish commission outcomes")
        elif self.outcome != "No outcome annotated" or self.statement_role != "Source excerpt":
            raise ValueError("generic source excerpts cannot establish roles or outcomes")
        return self


class Catalog(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = Field(default=1, ge=1, le=1)
    verified_at: date
    extractor: str
    rules: dict[str, list[str]]
    documents: list[CatalogDocument]
    evidence: list[SourceEvidence]
    corpus_version: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def coherent_evidence(self) -> Catalog:
        docs = {d.id: d for d in self.documents}
        if len(docs) != len(self.documents) or len({e.id for e in self.evidence}) != len(self.evidence):
            raise ValueError("duplicate catalog identity")
        counts: dict[str, int] = {}
        for e in self.evidence:
            d = docs.get(e.document_id)
            if d is None or not d.pdf_sha256 or e.theme not in self.rules or e.pdf_page > d.page_count:
                raise ValueError("evidence lacks a verified document/theme/page")
            if e.attribution_page is not None and e.attribution_page > d.page_count:
                raise ValueError("attribution page outside PDF")
            if bool(e.attribution_quote) != bool(e.attribution_page):
                raise ValueError("partial attribution citation")
            counts[d.id] = counts.get(d.id, 0) + 1
        if any(d.evidence_count != counts.get(d.id, 0) for d in self.documents):
            raise ValueError("catalog evidence counts differ")
        payload = json.loads(self.model_dump_json(exclude={"corpus_version"}))
        if digest(payload) != self.corpus_version:
            raise ValueError("catalog content/version mismatch")
        return self


def load_catalog(path: Path = CATALOG_PATH) -> Catalog:
    return Catalog.model_validate_json(path.read_bytes())


def verify_catalog(catalog: Catalog, raw_dir: Path = config.RAW_DIR) -> tuple[int, int]:
    reports = {r.id: r for r in load_reports(config.PROCESSED_DIR)}
    checked = 0
    for d in catalog.documents:
        if d.pdf_sha256 is None:
            continue
        r = reports.get(d.id)
        if r is None or r.pdf_download_url != d.source_url:
            raise ValueError(f"{d.id}: held source identity changed")
        path = pdf_for(r, raw_dir)
        if path is None or hashlib.sha256(path.read_bytes()).hexdigest() != d.pdf_sha256:
            raise ValueError(f"{d.id}: verified source bytes missing or changed")
        with fitz.open(path) as pdf:
            if len(pdf) != d.page_count:
                raise ValueError(f"{d.id}: source page count differs")
            pages: dict[int, list[str]] = {}
            for e in (e for e in catalog.evidence if e.document_id == d.id):
                citations = [(e.quote, e.pdf_page)]
                if e.attribution_quote:
                    citations.append((e.attribution_quote, e.attribution_page))
                for quote, number in citations:
                    if number not in pages:
                        page = pdf[number-1]
                        pages[number] = [normalize(page.get_text("text")), normalize(page.get_text("text", sort=True))]
                        pages[number].extend(normalize(b[4]) for b in page.get_text("blocks") if b[6] == 0)
                    if not any(normalize(quote) in view for view in pages[number]):
                        raise ValueError(f"{e.id}: quotation absent from physical PDF page {number}")
                checked += 1
    return sum(d.pdf_sha256 is not None for d in catalog.documents), checked


def candidate_quotes(text: str) -> list[str]:
    """Only existing structured text; prefer whole fields, then whole sentences."""
    choices = [text.strip()]
    choices.extend(p.strip() for p in re.split(r"\n\s*\n", text))
    sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", normalize(text))
    choices.extend(sentences)
    return list(dict.fromkeys(s for s in choices if 80 <= len(s) <= 2400 and not re.search(r"\.{5,}|\(cid:", s)))


def build_catalog(states: list[str], verified_at: date, raw_dir: Path = config.RAW_DIR) -> Catalog:
    reports = [r for r in load_reports(config.PROCESSED_DIR) if r.jurisdiction in states
               and (r.jurisdiction != "FERC" or r.collection == "ferc_audit")]
    annotations = [Annotation.model_validate(a) for a in json.loads((config.DATA_DIR / "case_annotations.json").read_text())]
    by_report: dict[str, list[Annotation]] = {}
    for a in annotations:
        by_report.setdefault(a.report_id, []).append(a)
    documents, evidence = [], []
    for r in sorted(reports, key=lambda r: r.id):
        path = pdf_for(r, raw_dir)
        rows: list[SourceEvidence] = []
        omitted = 0
        sha, pages, low = None, 0, []
        if path is not None:
            sha = hashlib.sha256(path.read_bytes()).hexdigest()
            with fitz.open(path) as pdf:
                pages = len(pdf)
                readings = [[p.get_text("text"), p.get_text("text", sort=True)] for p in pdf]
                views = [[normalize(t) for t in texts] for texts in readings]
                low = [i + 1 for i, texts in enumerate(readings) if len(texts[0].strip()) < config.MIN_TEXT_CHARS_PER_PAGE]

                def add(theme: str, quote: str, page: int, kind: str, **fields: object) -> None:
                    if page > len(views) or not any(normalize(quote) in view for view in views[page-1]):
                        verify_quote(pdf, quote, page)
                    if any(e.theme == theme and e.quote == quote and e.pdf_page == page for e in rows):
                        return
                    if fields.get("attribution_quote"):
                        verify_quote(pdf, str(fields["attribution_quote"]), int(fields["attribution_page"]))
                    key = digest([r.id, theme, kind, quote, page])[:24]
                    rows.append(SourceEvidence(id=f"ev-{key}", document_id=r.id, theme=theme, quote=quote,
                        pdf_page=page, kind=kind, speaker="Not separately annotated", statement_role="Source excerpt",
                        outcome="No outcome annotated", **fields))

                for a in by_report.get(r.id, []):
                    if a.pdf_sha256 != sha or a.source_url != r.pdf_download_url:
                        raise ValueError(f"{r.id}: annotated source identity changed")
                    # Explicitly constructed because curated labels replace generic defaults.
                    verify_quote(pdf, a.quote, a.pdf_page)
                    verify_quote(pdf, a.attribution_quote, a.attribution_page)
                    rows.append(SourceEvidence(id=a.id, document_id=r.id, theme=a.theme, kind="Reviewed position/outcome",
                        quote=a.quote, pdf_page=a.pdf_page, speaker=a.speaker, statement_role=ROLES[a.statement_role],
                        outcome=OUTCOMES[a.outcome], attribution_quote=a.attribution_quote, attribution_page=a.attribution_page))
                sidecar = config.PROCESSED_DIR / r.id / "evidence.json"
                # The canonical filename is topic_evidence.json in older cache layouts.
                if not sidecar.exists():
                    sidecar = config.PROCESSED_DIR / r.id / "topic_evidence.json"
                # VA/SC have reviewed role-bearing passages. Do not dilute them
                # with keyword-only appendix/CV material from the same filings.
                if sidecar.exists() and r.jurisdiction not in {"VA", "SC"}:
                    held = DocumentEvidence.model_validate_json(sidecar.read_bytes())
                    if held.pdf_sha256 != sha or held.source_url != r.pdf_download_url:
                        raise ValueError(f"{r.id}: topic source identity changed")
                    for e in held.excerpts:
                        if substantive_reference(e.quote):
                            add(e.theme, e.quote, e.pdf_page, "Document topic excerpt")
                        else:
                            omitted += 1
                for f in r.findings:
                    fields = [(f.summary or "", "Audit other matter" if f.is_other_matter else "Audit finding excerpt", None)]
                    fields.extend((rec.text, "Audit recommendation", rec.number) for rec in f.recommendations)
                    for text, kind, rec_number in fields:
                        found = False
                        for quote in candidate_quotes(text):
                            themes = list(literal_topic_terms(quote, EVIDENCE_RULES))
                            if not themes:
                                continue
                            needle = normalize(quote)
                            page = next((i + 1 for i, variants in enumerate(views) if any(needle in v for v in variants)), None)
                            if page is None:
                                continue
                            for theme in themes:
                                add(theme, quote, page, kind, finding_index=f.index, recommendation_number=rec_number)
                            found = True
                            break
                        if not found and text.strip():
                            omitted += 1
        evidence.extend(rows)
        documents.append(CatalogDocument(id=r.id, jurisdiction=r.jurisdiction, collection=r.collection, company=r.company,
            docket=r.docket, issued_date=r.issued_date, doc_type=r.doc_type or "FERC audit report", forms=r.forms,
            source_url=r.pdf_download_url, source_page_url=r.source_page_url, pdf_sha256=sha, page_count=pages,
            low_text_pages=low, evidence_count=len(rows), omitted_fields=omitted,
            coverage_note="Source PDF unavailable locally; no admitted passages" if sha is None else
                "Page-verified selected passages" if rows else "Readable/held source; no admitted passages"))
    payload = {"schema_version": 1, "verified_at": verified_at.isoformat(), "extractor": f"PyMuPDF {fitz.VersionBind}",
               "rules": EVIDENCE_RULES, "documents": [json.loads(d.model_dump_json()) for d in documents],
               "evidence": [json.loads(e.model_dump_json()) for e in evidence]}
    return Catalog.model_validate({**payload, "corpus_version": digest(payload)})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--states", nargs="+", default=["VA", "SC", "FERC"])
    parser.add_argument("--verified-at", type=date.fromisoformat)
    parser.add_argument("--verify", action="store_true", help="Verify the committed catalog against cached public PDF bytes")
    parser.add_argument("--out", type=Path, default=CATALOG_PATH)
    args = parser.parse_args()
    if args.verify:
        documents, passages = verify_catalog(load_catalog(args.out))
        logger.info("verified %d source PDFs / %d evidence entries including attribution citations", documents, passages)
        return
    if args.verified_at is None:
        parser.error("--verified-at is required when building")
    catalog = build_catalog(args.states, args.verified_at)
    args.out.write_text(catalog.model_dump_json(indent=2) + "\n")
    logger.info("catalog: %d held documents / %d verified evidence rows / %d jurisdictions",
                len(catalog.documents), len(catalog.evidence), len({d.jurisdiction for d in catalog.documents}))


if __name__ == "__main__":
    main()
