"""Replay held PUBLIC PDFs through the private CLI; save only public QA metadata.

Never accepts a filing path. Inputs must match a verified public catalog hash.
Private draft text, review packets and reviewer notes never enter the receipt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path
from typing import Optional

from pipeline import config
from pipeline.evidence import pdf_for
from pipeline.models import AuditReport
from pipeline.preflight import MAX_PAGES, Packet, rules_version, validate_packet
from pipeline.preflight_catalog import Catalog, CatalogDocument, digest, load_catalog
from pipeline.patterns import load_reports

logger = logging.getLogger(__name__)


def replay_plan(catalog: Catalog, extra_ids: list[str], states: Optional[list[str]] = None) -> list[tuple[CatalogDocument, str]]:
    inputs = [d for d in catalog.documents if d.issued_date and d.pdf_sha256 and
              d.collection != 'state_reference' and 0 < d.page_count <= MAX_PAGES]
    usable = [d for d in inputs if d.evidence_count]
    selected: dict[tuple[str, str], tuple[CatalogDocument, str]] = {}
    jurisdictions = sorted(set(states or [d.jurisdiction for d in usable]))
    if set(jurisdictions) - {d.jurisdiction for d in catalog.documents}:
        raise ValueError('Unknown replay jurisdiction')
    for state in jurisdictions:
        options = [d for d in usable if d.jurisdiction == state]
        forms = sorted({f for d in options for f in d.forms}) if state == 'FERC' else ['']
        for form in forms:
            matching = [d for d in options if not form or form in d.forms]
            if matching:
                d = max(matching, key=lambda row: (row.issued_date, row.id))
                selected[d.id, form] = d, form
    # An explicit held-out input needs no admitted passages of its own. Its
    # identical PDF is excluded from historical evidence in either case.
    by_id = {d.id: d for d in inputs}
    for report_id in extra_ids:
        if report_id not in by_id:
            raise ValueError(f'Extra public report has no dated, verified input: {report_id}')
        d = by_id[report_id]
        selected.setdefault((d.id, ''), (d, ''))
    return list(selected.values())


def verified_input(document: CatalogDocument, report: AuditReport, raw_dir: Path) -> Path:
    if report.id != document.id or report.pdf_download_url != document.source_url:
        raise ValueError('Public replay source identity differs from the catalog')
    path = pdf_for(report, raw_dir)
    if path is None or hashlib.sha256(path.read_bytes()).hexdigest() != document.pdf_sha256:
        raise ValueError('Public replay input is missing or its bytes changed')
    return path


def replay_one(document: CatalogDocument, form: str, report: AuditReport, catalog: Catalog, raw_dir: Path) -> dict:
    if document.issued_date is None:
        raise ValueError("Public replay input needs a recorded date")
    path = verified_input(document, report, raw_dir)
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='ferc-public-replay-') as folder:
        output = Path(folder) / 'review.json'
        command = [sys.executable, '-m', 'pipeline.preflight', 'review', str(path), '--jurisdiction', document.jurisdiction,
                   '--as-of', document.issued_date.isoformat(), '--company', document.company, '--output', str(output)]
        if document.docket:
            command.extend(['--docket', document.docket])
        if form:
            command.extend(['--form', form])
        subprocess.run(command, cwd=config.ROOT, check=True, capture_output=True, timeout=90)
        packet: Packet = validate_packet(json.loads(output.read_bytes()), catalog)
        if packet.draft.sha256 != document.pdf_sha256 or len(packet.draft.pages) != document.page_count:
            raise ValueError('Replay draft does not match the verified public PDF')
        evidence_documents = {e.document_id for e in packet.evidence}
        selected_documents = [d for d in packet.documents if d.id in evidence_documents]
        if any(d.pdf_sha256 == document.pdf_sha256 or d.collection == 'state_reference' or
               d.jurisdiction != document.jurisdiction or not d.issued_date or d.issued_date > document.issued_date or
               (form and form not in d.forms) for d in selected_documents):
            raise ValueError('Replay evidence scope or self-source exclusion failed')
        pages = {p.id: p for p in packet.draft.pages}
        for item in packet.items:
            citation = item.draft_citation
            if pages[citation.page_id].text[citation.start:citation.end] != citation.quote:
                raise ValueError('Replay citation offsets differ from the extracted draft')
        return {'input_report_id': document.id, 'input_source_url': document.source_url,
                'input_sha256': document.pdf_sha256, 'input_extractor': packet.draft.extractor,
                'draft_pages_sha256': digest([p.model_dump(mode='json') for p in packet.draft.pages]),
                'questions_sha256': digest([item.model_dump(mode='json') for item in packet.items]),
                'pdf_pages': document.page_count, 'jurisdiction': document.jurisdiction,
                'form': form, 'as_of': document.issued_date.isoformat(), 'seconds': round(time.monotonic()-started, 3),
                'status': 'passed', 'questions': len(packet.items), 'coverage': packet.coverage,
                'selected_document_ids': sorted(evidence_documents),
                'zero_question_meaning': 'No question in searched eligible passages; not an all-clear' if not packet.items else None}


def write_receipt(path: Path, value: dict) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump(value, output, indent=2, ensure_ascii=False)
            output.write('\n')
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='Public QA receipt; never a review packet')
    parser.add_argument('--evaluated-at', type=date.fromisoformat, required=True)
    parser.add_argument('--states', nargs='+')
    parser.add_argument('--extra-reports', nargs='*', default=[])
    args = parser.parse_args()
    catalog = load_catalog()
    reports = {r.id: r for r in load_reports(config.PROCESSED_DIR)}
    try:
        plan = replay_plan(catalog, args.extra_reports, args.states)
    except ValueError as exc:
        parser.error(str(exc))
    requested = set(args.states or [d.jurisdiction for d in catalog.documents])
    receipt = {'evaluated_at': args.evaluated_at.isoformat(), 'scope': 'Only held public PDFs; no private filing used',
               'corpus_version': catalog.corpus_version, 'rules_version': rules_version(catalog),
               'planned_cases': len(plan), 'run_completed': False,
               'jurisdictions_without_eligible_input': sorted(requested - {d.jurisdiction for d, _ in plan}), 'cases': []}
    write_receipt(args.out, receipt)
    failed = 0
    for document, form in plan:
        try:
            row = replay_one(document, form, reports[document.id], catalog, config.RAW_DIR)
        except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
            failed += 1
            row = {'input_report_id': document.id, 'jurisdiction': document.jurisdiction, 'form': form,
                   'status': 'failed', 'error_type': type(exc).__name__}
        receipt['cases'].append(row)
        write_receipt(args.out, receipt)
        logger.info('public replay %s %s: %s', document.id, form, row['status'])
    receipt.update(run_completed=True, failed_cases=failed)
    write_receipt(args.out, receipt)
    logger.info('%d public replays; %d failed', len(receipt['cases']), failed)
    if failed:
        parser.exit(1, 'Public replay failed; see the public QA receipt\n')


if __name__ == '__main__':
    main()
