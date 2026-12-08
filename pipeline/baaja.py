"""Pinned official BAAJA sources and reviewed excerpts; no legal findings parser.

capture downloads missing bytes and creates the first receipt only after review;
validate --live compares fresh bytes without replacing the reviewed snapshot;
bake reproduces the public assessment from the canonical source/data records.
"""
from __future__ import annotations
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import time
from typing import Literal, Optional
from urllib.parse import urlparse

import fitz
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field
from pipeline import config

ROOT = config.DATA_DIR / 'baaja'
CACHE = config.RAW_DIR / 'baaja'
log = logging.getLogger(__name__)

class Source(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-z0-9-]+$')
    url: str
    kind: Literal['pdf', 'html']
    title: str
    version: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')

class Excerpt(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-z0-9-]+$')
    source: str
    section: str
    page: Optional[int] = Field(default=None, ge=1)
    quote: str = Field(min_length=15)

class Idea(BaseModel):
    model_config = ConfigDict(extra='forbid')
    title: str
    priority: Literal['High', 'Medium', 'Low']
    citations: list[str] = Field(min_length=1)
    held: str
    missing: str
    gate: str

class Assessment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: Literal[1]
    reviewed_at: date
    scope: str
    sources: list[Source] = Field(min_length=1)
    excerpts: list[Excerpt] = Field(min_length=1)
    ideas: list[Idea] = Field(min_length=1)


class Receipt(BaseModel):
    model_config = ConfigDict(extra='forbid')
    url: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    bytes: int = Field(gt=0, le=15_000_000)
    captured_at: date


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def normalized(text: str) -> str:
    # Whitespace only: no punctuation or hyphenation repair in a quotation.
    return ' '.join(text.split())


def model() -> Assessment:
    data = Assessment.model_validate_json((ROOT/'assessment.json').read_text())
    sources = {s.id: s for s in data.sources}
    excerpts = {e.id: e for e in data.excerpts}
    if len(sources) != len(data.sources) or len(excerpts) != len(data.excerpts):
        raise ValueError('Duplicate source/excerpt identity')
    for s in sources.values():
        u = urlparse(s.url)
        if u.scheme != 'https' or u.hostname not in {'www.govinfo.gov','www.whitehouse.gov'} or u.username or u.password or u.port:
            raise ValueError('Source outside the exact official roster')
    for e in data.excerpts:
        if e.source not in sources or (sources[e.source].kind == 'pdf') != (e.page is not None):
            raise ValueError('Invalid excerpt source/page')
    for idea in data.ideas:
        if set(idea.citations)-set(excerpts):
            raise ValueError('Unknown idea citation')
    return data


def download(source: Source) -> bytes:
    """Bounded, identified downloads; no redirects or access-challenge bypass."""
    for attempt in range(3):
        time.sleep(config.REQUEST_DELAY_SECONDS)
        with requests.get(source.url, headers={'User-Agent':config.USER_AGENT}, timeout=(15,45), stream=True, allow_redirects=False) as response:
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(config.BACKOFF_BASE_SECONDS * 2**attempt)
                continue
            response.raise_for_status()
            if response.is_redirect:
                raise ValueError('Redirect requires source review')
            chunks, size, started = [], 0, time.monotonic()
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 15_000_000 or time.monotonic()-started > 120:
                    raise ValueError('Source exceeds byte/time bound')
                chunks.append(chunk)
            raw = b''.join(chunks)
            if source.kind == 'pdf' and not raw.startswith(b'%PDF'):
                raise ValueError('Expected PDF; possible challenge')
            return raw
    raise ValueError('Source retry budget exhausted')


def validate_bytes(data: Assessment, contents: dict[str, bytes]) -> None:
    for s in data.sources:
        raw = contents[s.id]
        if sha(raw) != s.sha256:
            raise ValueError(f'{s.id}: source bytes changed; review before promotion')
        excerpts = [e for e in data.excerpts if e.source == s.id]
        if s.kind == 'pdf':
            with fitz.open(stream=raw, filetype='pdf') as pdf:
                if len(pdf) > 500:
                    raise ValueError('PDF page bound exceeded')
                for e in excerpts:
                    if e.page > len(pdf) or normalized(e.quote) not in normalized(pdf[e.page-1].get_text()):
                        raise ValueError(f'{e.id}: excerpt absent on physical page')
        else:
            text = normalized(BeautifulSoup(raw, 'html.parser').get_text(' '))
            for e in excerpts:
                if normalized(e.quote) not in text:
                    raise ValueError(f'{e.id}: excerpt absent in official page')


def record_event(record: dict, progress: bool) -> None:
    with (ROOT/'ingest_log.jsonl').open('a') as stream:
        stream.write(json.dumps(record)+'\n')
    if progress:
        with (ROOT.parent/'ingest_log.jsonl').open('a') as stream:
            stream.write(json.dumps({**record, 'scope':'baaja', 'doc_id':record.get('source'),
                                     'timestamp':record['at']})+'\n')
        with (ROOT.parent/'ingest_manifest.jsonl').open('a') as stream:
            stream.write(json.dumps({'scope':'baaja', 'last_run':record['at'],
                                    'source':record.get('source'), 'status':record['status'],
                                    'stopping_point':record.get('resume','Source hash checked; exact-excerpt gate follows'),
                                    'method':'docs/baaja-tool-assessment.md'})+'\n')


