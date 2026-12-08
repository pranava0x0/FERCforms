"""Bake a bounded large-load chronology from verified case annotations.

python -m pipeline.large_load [--verify]
Network discovery is separate: pipeline.discover_state_portals. No automatic
promotion of a proposal, agreement, examiner recommendation, or effective date.
"""
from __future__ import annotations
import argparse
import json
from datetime import datetime, timezone
import requests
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pipeline import config
from pipeline.caseprep import build_index
from pipeline.discover_ca import write_json, download, digest
from pipeline.discover_state_portals import validate
from pipeline.publication import add_publication_args, publishable_reports

CATEGORIES = {
    'eligibility': 'Eligibility', 'collateral': 'Collateral',
    'minimum_demand': 'Minimum demand', 'contract': 'Contract length',
    'exit': 'Exit and capacity reduction', 'allocation': 'Cost allocation',
    'process': 'Procedural follow-through',
}

class Term(BaseModel):
    model_config = ConfigDict(extra='forbid')
    annotation_id: str
    title: str = Field(min_length=5, max_length=100)
    categories: list[str] = Field(min_length=1)
    adoption_id: Optional[str] = None
    context_ids: list[str] = Field(default_factory=list)
    effective_date: Optional[date] = None
    effective_basis_id: Optional[str] = None

    @model_validator(mode='after')
    def valid_tags_dates(self):
        if not set(self.categories) <= CATEGORIES.keys() or len(set(self.categories)) != len(self.categories):
            raise ValueError('Unknown or duplicate term category')
        if bool(self.effective_date) != bool(self.effective_basis_id):
            raise ValueError('Effective date requires a source basis')
        if len(set(self.context_ids)) != len(self.context_ids):
            raise ValueError('Duplicate context source')
        return self


def build(index: dict, path: Path) -> dict:
    terms = [Term.model_validate(t) for t in json.loads(path.read_text())]
    passages = {a['id']: (d, a) for d in index['documents'] for a in d['passages']}
    if len({t.annotation_id for t in terms}) != len(terms):
        raise ValueError('Duplicate timeline entry')
    events = []
    for t in terms:
        ids = [t.annotation_id] + t.context_ids + [v for v in (t.adoption_id, t.effective_basis_id) if v]
        if any(i not in passages for i in ids):
            raise ValueError('Unknown timeline source annotation')
        doc, a = passages[t.annotation_id]
        if not doc['issued_date'] or any(passages[i][0]['id'] != doc['id'] for i in ids):
            raise ValueError('Timeline citations must share the dated source document')
        adoption = passages[t.adoption_id][1] if t.adoption_id else None
        if adoption and (adoption['statement_role'] != 'determination' or adoption['outcome'] not in {'approved','adopted'}):
            raise ValueError('Adoption requires explicit commission determination')
        if adoption and a['statement_role'] not in {'recommendation','agreement','reported_position'}:
            raise ValueError('Only reviewed recommendation/agreement context may link adoption')
        effective_basis = passages[t.effective_basis_id][1] if t.effective_basis_id else None
        outcome = adoption['outcome'] if adoption else a['outcome']
        if t.effective_date:
            # A date is curated, not guessed from document issuance or another docket.
            literal = f'{t.effective_date:%B} {t.effective_date.day}, {t.effective_date.year}'
            if (literal not in effective_basis['quote'] or outcome not in {'approved','adopted'}
                    or effective_basis['statement_role'] != 'determination'
                    or effective_basis['outcome'] not in {'approved','adopted'}):
                raise ValueError('Scheduled date must appear in the approved source context')
        events.append({**t.model_dump(mode='json'),
            'id': t.annotation_id, 'issued_date':doc['issued_date'], 'company':doc['company'],
            'jurisdiction':doc['jurisdiction'], 'docket':doc['docket'], 'report_id':doc['id'],
            'doc_type':doc['doc_type'], 'passage':a, 'adoption':adoption,
            'context':[passages[i][1] for i in t.context_ids], 'effective_basis':effective_basis,
            'outcome':outcome})
    return {'schema_version':1, 'categories':CATEGORIES, 'roles':index['roles'],
            'outcomes':index['outcomes'], 'events':sorted(events,key=lambda e:(e['issued_date'],e['company'],e['id'])),
            'captured_at':max((a['captured_at'] for _,a in passages.values()),default=None),
            'scope':'Selected VA/SC passages, not complete dockets or a current-tariff determination.'}


def bake(out: Path, index: Optional[dict] = None, verify: bool = False,
         exclude_untracked: bool = False) -> dict:
    if index is None:
        # Same approved inventory as the site build: unreviewed edits never publish.
        index = build_index(publishable_reports(config.PROCESSED_DIR, exclude_untracked=exclude_untracked),config.DATA_DIR/'case_annotations.json',
                            config.DATA_DIR/'case_document_receipts.json',config.RAW_DIR if verify else None)
    data = build(index,config.DATA_DIR/'large_load_terms.json')
    write_json(out/'large_load.json',data)
    return data


def verify_live(data: dict) -> dict:
    """Re-fetch each cited source once; drift never replaces verified source bytes."""
    session = requests.Session(); session.headers['User-Agent'] = config.USER_AGENT
    result = {'checked_at': datetime.now(timezone.utc).isoformat(), 'sources': [], 'failures': []}
    documents = {e['report_id']: e for e in data['events']}
    for id, event in sorted(documents.items()):
        a = event['passage']; path = config.RAW_DIR/'large_load'/f'{id}.live.pdf'
        try:
            resolved = download(session, a['source_url'], path, 45_000_000,
                                lambda url: validate(event['jurisdiction'], url))
            sha = digest(path)
            if sha != a['pdf_sha256']:
                raise ValueError('Live source hash changed; review before replacing verified evidence')
            result['sources'].append({'report_id': id, 'source_url': a['source_url'],
                                      'resolved_url': resolved, 'sha256': sha, 'status': 'matched'})
        except (requests.RequestException, ValueError, OSError) as exc:
            failure = {'timestamp': datetime.now(timezone.utc).isoformat(), 'doc_id': id,
                       'status': 'failed', 'error': str(exc), 'url': a['source_url'],
                       'retryable': isinstance(exc, requests.RequestException),
                       'next_steps': 'Review source drift or retry; published evidence unchanged.'}
            result['failures'].append(failure)
            with (config.DATA_DIR/'ingest_log.jsonl').open('a') as stream:
                stream.write(json.dumps(failure)+'\n')
        finally:
            path.unlink(missing_ok=True)
            write_json(config.DATA_DIR/'sources'/'large-load-verification.json',result)
    if result['failures']:
        raise ValueError(f"{len(result['failures'])} live source checks failed; published evidence unchanged")
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--verify',action='store_true')
    ap.add_argument('--live', action='store_true', help='Re-fetch pinned source documents; preserve evidence on drift')
    add_publication_args(ap)
    args=ap.parse_args()
    index=build_index(publishable_reports(config.PROCESSED_DIR, exclude_untracked=args.exclude_untracked),config.DATA_DIR/'case_annotations.json',
                      config.DATA_DIR/'case_document_receipts.json',config.RAW_DIR if args.verify or args.live else None)
    data=build(index,config.DATA_DIR/'large_load_terms.json')
    if args.live: verify_live(data)
    write_json(config.SITE_DATA_DIR/'large_load.json',data)
    print(f"Validated {len(data['events'])} large-load timeline entries")

if __name__=='__main__':main()
