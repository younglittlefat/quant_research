"""Source-only capture and audit of bank income statement fields for FIRE60."""
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
RAW = OUT / 'bank-income-pages'
FIELDS = ('ts_code,ann_date,f_ann_date,end_date,report_type,comp_type,update_flag,'
          'total_revenue,int_income,int_exp,n_commis_income,credit_impa_loss,'
          'n_income_attr_p,comshare_payable_dvd')
PERIODS = [f'{year}1231' for year in range(2019, 2025)]


def fetch(period, offset):
    token = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not token:
        token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
    payload = {'api_name': 'income_vip', 'token': token,
               'params': {'period': period, 'report_type': '1', 'comp_type': '2',
                          'limit': 2000, 'offset': offset}, 'fields': FIELDS}
    request = Request('https://api.tushare.pro', data=json.dumps(payload).encode(),
                      headers={'Content-Type': 'application/json'}, method='POST')
    with urlopen(request, timeout=60) as response:
        body = response.read()
    return body, json.loads(body)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = {'kind': 'source_only', 'endpoint': 'income_vip', 'comp_type': '2',
                'report_type': '1', 'fields_requested': FIELDS, 'periods': PERIODS,
                'target_generation_called': False, 'returns_observed': False,
                'pages': [], 'errors': []}
    for period in PERIODS:
        seen = set()
        for n in range(4):
            offset = n * 2000
            path = RAW / f'income_vip-{period}-{offset:05d}.json'
            try:
                if path.exists():
                    body = path.read_bytes()
                    response = json.loads(body)
                else:
                    body, response = fetch(period, offset)
                    path.write_bytes(body)
                if response.get('code') != 0:
                    raise ValueError(f"provider code {response.get('code')}: {response.get('msg')}")
                data = response.get('data') or {}
                fields = data.get('fields') or []
                items = data.get('items') or []
                signature = hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()
                if items and signature in seen:
                    raise ValueError('repeated page')
                seen.add(signature)
                manifest['pages'].append({'period': period, 'offset': offset,
                    'path': str(path), 'sha256': hashlib.sha256(body).hexdigest(),
                    'rows': len(items), 'fields': fields})
                print(period, offset, len(items), flush=True)
                if not items:
                    break
            except Exception as exc:
                manifest['errors'].append({'period': period, 'offset': offset,
                                           'error': repr(exc)})
                break
        else:
            manifest['errors'].append({'period': period, 'error': 'no empty terminal page'})
    dest = OUT / 'bank-income-manifest.json'
    assert not dest.exists()
    dest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'manifest': str(dest), 'pages': len(manifest['pages']),
                      'errors': manifest['errors']}, ensure_ascii=False))
    if manifest['errors']:
        raise RuntimeError('bank source incomplete')


if __name__ == '__main__':
    main()
