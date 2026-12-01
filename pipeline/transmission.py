"""Public transmission series. Refresh online; bake and validate without network.

python -m pipeline.transmission refresh [--force]
python -m pipeline.transmission validate [--live]
Discovery uses an explicitly saved official index HTML (Cloudflare is not bypassed):
python -m pipeline.transmission discover --snapshot /path/to/index.html
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import math
import re
import time
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal, Optional
from urllib.parse import urljoin, urlparse

import pdfplumber
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pipeline import config

log = logging.getLogger(__name__)
BANDS = ['≤230 kV', '345 kV', '≥500 kV']


class Miles(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    year: int = Field(ge=2010, le=2100)
    report_year: int = Field(ge=2010, le=2100)
    bands: dict[str, float]
    source_bands: dict[str, float]
    total: float = Field(ge=0)
    source_id: str
    pdf_page: int = Field(ge=1)
    table_text: str

    @model_validator(mode='after')
    def reconcile(self) -> 'Miles':
        if self.report_year not in (self.year,self.year+1):
            raise ValueError('Observation is not current or prior report year')
        if not self.bands or set(self.bands) - set(BANDS):
            raise ValueError('Unknown or missing voltage bands')
        if any(v < 0 or not math.isfinite(v) for v in self.bands.values()):
            raise ValueError('Invalid mileage')
        if set(self.bands) != set(BANDS) or set(self.source_bands) - {'≤230 kV','345 kV','500 kV','≥500 kV','765 kV'}:
            raise ValueError('Unexpected source voltage band')
        grouped = {'≤230 kV':self.source_bands.get('≤230 kV'), '345 kV':self.source_bands.get('345 kV'),
                   '≥500 kV':sum(v for k,v in self.source_bands.items() if k not in ('≤230 kV','345 kV'))}
        if grouped != self.bands or any(v<0 or not math.isfinite(v) for v in self.source_bands.values()):
            raise ValueError('Grouped bands disagree with source rows')
        # Reviewed publisher discrepancy: May-2024 revision prints 251.4 while
        # its voltage rows sum to 251.9. Preserve both; never silently repair.
        known_discrepancy = (self.source_id == 'ferc-2023' and self.year == 2023
                             and self.total == 251.4 and self.bands ==
                             {'≤230 kV': 196.4, '345 kV': 55.5, '≥500 kV': 0.0})
        if abs(sum(self.bands.values()) - self.total) > 0.21 and not known_discrepancy:
            raise ValueError('Voltage rows do not reconcile to source total')
        return self


class Spending(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    year: int = Field(ge=2003, le=2023)
    billion_2023_usd: float = Field(ge=0, le=60)
    approximate: Literal[True] = True
    source_id: Literal['eia-capex'] = 'eia-capex'


class Source(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(pattern=r'^[a-z0-9-]+$')
    year: Optional[int] = None
    kind: Literal['ferc_pdf', 'eia_svg']
    url: str
    discovered_at: str

    @model_validator(mode='after')
    def check_kind(self) -> 'Source':
        if self.kind == 'ferc_pdf' and (self.year is None or not 2010 <= self.year <= 2100):
            raise ValueError('Annual PDF requires a reporting year')
        if self.kind == 'eia_svg' and self.id != 'eia-capex':
            raise ValueError('Unexpected EIA source identity')
        return self


class Receipt(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    url: str
    sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    captured_at: date
    bytes: int = Field(gt=0)


def official(url: str) -> str:
    p = urlparse(url)
    if p.scheme != 'https' or p.username or p.password or p.port not in (None,443) or p.hostname not in {'ferc.gov', 'www.ferc.gov', 'cms.ferc.gov', 'www.eia.gov'}:
        raise ValueError(f'Unapproved source: {url}')
    return url


def sources() -> list[dict]:
    result = [Source.model_validate(s).model_dump(exclude_none=True) for s in json.loads((config.TRANSMISSION_DIR / 'sources.json').read_text())]
    if len({s['id'] for s in result}) != len(result):
        raise ValueError('Duplicate source ids')
    for s in result:
        official(s['url']); official(s['discovered_at'])
    return result


def fetch(source: dict, force: bool = False) -> tuple[bytes, dict]:
    """Cache receipts and retain old versions by hash; reject non-government redirects."""
    cache = config.TRANSMISSION_CACHE
    cache.mkdir(parents=True, exist_ok=True)
    rp = cache / (source['id'] + '.json')
    if rp.exists() and not force:
        receipt = Receipt.model_validate_json(rp.read_text()).model_dump(mode='json')
        content = (cache / receipt['sha256']).read_bytes()
        if receipt['id'] != source['id'] or receipt['url'] != source['url'] or len(content) != receipt['bytes'] or hashlib.sha256(content).hexdigest() != receipt['sha256']:
            raise ValueError('Cache identity/hash mismatch')
        log.info('cached %s', source['id'])
        return content, receipt
    url = source['url']
    for attempt in range(4):
        time.sleep(config.REQUEST_DELAY_SECONDS)
        r = requests.get(official(url), headers={'User-Agent': config.USER_AGENT}, timeout=60, allow_redirects=False, stream=True)
        if r.is_redirect:
            url = official(urljoin(url, r.headers['Location']))
            r.close()
            continue
        if r.status_code == 429 or r.status_code >= 500:
            r.close()
            time.sleep(config.BACKOFF_BASE_SECONDS * 2 ** attempt)
            continue
        r.raise_for_status()
        chunks, size = [], 0
        for chunk in r.iter_content(65536):
            size += len(chunk)
            if size > 15_000_000:
                r.close()
                raise ValueError('Source exceeds 15 MB bound')
            chunks.append(chunk)
        r.close()
        content = b''.join(chunks)
        if source['kind'] == 'ferc_pdf' and not content.startswith(b'%PDF'):
            raise ValueError('Expected a PDF, not HTML/challenge')
        digest = hashlib.sha256(content).hexdigest()
        receipt = Receipt(id=source['id'], url=source['url'], sha256=digest, captured_at=date.today(), bytes=size).model_dump(mode='json')
        (cache / digest).write_bytes(content)
        rp.write_text(json.dumps(receipt, indent=2)+'\n')
        log.info('fetched %s (%d bytes)', source['id'], size)
        return content, receipt
    raise ValueError('Retry/redirect budget exhausted')


def parse_miles(content: bytes, year: int, source_id: str, prior: bool = False) -> Miles:
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ''
            if 'Transmission Projects Completed' not in text:
                continue
            if not re.search(rf'For December\s+{year}\b', text):
                raise ValueError('PDF reporting year mismatch')
            # Both historical and modern layouts have two monthly columns before
            # current-year cumulative. NEVER sum YTD values across monthly reports.
            region = text[text.index('Transmission Projects Completed'):]
            if not (re.search(r'January\s*[–−-]\s*December', region) and
                    (re.search(rf'\b{year}\s+Cumulative\b', region) or
                     re.search(rf'January\s*[–−-]\s*December\s+{year}', region))):
                raise ValueError('Missing current-year cumulative column')
            if prior and not (re.search(rf'\b{year-1}\s+Cumulative\b', region) or
                              re.search(rf'January\s*[–−-]\s*December\s+{year-1}', region)):
                raise ValueError('Missing prior-year cumulative column')
            bands = {}
            for match in re.finditer(r'(?m)^\s*(≤230|345|≥?500|765)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)\s+([\d.,]+)', region):
                label = ('≤230' if match[1] in ('230','≤230') else match[1]) + ' kV'
                if label in bands:
                    raise ValueError('Duplicate voltage row')
                bands[label] = float(match[5 if prior else 4].replace(',',''))
            if not {'≤230 kV','345 kV'} <= set(bands) or not ({'500 kV','≥500 kV'} & set(bands)):
                raise ValueError('Incomplete transmission table')
            # Spatial column lookup handles 2012's total printed below its peers.
            words = page.extract_words()
            anchor = next((w for w in words if w['text'] == '≤230'), None)
            if anchor is None:
                raise ValueError('Missing voltage row anchor')
            row = sorted([w for w in words if abs(w['top']-anchor['top']) < 3
                          and re.fullmatch(r'[\d.,]+',w['text'])],key=lambda w:w['x0'])
            column = 3 if prior else 2
            if len(row) < 4:
                raise ValueError('Incomplete annual value columns')
            x = (row[column]['x0']+row[column]['x1'])/2
            total_label = next((w for w in words if w['text']=='Total' and w['top']>anchor['top']), None)
            if total_label is None:
                raise ValueError('Missing total row anchor')
            cells = [w for w in words if total_label['top']-3 <= w['top'] <= total_label['top']+32
                     and abs((w['x0']+w['x1'])/2-x)<14 and re.fullmatch(r'[\d.,]+',w['text'])]
            if len(cells)!=1:
                raise ValueError('Ambiguous annual total cell')
            grouped = {'≤230 kV':bands['≤230 kV'],'345 kV':bands['345 kV'],
                       '≥500 kV':sum(v for k,v in bands.items() if k not in ('≤230 kV','345 kV'))}
            return Miles(year=year-int(prior), report_year=year, bands=grouped, source_bands=bands, total=float(cells[0]['text'].replace(',','')), source_id=source_id, pdf_page=i+1, table_text=region)
    raise ValueError('No completed transmission table')


def parse_spending(content: bytes) -> list[Spending]:
    """Digitize published SVG coordinates, not guessed screen pixels.

    Source calibration: $0 at y=904.5, $60 at y=183.5; 21 equally spaced
    observations, 2003–2023. Output rounded to $0.1B; it remains approximate.
    Strict geometry/text gates reject a changed chart rather than silently drift.
    """
    root = ET.fromstring(content)
    texts = [''.join(e.itertext()) for e in root.iter() if e.tag.endswith('}text')]
    for required in ['billions of 2023 U.S. dollars', 'transmission', '2003', '2023', '$0', '$60']:
        if required not in texts:
            raise ValueError('EIA chart labels changed')
    paths = [e for e in root.iter() if e.tag.endswith('}path')]
    lines = [e for e in paths if e.get('stroke') == '#5D9732']
    if len(lines) != 1 or not any('131.5 183.5 131.5 904.5' in e.get('d','') for e in paths):
        raise ValueError('EIA transmission series/axis geometry changed')
    d = lines[0].get('d','')
    if not re.fullmatch(r'M[\d. ]+', d):
        raise ValueError('Unsupported chart path commands')
    xy = [float(x) for x in re.findall(r'[\d.]+',d)]
    points = list(zip(xy[::2],xy[1::2]))
    if len(points) != 21 or any(abs(x - (132 + j*(1659-132)/20)) > 1 for j,(x,_) in enumerate(points)):
        raise ValueError('EIA year geometry changed')
    result = [Spending(year=2003+j, billion_2023_usd=round((904.5-y)*60/721,1)) for j,(_,y) in enumerate(points)]
    if abs(result[-1].billion_2023_usd - 27.7) > 0.1:
        raise ValueError('Digitization disagrees with published 2023 figure')
    return result


def refresh(force: bool = False, verify: bool = False) -> None:
    miles, spending, receipts, failures = [], [], [], []
    log_path = config.TRANSMISSION_DIR / 'ingest_log.jsonl'
    last_status = {}
    if log_path.exists():
        for line in log_path.read_text().splitlines():
            entry = json.loads(line)
            last_status[entry['doc_id']] = entry['status']
    for s in sources():
        try:
            content, receipt = fetch(s, force)
            if s['kind'] == 'ferc_pdf':
                miles.append(parse_miles(content, s['year'], s['id']).model_dump())
                if s['year']>2010:
                    miles.append(parse_miles(content,s['year'],s['id'],prior=True).model_dump())
            elif s['kind'] == 'eia_svg':
                spending = [r.model_dump() for r in parse_spending(content)]
            else:
                raise ValueError('Unknown source kind')
            receipts.append(receipt)
            if last_status.get(s['id']) == 'failed':
                with log_path.open('a') as f:
                    f.write(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),
                                        'doc_id':s['id'], 'status':'recovered',
                                        'url':s['url'], 'sha256':receipt['sha256'],
                                        'reason':'Source fetched and parsed successfully; publication still requires all sources to pass.'})+'\n')
        except Exception as e:
            # The per-source boundary also records malformed XML/PDF exceptions.
            # KeyboardInterrupt/SystemExit still stop the run without publishing.
            failure = {'timestamp':datetime.now(timezone.utc).isoformat(), 'doc_id':s['id'], 'status':'failed', 'error':str(e), 'url':s['url'], 'next_steps':'Inspect source; retain last published series.'}
            with log_path.open('a') as f:
                f.write(json.dumps(failure)+'\n')
            failures.append(failure)
            log.error('%s: %s',s['id'],e)
    if failures:
        raise ValueError(f'{len(failures)} sources failed; published series unchanged')
    # Preserve every captured observation and select the latest reporting year.
    latest = {}
    for r in sorted(miles,key=lambda r:r['report_year']):
        latest[r['year']] = r
    result = {'version':1, 'miles':[latest[y] for y in sorted(latest)],
              'observations':miles, 'spending':spending, 'receipts':receipts}
    validate_series(result)
    path = config.TRANSMISSION_DIR / 'series.json'
    if verify:
        old = json.loads(path.read_text())
        if any(old[k] != result[k] for k in ('miles','observations','spending')) or [r['sha256'] for r in old['receipts']] != [r['sha256'] for r in receipts]:
            raise ValueError('Source revision detected; run refresh and review diff')
        log.info('Live source replay matches published series')
    else:
        tmp = path.with_suffix('.tmp')
        tmp.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
        tmp.replace(path)
        log.info('Saved %d annual mileage rows and %d spending estimates',len(miles),len(spending))


def validate_series(data: dict) -> None:
    if set(data) != {'version','miles','observations','spending','receipts'} or data['version'] != 1:
        raise ValueError('Unexpected series schema/version')
    miles = [Miles.model_validate(r) for r in data['miles']]
    observations = [Miles.model_validate(r) for r in data['observations']]
    if len({(r.year,r.source_id) for r in observations})!=len(observations):
        raise ValueError('Duplicate observations')
    for r in miles:
        choices=[o for o in observations if o.year==r.year]
        if not choices or r!=max(choices,key=lambda o:o.report_year):
            raise ValueError('Series does not select latest held observation')
    spending = [Spending.model_validate(r) for r in data['spending']]
    if [r.year for r in spending] != list(range(2003,2024)):
        raise ValueError('EIA source coverage changed')
    for rows in (miles, spending):
        years = [r.year for r in rows]
        if not years or years != list(range(min(years),max(years)+1)):
            raise ValueError('Duplicate, missing or unordered years')
    receipts = [Receipt.model_validate(r) for r in data['receipts']]
    source_map = {s['id']:s for s in sources()}
    expected_observations = {(s['year'], s['id']) for s in source_map.values() if s['kind'] == 'ferc_pdf'}
    expected_observations |= {(s['year']-1, s['id']) for s in source_map.values() if s['kind'] == 'ferc_pdf' and s['year'] > 2010}
    if {(r.year, r.source_id) for r in observations} != expected_observations:
        raise ValueError('Missing annual or prior-year observation')
    if {r.year for r in miles} != {year for year, _ in expected_observations}:
        raise ValueError('Missing selected mileage year')
    if {r.id for r in receipts} != set(source_map) or len(receipts) != len(source_map):
        raise ValueError('Missing/duplicate source receipts')
    for r in receipts:
        if r.url != source_map[r.id]['url']:
            raise ValueError('Source receipt URL mismatch')
    if {r.source_id for r in observations} != {s['id'] for s in source_map.values() if s['kind']=='ferc_pdf'}:
        raise ValueError('Missing mileage source')
    for r in observations:
        if source_map[r.source_id]['year'] != r.report_year:
            raise ValueError('Mileage year/source mismatch')


def evidence_leads(reports: list[dict]) -> list[dict]:
    """Literal search of already page-cited excerpts, not new finding inference."""
    leads = []
    for report in reports:
        ev = report.get('topic_evidence') or {}
        for excerpt in ev.get('excerpts',[]):
            if re.search(r'\b(transmission|substation|reconductoring)\b', excerpt['quote'],re.I):
                leads.append({'id':report['id'], 'company':report['company'], 'docket':report['docket'], 'collection':report['collection'], 'doc_type':report.get('doc_type'), 'issued_date':report['issued_date'], 'quote':excerpt['quote'], 'pdf_page':excerpt['pdf_page'], 'source_url':ev['source_url'], 'captured_at':ev['captured_at']})
    return leads


def opportunities(reports: list[dict]) -> list[dict]:
    """Inventory research questions against existing cited passages, not descriptors."""
    specs = [
        ('Who pays for large loads?', r'large.load|cost allocation|collateral|minimum demand',
         'Now available: a VA/SC timeline of collateral, minimum-demand, contract and allocation terms, with separate proposal and adoption evidence.'),
        ('What enters the asset base?', r'capitaliz|construction work|plant in service|AFUDC',
         'Link plant-accounting passages to cited amounts. Add account, period and proposed/adopted status before comparing dollars.'),
        ('What did reliability spending deliver?', r'reliability|outage|storm|resilien',
         'Compare stated projects and recommendations with later implementation reports. Add official reliability metrics before judging outcomes.'),
        ('How are fuel costs passed through?', r'fuel cost|fuel factor|hedg|purchased power',
         'Build utility timelines of fuel factors, true-ups and hedging evidence. Obtain matching final orders and billing periods before calculating customer effects.'),
    ]
    result = []
    for title, pattern, next_step in specs:
        ids, count = set(), 0
        for report in reports:
            for e in (report.get('topic_evidence') or {}).get('excerpts',[]):
                if re.search(pattern,e['quote'],re.I):
                    ids.add(report['id']); count += 1
        result.append({'title':title,'pattern':pattern,'documents':len(ids),'passages':count,'document_ids':sorted(ids),'next_step':next_step})
    return result


def bake(out: Path, reports: list[dict]) -> None:
    path = config.TRANSMISSION_DIR / 'series.json'
    if not path.exists():
        return
    data = json.loads(path.read_text())
    validate_series(data)
    data['sources'] = sources()
    data['evidence'] = evidence_leads(reports)
    data['opportunities'] = opportunities(reports)
    data['corpus_documents'] = len(reports)
    out.mkdir(parents=True, exist_ok=True)
    from pipeline.transmission_accounts import bake as bake_accounts
    data['plant_additions'] = bake_accounts(out)
    # Keep long table receipts in the canonical input, not the first-paint payload.
    for row in data['miles']:
        row.pop('table_text')
    for row in data['observations']:
        row.pop('table_text')
    out.mkdir(parents=True,exist_ok=True)
    (out/'transmission.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    spending = {r['year']:r for r in data['spending']}
    urls = {s['id']:s['url'] for s in data['sources']}
    with (out/'transmission.csv').open('w',newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['year',*BANDS,'total_miles','approx_capex_billion_2023_usd','miles_source','report_year','pdf_page','capex_source','capex_method','form1_additions_nominal_usd','form1_respondents','form1_missing_totals','form1_source'])
        accounts = {r['year']:r for r in data['plant_additions']['years']}
        for r in data['miles']:
            a = accounts.get(r['year'],{})
            w.writerow([r['year'],*[r['bands'].get(b,'') for b in BANDS],r['total'],spending.get(r['year'],{}).get('billion_2023_usd',''),urls[r['source_id']],r['report_year'],r['pdf_page'],urls['eia-capex'] if r['year'] in spending else '', 'SVG digitization; approximate' if r['year'] in spending else 'Not available',a.get('total_usd',''),a.get('respondents',''),a.get('missing_totals',''),data['plant_additions']['source_url'] if a else ''])
    log.info('Baked transmission series and %d cited reading leads',len(data['evidence']))


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['refresh','validate','discover'])
    p.add_argument('--force',action='store_true')
    p.add_argument('--live',action='store_true')
    p.add_argument('--snapshot',type=Path)
    args=p.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    if args.command=='refresh':
        refresh(args.force)
    elif args.command=='validate':
        if args.live:
            refresh(force=True,verify=True)
        else:
            validate_series(json.loads((config.TRANSMISSION_DIR/'series.json').read_text()))
            log.info('Transmission schema, source and arithmetic checks passed')
    else:
        if not args.snapshot:
            p.error('discover requires --snapshot: save the official index in a real browser')
        soup=BeautifulSoup(args.snapshot.read_text(),'html.parser')
        candidates=[]
        for a in soup.find_all('a',href=True):
            m=re.search(r'Energy Infrastructure Update for December (20\d\d)',a.get_text(' ',strip=True))
            if m:
                candidates.append({'year':int(m[1]),'url':official(urljoin(config.TRANSMISSION_INDEX,a['href']))})
        if not candidates:
            raise ValueError('No annual links found; challenge pages are not snapshots')
        (config.TRANSMISSION_DIR/'candidates.json').write_text(json.dumps(candidates,indent=2)+'\n')
        log.info('Discovered %d annual links; review/resolve media pages before changing sources.json',len(candidates))


if __name__=='__main__':
    main()
