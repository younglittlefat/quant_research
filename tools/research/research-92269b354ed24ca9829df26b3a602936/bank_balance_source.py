"""Source-only annual bank deposit and loan balance capture."""
from pathlib import Path
from urllib.request import Request, urlopen
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-92269b354ed24ca9829df26b3a602936'
RAW = OUT / 'bank-balance-pages'
FIELDS = ('ts_code,ann_date,f_ann_date,end_date,report_type,comp_type,update_flag,'
          'depos,decr_in_disbur,total_assets,depos_ib_deposits,depos_oth_bfi,client_depos')
PERIODS = [f'{y}1231' for y in range(2019, 2025)]


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    manifest = {'kind': 'source_only', 'endpoint': 'balancesheet_vip',
                'fields_requested': FIELDS, 'comp_type': '2', 'report_type': '1',
                'pages': [], 'errors': [], 'target_generation_called': False,
                'returns_observed': False}
    for period in PERIODS:
        seen = set()
        for n in range(4):
            offset = n * 2000
            path = RAW / f'balancesheet_vip-{period}-{offset:05d}.json'
            try:
                if path.exists():
                    body = path.read_bytes()
                    response = json.loads(body)
                else:
                    token = os.environ.get('TUSHARE_TOKEN', '').strip()
                    if not token:
                        token = Path('D:/git/backtesting/doc/tushare_token.txt').read_text(encoding='utf-8').strip()
                    payload = {'api_name': 'balancesheet_vip', 'token': token,
                               'params': {'period': period, 'report_type': '1',
                                          'comp_type': '2', 'limit': 2000, 'offset': offset},
                               'fields': FIELDS}
                    request = Request('https://api.tushare.pro',
                                      data=json.dumps(payload).encode(),
                                      headers={'Content-Type': 'application/json'}, method='POST')
                    with urlopen(request, timeout=60) as response:
                        body = response.read()
                    path.write_bytes(body)
                    response = json.loads(body)
                if response.get('code') != 0:
                    raise ValueError(f"provider code {response.get('code')}: {response.get('msg')}")
                data = response.get('data') or {}
                items = data.get('items') or []
                fields = data.get('fields') or []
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
            manifest['errors'].append({'period': period, 'error': 'no terminal page'})
    dest = OUT / 'bank-balance-manifest.json'
    assert not dest.exists()
    dest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'pages': len(manifest['pages']), 'errors': manifest['errors']},
                     ensure_ascii=False))
    if manifest['errors']:
        raise RuntimeError('bank balance source incomplete')


if __name__ == '__main__':
    main()