def run(action: str, live: bool = False) -> None:
    data = model(); CACHE.mkdir(parents=True, exist_ok=True)
    contents = {}; receipts = {}; receipt_path = ROOT/'receipts.json'
    if receipt_path.exists():
        receipts = {key: Receipt.model_validate(value).model_dump(mode='json')
                    for key, value in json.loads(receipt_path.read_text()).items()}
    for source in data.sources:
        path = CACHE/source.sha256
        try:
            fetched = live or not path.exists() or source.id not in receipts
            raw = download(source) if fetched else path.read_bytes()
            if sha(raw) != source.sha256:
                raise ValueError(f'{source.id}: hash changed ({sha(raw)}); review required')
            if not path.exists(): path.write_bytes(raw)
            contents[source.id] = raw
            existing = receipts.get(source.id)
            identity = {'url':source.url,'sha256':source.sha256,'bytes':len(raw)}
            if existing and any(existing.get(k) != v for k,v in identity.items()):
                raise ValueError('Receipt identity changed; review required')
            if not existing:
                if action != 'capture': raise ValueError('Run capture for the first source receipt')
                receipts[source.id] = {**identity,'captured_at':date.today().isoformat()}
            record = {'at':datetime.now(timezone.utc).isoformat(),'source':source.id,'status':'matched','live':fetched,'sha256':sha(raw)}
        except (requests.RequestException, ValueError, OSError) as exc:
            record = {'at':datetime.now(timezone.utc).isoformat(),'source':source.id,'status':'failed','live':live,'error':str(exc),'resume':'Rerun after access or reviewed source correction; previous bytes retained'}
            record_event(record, action == 'capture' or live)
            raise
        record_event(record, action == 'capture' or live)
    try:
        validate_bytes(data, contents)
    except (ValueError, fitz.FileDataError) as exc:
        record_event({'at':datetime.now(timezone.utc).isoformat(), 'status':'failed',
                      'stage':'excerpts', 'error':str(exc), 'resume':'Review excerpt/page; no output promoted'},
                     action == 'capture' or live)
        raise
    if action == 'capture' or live:
        record_event({'at':datetime.now(timezone.utc).isoformat(), 'status':'validated',
                      'stage':'excerpts', 'resume':'Pinned sources complete; later amendments and implementing rules require official discovery'}, True)
    if action == 'capture': receipt_path.write_text(json.dumps(receipts,indent=2)+'\n')
    if action == 'bake':
        text = render(data,receipts)
        (config.DOCS_DIR/'baaja-tool-assessment.md').write_text(text)
    log.info('Validated %d sources and %d page/text excerpts',len(contents),len(data.excerpts))


def render(data: Assessment, receipts: dict) -> str:
    sources={s.id:s for s in data.sources}; excerpts={e.id:e for e in data.excerpts}
    def cite(e: Excerpt) -> str:
        s=sources[e.source]; locator=f' · PDF p. {e.page}' if e.page else ''
        return f'[{e.section}{locator}]({s.url}'+(f'#page={e.page}' if e.page else '')+')'
    lines=['# BAAJA: tools we can build and the data still needed','',
           f'Reviewed {data.reviewed_at}. {data.scope}','',
           'Start with a cited cost-allocation checklist and a local-transmission evidence packet. The account explorer supplies historical context; it cannot establish a project’s incremental cost, a rate’s legal sufficiency, or who must pay.','',
           '## Prioritized tools','', '| Priority / tool | Held evidence | New data needed | Acceptance gate |', '| --- | --- | --- | --- |']
    for idea in data.ideas:
        citations='; '.join(cite(excerpts[k]) for k in idea.citations)
        lines.append(f'| **{idea.priority}: {idea.title}** ({citations}) | {idea.held} | {idea.missing} | {idea.gate} |')
    lines += ['','## Reviewed source passages','', 'Excerpts below are source text with whitespace collapsed only. The table above contains our product assessment, not statutory text. Physical PDF pages are used; line numbers in the technical bill remain in its extracted quotations.']
    for e in data.excerpts:
        lines += ['',cite(e),'',f'> {normalized(e.quote)}']
    lines += ['','## Source versions and reading limits','']
    for s in data.sources:
        r=receipts[s.id]
        lines += [f'- [{s.title}]({s.url}) — {s.version}; captured {r["captured_at"]}; SHA-256 `{s.sha256}`.']
    lines += ['','The bill caption retains an earlier tax title; section 1 supplies BAAJA’s short title. The signing notice establishes signing on December 3, 2026. This assessment uses the enrolled text, not an introduced bill or a claim of a separately verified Public Law number. Pages 1–3 and selected electricity provisions were read; it is not a full-act legal review. The separate H.R. 11213 introduced print is retained as a proposal, with pages 1–3 and selected definition-change headings read; it is not merged into the enrolled text. Subsequent bill actions and implementing rules require separate discovery and version review. No current-rule or complete-implementation claim is made.','',
              '## Repeatable refresh','',
              '`python -m pipeline.baaja capture` downloads the exact reviewed roster and verifies pinned hashes and excerpts before creating receipts. `python -m pipeline.baaja validate --live` fetches both originals again; changed bytes stop the run and preserve the prior snapshot. `python -m pipeline.baaja bake` checks cached original bytes and regenerates this assessment. An absent cache is fetched within bounded retries. Sources are stored by hash under ignored `data/raw/baaja/`; logs and receipt dates remain separate from editorial review dates.','',
              'For additions, discover an official document URL, read its caption and relevant pages, add a reviewed source hash and exact excerpt to `data/baaja/assessment.json`, capture, validate, then bake. Do not substitute a press summary for a new bill print or silently migrate section numbers. Refresh before relying on the assessment; the script checks pinned sources, not completeness of later rulemaking.','',
              '[Account explorer](transmission-accounts.html) · [Large-load timeline](large-load.html) · [Transmission methodology](transmission-methodology.md)','']
    return '\n'.join(lines)


def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['capture','validate','bake']);parser.add_argument('--live',action='store_true')
    args=parser.parse_args();logging.basicConfig(level=logging.INFO);run(args.action,args.live)

if __name__ == '__main__': main()
