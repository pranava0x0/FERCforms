"""Private, offline filing review: source-linked questions, never a verdict.

Use `review INPUT --jurisdiction VA --as-of YYYY-MM-DD --output /private/packet.json`.
Use `serve` to import/review packets in a loopback-only local viewer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import multiprocessing
import os
import re
import signal
import stat
import subprocess
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import date
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Literal, Optional

import fitz
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from pipeline import config
from pipeline.evidence import normalize
from pipeline.preflight_catalog import CATALOG_PATH, KNOWN_FORMS, Catalog, CatalogDocument, SourceEvidence, digest, limited_text, literal_topic_terms, load_catalog

logger = logging.getLogger(__name__)
MAX_BYTES = 50 * 1024 * 1024
MAX_PAGES = 500
MAX_PAGE_LABEL = 1_000_000
MAX_TEXT = 8_000_000
MAX_PACKET_BYTES = 24 * 1024 * 1024
MAX_FLAGS = 100
ENGINE_VERSION = "preflight-1"
PDF_TIMEOUT_SECONDS = 45.0
PDF_CPU_SECONDS = 40
# One question per catalog topic. Each names the checks that recur in held FERC
# audit findings for that topic (see docs/audit-failure-patterns.md, generated
# by pipeline.failure_patterns). They are prompts for a reviewer, not findings.
QUESTIONS = {
    "Accounting misclassification": "Which account is each cost or revenue described here recorded to, and what account definition and written procedure support that choice? Audit findings often involve settlements, lobbying, administrative and general costs, and AFUDC.",
    "AFUDC / cost of capital": "How was the AFUDC rate here calculated, including the short-term debt and construction balances used, the accrual start and stop dates, and the compounding period? What records show it stays within the Commission's formula?",
    "Tariff administration & oversight": "Which tariff provision governs the charge, credit, or service described here, and what records show it was applied as filed? Audit findings often involve reservation charge credits, penalty crediting, and unfiled agreements.",
    "Informational postings": "Where and when was the information described here posted, and what records show the posting was complete and on time? Audit findings often involve OASIS capability, study metrics, and outage postings.",
    "Depreciation": "Which Commission-approved depreciation rates and study support the depreciation described here, and when were they approved? How are asset retirement obligations and removal costs accounted for?",
    "Affiliate / intercompany transactions": "What allocation method, pricing basis, and supporting agreements apply to the affiliate transaction described here, and how is it reported? Audit findings often involve service company allocations and associated-company reporting.",
    "Membership dues & industry associations": "How are the membership dues described here split between lobbying and other activities, and to which accounts is each portion recorded?",
    "Below-the-line costs (lobbying, charitable, etc.)": "What records show that lobbying, charitable, penalty, and other nonoperating costs connected to this passage are recorded below the line and excluded from rates?",
    "Form reporting (Form No. 1/2/6, Page 700)": "What reconciliation ties the amounts described here to the books and to each form schedule, including affiliate and Page 700 schedules? Audit findings often involve omitted or incorrect schedule amounts.",
    "Property & plant records": "What continuing property records, property unit listing, and overhead allocation support the plant amounts described here? How are retirements and completed construction recorded?",
    "Creditworthiness": "Which tariff credit standards apply to the customer described here, and what records show they were applied?",
    "Capitalization vs. expense": "What records and written policy support capitalizing or expensing the costs described here? Audit findings often involve overheads allocated to construction, minor items of property, and vegetation management.",
    "Cost of service & rates": "What evidence supports the cost allocation, rate base, and return inputs described here? If a formula rate uses them, how are input errors found, corrected, and refunded?",
    "Cybersecurity & physical security": "What assessments, controls, and records support the cyber or physical security measures described here?",
    "Emergency preparedness & business continuity": "What plans, exercises, and follow-up records support the emergency preparedness or continuity measures described here?",
    "Workforce, training & succession planning": "What staffing, training, and succession records support the workforce measures described here, and who is trained on the related procedures?",
    "Internal audit & internal controls": "What internal controls, compliance monitoring, and internal-audit coverage apply to the process described here?",
    "Information technology & systems": "What governance, budget, and project records support the information technology work described here, including how its costs are allocated?",
    "Customer service & billing": "What performance data and billing-accuracy records support the customer service or billing practices described here?",
    "Inventory, materials & fleet": "What inventory counts, materials records, and accounting support the materials, supplies, or fleet amounts described here?",
    "Service reliability & vegetation management": "What reliability data and vegetation-management records support the measures described here, and how are their costs capitalized or expensed?",
    "Gas safety & pipeline integrity": "What leak, corrosion, and integrity-management records support the gas safety measures described here?",
    "Dividend policy & capital management": "What policy, approvals, and capital-structure records support the dividend or capital-management practice described here?",
    "Fuel & purchased-power cost recovery": "What records support the fuel or purchased-power costs and recovery treatment described here, including contracts, retention quantities, and the accounts used?",
    "Storm cost recovery & securitization": "What records support the storm costs, wholesale treatment, financing assumptions, and recovery conditions described here?",
    "Income taxes & deferred income taxes": "What tax records and calculations support the income tax and accumulated deferred income tax amounts described here, including any excess deferred taxes and how they are returned to customers? Audit findings often involve income tax receivables and excess deferred taxes.",
    "Regulatory assets & liabilities": "What Commission authorization supports recording the regulatory asset or liability described here, and what amortization period and accounts are used?",
    "Merger & acquisition costs": "How are the merger or acquisition costs described here identified, tracked, and recorded, and what Commission authorization supports any recovery from customers? Audit findings often involve merger costs and related deferred taxes recorded in operating accounts.",
    "Asset retirement obligations & decommissioning": "What records support recognizing and measuring the asset retirement obligation or decommissioning costs described here, and how are related trust funds and removal costs accounted for?",
}


class DraftPage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    page_number: Optional[StrictInt] = Field(default=None, ge=1, le=MAX_PAGE_LABEL)
    label: str
    text: str = Field(max_length=MAX_TEXT)
    low_text: bool


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filename: str = Field(min_length=1, max_length=255)
    sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    input_format: Literal["pdf", "text", "page_json"]
    extractor: str
    pages: list[DraftPage] = Field(min_length=1, max_length=MAX_PAGES)

    @model_validator(mode="after")
    def consistent_pages(self) -> Draft:
        if len({p.id for p in self.pages}) != len(self.pages):
            raise ValueError("duplicate draft page identity")
        labels = [p.page_number for p in self.pages if p.page_number is not None]
        if len(labels) != len(set(labels)) or sum(len(p.text) for p in self.pages) > MAX_TEXT:
            raise ValueError("duplicate page labels or draft text limit exceeded")
        if self.input_format == "text" and any(p.page_number is not None for p in self.pages):
            raise ValueError("plain text cannot have invented PDF page numbers")
        if any(p.low_text != limited_text(p.text) for p in self.pages):
            raise ValueError("draft text-coverage flags differ")
        return self


class Scope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    jurisdiction: str
    as_of: date
    company: str = Field(default="", max_length=300)
    docket: str = Field(default="", max_length=100)
    form: str = ""
    analogies: bool = False


class DraftCitation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    page_id: str
    label: str
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    quote: str = Field(min_length=1, max_length=3000)


class ReviewItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    theme: str
    original_question: str
    question: str = Field(min_length=1, max_length=2000)
    draft_citation: DraftCitation
    matched_terms: list[str]
    negation_context: bool
    occurrences: int = Field(ge=1)
    source_ids: list[str] = Field(min_length=1, max_length=3)
    status: Literal["needs_review", "addressed", "dismissed"] = "needs_review"
    note: str = Field(default="", max_length=4000)


class TopicHistory(BaseModel):
    """Plain counts of eligible audit findings with a verified passage on one topic."""
    model_config = ConfigDict(extra="forbid")
    theme: str
    findings: int = Field(ge=1)
    audits: int = Field(ge=1)
    first_issued: date
    last_issued: date


class Packet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = Field(default=1, ge=1, le=1)
    engine_version: Literal["preflight-1"] = ENGINE_VERSION
    rules_version: str
    corpus_version: str = Field(pattern=r"^[a-f0-9]{64}$")
    draft: Draft
    scope: Scope
    coverage: dict[str, int]
    limitations: list[str]
    documents: list[CatalogDocument]
    evidence: list[SourceEvidence]
    items: list[ReviewItem] = Field(max_length=MAX_FLAGS)
    audit_history: list[TopicHistory] = Field(default_factory=list)


def _pdf_worker(data: bytes, max_pages: int, connection: Connection) -> None:
    """Native PDF parsing is disposable, bounded, and writes no temporary PDF."""
    try:
        if os.name == "posix":
            import resource
            for kind, budget in ((resource.RLIMIT_CPU, PDF_CPU_SECONDS), (resource.RLIMIT_DATA, 1024**3)):
                _, hard = resource.getrlimit(kind)
                bounded = budget if hard == resource.RLIM_INFINITY else min(budget, hard)
                try:
                    resource.setrlimit(kind, (bounded, hard))
                except (ValueError, OSError):
                    # Some OSes expose limits they cannot lower. The parent
                    # independently enforces the full wall-clock deadline.
                    pass
        fitz.TOOLS.mupdf_display_errors(False)
        fitz.TOOLS.mupdf_display_warnings(False)
        with fitz.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("Encrypted PDF: use an authorized unencrypted local copy")
            if not 1 <= len(pdf) <= max_pages:
                raise ValueError(f"PDF must have 1–{max_pages} pages")
            pages, total = [], 0
            for i, page in enumerate(pdf):
                text = page.get_text("text") or ""
                total += len(text)
                if total > MAX_TEXT:
                    raise ValueError("Extracted text limit exceeded")
                pages.append({"id": f"page-{i+1}", "page_number": i+1, "label": f"PDF page {i+1}", "text": text,
                              "low_text": limited_text(text)})
            result = {"pages": pages}
    except ValueError as exc:
        result = {"error": str(exc)[:500]}
    except Exception as exc:
        result = {"error": f"PDF could not be read ({type(exc).__name__}); no review was saved"}
    try:
        # JSON IPC, not unpickling data produced by the native parser process.
        connection.send_bytes(json.dumps(result, ensure_ascii=False).encode())
    except (OSError, EOFError):
        pass
    finally:
        connection.close()


def extract_private_pdf(data: bytes, max_pages: int, timeout: float = PDF_TIMEOUT_SECONDS) -> list[DraftPage]:
    context = multiprocessing.get_context("spawn")
    reader, writer = context.Pipe(duplex=False)
    process = context.Process(target=_pdf_worker, args=(data, max_pages, writer), daemon=True)
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        process.start()
        writer.close()
        future = executor.submit(reader.recv_bytes, MAX_PACKET_BYTES)
        try:
            raw = future.result(timeout=timeout)
        except FutureTimeout as exc:
            raise ValueError("PDF parsing exceeded the local time limit; no review was saved") from exc
        try:
            result = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("PDF parsing returned an invalid result; no review was saved") from exc
        if not isinstance(result, dict) or set(result) not in ({"error"}, {"pages"}):
            raise ValueError("PDF parsing returned an invalid result; no review was saved")
        if "error" in result:
            raise ValueError(str(result["error"])[:500])
        if not isinstance(result["pages"], list) or not 1 <= len(result["pages"]) <= max_pages:
            raise ValueError("PDF parsing returned an invalid page inventory; no review was saved")
        return [DraftPage.model_validate(p) for p in result["pages"]]
    except (EOFError, OSError) as exc:
        if process.pid is not None:
            process.join(timeout=0.2)
        code = process.exitcode
        cpu_signal = getattr(signal, "SIGXCPU", None)
        reason = ("PDF parsing reached the local CPU time limit" if cpu_signal and code == -cpu_signal
                  else f"PDF parsing process stopped before completion (worker exit {code})")
        raise ValueError(f"{reason}; no review was saved") from exc
    finally:
        writer.close()
        if process.pid is not None:
            if process.is_alive():
                process.terminate()
            process.join(timeout=2)
            if process.is_alive():
                process.kill()
                process.join(timeout=2)
        reader.close()
        executor.shutdown(wait=True)


def read_draft(path: Path, max_bytes: int = MAX_BYTES, max_pages: int = MAX_PAGES) -> Draft:
    # Inspect the opened descriptor, so a renamed path cannot substitute a pipe
    # after a separate stat. Nonblocking open also rejects FIFOs without waiting.
    with os.fdopen(os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)), "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > max_bytes:
            raise ValueError(f"Input must be a regular file no larger than {max_bytes} bytes")
        data = source.read(max_bytes + 1)
    if len(data) > max_bytes or not data:
        raise ValueError("Empty input or input byte limit exceeded")
    suffix = path.suffix.lower()
    pages: list[DraftPage] = []
    if suffix == ".pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError("Input is not a PDF")
        pages = extract_private_pdf(data, max_pages)
        fmt, extractor = "pdf", f"PyMuPDF {fitz.VersionBind}; text reading order"
    elif suffix in {".txt", ".text"}:
        text = data.decode("utf-8-sig")
        pages = [DraftPage(id="text-1", label="Text section 1 — no PDF pagination supplied", text=text,
                           low_text=limited_text(text))]
        fmt, extractor = "text", "UTF-8 text; no PDF pagination"
    elif suffix == ".json":
        try:
            value = json.loads(data)
        except RecursionError as exc:
            raise ValueError("Page JSON is nested too deeply") from exc
        if not isinstance(value, dict) or set(value) != {"pages"} or not isinstance(value["pages"], list):
            raise ValueError('Page JSON must contain only {"pages":[{"page":1,"text":"…"}]}')
        if not 1 <= len(value["pages"]) <= max_pages:
            raise ValueError("Page JSON page limit exceeded")
        for p in value["pages"]:
            if not isinstance(p, dict) or set(p) != {"page", "text"} or not isinstance(p["text"], str):
                raise ValueError("Each supplied page needs only a page number and text")
            number = p["page"]
            if not isinstance(number, int) or isinstance(number, bool) or not 1 <= number <= MAX_PAGE_LABEL:
                raise ValueError(f"Supplied page label must be an integer from 1 to {MAX_PAGE_LABEL}")
            pages.append(DraftPage(id=f"page-{number}", page_number=number, label=f"Supplied page {number}", text=p["text"],
                                   low_text=limited_text(p["text"])))
        fmt, extractor = "page_json", "User-supplied page-indexed UTF-8 text; pagination not PDF-verified"
    else:
        raise ValueError("Supported inputs: .pdf, .txt, or page-indexed .json")
    return Draft(filename=path.name, sha256=hashlib.sha256(data).hexdigest(), input_format=fmt, extractor=extractor, pages=pages)


def segments(page: DraftPage) -> list[DraftCitation]:
    """Complete short paragraphs/lines, with exact offsets into the private page."""
    chunks = []
    for block in re.finditer(r"\S[\s\S]*?(?=\n[ \t]*\n|\Z)", page.text):
        start, end = block.span()
        if end - start <= 3000:
            chunks.append((start, end))
        else:
            # Long PDF paragraphs use whole extracted lines, never a window around
            # a keyword. A single overlong line is omitted and counted in coverage.
            offset = start
            for line in block.group().splitlines(keepends=True):
                if len(line.strip()) >= 40 and len(line) <= 3000:
                    chunks.append((offset, offset + len(line)))
                offset += len(line)
    result = []
    for start, end in chunks:
        raw = page.text[start:end]
        left = len(raw) - len(raw.lstrip())
        start += left
        end = start + len(raw.strip())
        quote = page.text[start:end]
        if len(quote) < 40 or re.search(r"\.{5,}|…{2,}|table of contents|this page intentionally left blank", quote, re.I):
            continue
        result.append(DraftCitation(page_id=page.id, label=page.label, start=start, end=end, quote=quote))
    return result


def rules_version(catalog: Catalog) -> str:
    return digest({"engine": ENGINE_VERSION, "rules": catalog.rules, "questions": QUESTIONS,
                   "max_flags": MAX_FLAGS, "audit_history": "eligible audit finding excerpts per matched topic", "source_limit": 3, "text_coverage": "short-or-garbled-v1",
                   "min_text_chars": config.MIN_TEXT_CHARS_PER_PAGE,
                   "source_scope": "dated; exact form context; exclude identical input and state references",
                   "matching": "literal-left-boundary; exclude capitalize-on-issue/opportunity idioms; whole draft segments; docket/utility before shared literal terms; curated/date tie-break"})


def audit_history(themes: set[str], docs: dict[str, CatalogDocument], candidates: list[SourceEvidence]) -> list[TopicHistory]:
    """Count eligible audit findings per matched topic: context for a reviewer, never a score."""
    found: dict[str, set[tuple[str, int]]] = {}
    for e in candidates:
        if e.theme in themes and e.kind == "Audit finding excerpt" and e.finding_index is not None:
            found.setdefault(e.theme, set()).add((e.document_id, e.finding_index))
    result = []
    for theme in sorted(found):
        dates = sorted(docs[doc].issued_date for doc in {d for d, _ in found[theme]})
        result.append(TopicHistory(theme=theme, findings=len(found[theme]), audits=len(dates),
                                   first_issued=dates[0], last_issued=dates[-1]))
    return result


def review(draft: Draft, scope: Scope, catalog: Catalog) -> Packet:
    jurisdictions = {d.jurisdiction for d in catalog.documents}
    if scope.jurisdiction not in jurisdictions:
        raise ValueError("Jurisdiction has no catalog inventory")
    if scope.form and (scope.jurisdiction != "FERC" or scope.form not in KNOWN_FORMS):
        raise ValueError("Choose a supported FERC form only in FERC mode")
    held = [d for d in catalog.documents if d.jurisdiction == scope.jurisdiction or scope.analogies]
    compatible = [d for d in held if d.jurisdiction != "FERC" or not scope.form or scope.form in d.forms]
    dated = [d for d in compatible if d.issued_date is not None and d.issued_date <= scope.as_of]
    different = [d for d in dated if d.pdf_sha256 != draft.sha256]
    eligible = [d for d in different if d.collection != "state_reference"]
    docs = {d.id: d for d in eligible}
    candidates = [e for e in catalog.evidence if e.document_id in docs]
    source_terms = {e.id: set(literal_topic_terms(e.quote, {e.theme: catalog.rules[e.theme]}).get(e.theme, [])) for e in candidates}
    def priority(e: SourceEvidence, terms: list[str]) -> tuple:
        d = docs[e.document_id]
        group = 3 if d.jurisdiction != scope.jurisdiction else 0 if scope.docket and (d.docket or "").upper() == scope.docket.strip().upper() else 1 if scope.company and d.company == scope.company else 2
        return (group, -len(source_terms[e.id].intersection(terms)), e.kind != "Reviewed position/outcome", -d.issued_date.toordinal(), d.id, e.id)
    by_theme: dict[str, list[SourceEvidence]] = {}
    for e in candidates:
        by_theme.setdefault(e.theme, []).append(e)
    all_segments = [s for p in draft.pages if not p.low_text for s in segments(p)]
    repeats = Counter(normalize(s.quote) for s in all_segments)
    seen: set[str] = set()
    items: list[ReviewItem] = []
    matched_themes: set[str] = set()
    unsupported: set[str] = set()
    total_items = 0
    for s in all_segments:
        normalized = normalize(s.quote)
        if normalized in seen:
            continue
        seen.add(normalized)
        for theme, terms in literal_topic_terms(s.quote, catalog.rules).items():
            matched_themes.add(theme)
            options = by_theme.get(theme, [])
            if not options:
                unsupported.add(theme)
                continue
            picked: list[SourceEvidence] = []
            used_docs: set[str] = set()
            for e in sorted(options, key=lambda e: priority(e, terms)):
                if e.document_id not in used_docs:
                    picked.append(e)
                    used_docs.add(e.document_id)
                if len(picked) == 3:
                    break
            total_items += 1
            if len(items) == MAX_FLAGS:
                continue
            question = QUESTIONS[theme]
            source_ids = [e.id for e in picked]
            key = digest([draft.sha256, s.model_dump(), theme, source_ids, scope.model_dump(mode="json"), rules_version(catalog)])[:24]
            items.append(ReviewItem(id=f"question-{key}", theme=theme, original_question=question, question=question,
                draft_citation=s, matched_terms=terms, negation_context=bool(re.search(r"\b(?:no|not|never|without|neither|except)\b", s.quote, re.I)),
                occurrences=repeats[normalized], source_ids=source_ids))
    used = {eid for item in items for eid in item.source_ids}
    selected = [e for e in catalog.evidence if e.id in used]
    coverage = {"held_historical_documents": len(held), "form_compatible_documents": len(compatible),
        "form_excluded_documents": len(held)-len(compatible), "date_eligible_documents": len(dated),
        "same_input_documents_excluded": len(dated)-len(different), "reference_documents_excluded": len(different)-len(eligible),
        "eligible_review_documents": len(eligible),
        "future_documents_excluded": sum(d.issued_date is not None and d.issued_date > scope.as_of for d in compatible),
        "undated_documents_excluded": sum(d.issued_date is None for d in compatible),
        "verified_source_documents": sum(d.pdf_sha256 is not None for d in eligible),
        "searched_documents": len({e.document_id for e in candidates}), "searched_evidence_rows": len(candidates),
        "documents_without_admitted_passages": sum(d.evidence_count == 0 for d in eligible),
        "draft_sections": len(draft.pages), "draft_low_text_sections": sum(p.low_text for p in draft.pages),
        "searched_draft_segments": len(all_segments), "unique_draft_segments": len(seen),
        "draft_topics_matched": len(matched_themes), "topics_without_eligible_evidence": len(unsupported),
        "suggested_questions": len(items), "questions_omitted_at_limit": total_items-len(items),
        "matched_historical_documents": len({e.document_id for e in selected})}
    limitations = [
        "Questions are deterministic topic matches for human review, not findings, rule applicability, predicted outcomes, or a compliance verdict.",
        "Search covers selected source-verified passages in held documents, not full dockets or every PDF page. No match does not mean no issue.",
        "Cutoff compares recorded document dates. Source receipts identify issuance, filed/entered, or printed document dates. Later and undated sources are excluded; current legal effect is not established.",
        "Utility and docket prioritize evidence; other utilities remain examples. Other jurisdictions appear only when analogies are explicitly enabled.",
        "Form filtering uses the source report's recorded form context; an audit passage is not necessarily specific to that form. Numeric and XBRL fields are not validated.",
        "Low-text pages may be blank, scanned, or visibly garbled. No OCR is performed. Negation, exceptions, and repeated language require context review.",
        "Audit history counts eligible held audit findings with a verified passage on each topic. Counts are context, not scores, risk estimates, or predictions.",
    ]
    if unsupported:
        limitations.append("No eligible cited question for: " + "; ".join(sorted(unsupported)))
    return Packet(rules_version=rules_version(catalog), corpus_version=catalog.corpus_version, draft=draft, scope=scope,
        coverage=coverage, limitations=limitations, documents=held, evidence=selected, items=items,
        audit_history=audit_history({i.theme for i in items}, docs, candidates))


def validate_packet(value: object, catalog: Catalog) -> Packet:
    packet = Packet.model_validate(value)
    if packet.rules_version != rules_version(catalog):
        raise ValueError("Packet uses a different catalog/rules version; regenerate it with this checkout")
    expected = review(packet.draft, packet.scope, catalog)
    mutable = {"question", "status", "note"}
    if packet.audit_history != expected.audit_history:
        raise ValueError("Packet audit history differs")
    if len(packet.items) != len(expected.items):
        raise ValueError("Packet question inventory differs")
    for actual, generated in zip(packet.items, expected.items):
        if actual.model_dump(exclude=mutable) != generated.model_dump(exclude=mutable):
            raise ValueError("Read-only draft/source question data was changed")
    for field in ("documents", "evidence", "coverage", "limitations", "engine_version"):
        if getattr(packet, field) != getattr(expected, field):
            raise ValueError(f"Read-only {field} data was changed")
    return packet


def protected_roots() -> list[Path]:
    """Protect every Git worktree, not only the checkout running this process."""
    roots = [config.ROOT.resolve()]
    try:
        result = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=config.ROOT, capture_output=True, text=True, check=False, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return roots  # Archive installs still protect ROOT and every .git ancestor.
    if result.returncode == 0:
        roots.extend(Path(line.removeprefix("worktree ")).resolve() for line in result.stdout.splitlines() if line.startswith("worktree "))
    return roots


def write_packet(packet: Packet, path: Path) -> Path:
    expanded = path.expanduser()
    if not expanded.is_absolute():
        raise ValueError("Choose an absolute private output path")
    try:
        target = expanded.resolve()
    except RuntimeError as exc:
        raise ValueError("Private output path contains a symlink loop") from exc
    if target.suffix.lower() != ".json":
        raise ValueError("Choose a private .json packet output path")
    if any(target == root or root in target.parents for root in protected_roots()):
        raise ValueError("Private output must be outside all repository/worktree directories")
    if any((parent / ".git").exists() for parent in target.parents):
        raise ValueError("Private output must be outside all Git checkouts")
    if not target.parent.is_dir():
        raise ValueError("Private output directory must already exist")
    payload = (packet.model_dump_json(indent=2) + "\n").encode()
    if len(payload) > MAX_PACKET_BYTES:
        raise ValueError("Review packet size limit exceeded")
    # Complete the owner-only file before publishing it. A hard link is atomic
    # and exclusive: it cannot overwrite a packet or follow a raced-in symlink.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=target.parent, prefix=".preflight-", suffix=".tmp", delete=False) as output:
            temporary = Path(output.name)
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return target


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("review", help="Read a local filing; save only to the explicit private output path")
    check.add_argument("input", type=Path)
    check.add_argument("--jurisdiction", required=True)
    check.add_argument("--as-of", type=date.fromisoformat, required=True)
    check.add_argument("--company", default="")
    check.add_argument("--docket", default="")
    check.add_argument("--form", default="")
    check.add_argument("--analogies", action="store_true")
    check.add_argument("--output", type=Path, required=True)
    check.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    serve = commands.add_parser("serve", help="Run the private packet viewer on loopback")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--catalog", type=Path, default=CATALOG_PATH)
    args = parser.parse_args()
    try:
        if args.command == "serve":
            from pipeline.preflight_server import serve as run_server
            run_server(args.port, args.catalog)
        else:
            scope = Scope(jurisdiction=args.jurisdiction.upper(), as_of=args.as_of, company=args.company,
                          docket=args.docket, form=args.form, analogies=args.analogies)
            packet = review(read_draft(args.input), scope, load_catalog(args.catalog))
            write_packet(packet, args.output)
            logger.info("Saved private review packet: %d cited questions; %d low-text draft sections. No external requests.",
                        len(packet.items), packet.coverage["draft_low_text_sections"])
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Preflight: {exc}\n")


if __name__ == "__main__":
    main()
