"""Official Form 1 plant additions: deterministic public-dataset capture and checks."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from decimal import Decimal
import hashlib
import io
import json
import logging
import re
import time
import zipfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from typing import Optional

import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, ConfigDict, Field, model_validator
from pipeline import config

log = logging.getLogger(__name__)
SUFFIX = 'TransmissionPlantAdditions'
ACCOUNTS = {
    'Total': 'Total transmission plant additions',
    'LandAndLandRights': 'Land and land rights',
    'StructuresAndImprovements': 'Structures and improvements',
    'StationEquipment': 'Station equipment',
    'TowersAndFixtures': 'Towers and fixtures',
    'PolesAndFixtures': 'Poles and fixtures',
    'OverheadConductorsAndDevices': 'Overhead conductors and devices',
    'UndergroundConduit': 'Underground conduit',
    'UndergroundConductorsAndDevices': 'Underground conductors and devices',
    'RoadsAndTrails': 'Roads and trails',
    'AssetRetirementCostsForTransmissionPlant': 'Asset retirement costs',
    'ComputerHardware': 'Computer hardware',
    'ComputerSoftware': 'Computer software',
    'CommunicationEquipment': 'Communication equipment',
    'EnergyStorageEquipment': 'Energy storage equipment',
}


class Filing(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    year: int = Field(ge=2010, le=2100)
    cid: str = Field(pattern=r'^[CR]\d{6}$')
    company: str = Field(min_length=1)
    report_id: str = Field(pattern=r'^\d+$')
    accepted_at: datetime
    submission_type: str
    additions_usd: dict[str, Optional[Decimal]]
    footnoted_accounts: list[str]

    @model_validator(mode='after')
    def validate_accounts(self) -> 'Filing':
        if not self.additions_usd or set(self.additions_usd)-set(ACCOUNTS):
            raise ValueError('Unrecognized transmission account')
        if set(self.footnoted_accounts)-set(self.additions_usd):
            raise ValueError('Unknown footnoted account')
        if len(set(self.footnoted_accounts)) != len(self.footnoted_accounts):
            raise ValueError('Duplicate footnote indicator')
        for value in self.additions_usd.values():
            if value is not None and (not value.is_finite() or value*100 != (value*100).to_integral_value()):
                raise ValueError('Invalid monetary precision')
        if self.submission_type not in {'O','R'} or self.accepted_at.tzinfo is None:
            raise ValueError('Invalid filing vintage')
        return self


def parse_facts(rows: list[dict]) -> list[Filing]:
    groups = {}
    for row in rows:
        year = int(row['Fiscal_Year'])
        properties = json.loads(row['Properties'])
        expected = {'cid':row['CID'],'form_type':row['Form_Type'],'report_year':str(year),
                    'report_period':row['Report_Period'],'submission_type':row['Submission_Type']}
        if any(str(properties.get(k)) != v for k,v in expected.items()):
            raise ValueError('Filing properties disagree with fact identity')
        if year != int(row['Report_Year']) or (row['Form_Type'],row['Report_Period'],row['Fiscal_Period']) != ('1','Q4','Y'):
            raise ValueError('Not a current-year annual Form 1 observation')
        if (row['Dimension_Local_Name'],row['Member_Local_Name'],row['Unit_Local_Name']) != ('None','None','USD'):
            raise ValueError('Unexpected dimension or unit; cannot aggregate')
        if (row['Period_Start'],row['Period_End'],row['Period_Instant']) != (f'{year}-01-01T00:00:00Z',f'{year+1}-01-01T00:00:00Z',None):
            raise ValueError('Not a complete annual duration')
        element = row['Element_Local_Name']
        if not element.endswith(SUFFIX):
            raise ValueError('Export filter returned an unrelated account')
        account = element[:-len(SUFFIX)] or 'Total'
        value = Decimal(row['Fact_Value']) if row['Fact_Value'] is not None else None
        numeric = Decimal(row['Fact_Numerical_Value']) if row['Fact_Numerical_Value'] is not None else None
        if value != numeric:
            raise ValueError('Numeric and original fact values disagree')
        key = (year,row['CID'],row['Report_Id'])
        identity = {'year':year,'cid':row['CID'],'company':row['Entity_Name'],
                    'report_id':row['Report_Id'],'accepted_at':row['Accepted_Timestamp'],
                    'submission_type':row['Submission_Type']}
        group = groups.setdefault(key,{**identity,'additions_usd':{},'footnoted_accounts':[]})
        if any(group[k] != v for k,v in identity.items()) or account in group['additions_usd']:
            raise ValueError('Conflicting filing identity or duplicate fact')
        group['additions_usd'][account] = value
        if row['Has_Footnote'] not in {'Yes','No'}:
            raise ValueError('Unknown footnote indicator')
        if row['Has_Footnote'] == 'Yes':
            group['footnoted_accounts'].append(account)
    return [Filing.model_validate({**g,'additions_usd':dict(sorted(g['additions_usd'].items())),
                                  'footnoted_accounts':sorted(g['footnoted_accounts'])})
            for _,g in sorted(groups.items())]


def latest_filings(filings: list[Filing]) -> list[Filing]:
    if len({(f.year,f.cid,f.report_id) for f in filings}) != len(filings):
        raise ValueError('Duplicate filing identity')
    groups = defaultdict(list)
    for filing in filings:
        groups[(filing.year,filing.cid)].append(filing)
    selected = []
    for _, versions in sorted(groups.items()):
        stamp = max(f.accepted_at for f in versions)
        current = [f for f in versions if f.accepted_at == stamp]
        if len(current) != 1:
            raise ValueError('Tied latest filings require review')
        # Select a WHOLE filing. Never fill a missing revised fact from an older one.
        selected.append(current[0])
    return selected


def summarize(filings: list[Filing]) -> list[dict]:
    groups = defaultdict(list)
    for filing in latest_filings(filings):
        groups[filing.year].append(filing)
    result = []
    for year, filings in sorted(groups.items()):
        covered = [f for f in filings if f.additions_usd.get('Total') is not None]
        total = sum((f.additions_usd['Total'] for f in covered), Decimal(0))
        components = {key:sum((f.additions_usd.get(key) or Decimal(0) for f in covered),Decimal(0))
                      for key in ACCOUNTS if key != 'Total'}
        gaps = []
        for f in covered:
            difference = f.additions_usd['Total']-sum((v for k,v in f.additions_usd.items() if k!='Total' and v is not None),Decimal(0))
            if difference:
                gaps.append({'cid':f.cid,'company':f.company,'report_id':f.report_id,'difference_usd':str(difference)})
        result.append({'year':year,'total_usd':str(total),'billion_nominal_usd':float(total/Decimal(10**9)) if covered else None,
                       'respondents':len(covered),'missing_totals':len(filings)-len(covered),
                       'components_usd':{k:str(v) for k,v in components.items()},
                       'component_reporters':{k:sum(f.additions_usd.get(k) is not None for f in covered) for k in components},
                       'component_difference_usd':str(total-sum(components.values())), 'reconciliation_gaps':gaps})
    return result


def validate_snapshot(data: dict) -> list[Filing]:
    if set(data) != {'version','receipt','filings'} or data['version'] != 1:
        raise ValueError('Unexpected plant-additions schema')
    receipt = data['receipt']
    if receipt['source_url'] != config.PLANT_PAGE or receipt['endpoint'] != config.PLANT_ENDPOINT or receipt['dataset_id'] != 44:
        raise ValueError('Wrong dataset provenance')
    if receipt['filter'] != {'Element_Local_Name':{'filterType':'text','type':'endsWith','filter':SUFFIX}}:
        raise ValueError('Unexpected transmission filter')
    for key in ('export_sha256','metadata_sha256'):
        if not re.fullmatch('[a-f0-9]{64}',receipt[key]):
            raise ValueError('Invalid source hash')
    filings = [Filing.model_validate(f) for f in data['filings']]
    if sum(len(f.additions_usd) for f in filings) != receipt['row_count'] or not filings:
        raise ValueError('Fact count differs from capture receipt')
    latest_filings(filings)
    return filings


def explorer_data(filings: list[Filing]) -> tuple[dict, dict]:
    """Aggregate only paired account/total facts; never turn absence into zero."""
    selected = latest_filings(filings)
    annual = []
    for year in sorted({f.year for f in selected}):
        rows = [f for f in selected if f.year == year]
        covered = [f for f in rows if f.additions_usd.get('Total') is not None]
        accounts = {}
        for account in ACCOUNTS:
            paired = [f for f in covered if f.additions_usd.get(account) is not None]
            accounts[account] = {
                'additions_usd': str(sum((f.additions_usd[account] for f in paired), Decimal(0))) if paired else None,
                'matched_total_usd': str(sum((f.additions_usd['Total'] for f in paired), Decimal(0))) if paired else None,
                'reporters': len(paired),
            }
        annual.append({'year': year, 'total_reporters': len(covered),
                       'missing_totals': len(rows)-len(covered), 'accounts': accounts})
    by_cid = defaultdict(list)
    for f in selected:
        row = f.model_dump(mode='json')
        total = f.additions_usd.get('Total')
        row['component_difference_usd'] = str(total-sum((v for k,v in f.additions_usd.items() if k != 'Total' and v is not None), Decimal(0))) if total is not None else None
        by_cid[f.cid].append(row)
    utilities = [{'cid': cid, 'company': rows[-1]['company']} for cid, rows in sorted(by_cid.items())]
    return {'version': 1, 'accounts': ACCOUNTS, 'years': annual, 'utilities': utilities}, dict(by_cid)


def bake(out: Path) -> dict:
    data = json.loads((config.TRANSMISSION_DIR/'plant_additions.json').read_text())
    filings = validate_snapshot(data)
    from pipeline.transmission_verify import validate_report
    validation = json.loads((config.TRANSMISSION_DIR/'form1_validation.json').read_text())
    validate_report(data,validation)
    overview, utilities = explorer_data(filings)
    overview['source'] = {k: data['receipt'][k] for k in ('source_url', 'captured_at', 'source_updated_at', 'export_sha256')}
    overview['source']['validated_at'] = validation['validated_at']
    utility_bytes = (json.dumps(utilities, separators=(',', ':'))+'\n').encode()
    # The overview binds deferred detail to the same build, including across deployments.
    overview['utilities_sha256'] = digest(utility_bytes)
    (out/'transmission_utilities.json').write_bytes(utility_bytes)
    (out/'transmission_explorer.json').write_text(json.dumps(overview, separators=(',', ':'))+'\n')
    (out/'transmission_validation.json').write_text(json.dumps(validation,indent=2)+'\n')
    with (out/'transmission_accounts.csv').open('w',newline='') as stream:
        writer = csv.writer(stream,lineterminator='\n')
        writer.writerow(['year','cid','company','report_id','accepted_at','account','additions_nominal_usd','footnote_present','source'])
        for f in latest_filings(filings):
            for key,value in sorted(f.additions_usd.items()):
                company = "'"+f.company if f.company.startswith(('=','+','-','@')) else f.company
                writer.writerow([f.year,f.cid,company,f.report_id,f.accepted_at.isoformat(),ACCOUNTS[key],
                                 '' if value is None else str(value),key in f.footnoted_accounts,config.PLANT_PAGE])
    return {'source_url':config.PLANT_PAGE,'source_updated_at':data['receipt']['source_updated_at'],
            'captured_at':data['receipt']['captured_at'],'export_sha256':data['receipt']['export_sha256'],
            'measure':'Transmission plant additions; nominal USD; latest matching filing per CID/year',
            'accounts':ACCOUNTS,'years':summarize(filings), 'filings_held':len(filings),
            'validation':{k:validation[k] for k in ('validated_at','facts_compared','snapshot_sha256','scope','limitations')}}


def digest(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def request(session: requests.Session, url: str, payload: dict | None = None, form: bool = False) -> bytes:
    for attempt in range(3):
        time.sleep(config.REQUEST_DELAY_SECONDS)
        options = {'data' if form else 'json': payload} if payload is not None else {}
        with session.request('POST' if payload is not None else 'GET', url, **options,
                             timeout=90, allow_redirects=False, stream=True) as response:
            if response.status_code == 429 or response.status_code >= 500:
                time.sleep(config.BACKOFF_BASE_SECONDS * 2 ** attempt)
                continue
            if response.status_code == 400:
                raise ValueError(f'Dataset rejected query: {response.text[:500]}')
            response.raise_for_status()
            if response.is_redirect:
                raise ValueError('Dataset redirect requires review')
            parts, size, started = [], 0, time.monotonic()
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > 25_000_000 or time.monotonic()-started > 180:
                    raise ValueError('Dataset response exceeds byte/time limit')
                parts.append(chunk)
            return b''.join(parts)
    raise ValueError('Dataset request retry budget exhausted')


def metadata(content: bytes) -> dict:
    script = BeautifulSoup(content, 'html.parser').find('script', id='__NEXT_DATA__')
    if script is None:
        raise ValueError('Missing public dataset metadata')
    data = json.loads(script.string)['props']['pageProps']
    if data['datasetId'] != 44 or data['metadata']['data_set_security_level'] != 'Public':
        raise ValueError('Unexpected dataset identity/access')
    return data


def read_export(raw: bytes, columns: list[str]) -> list[dict]:
    """Read the portal's plain-value OOXML export without a new dependency.

    Reject formulas/shared-string layout changes. Dates use the portal's UTC
    export and Excel's 1899-12-30 epoch; preserve the exclusive period end.
    """
    ns = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    rows, row_number = [], 0
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if sum(i.file_size for i in archive.infolist()) > 150_000_000:
            raise ValueError('Uncompressed export exceeds 150 MB')
        if 'xl/sharedStrings.xml' in archive.namelist():
            raise ValueError('Export string layout changed')
        with archive.open('xl/worksheets/sheet1.xml') as stream:
            for _, element in ET.iterparse(stream, events=['end']):
                if element.tag != ns+'row':
                    continue
                row_number += 1
                if element.get('r') != str(row_number):
                    raise ValueError('Missing or duplicate export row')
                cells = element.findall(ns+'c')
                if any(c.find(ns+'f') is not None or c.get('t') not in (None,'n','str') for c in cells):
                    raise ValueError('Export columns/formulas changed')
                values, seen = [None]*len(columns), set()
                for cell in cells:
                    ref = re.fullmatch(r'([A-Z]+)(\d+)', cell.get('r',''))
                    if not ref:
                        raise ValueError('Invalid cell coordinate')
                    col = 0
                    for letter in ref[1]:
                        col = col*26 + ord(letter)-64
                    if not 1 <= col <= len(columns) or col in seen or ref[2] != element.get('r'):
                        raise ValueError('Duplicate/unexpected cell coordinate')
                    seen.add(col)
                    values[col-1] = cell.findtext(ns+'v')
                if not rows and element.get('r') == '1':
                    if values != columns:
                        raise ValueError('Export header changed')
                    element.clear()
                    continue
                row = dict(zip(columns, values))
                for name in ['Accepted_Timestamp','Period_Start','Period_End','Period_Instant']:
                    if row[name] is not None:
                        stamp = datetime(1899,12,30) + timedelta(seconds=round(float(row[name])*86400))
                        row[name] = stamp.isoformat()+'Z'
                rows.append(row)
                element.clear()
    if not rows:
        raise ValueError('Empty export')
    return rows


def capture(force: bool = False) -> tuple[list[dict], dict]:
    cache = config.TRANSMISSION_CACHE / 'accounts'
    cache.mkdir(parents=True, exist_ok=True)
    index = cache / 'snapshot.json'
    if index.exists() and not force:
        receipt = json.loads(index.read_text())
        raw = (cache / receipt['export_sha256']).read_bytes()
        if digest(raw) != receipt['export_sha256']:
            raise ValueError('Cached dataset export hash mismatch')
        rows = read_export(raw, receipt['columns'])
        if len(rows) != receipt['row_count']:
            raise ValueError('Cached dataset page count mismatch')
        return rows, receipt
    session = requests.Session()
    session.headers.update({'User-Agent': config.USER_AGENT, 'Origin': 'https://data.ferc.gov',
                            'Referer': config.PLANT_PAGE})
    raw_meta = request(session, config.PLANT_PAGE)
    info = metadata(raw_meta)
    columns = [r['column_name'] for r in info['format']]
    filters = {'Element_Local_Name': {'filterType': 'text', 'type': 'endsWith', 'filter': 'TransmissionPlantAdditions'}}
    receipt = {'source_url': config.PLANT_PAGE, 'endpoint': config.PLANT_ENDPOINT,
               'dataset_id': 44, 'source_updated_at': info['metadata']['data_last_updated'],
               'captured_at': date.today().isoformat(), 'metadata_sha256': digest(raw_meta),
               'filter': filters, 'columns': columns}
    (cache / digest(raw_meta)).write_bytes(raw_meta)
    query = {'startRow':0, 'endRow':20, 'columns':columns, 'castData':[], 'search':'',
             'filterModel':filters, 'sortModel':[{'colId':'Fiscal_Year','sort':'asc'},{'colId':'CID','sort':'asc'}]}
    count_data = json.loads(request(session, config.PLANT_ENDPOINT, query))
    export_query = {k: json.dumps(query[k]) for k in ('columns','filterModel','sortModel')}
    export_query.update({'search':'', 'timeZone':'UTC'})
    raw = request(session, config.PLANT_ENDPOINT+'export/?format=xlsx', export_query, form=True)
    rows = read_export(raw, columns)
    if len(rows) != int(count_data['totalCount']):
        raise ValueError('Export count differs from public grid count')
    lookup = {(r['CID'],r['Fiscal_Year'],r['Report_Id'],r['Element_Local_Name']):r for r in rows}
    for sample in count_data['rowData']:
        key = (sample['CID'],str(sample['Fiscal_Year']),sample['Report_Id'],sample['Element_Local_Name'])
        match = lookup.get(key)
        value = lambda v: Decimal(str(v)) if v is not None else None
        if match is None or value(match['Fact_Value']) != value(sample['Fact_Value']):
            raise ValueError('Export disagrees with public JSON sample')
        if datetime.fromisoformat(match['Accepted_Timestamp'].replace('Z','+00:00')) != datetime.fromisoformat(sample['Accepted_Timestamp'].replace('Z','+00:00')):
            raise ValueError('Export timestamp differs from public JSON sample')
    receipt['export_sha256'] = digest(raw)
    receipt['export_query'] = export_query
    (cache / digest(raw)).write_bytes(raw)
    if metadata(request(session, config.PLANT_PAGE))['metadata']['data_last_updated'] != receipt['source_updated_at']:
        raise ValueError('Dataset revision changed during capture')
    receipt['row_count'] = len(rows)
    index.write_text(json.dumps(receipt, indent=2) + '\n')
    return rows, receipt


def main() -> None:
    logging.basicConfig(level=logging.INFO, format='%(levelname)s %(message)s')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['capture','refresh','validate'])
    parser.add_argument('--force', action='store_true')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    try:
        path = config.TRANSMISSION_DIR/'plant_additions.json'
        if args.command == 'validate' and not args.live:
            data = json.loads(path.read_text())
        else:
            rows, receipt = capture(args.force or args.live)
            data = {'version':1,'receipt':receipt,'filings':[f.model_dump(mode='json') for f in parse_facts(rows)]}
        filings = validate_snapshot(data)
        if args.command == 'validate' and args.live:
            if data['filings'] != json.loads(path.read_text())['filings']:
                raise ValueError('Official facts changed; refresh and review before publication')
        elif args.command == 'refresh':
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
            temp.replace(path)
        log.info('%s: %d filings, %d selected utility-years',args.command,len(filings),len(latest_filings(filings)))
    except Exception as exc:
        with (config.TRANSMISSION_DIR / 'ingest_log.jsonl').open('a') as f:
            f.write(json.dumps({'timestamp': datetime.now(timezone.utc).isoformat(),
                                'doc_id': 'ferc-plant-44', 'status': 'failed', 'error': str(exc),
                                'url': config.PLANT_PAGE, 'next_steps': 'Review source; published data unchanged.'})+'\n')
        raise


if __name__ == '__main__':
    main()
