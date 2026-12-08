"""Resume an immutable Tushare SH/SZ stock capture, one transaction per ZIP."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from zipfile import ZIP_DEFLATED, ZipFile

import requests

from .etf_source_capture import START, END, read_pages
from .etf_source_freeze import put

DAILY = ('daily', 'adj_factor', 'stk_limit', 'daily_basic', 'suspend_d', 'stock_st')
FIELDS = {
    'daily': 'ts_code,trade_date,open,high,low,close,pre_close,vol,amount',
    'adj_factor': 'ts_code,trade_date,adj_factor',
    'stk_limit': 'ts_code,trade_date,pre_close,up_limit,down_limit',
    'daily_basic': 'ts_code,trade_date,turnover_rate,circ_mv',
    'suspend_d': 'ts_code,trade_date,suspend_timing,suspend_type',
    'stock_st': 'ts_code,name,trade_date,type,type_name',
    'stock_basic': 'ts_code,name,market,exchange,curr_type,list_status,list_date,delist_date',
    'trade_cal': 'exchange,cal_date,is_open,pretrade_date',
    'namechange': 'ts_code,name,start_date,end_date,ann_date,change_reason',
    'new_share': 'ts_code,ipo_date,issue_date',
    'dividend': 'ts_code,end_date,ann_date,div_proc,imp_ann_date,record_date,ex_date,pay_date,div_listdate,stk_div,stk_bo_rate,stk_co_rate,cash_div_tax',
}
LOCAL = threading.local()

# Effective code changes confirmed in issuer notices. The stable entity key is
# the original code, so a historical consumer need never see its future ticker.
ALIASES = {
    '000022.SZ': ('001872.SZ', '20181226', '2018-12-24/1205685035.PDF', 'd90700227158a98e7bc3745e2a1aa233e59b720e953b5f8ccaf6248e62720987'),
    '000043.SZ': ('001914.SZ', '20191216', '2019-12-16/1207164397.PDF', '46160431c51df23c30b3be802eb140492255128fb166d103ed735a62f303ab05'),
    '300114.SZ': ('302132.SZ', '20250217', '2025-02-15/1222544408.PDF', 'dd68049c48df826848f361fd9e7b23dd20b6805144a2e5bc36e54db638611488'),
}


def references(root, token):
    collect(root/'new_share.zip', [('new_share', dict(start_date=START, end_date=END))], token)
    collect(root/'prior_calendar.zip', [('trade_cal', dict(exchange=x, start_date='20130101',
        end_date='20131231', is_open='1')) for x in ('SSE','SZSE')], token)
    for _, _, ref, digest in ALIASES.values():
        path = root/'notices'/ref.split('/')[-1]
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            response = requests.get('https://static.cninfo.com.cn/finalpage/'+ref, timeout=45)
            response.raise_for_status()
            if sha256(response.content).hexdigest() != digest:
                raise ValueError(f'issuer notice changed {ref}')
            path.with_suffix('.partial').write_bytes(response.content)
            path.with_suffix('.partial').replace(path)
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f'issuer notice changed {ref}')


def a_share(code):
    return bool(re.fullmatch(r'(?:60\d{4}|68[89]\d{3})\.SH|(?:00\d{4}|30\d{4})\.SZ', code))


def get_page(api, params, token):
    if not hasattr(LOCAL, 'http'):
        LOCAL.http = requests.Session()
    errors = []
    for attempt in range(9):
        try:
            response = LOCAL.http.post('https://api.tushare.pro', json=dict(api_name=api,
                params=params, fields=FIELDS[api], token=token), timeout=(10, 60), allow_redirects=False)
            response.raise_for_status()
            raw = response.content
            if token.encode() in raw:
                raise RuntimeError('credential found in response')
            doc = json.loads(raw)
            if doc['code']:
                raise ValueError(f"provider code {int(doc['code'])}")
            data = doc['data']
            if data['fields'] != FIELDS[api].split(','):
                raise RuntimeError(f'{api} changed fields {data["fields"]}')
            return raw, data, errors
        except (ValueError, requests.RequestException) as exc:
            errors.append(str(exc) if type(exc) is ValueError and str(exc).startswith('provider code ') else type(exc).__name__)
            if attempt == 8:
                raise RuntimeError(f'{api} {params} retries exhausted: {errors}') from None
            time.sleep(min(65, 2 ** attempt))


def write_pages(tmp, queries, token):
    with ZipFile(tmp, 'w') as archive:
        pages = []
        for api, query in queries:
            offset = 0
            seen = set()
            while True:
                params = dict(query, offset=offset, limit=6000)
                raw, data, errors = get_page(api, params, token)
                rows = data['items']
                fields = data['fields']
                for row in rows:
                    if len(row) != len(fields) or any(row[fields.index(key)] != val for key, val in query.items() if key in fields and key != 'is_open'):
                        raise ValueError(f'{api} provider scope differs {params}')
                digest = sha256(raw).hexdigest()
                if rows and digest in seen:
                    raise ValueError(f'{api} repeated page')
                seen.add(digest)
                member = f'{api}-{len(pages)}.json'
                put(archive, member, raw, ZIP_DEFLATED)
                pages.append(dict(member=member, source_ref='https://api.tushare.pro/'+api,
                    api=api, params=params, fields=fields, rows=len(rows), bytes=len(raw), sha256=digest,
                    fetched_at=datetime.now(timezone.utc).isoformat(), retry_errors=errors))
                if not rows or (not data.get('has_more', True) and len(rows) < params['limit']):
                    break
                offset += len(rows)
        put(archive, 'pages.json', json.dumps(pages, sort_keys=True))


def collect(path, queries, token):
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.stem+'-', suffix='.partial', delete=False) as f:
        partial = Path(f.name)
    try:
        write_pages(partial, queries, token)
        # The first complete vintage wins even when two resumptions discover the same missing day.
        try:
            os.link(partial, path)
        except FileExistsError:
            pass
    finally:
        partial.unlink(missing_ok=True)


def master(path):
    calendars = {'SSE': [], 'SZSE': []}
    stocks = {}
    for page, rows in read_pages(path):
        if page['api'] == 'trade_cal':
            calendars[page['params']['exchange']].extend(r['cal_date'] for r in rows if int(r['is_open']) == 1)
        elif page['api'] == 'stock_basic':
            for row in rows:
                code = row['ts_code']
                if a_share(code) and row['curr_type'] == 'CNY' and (row['list_date'] or START) <= END and (row['delist_date'] or END) >= START:
                    if code in stocks:
                        raise ValueError(f'duplicate stock_basic {code}')
                    stocks[code] = dict(row, source_ref='master.zip/'+page['member'], vintage_id=page['sha256'], known_at=page['fetched_at'])
    sessions = sorted(set(calendars['SSE']))
    if len(sessions) != 3143 or sessions != sorted(calendars['SZSE']) or len(calendars['SSE']) != len(sessions):
        raise ValueError('SSE/SZSE calendar differs from approved 3,143 sessions')
    return stocks, sessions


def capture(root, workers, token):
    master_path = root/'master.zip'
    collect(master_path, [('stock_basic', dict(list_status=s)) for s in ('L', 'D', 'P')] + [
        ('trade_cal', dict(exchange=x, start_date=START, end_date=END, is_open='1')) for x in ('SSE', 'SZSE')], token)
    stocks, sessions = master(master_path)
    collect(root/'namechange.zip', [('namechange', {})], token)
    references(root, token)

    def day(date):
        path = root/'days'/(date+'.zip')
        collect(path, [(api, dict(trade_date=date)) for api in DAILY], token)
        # Only daily bars participate in identity discovery. Other endpoints mix venues and products.
        with ZipFile(path) as z:
            codes = set()
            for page in json.loads(z.read('pages.json')):
                if page['api'] == 'daily':
                    raw = z.read(page['member'])
                    if sha256(raw).hexdigest() != page['sha256']:
                        raise ValueError('daily capture changed')
                    codes.update(r[0] for r in json.loads(raw)['data']['items'] if a_share(r[0]))
            return codes

    def dividend(code):
        collect(root/'dividend'/(code+'.zip'), [('dividend', dict(ts_code=code))], token)

    codes = set(stocks)
    with ThreadPoolExecutor(workers) as pool:
        for i, discovered in enumerate(pool.map(day, sessions), 1):
            codes.update(discovered)
            if i % 100 == 0:
                print('sessions', i, flush=True)
        for i, _ in enumerate(pool.map(dividend, sorted(codes)), 1):
            if i % 500 == 0:
                print('dividend histories', i, flush=True)
    print('captured', len(sessions), 'sessions and', len(codes), 'dividend histories', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('--workers', type=int, choices=(4, 5, 6), default=6)
    args = parser.parse_args()
    token = os.environ.get('TUSHARE_TOKEN') or Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8-sig').strip()
    if not token:
        raise ValueError('missing configured provider credential')
    capture(args.root, args.workers, token)
