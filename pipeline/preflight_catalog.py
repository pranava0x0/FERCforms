"""Build an offline preflight catalog from held, page-verified public sources.

This stage never reads private filings or downloads documents. Unavailable or
unlocatable source text is accounted for rather than promoted to evidence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import tempfile
from datetime import date
from pathlib import Path
from typing import Literal, Optional

import fitz
from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator, model_validator

from pipeline import config
from pipeline.caseprep import Annotation, OUTCOMES, ROLES, verify_quote
from pipeline.evidence import EVIDENCE_RULES, normalize, pdf_for
from pipeline.models import AuditReport, DocumentEvidence
from pipeline.patterns import load_reports
from pipeline.sources import is_official_gov

logger = logging.getLogger(__name__)
CATALOG_PATH = config.DATA_DIR / "preflight_catalog.json"
KNOWN_FORMS = {"1", "2", "2-A", "3-Q", "6", "6-Q", "60", "61", "65", "552", "549D", "501-G", "580", "714"}
DATE_RECEIPTS_PATH = config.DATA_DIR / "preflight_source_dates.json"
FORM_RECEIPTS_PATH = config.DATA_DIR / "preflight_form_contexts.json"
# Checker-only topics for subjects that recur in FERC audit findings but have no
# explorer theme (docs/audit-failure-patterns.md). They extend the catalog rules
# without changing public theme tagging. Findings are scanned for them in a
# separate pass so adding them cannot displace a passage chosen for an existing topic.
PREFLIGHT_ONLY_RULES: dict[str, list[str]] = {
    "Income taxes & deferred income taxes": ["income tax", "deferred tax", "accumulated deferred", "adit", "tax receivable", "investment tax credit"],
    "Regulatory assets & liabilities": ["regulatory asset", "regulatory liabilit"],
    "Merger & acquisition costs": ["merger", "acquisition premium", "acquisition adjustment", "transaction-related cost", "transaction related cost"],
    "Asset retirement obligations & decommissioning": ["asset retirement obligation", "decommissioning"],
}
PREFLIGHT_RULES: dict[str, list[str]] = {**EVIDENCE_RULES, **PREFLIGHT_ONLY_RULES}
CAPITALIZE_IDIOM = re.compile(r"\bcapitaliz(?:e[sd]?|ing)\s+on\s+(?:(?:this|that|an?|the|these|those)\s+)?(?:issue|opportunit)\w*\b", re.I)


def limited_text(text: str) -> bool:
    """Expose short/visibly broken extraction; do not infer missing PDF content."""
    clean = text.strip()
    controls = sum(ord(c) < 32 and c not in "\n\r\t\f" for c in clean)
    replacements = clean.count("\ufffd")
    return (len(clean) < config.MIN_TEXT_CHARS_PER_PAGE or
            controls >= max(3, len(clean) * .02) or
            replacements >= max(5, len(clean) * .01) or "(cid:" in clean)


def literal_topic_terms(text: str, rules: dict[str, list[str]]) -> dict[str, list[str]]:
    low = normalize(text).lower()
    accounting_text = CAPITALIZE_IDIOM.sub("", low)
    result = {}
    for theme, terms in rules.items():
        matches = [term for term in terms if re.search(r"(?<!\w)" + re.escape(term.lower()), accounting_text if term=="capitaliz" else low)]
        if matches:
            result[theme] = matches
    return result


def substantive_reference(quote: str) -> bool:
    if re.match(r"^\d{1,4}\s+[A-Za-z(“\"]", quote.strip()):
        return False  # Footnote/citation blocks are not a case's body paragraph.
    if re.match(r"^(?:APPENDIX\b|Ex\.-|Exhibit\s+\S+\s*$)", quote.strip(), re.I):
        return False  # Exhibit inventories and contents entries are not evidence.
    if CAPITALIZE_IDIOM.search(normalize(quote)):
        return False
    return not re.search(r"\b(?:curriculum vitae|expert witness testimony|testified as an? expert witness|professional experience|educational background|testified before|list of cases)\b", quote, re.I)


def topic_prose_quotes(pdf: fitz.Document) -> list[tuple[str, str, int]]:
    """Selected complete body blocks; never promote them to findings or outcomes."""
    candidates: dict[str, list[tuple[int, int, str]]] = {}
    for i, page in enumerate(pdf):
        for block in page.get_text("blocks", sort=True):
            if block[6] != 0:
                continue
            quote = block[4].strip()
            clean = normalize(quote)
            if not 120 <= len(clean) <= 2400 or len(quote) > 2400 or len(clean.split()) < 20:
                continue
            if not substantive_reference(quote) or re.search(r"\.{5,}|…{2,}|\(cid:|\ufffd|table of contents", clean, re.I):
                continue
            if not re.match(r'^[A-Z0-9“"(]', clean) or clean[-1] not in '.!?;:”)"':
                continue
            if sum(c.isalpha() for c in clean) < len(clean) * .55:
                continue
            for theme, matches in literal_topic_terms(quote, PREFLIGHT_RULES).items():
                score = len(matches)*1000 + min(len(clean),1000)
                candidates.setdefault(theme, []).append((score,i+1,quote))
    result = []
    for theme in PREFLIGHT_RULES:
        if candidates.get(theme):
            _, page, quote = sorted(candidates[theme], key=lambda item:(-item[0],item[1],item[2]))[0]
            result.append((theme,quote,page))
    return result


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class SourceDateReceipt(BaseModel):
    """An explicit caption reading when a held record uses another date basis."""
    model_config = ConfigDict(extra="forbid")
    report_id: str
    issued_date: Optional[date]
    doc_type: Optional[str] = Field(default=None, min_length=3, max_length=200)
    basis: Literal["issuance", "filing", "document_date"] = "issuance"
    quote: str = Field(min_length=15, max_length=500)
    pdf_page: int = Field(ge=1)
    pdf_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    verified_at: date
    note: str = Field(min_length=15, max_length=1000)


class FormContextReceipt(BaseModel):
    """A source-verified correction to a held report's legacy form tags."""
    model_config = ConfigDict(extra="forbid")
    report_id: str
    forms: list[str] = Field(min_length=1)
    quote: str = Field(min_length=15, max_length=1000)
    pdf_page: int = Field(ge=1)
    pdf_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    verified_at: date
    note: str = Field(min_length=15, max_length=1000)

    @field_validator("forms")
    @classmethod
    def known_forms(cls, value: list[str]) -> list[str]:
        if len(set(value)) != len(value) or set(value) - KNOWN_FORMS:
            raise ValueError("form receipt requires distinct supported form contexts")
        return value


class CatalogDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-zA-Z0-9_()-]+$")
    jurisdiction: str
    collection: str
    company: str
    docket: Optional[str] = None
    issued_date: Optional[date] = None
    date_receipt: Optional[SourceDateReceipt] = None
    doc_type: str
    forms: list[str]
    form_receipt: Optional[FormContextReceipt] = None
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
        if self.date_receipt and (self.date_receipt.report_id != self.id or self.date_receipt.issued_date != self.issued_date
                or self.date_receipt.pdf_sha256 != self.pdf_sha256 or self.date_receipt.pdf_page > self.page_count):
            raise ValueError("date receipt must identify this verified source and issuance date")
        if self.date_receipt and self.date_receipt.doc_type and self.date_receipt.doc_type != self.doc_type:
            raise ValueError("caption document type must match its verified receipt")
        if self.form_receipt and (self.jurisdiction != "FERC" or self.form_receipt.report_id != self.id
                or self.form_receipt.forms != self.forms or self.form_receipt.pdf_sha256 != self.pdf_sha256
                or self.form_receipt.pdf_page > self.page_count):
            raise ValueError("form receipt must identify this verified FERC source and form context")
        return self


class SourceEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    document_id: str
    theme: str
    kind: Literal["Reviewed position/outcome", "Document topic excerpt", "Audit other matter", "Audit finding excerpt", "Audit recommendation", "Structured source excerpt"]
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
    def coherent_evidence(self, info: ValidationInfo) -> Catalog:
        docs = {d.id: d for d in self.documents}
        if len(docs) != len(self.documents) or len({e.id for e in self.evidence}) != len(self.evidence):
            raise ValueError("duplicate catalog identity")
        counts: dict[str, int] = {}
        previous_snapshot = bool(info.context and info.context.get("previous_snapshot"))
        for e in self.evidence:
            d = docs.get(e.document_id)
            if d is None or not d.pdf_sha256 or e.theme not in self.rules or e.pdf_page > d.page_count:
                raise ValueError("evidence lacks a verified document/theme/page")
            if d.collection == "state_reference":
                raise ValueError("reference documents cannot provide utility case evidence")
            # Rebuilds retain a prior snapshot's integrity/source inventory, even
            # when stricter passage rules make an old excerpt inadmissible. Only
            # the replacement is used for reviews, with current checks enabled.
            if not previous_snapshot and e.kind != "Reviewed position/outcome" and not literal_topic_terms(e.quote, {e.theme:self.rules[e.theme]}):
                raise ValueError("generic evidence must contain a literal term for its recorded topic")
            if not previous_snapshot and e.kind == "Document topic excerpt" and not substantive_reference(e.quote):
                raise ValueError("generic evidence cannot be a citation list, biography, or exhibit inventory")
            if e.attribution_page is not None and e.attribution_page > d.page_count:
                raise ValueError("attribution page outside PDF")
            if bool(e.attribution_quote) != bool(e.attribution_page):
                raise ValueError("partial attribution citation")
            counts[d.id] = counts.get(d.id, 0) + 1
        if any(d.evidence_count != counts.get(d.id, 0) for d in self.documents):
            raise ValueError("catalog evidence counts differ")
        payload = json.loads(self.model_dump_json(exclude={"corpus_version"}))
        raw_version_checked = bool(info.context and info.context.get("raw_version_checked"))
        if not (previous_snapshot and raw_version_checked) and digest(payload) != self.corpus_version:
            raise ValueError("catalog content/version mismatch")
        return self


