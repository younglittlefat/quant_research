"""Capture bounded FIRE58 annual statement source pages, with resumable immutable raw files."""
from pathlib import Path
import hashlib
import json
import os
from urllib.request import Request, urlopen
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider'
FIELDS = {
    'cashflow_vip': 'ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,c_fr_sale_sg,c_paid_goods_s,c_paid_to_for_empl,c_paid_for_taxes,n_cashflow_act',
    'balancesheet_vip': 'ts_code,ann_date,f_ann_date,end_date,report_type,update_flag,money_cap,st_borr,non_cur_liab_due_1y,total_assets,accounts_receiv',
}
PERIODS = [f'{year}1231' for year in range(2019, 2025)]
PAGE_LIMIT = 2000
MAX_PAGES = 20
token = os.environ.get('TUSHARE_TOKEN', '').strip()
if not token:
    token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()

def call(endpoint, period, offset):
    payload = {'api_name': endpoint, 'token': token,
               'params': {'period': period, 'report_type': '1', 'limit': PAGE_LIMIT, 'offset': offset},
               'fields': FIELDS[endpoint]}
    request = Request('https://api.tushare.pro', data=json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'}, method='POST')
    with urlopen(request, timeout=60) as response:
        body = response.read()
    return body, json.loads(body)

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {'kind': 'source_only', 'permission_ceiling_points': 8000, 'target_generation_called': False,
                'accounts_called': False, 'returns_observed': False, 'periods': PERIODS,
                'fields': FIELDS, 'page_limit': PAGE_LIMIT, 'pages': [], 'errors': []}
    for endpoint in FIELDS:
        for period in PERIODS:
            previous = set()
            for page in range(MAX_PAGES):
                offset = page * PAGE_LIMIT
                path = OUT / f'{endpoint}-{period}-{offset:05d}.json'
                if path.exists():
                    body = path.read_bytes()
                    response = json.loads(body)
                else:
                    try:
                        body, response = call(endpoint, period, offset)
                    except (URLError, TimeoutError) as exc:
                        manifest['errors'].append({'endpoint':endpoint,'period':period,'offset':offset,'error':repr(exc)})
                        break
                    if response.get('code') != 0:
                        manifest['errors'].append({'endpoint':endpoint,'period':period,'offset':offset,
                                                   'code':response.get('code'),'message':response.get('msg')})
                        break
                    path.write_bytes(body)
                data = response.get('data') or {}
                fields = data.get('fields') or []
                items = data.get('items') or []
                signature = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()
                if items and signature in previous:
                    manifest['errors'].append({'endpoint':endpoint,'period':period,'offset':offset,'error':'repeated page'})
                    break
                previous.add(signature)
                row = {'endpoint':endpoint,'period':period,'offset':offset,'rows':len(items),
                       'fields':fields,'sha256':hashlib.sha256(body).hexdigest(),'path':str(path)}
                manifest['pages'].append(row)
                print(endpoint, period, offset, len(items), flush=True)
                if not items:
                    break
            else:
                manifest['errors'].append({'endpoint':endpoint,'period':period,'error':'max_pages without empty terminator'})
    dest = OUT.parent / 'provider-manifest.json'
    if dest.exists():
        # A failed first attempt remains an original; a later attempt gets a new file.
        n = 2
        while (OUT.parent / f'provider-manifest-v{n}.json').exists():
            n += 1
        dest = OUT.parent / f'provider-manifest-v{n}.json'
    dest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'manifest':str(dest),'pages':len(manifest['pages']),'errors':manifest['errors']},ensure_ascii=False))
    if manifest['errors']:
        raise RuntimeError('source capture incomplete; inspect immutable manifest')

if __name__ == '__main__':
    main()
