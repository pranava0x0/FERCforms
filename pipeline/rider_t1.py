"""Reproduce one reviewed Rider T1 allocation workpaper; never infer tariff bills.

python -m pipeline.rider_t1 [--live]
The format-specific parser covers physical page 10 of the August 11, 2026 filing.
Changed bytes/layout or arithmetic outside displayed precision stop publication.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import json
import logging
from pathlib import Path
import re

import fitz
import requests

from pipeline import config
from pipeline.caseprep import Receipt
from pipeline.discover_ca import digest, download, write_json
from pipeline.discover_state_portals import validate
from pipeline.publication import publishable_reports
from pipeline.sources import load_seed

log = logging.getLogger(__name__)
REPORT_ID = '2026-08-11_dominion-energy-virginia_va-pur-2026-00056-rider-t1-workpapers'
SEED = 'va_scc_followthrough.json'
LABELS = ['RES', 'GS-1', 'GS-2', 'GS-3', 'GS-4', 'CHURCH', 'OD LIGHT']
SCOPE = ('Filed forecast revenue-requirement allocation for twelve months ended August 31, 2027. '
         'Not actual plant additions, a project cost study, data-center-specific load, '
         'the incremental Rider T1 tariff, or a current bill calculation.')
INTEGER = r'(?:\d{1,3}(?:,\d{3})+|\d+)'
ROW = re.compile(rf'([A-G])\.\s+(.+?)\s+\$({INTEGER})\s+(0\.\d{{8}})\s+\$({INTEGER})\s+({INTEGER})\s+\$(\.\d{{8}})')
TOTAL = re.compile(rf'(1\.\d{{8}})\s+\$({INTEGER})\s+({INTEGER})')


def number(value: str) -> Decimal:
    return Decimal(value.replace(',', ''))


def parse_table(text: str) -> dict:
    """Require the reviewed header, seven ordered classes, totals and precision."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    joined = ' '.join(lines)
    anchors = ['VIRGINIA ELECTRIC AND POWER COMPANY', '260820018',
               'ALLOCATION OF VIRGINIA JURISDICTIONAL REVENUE REQUIREMENT TO THE CUSTOMER CLASSES AND',
               'CALCULATION OF A 4 RATE ADJUSTMENT CLAUSE CUSTOMER CLASS RECOVERY FACTORS',
               '08/31/2027', 'FORECAST KWH']
    if any(a not in joined for a in anchors):
        raise ValueError('Unrecognized workpaper header or period')
    starts = [i for i, line in enumerate(lines) if re.match(r'^[A-Z]\.', line)]
    if not starts or len(lines[starts[0]:]) != 8:
        raise ValueError('Expected exactly seven classes and one total')
    rows = []
    for i, line in enumerate(lines[starts[0]:-1]):
        match = ROW.fullmatch(line)
        if not match or match[1] != chr(65+i) or match[2] != LABELS[i]:
            raise ValueError('Unrecognized or reordered class row')
        total, factor, allocation, kwh, rate = map(number, match.groups()[2:])
        if not all(v > 0 for v in (total, factor, allocation, kwh, rate)):
            raise ValueError('Nonpositive workpaper value')
        if abs(allocation-total*factor) > total*Decimal('0.000000005')+Decimal('0.5'):
            raise ValueError('Allocation differs beyond displayed factor/dollar precision')
        if abs(rate-allocation/kwh) > Decimal('0.000000005'):
            raise ValueError('Recovery factor differs beyond displayed precision')
        rows.append(dict(customer_class=match[2], jurisdictional_revenue_requirement_usd=str(total),
                         allocation_factor=str(factor), allocated_revenue_usd=str(allocation),
                         forecast_kwh=str(kwh), recovery_factor_usd_per_kwh=str(rate)))
    match = TOTAL.fullmatch(lines[-1])
    if not match:
        raise ValueError('Missing or malformed printed totals')
    factor, dollars, kwh = map(number, match.groups())
    if factor != 1 or any(Decimal(r['jurisdictional_revenue_requirement_usd']) != dollars for r in rows):
        raise ValueError('Inconsistent jurisdictional total')
    deltas = {key:sum(Decimal(r[key]) for r in rows)-value for key,value in
              [('allocation_factor',factor),('allocated_revenue_usd',dollars),('forecast_kwh',kwh)]}
    limits = {'allocation_factor':Decimal('0.00000004'), 'allocated_revenue_usd':Decimal('4'), 'forecast_kwh':Decimal('4')}
    if any(abs(value)>limits[key] for key,value in deltas.items()):
        raise ValueError('Class sums differ beyond displayed rounding precision')
    return dict(rows=rows, printed_totals=dict(allocation_factor=str(factor),allocated_revenue_usd=str(dollars),forecast_kwh=str(kwh)),
                class_sum_minus_printed_total={k:format(v,'f') for k,v in deltas.items()},
                validation='Compatible with displayed rounding precision; printed differences retained, not corrected.')


def sources() -> list[tuple]:
    reports = {r.id:r for r in publishable_reports(config.PROCESSED_DIR)}
    receipts = [Receipt.model_validate(r) for r in json.loads((config.DATA_DIR/'case_document_receipts.json').read_text())]
    if len({r.report_id for r in receipts}) != len(receipts):
        raise ValueError('Duplicate source receipt')
    by_id = {r.report_id:r for r in receipts}
    result=[]
    for seed in load_seed(config.SEEDS_DIR/SEED):
        report, receipt = reports[seed.id], by_id[seed.id]
        validate('VA', receipt.source_url)
        if not receipt.pdf_sha256 or report.pdf_download_url != receipt.source_url or seed.pdf_url != receipt.source_url:
            raise ValueError('Source identity differs from reviewed receipt')
        result.append((report,receipt))
    if sum(r.id==REPORT_ID for r,_ in result)!=1:
        raise ValueError('Missing workpaper source')
    return result


