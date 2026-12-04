"""Exhaustive, resumable JSON-API comparison of the held Form 1 transmission facts.

python -m pipeline.transmission_verify [--force]
Pages are cached by dataset vintage + query; --force downloads every page again.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
import json
import threading
import time

import requests
from pipeline import config
from pipeline import transmission_accounts as a


def canonical(filings: list[a.Filing]) -> list[dict]:
    return [f.model_dump(mode='json') for f in sorted(filings, key=lambda f:(f.year,f.cid,f.report_id))]


def fingerprint(filings: list[a.Filing]) -> str:
    return a.digest(json.dumps(canonical(filings),sort_keys=True,separators=(',',':')).encode())


def normalize(row: dict) -> dict:
    result = {}
    for key,value in row.items():
        if value is None:
            result[key] = None
        elif key in {'Accepted_Timestamp','Period_Start','Period_End','Period_Instant'}:
            result[key] = datetime.fromisoformat(value.replace('Z','+00:00')).isoformat().replace('+00:00','Z')
        elif key in {'Fact_Value','Fact_Numerical_Value','Tree_Sequence','Tree_Depth','Reln_Order','Fiscal_Year','Report_Year'}:
            result[key] = str(Decimal(str(value)).normalize())
        elif key == 'Properties':
            result[key] = json.dumps(json.loads(value),sort_keys=True,separators=(',',':'))
        else:
            result[key] = str(value)
    return result


def compare_rows(export: list[dict], api: list[dict]) -> None:
    def indexed(rows):
        result = {}
        for raw in rows:
            row = normalize(raw)
            key = tuple(row[k] for k in ('CID','Fiscal_Year','Report_Id','Element_Local_Name'))
            if key in result:
                raise ValueError('Duplicate API/export identity; pagination is not complete')
            result[key] = row
        return result
    left,right = indexed(export),indexed(api)
    if left.keys() != right.keys():
        raise ValueError('API/export identities differ: missing or extra facts')
    for key in left:
        if left[key] != right[key]:
            fields = [k for k in set(left[key])|set(right[key]) if left[key].get(k)!=right[key].get(k)]
            raise ValueError(f'API/export mismatch {key}: {fields}')


def verify(force: bool = False) -> None:
    path = config.TRANSMISSION_DIR/'plant_additions.json'
    snapshot = json.loads(path.read_text())
    held = a.validate_snapshot(snapshot)
    receipt = snapshot['receipt']
    original = config.TRANSMISSION_CACHE/'accounts'/receipt['export_sha256']
    if not original.exists():
        raise ValueError('Canonical export is not cached. Run pipeline.transmission_accounts refresh --force, review the diff, then verify again.')
    raw = original.read_bytes()
    if a.digest(raw) != receipt['export_sha256']:
        raise ValueError('Canonical export hash mismatch')
    export = a.read_export(raw,receipt['columns'])
    if canonical(a.parse_facts(export)) != canonical(held):
        raise ValueError('Cached export differs from the canonical snapshot; refresh first')
    session = requests.Session()
    session.headers.update({'User-Agent':config.USER_AGENT,'Origin':'https://data.ferc.gov','Referer':config.PLANT_PAGE})
    stamp = a.metadata(a.request(session,config.PLANT_PAGE))['metadata']['data_last_updated']
    if stamp != receipt['source_updated_at']:
        raise ValueError('Dataset vintage changed; refresh Form 1 before verifying')
    cache = config.TRANSMISSION_CACHE/'api-pages'
    cache.mkdir(parents=True,exist_ok=True)
    rows,pages = [],[]
    pace = threading.Lock()
    last_request = [0.0]

    class PacedSession(requests.Session):
        def request(self, *args, **kwargs):
            # Allow slow responses to overlap without increasing the host's
            # request-start rate. Each worker owns its session and page paths.
            with pace:
                time.sleep(max(0,config.REQUEST_DELAY_SECONDS-(time.monotonic()-last_request[0])))
                last_request[0] = time.monotonic()
            return super().request(*args, **kwargs)

    def page_at(offset: int) -> tuple[list[dict], dict]:
        query = {'startRow':offset,'endRow':offset+100,'columns':receipt['columns'],'castData':[],
                 'search':'','filterModel':receipt['filter'],
                 'sortModel':[{'colId':column,'sort':'asc'} for column in
                              ('Fiscal_Year','CID','Report_Id','Element_Local_Name')]}
        key = a.digest(json.dumps([stamp,query],sort_keys=True).encode())
        pointer = cache/(key+'.json')
        if pointer.exists() and not force:
            sha = json.loads(pointer.read_text())['sha256']
            raw = (cache/sha).read_bytes()
            if a.digest(raw) != sha:
                raise ValueError('Cached API page hash mismatch')
        else:
            with PacedSession() as worker:
                worker.headers.update(session.headers)
                raw = a.request(worker,config.PLANT_ENDPOINT,query)
            sha = a.digest(raw)
            (cache/sha).write_bytes(raw)
            pointer.write_text(json.dumps({'sha256':sha}))
        page = json.loads(raw,parse_float=Decimal)
        if int(page['totalCount']) != receipt['row_count'] or len(page['rowData']) != min(100,receipt['row_count']-offset):
            raise ValueError(f'API page count changed at offset {offset}')
        return page['rowData'],{'offset':offset,'rows':len(page['rowData']),'sha256':sha}

    # Ordered map preserves the manifest; cached pages resume without network.
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = [pool.submit(page_at,offset) for offset in range(0,receipt['row_count'],100)]
        try:
            for job in jobs:
                facts,page = job.result()
                rows.extend(facts); pages.append(page)
                if page['offset']%1000==0:
                    print(f'Captured for comparison: {len(rows)}/{receipt["row_count"]} facts',flush=True)
        except BaseException:
            for job in jobs:
                job.cancel()
            raise
    if a.metadata(a.request(session,config.PLANT_PAGE))['metadata']['data_last_updated'] != stamp:
        raise ValueError('Dataset changed during pagination')
    compare_rows(export,rows)
    identity = lambda r:tuple(str(r[k]) for k in ('CID','Fiscal_Year','Report_Id','Element_Local_Name'))
    original_values = {identity(r):r['Fact_Value'] for r in export}
    formatting_differences = sum(original_values[identity(r)] != r['Fact_Value'] for r in rows)
    latest = a.latest_filings(held)
    report = {'version':1,'validated_at':datetime.now(timezone.utc).isoformat(),
              'endpoint':config.PLANT_ENDPOINT,'source_updated_at':stamp,
              'snapshot_sha256':fingerprint(held),'export_sha256':receipt['export_sha256'],
              'facts_compared':len(rows),'columns_compared':receipt['columns'],'pages':pages,
              'sort_columns':['Fiscal_Year','CID','Report_Id','Element_Local_Name'],
              'numeric_text_formatting_differences':formatting_differences,
              'normalization':'Exact Decimal equality for numeric fields (including Fact_Value); UTC timestamps; JSON object key order. No rounding or tolerance.',
              'filings':len(held),'selected_utility_years':len(latest),
              'superseded_matching_filings':len(held)-len(latest),
              'nil_facts':sum(v is None for f in held for v in f.additions_usd.values()),
              'annual_checks':a.summarize(held),
              'scope':'All held dataset-44 transmission-addition facts, all columns, all matching filing versions. Not all Form 1 schedules.',
              'limitations':['Latest matching filing, not a full submission inventory: a newer filing without any matching facts cannot be detected.',
                             'Publisher reconciliation differences are disclosed, not corrected. Public dataset omits footnotes.',
                             'Historical VFP-to-XBRL conversion and 2025 energy-storage account changes require comparability review.']}
    target = config.TRANSMISSION_DIR/'form1_validation.json'
    tmp = target.with_suffix('.tmp')
    tmp.write_text(json.dumps(report,indent=2)+'\n'); tmp.replace(target)
    with (config.TRANSMISSION_DIR/'ingest_log.jsonl').open('a') as stream:
        stream.write(json.dumps({'timestamp':report['validated_at'],'doc_id':'ferc-api-validation',
                    'status':'recovered','facts_compared':len(rows),'url':config.PLANT_ENDPOINT,
                    'reason':'All identities and columns match; validation bound to the current canonical snapshot.'})+'\n')
    print(f'PASS: all {len(rows)} facts and {len(receipt["columns"])} columns match the JSON API',flush=True)


def validate_report(snapshot: dict, report: dict) -> None:
    filings = a.validate_snapshot(snapshot)
    pages = report['pages']
    count = snapshot['receipt']['row_count']
    if (report['version'] != 1 or report['endpoint'] != config.PLANT_ENDPOINT
        or report['sort_columns'] != ['Fiscal_Year','CID','Report_Id','Element_Local_Name']
        or report['columns_compared'] != snapshot['receipt']['columns']
        or [p['offset'] for p in pages] != list(range(0,count,100))
        or any(p['rows'] != min(100,count-p['offset']) for p in pages)
        or report['snapshot_sha256'] != fingerprint(filings)
        or report['export_sha256'] != snapshot['receipt']['export_sha256']
        or report['source_updated_at'] != snapshot['receipt']['source_updated_at']
        or report['facts_compared'] != snapshot['receipt']['row_count']
        or report['annual_checks'] != a.summarize(filings)):
        raise ValueError('Form 1 API validation is stale; rerun pipeline.transmission_verify')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force',action='store_true')
    try:
        verify(parser.parse_args().force)
    except Exception as exc:
        with (config.TRANSMISSION_DIR/'ingest_log.jsonl').open('a') as stream:
            stream.write(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'doc_id':'ferc-api-validation',
                         'status':'failed','error':str(exc),'url':config.PLANT_ENDPOINT,
                         'next_steps':'Resume cached pages; refresh snapshot if dataset vintage changed.'})+'\n')
        raise
