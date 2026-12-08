"""Capture provider response bytes, with resumable, atomic per-instrument archives."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import threading
import time
from zipfile import ZipFile, ZIP_DEFLATED

import requests

START, END = '20140101', '20261207'
LOCAL = threading.local()
FIELDS = {
    'fund_daily': 'ts_code,trade_date,pre_close,open,high,low,close,vol,amount',
    'fund_adj': 'ts_code,trade_date,adj_factor',
    'etf_limit': 'ts_code,trade_date,up_limit,down_limit',
    'etf_basic': 'ts_code,cname,csname,list_date,list_status,exchange',
    'fund_basic': 'ts_code,name,list_date,delist_date,status',
    'fund_div': 'ts_code,ann_date,imp_anndate,div_proc,base_date,record_date,ex_date,pay_date,div_cash,base_unit',
    'trade_cal': 'exchange,cal_date,is_open,pretrade_date',
}


def capture_page(archive, manifest, api, params, token):
    if not hasattr(LOCAL, 'session'):
        LOCAL.session = requests.Session()
    fields = FIELDS[api].split(',')
    attempts = []
    for i in range(8):
        try:
            response = LOCAL.session.post('https://api.tushare.pro', json=dict(api_name=api,
                params=params, fields=FIELDS[api], token=token), timeout=(10, 45))
            response.raise_for_status()
            raw = response.content
            doc = json.loads(raw)
            if doc['code']:
                raise ValueError(f"provider code {doc['code']}")
            if doc['data']['fields'] != fields:
                raise RuntimeError(f'{api} schema mismatch')
            if token.encode() in raw:
                raise RuntimeError('credential in provider response')
            break
        except (ValueError, requests.RequestException) as exc:
            attempts.append({'attempt': i+1, 'error': type(exc).__name__})
            if i == 7:
                raise RuntimeError(f'{api} retries exhausted: {params}') from None
            time.sleep(min(65, 2 ** i))
    name = f'{api}-{len(manifest)}.json'
    archive.writestr(name, raw)
    items = doc['data']['items']
    manifest.append(dict(member=name, source_ref='https://api.tushare.pro/'+api, api=api,
        params=params, fields=fields, fetched_at=datetime.now(timezone.utc).isoformat(),
        sha256=sha256(raw).hexdigest(), bytes=len(raw), rows=len(items), attempts=attempts))
    return [dict(zip(fields, row, strict=True)) for row in items]


def read_pages(path):
    with ZipFile(path) as archive:
        for page in json.loads(archive.read('pages.json')):
            raw = archive.read(page['member'])
            if len(raw) != page['bytes'] or sha256(raw).hexdigest() != page['sha256']:
                raise ValueError('response changed')
            data = json.loads(raw)['data']
            yield page, [dict(zip(data['fields'], r, strict=True)) for r in data['items']]


def directory(path):
    rows = []
    funds = {}
    for page, values in read_pages(path):
        if page['api'] == 'fund_basic':
            funds.update({r['ts_code']: r for r in values})
        if page['api'] == 'etf_basic':
            for row in values:
                name = (row['cname'] or '') + ' ' + (row['csname'] or '')
                if re.search('交易型开放式|交易型开放指数|ETF', name, re.I) and not re.search('联接|连接', name):
                    rows.append(row)
    for row in rows:
        fund = funds.get(row['ts_code'])
        if fund and fund['status'] != row['list_status']:
            raise ValueError('conflicting listing status')
        row['delist_date'] = fund['delist_date'] if fund else None
    if (len(set(r['ts_code'] for r in rows)), len(rows), sum(r['list_status']=='D' for r in rows)) != (1878,1878,131):
        raise ValueError('directory differs from approved vintage')
    return rows


def capture(root, workers, token):
    root.mkdir(parents=True, exist_ok=True)
    def build(name, collect):
        dest = root / (name+'.zip')
        if dest.exists():
            return
        tmp = dest.with_suffix('.partial')
        with ZipFile(tmp, 'w', ZIP_DEFLATED, compresslevel=3) as archive:
            pages = []
            collect(lambda api, params: capture_page(archive, pages, api, params, token))
            archive.writestr('pages.json', json.dumps(pages, ensure_ascii=False))
        tmp.replace(dest)

    def master(get):
        for status in ('L','D'):
            get('etf_basic', dict(list_status=status))
            get('fund_basic', dict(market='E', status=status))
        for exchange in ('SSE','SZSE'):
            get('trade_cal', dict(exchange=exchange, start_date=START, end_date=END, is_open='1'))
    build('master', master)
    members = directory(root/'master.zip')

    def instrument(member):
        code = member['ts_code']
        def collect(get):
            for api, start, cap in [('fund_daily',START,2000), ('fund_adj',START,2000), ('etf_limit','20200101',2000)]:
                end = END
                while start <= end:
                    rows = get(api, dict(ts_code=code, start_date=start, end_date=end))
                    days = {r['trade_date'] for r in rows}
                    if (len(days) != len(rows) or any(r['ts_code'] != code for r in rows)
                            or any(not start <= d <= end for d in days)):
                        raise ValueError(f'{api} inconsistent page {code}')
                    if len(rows) < cap:
                        break
                    end = (datetime.strptime(min(days), '%Y%m%d')-timedelta(days=1)).strftime('%Y%m%d')
            events = get('fund_div', dict(ts_code=code))
            if len(events) >= 2000 or any(r['ts_code'] != code for r in events):
                raise ValueError(f'inconsistent events for {code}')
        build(code, collect)
    with ThreadPoolExecutor(workers) as pool:
        for index, _ in enumerate(pool.map(instrument, members), 1):
            if index % 100 == 0:
                print(index, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--workers', type=int, choices=range(1,9), default=4)
    args = parser.parse_args()
    credential = os.environ.get('TUSHARE_TOKEN') or Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8-sig').strip()
    if not credential:
        raise ValueError('missing configured provider credential')
    capture(args.root, args.workers, credential)