def verify_pdf(path: Path, receipt: Receipt) -> None:
    if digest(path) != receipt.pdf_sha256:
        raise ValueError('Source hash changed; review required')
    with fitz.open(path) as pdf:
        if len(pdf) != receipt.page_count:
            raise ValueError('Source page count changed')


def verify_live(records: list[tuple]) -> None:
    """Sequential bounded checks; checkpoint failures and retain original bytes."""
    result={'checked_at':datetime.now(timezone.utc).isoformat(),'sources':[],'failures':[]}
    with requests.Session() as session:
        session.headers['User-Agent']=config.USER_AGENT
        for report, receipt in records:
            temp=config.RAW_DIR/'rider_t1'/f'{report.id}.live.pdf'
            event=dict(timestamp=datetime.now(timezone.utc).isoformat(),doc_id=report.id,url=receipt.source_url,scope='rider-t1-followthrough')
            try:
                download(session,receipt.source_url,temp,45_000_000,lambda u:validate('VA',u))
                verify_pdf(temp,receipt)
                dest=config.RAW_DIR/f'{report.id}.pdf'
                if not dest.exists():
                    temp.replace(dest)
                result['sources'].append(dict(report_id=report.id,source_url=receipt.source_url,sha256=receipt.pdf_sha256,status='matched'))
                event.update(status='matched',sha256=receipt.pdf_sha256)
            except (requests.RequestException,ValueError,OSError,RuntimeError) as exc:
                event.update(status='failed',error=str(exc))
                result['failures'].append(event.copy())
            finally:
                temp.unlink(missing_ok=True)
                event['next_steps']='Review changed source or retry inaccessible URL; previous published evidence retained.' if event['status']=='failed' else 'Pinned source verified; numerical and quotation checks follow.'
                with (config.DATA_DIR/'ingest_log.jsonl').open('a') as out:out.write(json.dumps(event)+'\n')
                with (config.DATA_DIR/'ingest_manifest.jsonl').open('a') as out:out.write(json.dumps(dict(scope=event['scope'],last_run=event['timestamp'],source=report.id,status=event['status'],stopping_point=event['next_steps']))+'\n')
                write_json(config.DATA_DIR/'sources'/'rider-t1-verification.json',result)
    if result['failures']:
        raise ValueError('Follow-through source checks failed; no new output published')


def build(records: list[tuple]) -> dict:
    report,receipt=next((r,c) for r,c in records if r.id==REPORT_ID)
    path=config.RAW_DIR/f'{report.id}.pdf'
    verify_pdf(path,receipt)
    if receipt.page_count!=16:
        raise ValueError('Unrecognized workpaper format')
    with fitz.open(path) as pdf:
        table=parse_table(pdf[9].get_text(sort=True))
    return dict(version=1,scope=SCOPE,report_id=report.id,source_url=receipt.source_url,
                pdf_sha256=receipt.pdf_sha256,captured_at=report.captured_at.isoformat(),pdf_page=10,
                filed_at=report.issued_date.isoformat(),forecast_period_end='2027-08-31',**table)


def render(data: dict) -> str:
    lines=['# Rider T1: reproduced allocation workpaper','',SCOPE,'',
           f"[Filed August 11, 2026 · physical PDF page 10]({data['source_url']}#page=10). Captured {data['captured_at']}; SHA-256 `{data['pdf_sha256']}`.",'',
           '| Customer class | Allocation factor | Allocated revenue ($) | Forecast sales (kWh) | Recovery factor ($/kWh) |',
           '| --- | ---: | ---: | ---: | ---: |']
    for r in data['rows']:
        lines.append('| '+ ' | '.join(r[k] for k in ['customer_class','allocation_factor','allocated_revenue_usd','forecast_kwh','recovery_factor_usd_per_kwh'])+' |')
    lines.extend(['',f"Printed totals: {data['printed_totals']['allocated_revenue_usd']} dollars; {data['printed_totals']['forecast_kwh']} forecast kWh; allocation factor {data['printed_totals']['allocation_factor']}.",'',
                  'Class sums minus printed totals: '+', '.join(f'{k}: {v}' for k,v in data['class_sum_minus_printed_total'].items())+'.',
                  data['validation'],'',
                  'The parser checks seven ordered classes, the exact period and structural headings, every row calculation and the printed totals. Factor and rate tolerances follow eight displayed decimal places; integer sums allow rounding of seven rows plus a total. This reproduces internal arithmetic, not the accuracy of forecasts or the legal sufficiency of cost allocation. Customer classes are not data-center classifications. The workpaper recovery factors differ from the incremental tariff charges; do not use them to calculate a bill.','',
                  '[Machine-readable values](data/rider_t1_allocation.json) · [Source context and refresh](rider-t1-followthrough.md) · [Large-load timeline](large-load.html)',''])
    return '\n'.join(lines)


def main() -> None:
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--live',action='store_true');args=ap.parse_args()
    logging.basicConfig(level=logging.INFO)
    records=sources()
    if args.live:verify_live(records)
    data=build(records)
    write_json(config.SITE_DATA_DIR/'rider_t1_allocation.json',data)
    (config.SITE_DATA_DIR.parent/'rider-t1-workpaper.md').write_text(render(data))
    log.info('Reproduced seven allocation classes; printed rounding differences retained')

if __name__=='__main__':main()
