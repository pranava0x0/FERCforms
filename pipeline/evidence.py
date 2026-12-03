"""Build and verify page-cited topic excerpts from cached reference-document PDFs.

These are reading leads, never findings or commission-adopted conclusions.
Only whole PDF text blocks are quoted; no blind character-window harvesting.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
from datetime import date
from pathlib import Path

import fitz

from pipeline.publication import publishable_reports
from pipeline import config
from pipeline.models import AuditReport, DocumentEvidence, TopicExcerpt
from pipeline.patterns import THEME_RULES

logger = logging.getLogger(__name__)
# Reference-topic terms augment existing labels without changing audit tagging
# or the curated ratepayer-harm rules. They express subject matter, not fault.
EVIDENCE_RULES = {theme: list(keywords) for theme, keywords in THEME_RULES}
EVIDENCE_RULES["Cost of service & rates"] += ["cost allocation", "cost shifting", "minimum demand", "collateral"]
EVIDENCE_RULES["Customer service & billing"] += ["billing error", "lighting account", "billing exemption", "billing proration", "billing correction"]
_NOISE = re.compile(r"\.{5,}|…{2,}|\(cid:|\ufffd|table of contents", re.I)
_CAPTION = re.compile(
    r"^(?:FINAL ORDER(?: AND OPINION)?|ORDER FOR NOTICE AND (?:HEARING|COMMENT)|"
    r"ORDER ESTABLISHING[^\n]{0,150}|ORDER APPROVING[^\n]{0,150}|"
    r"DIRECT TESTIMONY[^\n]{0,150}|REBUTTAL TESTIMONY[^\n]{0,150}|"
    r"SETTLEMENT AGREEMENT)\s*$", re.M,
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def keyword_present(keyword: str, text: str) -> bool:
    """Left boundary prevents e.g. 'tariff' within a larger unrelated word.

    Several canonical keywords intentionally match stems (capitaliz, corros).
    Keep those stems while rejecting matches embedded in the previous word.
    """
    return bool(re.search(r"(?<!\w)" + re.escape(keyword.lower()), normalize(text).lower()))


def pdf_for(report: AuditReport, raw_dir: Path) -> Path | None:
    candidates = [raw_dir / f"{report.id}.pdf"]
    # eLibrary sources use accession filenames; take it from the actual URL.
    match = re.search(r"(?:accesssionNumber|accession_number)=(\d{8}-\d+)", report.pdf_download_url, re.I)
    if match:
        candidates.append(raw_dir / f"{match.group(1)}.pdf")
    return next((p for p in candidates if p.is_file()), None)


def build_evidence(report: AuditReport, pdf_path: Path) -> DocumentEvidence:
    candidates: dict[str, list[tuple[int, int, str, str]]] = {}
    with fitz.open(pdf_path) as pdf:
        first_pages = "\n".join(pdf[i].get_text("text") for i in range(min(3, len(pdf))))
        caption = _CAPTION.search(first_pages)
        for page_index, page in enumerate(pdf):
            for block in page.get_text("blocks", sort=True):
                if len(block) > 6 and block[6] != 0:
                    continue
                quote = block[4].strip()
                clean = normalize(quote)
                # Keep whole substantive blocks, never a clipped mid-sentence slice.
                if not 120 <= len(clean) <= 2400 or len(quote) > 2400 or len(clean.split()) < 20 or _NOISE.search(clean):
                    continue
                if not re.match(r'^[A-Z0-9“"(]', clean) or clean[-1] not in '.!?;:”)"':
                    continue
                if sum(c.isalpha() for c in clean) < len(clean) * .55:
                    continue
                for theme, keywords in EVIDENCE_RULES.items():
                    matches = [k for k in keywords if keyword_present(k, clean)]
                    if matches:
                        # Rank by explicit topic coverage then prose length; ties
                        # favor earlier PDF pages. This is relevance, not stance.
                        score = len(matches) * 1000 + min(len(clean), 1000)
                        candidates.setdefault(theme, []).append((score, page_index + 1, quote, matches[0]))
        excerpts: list[TopicExcerpt] = []
        for theme, _ in THEME_RULES:
            items = candidates.get(theme, [])
            if items:
                _, page, quote, keyword = sorted(items, key=lambda x: (-x[0], x[1], x[2]))[0]
                excerpts.append(TopicExcerpt(theme=theme, keyword=keyword, quote=quote, pdf_page=page))
        return DocumentEvidence(
            id=report.id, source_url=report.pdf_download_url,
            pdf_sha256=hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
            page_count=len(pdf), captured_at=date.today(),
            document_label=normalize(caption.group(0)) if caption else "Document excerpt",
            excerpts=excerpts,
        )


def validate_evidence(evidence: DocumentEvidence, report: AuditReport) -> None:
    if evidence.id != report.id or evidence.source_url != report.pdf_download_url:
        raise ValueError(f"{report.id}: evidence identity/source does not match report")
    if report.structured:
        raise ValueError(f"{report.id}: topic evidence is for reference records only")
    rules = EVIDENCE_RULES
    for excerpt in evidence.excerpts:
        if excerpt.keyword not in rules.get(excerpt.theme, []) or not keyword_present(excerpt.keyword, excerpt.quote):
            raise ValueError(f"{report.id}: unsupported theme/keyword in excerpt")
        if excerpt.pdf_page > evidence.page_count or _NOISE.search(excerpt.quote):
            raise ValueError(f"{report.id}: invalid page/noisy excerpt")


def verify_pdf(evidence: DocumentEvidence, report: AuditReport, pdf_path: Path) -> None:
    validate_evidence(evidence, report)
    if hashlib.sha256(pdf_path.read_bytes()).hexdigest() != evidence.pdf_sha256:
        raise ValueError(f"{report.id}: PDF hash differs from evidence source")
    with fitz.open(pdf_path) as pdf:
        if len(pdf) != evidence.page_count:
            raise ValueError(f"{report.id}: PDF page count differs")
        if evidence.document_label != "Document excerpt":
            front = normalize("\n".join(pdf[i].get_text("text") for i in range(min(3, len(pdf)))))
            if evidence.document_label not in front:
                raise ValueError(f"{report.id}: document caption absent from source")
        for excerpt in evidence.excerpts:
            page = pdf[excerpt.pdf_page - 1]
            # The same reading order as block extraction; no joins between pages.
            readings = [normalize(page.get_text("text")), normalize(page.get_text("text", sort=True))]
            readings += [normalize(block[4]) for block in page.get_text("blocks") if block[6] == 0]
            if not any(normalize(excerpt.quote) in text for text in readings):
                raise ValueError(f"{report.id}: quote absent from PDF page {excerpt.pdf_page}")


def load_evidence(processed_dir: Path, reports: list[AuditReport]) -> dict[str, DocumentEvidence]:
    result: dict[str, DocumentEvidence] = {}
    for report in reports:
        path = processed_dir / report.id / "evidence.json"
        if path.exists():
            item = DocumentEvidence.model_validate_json(path.read_text(encoding="utf-8"))
            validate_evidence(item, report)
            cached_pdf = pdf_for(report, config.RAW_DIR)
            if cached_pdf and hashlib.sha256(cached_pdf.read_bytes()).hexdigest() != item.pdf_sha256:
                raise ValueError(f"{report.id}: cached PDF changed; regenerate and review evidence")
            result[report.id] = item
    return result


def merge_curated(evidence: DocumentEvidence, curated: DocumentEvidence | None) -> DocumentEvidence:
    """Preserve reviewed paragraphs on regeneration, with the exact same source."""
    if curated is None:
        return evidence
    for field in ("id", "source_url", "pdf_sha256", "page_count"):
        if getattr(curated, field) != getattr(evidence, field):
            raise ValueError(f"{evidence.id}: curated source mismatch ({field})")
    themes = {e.theme for e in curated.excerpts}
    return evidence.model_copy(update={
        "document_label": curated.document_label,
        "excerpts": curated.excerpts + [e for e in evidence.excerpts if e.theme not in themes],
    })


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--jurisdiction", nargs="+")
    parser.add_argument("--verify", action="store_true", help="verify committed sidecars against cached PDFs")
    parser.add_argument("--exclude-untracked", action="store_true",
                        help="publish without processed records missing from the Git index (default: stop)")
    args = parser.parse_args()
    reports = publishable_reports(config.PROCESSED_DIR, exclude_untracked=args.exclude_untracked)
    curated_path = config.DATA_DIR / "topic_evidence_curated.json"
    curated: dict[str, DocumentEvidence] = {}
    if curated_path.exists():
        for row in json.loads(curated_path.read_text(encoding="utf-8")):
            item = DocumentEvidence.model_validate(row)
            if item.id in curated:
                raise ValueError(f"duplicate curated evidence: {item.id}")
            curated[item.id] = item
    if args.ids:
        missing = set(args.ids) - {r.id for r in reports}
        if missing:
            parser.error(f"unknown ids: {sorted(missing)}")
    checked = missing_pdf = failed = excerpt_count = 0
    for report in reports:
        if report.structured or (args.ids and report.id not in args.ids):
            continue
        if args.jurisdiction and report.jurisdiction not in args.jurisdiction:
            continue
        path = config.PROCESSED_DIR / report.id / "evidence.json"
        if args.verify and not path.exists():
            continue
        pdf_path = pdf_for(report, config.RAW_DIR)
        if pdf_path is None:
            missing_pdf += 1
            logger.info("no cached PDF: %s", report.id)
            continue
        try:
            evidence = (DocumentEvidence.model_validate_json(path.read_text())
                        if args.verify else merge_curated(build_evidence(report, pdf_path), curated.get(report.id)))
            verify_pdf(evidence, report, pdf_path)
            if not args.verify and evidence.excerpts:
                # Keep unchanged artifacts byte-identical, including capture date.
                if path.exists():
                    old = DocumentEvidence.model_validate_json(path.read_text())
                    evidence.captured_at = old.captured_at
                payload = evidence.model_dump_json(indent=2) + "\n"
                if not path.exists() or path.read_text() != payload:
                    path.write_text(payload, encoding="utf-8")
            elif not args.verify and path.exists():
                # A new source with no topic matches must not leave a stale old
                # quote/hash to be published by a later offline build.
                path.unlink()
            checked += 1
            excerpt_count += len(evidence.excerpts)
        except Exception as exc:  # isolate each document, but make the run fail
            failed += 1
            logger.error("%s: %s", report.id, exc)
    logger.info("%s %d documents, %d excerpts; %d without cached PDF; %d failures",
                "verified" if args.verify else "processed", checked, excerpt_count, missing_pdf, failed)
    # A verification run cannot claim success when a committed source is missing.
    return 1 if failed or (args.verify and missing_pdf) else 0


if __name__ == "__main__":
    raise SystemExit(main())