def load_catalog(path: Path = CATALOG_PATH, *, previous_snapshot: bool = False) -> Catalog:
    if previous_snapshot:
        # Check the exact saved payload before additive schema defaults normalize
        # it. Source/role/count invariants still run; this is rebuild input only.
        value = json.loads(path.read_bytes())
        if not isinstance(value, dict) or digest({k:v for k,v in value.items() if k != "corpus_version"}) != value.get("corpus_version"):
            raise ValueError("catalog content/version mismatch")
        return Catalog.model_validate(value, context={"previous_snapshot": True, "raw_version_checked": True})
    return Catalog.model_validate_json(path.read_bytes())


def preserve_verified_sources(previous: Catalog, rebuilt: Catalog) -> None:
    """A missing cache must not erase a committed historical source snapshot."""
    states = {d.jurisdiction for d in rebuilt.documents}
    actual = {d.id: d for d in rebuilt.documents}
    lost = [d.id for d in previous.documents if d.jurisdiction in states and d.pdf_sha256
            and (d.id not in actual or actual[d.id].pdf_sha256 != d.pdf_sha256)]
    if lost:
        raise ValueError("Previously verified source bytes missing or changed: " + ", ".join(lost)
                         + ". Restore the verified public cache; no catalog was written.")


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
        data = path.read_bytes() if path else None
        if data is None or hashlib.sha256(data).hexdigest() != d.pdf_sha256:
            raise ValueError(f"{d.id}: verified source bytes missing or changed")
        with fitz.open(stream=data, filetype="pdf") as pdf:
            if len(pdf) != d.page_count:
                raise ValueError(f"{d.id}: source page count differs")
            pages: dict[int, list[str]] = {}
            if d.date_receipt:
                verify_quote(pdf, d.date_receipt.quote, d.date_receipt.pdf_page)
            if d.form_receipt:
                verify_quote(pdf, d.form_receipt.quote, d.form_receipt.pdf_page)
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
    held = load_reports(config.PROCESSED_DIR)
    unknown = set(states) - {r.jurisdiction for r in held}
    if unknown or not states:
        raise ValueError(f"No held inventory for requested jurisdictions: {sorted(unknown)}")
    reports = [r for r in held if r.jurisdiction in states
               and (r.jurisdiction != "FERC" or r.collection == "ferc_audit")]
    annotation_paths = [config.DATA_DIR / "case_annotations.json", config.DATA_DIR / "preflight_annotations.json"]
    annotations = [Annotation.model_validate(a) for path in annotation_paths if path.exists() for a in json.loads(path.read_text())]
    if len({a.id for a in annotations}) != len(annotations) or {a.report_id for a in annotations} - {r.id for r in held}:
        raise ValueError("duplicate or unknown preflight annotation")
    by_report: dict[str, list[Annotation]] = {}
    for a in annotations:
        by_report.setdefault(a.report_id, []).append(a)
    date_receipts = [SourceDateReceipt.model_validate(r) for r in json.loads(DATE_RECEIPTS_PATH.read_text())] if DATE_RECEIPTS_PATH.exists() else []
    if len({r.report_id for r in date_receipts}) != len(date_receipts) or {r.report_id for r in date_receipts} - {r.id for r in held}:
        raise ValueError("duplicate or unknown source date receipt")
    date_by_report = {r.report_id: r for r in date_receipts}
    form_receipts = [FormContextReceipt.model_validate(r) for r in json.loads(FORM_RECEIPTS_PATH.read_text())] if FORM_RECEIPTS_PATH.exists() else []
    if len({r.report_id for r in form_receipts}) != len(form_receipts) or {r.report_id for r in form_receipts} - {r.id for r in held}:
        raise ValueError("duplicate or unknown form context receipt")
    form_by_report = {r.report_id: r for r in form_receipts}
    documents, evidence = [], []
    for r in sorted(reports, key=lambda r: r.id):
        path = pdf_for(r, raw_dir)
        rows: list[SourceEvidence] = []
        omitted = 0
        sha, pages, low = None, 0, []
        date_receipt = date_by_report.get(r.id)
        form_receipt = form_by_report.get(r.id)
        if path is not None:
            data = path.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            with fitz.open(stream=data, filetype="pdf") as pdf:
                if date_receipt:
                    if date_receipt.pdf_sha256 != sha:
                        raise ValueError(f"{r.id}: issuance-date source bytes changed")
                    verify_quote(pdf, date_receipt.quote, date_receipt.pdf_page)
                if form_receipt:
                    if form_receipt.pdf_sha256 != sha:
                        raise ValueError(f"{r.id}: form-context source bytes changed")
                    verify_quote(pdf, form_receipt.quote, form_receipt.pdf_page)
                pages = len(pdf)
                readings = [[p.get_text("text"), p.get_text("text", sort=True)] for p in pdf]
                views = [[normalize(t) for t in texts] for texts in readings]
                low = [i + 1 for i, texts in enumerate(readings) if limited_text(texts[0])]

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
                if r.jurisdiction not in {"VA", "SC"} and r.collection != "state_reference" and (sidecar.exists() or not r.structured):
                    accepted: dict[str, tuple[str,int]] = {}
                    rejected = 0
                    if sidecar.exists():
                        topic_evidence = DocumentEvidence.model_validate_json(sidecar.read_bytes())
                        if topic_evidence.pdf_sha256 != sha or topic_evidence.source_url != r.pdf_download_url:
                            raise ValueError(f"{r.id}: topic source identity changed")
                        for e in topic_evidence.excerpts:
                            if substantive_reference(e.quote):
                                accepted[e.theme] = (e.quote,e.pdf_page)
                            else:
                                rejected += 1
                    if not r.structured and (not sidecar.exists() or rejected):
                        for theme, quote, page in topic_prose_quotes(pdf):
                            accepted.setdefault(theme,(quote,page))
                    omitted += rejected
                    for theme,(quote,page) in accepted.items():
                        add(theme, quote, page, "Document topic excerpt")
                for f in r.findings:
                    audit = r.collection in {"ferc_audit", "state_audit"}
                    fields = [(f.summary or "", ("Audit other matter" if f.is_other_matter else "Audit finding excerpt") if audit else "Structured source excerpt", None)]
                    fields.extend((rec.text, "Audit recommendation" if audit else "Structured source excerpt", rec.number) for rec in f.recommendations)
                    for text, kind, rec_number in fields:
                        for rules in (EVIDENCE_RULES, PREFLIGHT_ONLY_RULES):
                            found = False
                            for quote in candidate_quotes(text):
                                themes = list(literal_topic_terms(quote, rules))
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
                            # Omission counts describe the existing topics' pass only.
                            if not found and text.strip() and rules is EVIDENCE_RULES:
                                omitted += 1
        if r.collection == "state_reference":
            omitted += len(rows)
            rows = []
        evidence.extend(rows)
        documents.append(CatalogDocument(id=r.id, jurisdiction=r.jurisdiction, collection=r.collection, company=r.company,
            docket=r.docket, issued_date=(date_receipt.issued_date if sha else None) if date_receipt else r.issued_date,
            date_receipt=date_receipt if sha else None, doc_type=(date_receipt.doc_type if date_receipt and sha else None) or r.doc_type or ("FERC audit report" if r.jurisdiction == "FERC" else "Source document"),
            forms=form_receipt.forms if form_receipt else r.forms, form_receipt=form_receipt if sha else None,
            source_url=r.pdf_download_url, source_page_url=r.source_page_url, pdf_sha256=sha, page_count=pages,
            low_text_pages=low, evidence_count=len(rows), omitted_fields=omitted,
            coverage_note="Reference record excluded from utility case comparisons" if r.collection == "state_reference" else
                "Source PDF unavailable locally; no admitted passages" if sha is None else
                "Page-verified selected passages" if rows else "Readable/held source; no admitted passages"))
    payload = {"schema_version": 1, "verified_at": verified_at.isoformat(), "extractor": f"PyMuPDF {fitz.VersionBind}",
               "rules": PREFLIGHT_RULES, "documents": [json.loads(d.model_dump_json()) for d in documents],
               "evidence": [json.loads(e.model_dump_json()) for e in evidence]}
    return Catalog.model_validate({**payload, "corpus_version": digest(payload)})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--states", nargs="+", help="Default: preserve the committed catalog's jurisdictions")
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
    previous = load_catalog(args.out, previous_snapshot=True) if args.out.exists() else load_catalog(previous_snapshot=True) if CATALOG_PATH.exists() else None
    states = args.states or (sorted({d.jurisdiction for d in previous.documents}) if previous else ["VA", "SC", "FERC"])
    catalog = build_catalog(states, args.verified_at)
    if previous:
        try:
            preserve_verified_sources(previous, catalog)
        except ValueError as exc:
            parser.error(str(exc))
    # Publish atomically so a simultaneous local review sees a complete snapshot.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=args.out.parent, suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            output.write(catalog.model_dump_json(indent=2) + "\n")
        os.replace(temporary, args.out)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    logger.info("catalog: %d held documents / %d verified evidence rows / %d jurisdictions",
                len(catalog.documents), len(catalog.evidence), len({d.jurisdiction for d in catalog.documents}))


if __name__ == "__main__":
    main()
