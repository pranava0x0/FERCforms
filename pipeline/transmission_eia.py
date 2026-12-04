"""Numeric EIA GDP-deflator capture; no financial values are digitized from charts."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
from typing import Optional
import time

import requests
from pipeline import config

ENDPOINT = 'https://api.eia.gov/v2/steo/data/'
SERIES = 'GDPDIUS'
UNIT = 'Index, 2017 = 100'
BASE_YEAR = 2023


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def query(frequency: str, start: int, end: int) -> dict:
    return {'frequency':frequency,'data[0]':'value','facets[seriesId][]':SERIES,
            'start':str(start) + ('-Q1' if frequency=='quarterly' else ''),
            'end':str(end) + ('-Q4' if frequency=='quarterly' else ''),
            'sort[0][column]':'period','sort[0][direction]':'asc','length':5000}


def fetch(params: dict) -> dict:
    # Never persist EIA's top-level `request`: it echoes the API key.
    for attempt in range(3):
        time.sleep(config.REQUEST_DELAY_SECONDS)
        try:
            with requests.get(ENDPOINT,params={**params,'api_key':os.environ.get('EIA_API_KEY','DEMO_KEY')},
                              headers={'User-Agent':config.USER_AGENT},timeout=60,allow_redirects=False,stream=True) as response:
                if response.status_code == 429 or response.status_code >= 500:
                    time.sleep(config.BACKOFF_BASE_SECONDS*2**attempt)
                    continue
                if response.status_code != 200:
                    raise ValueError(f'EIA API returned HTTP {response.status_code}; request URL suppressed')
                chunks,size,started = [],0,time.monotonic()
                for chunk in response.iter_content(65536):
                    size += len(chunk)
                    if size>2_000_000 or time.monotonic()-started>90:
                        raise ValueError('EIA response exceeds byte/time limit')
                    chunks.append(chunk)
                try:
                    return json.loads(b''.join(chunks))['response']
                except (ValueError,KeyError):
                    raise ValueError('Malformed EIA response; raw response suppressed') from None
        except requests.RequestException:
            if attempt < 2:
                continue
            raise ValueError('EIA API connection failed; key-bearing request URL suppressed') from None
    raise ValueError('EIA retry budget exhausted')


def validate(data: dict) -> dict[int, Decimal]:
    if data['version'] != 1 or data['endpoint'] != ENDPOINT or data['base_year'] != BASE_YEAR:
        raise ValueError('Wrong EIA provenance or base year')
    start,end = data['start_year'],data['end_year']
    if not 1974 <= start <= BASE_YEAR <= end < datetime.now(timezone.utc).year:
        raise ValueError('Deflator range missing base year or includes a current/future year')
    parsed = {}
    for frequency in ('annual','quarterly'):
        capture = data[frequency]
        response = capture['response']
        if capture['query'] != query(frequency,start,end) or capture['sha256'] != digest(response):
            raise ValueError('EIA query or response hash mismatch')
        rows = response['data']
        periods = [str(y) if frequency=='annual' else f'{y}-Q{q}'
                   for y in range(start,end+1) for q in ([1] if frequency=='annual' else range(1,5))]
        if response['frequency'] != frequency or int(response['total']) != len(periods) or [r['period'] for r in rows] != periods:
            raise ValueError('EIA periods missing, duplicated or unordered')
        values = {}
        for row in rows:
            if row['seriesId'] != SERIES or row['unit'] != UNIT:
                raise ValueError('EIA series or units changed')
            value = Decimal(str(row['value']))
            if not value.is_finite() or value <= 0:
                raise ValueError('Invalid EIA deflator value')
            values[row['period']] = value
        parsed[frequency] = values
    for year,value in parsed['annual'].items():
        mean = sum(parsed['quarterly'][f'{year}-Q{q}'] for q in range(1,5))/4
        if abs(mean-value)>Decimal('0.000001'):
            raise ValueError(f'EIA annual/quarterly mean differs in {year}')
    return {int(y):v for y,v in parsed['annual'].items()}


def adjusted(annual: list[dict], out: Optional[Path] = None) -> dict:
    data = json.loads((config.TRANSMISSION_DIR/'eia_deflator.json').read_text())
    values = validate(data)
    if out is not None:
        (out/'eia_deflator.json').write_text(json.dumps(data,indent=2)+'\n')
    rows = []
    for row in annual:
        year = row['year']
        if year not in values:
            raise ValueError('EIA deflator does not cover all Form 1 years')
        value = Decimal(row['total_usd'])*values[BASE_YEAR]/values[year] if row['respondents'] else None
        rows.append({'year':year,'deflator':str(values[year]),
                     'billion_2023_usd':float(value/Decimal(10**9)) if value is not None else None,
                     'additions_2023_usd':str(value.quantize(Decimal('0.01'))) if value is not None else None})
    return {'endpoint':ENDPOINT,'series':SERIES,'unit':UNIT,'base_year':BASE_YEAR,
            'captured_at':data['captured_at'],'annual_response_sha256':data['annual']['sha256'],
            'quarterly_response_sha256':data['quarterly']['sha256'],
            'method':'Derived Form 1 additions × GDPDIUS(2023) / GDPDIUS(year); not EIA’s published transmission-spending series.',
            'years':rows}


def refresh(force: bool = False, live: bool = False) -> None:
    target = config.TRANSMISSION_DIR/'eia_deflator.json'
    if target.exists() and not (force or live):
        validate(json.loads(target.read_text()))
        return
    filings = json.loads((config.TRANSMISSION_DIR/'plant_additions.json').read_text())['filings']
    start,end = min(f['year'] for f in filings),max(f['year'] for f in filings)
    data = {'version':1,'endpoint':ENDPOINT,'base_year':BASE_YEAR,'start_year':start,'end_year':end,
            'captured_at':datetime.now(timezone.utc).isoformat()}
    for frequency in ('annual','quarterly'):
        params = query(frequency,start,end)
        response = fetch(params)
        data[frequency] = {'query':params,'response':response,'sha256':digest(response)}
    validate(data)
    # Archive sanitized response snapshots before publication, including revisions.
    cache = config.TRANSMISSION_CACHE/'eia'
    cache.mkdir(parents=True,exist_ok=True)
    (cache/digest(data)).write_text(json.dumps(data,indent=2)+'\n')
    if live:
        old = json.loads(target.read_text())
        validate(old)
        if any(old[f]['response']['data'] != data[f]['response']['data'] for f in ('annual','quarterly')):
            raise ValueError('EIA values revised; refresh --force and review before publication')
    else:
        tmp = target.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2)+'\n'); tmp.replace(target)
    print(f'EIA: {end-start+1} annual values reconciled against {(end-start+1)*4} quarters')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['refresh','validate'])
    p.add_argument('--force',action='store_true')
    p.add_argument('--live',action='store_true')
    args = p.parse_args()
    try:
        if args.command=='validate' and not args.live:
            validate(json.loads((config.TRANSMISSION_DIR/'eia_deflator.json').read_text()))
        else:
            refresh(args.force,args.live)
    except Exception as exc:
        with (config.TRANSMISSION_DIR/'ingest_log.jsonl').open('a') as stream:
            stream.write(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'doc_id':'eia-gdpdius',
                                    'status':'failed','error':str(exc),'url':ENDPOINT,
                                    'next_steps':'Inspect numeric API response; retain last published snapshot.'})+'\n')
        raise
