"""Read a bounded, frozen Tushare request list through existing credentials."""
from pathlib import Path
import hashlib
import json
import os
import sys
import time


def main():
    request_path, output_path = map(Path, sys.argv[1:3])
    specs = json.loads(request_path.read_text(encoding='utf-8'))['requests']
    assert 0 < len(specs) <= 12
    allowed = {'fund_daily', 'fund_adj', 'fund_div', 'trade_cal', 'etf_basic',
               'etf_sh_cons', 'etf_sz_cons'}
    assert all(s['endpoint'] in allowed and 0 <= s['minimum_points'] <= 8000 for s in specs)
    output_path.mkdir(exist_ok=False)
    sys.path.insert(0, 'D:/git/backtesting')
    from common.research_mysql_profile import apply_research_mysql_profile
    import tushare as ts
    apply_research_mysql_profile('local-defaults')
    token = os.environ.get('TUSHARE_TOKEN')
    if not token:
        from scripts.research.equity_market_neutral.data.equity_market_neutral_iter50_source_gate import read_token
        token = read_token()
    if not token:
        raise RuntimeError('Existing authorized token unavailable')
    api = ts.pro_api(token, timeout=25)
    receipts = []
    denied = set()
    for i, spec in enumerate(specs):
        row = dict(spec, calls=0)
        if spec['endpoint'] in denied:
            row['status'] = 'not_requested_after_endpoint_denial'
            receipts.append(row)
            continue
        started = time.perf_counter()
        row['calls'] = 1
        try:
            frame = api.query(spec['endpoint'], **spec['parameters'])
            assert len(frame) < spec['row_limit'], 'response reached row cap'
            assert set(spec['required_fields']) <= set(frame.columns)
            name = f'{i:02d}-{spec["endpoint"]}.parquet'
            frame.to_parquet(output_path/name, index=False)
            row.update(status='received' if len(frame) else 'empty_response', rows=len(frame),
                       file=name, sha256=hashlib.sha256((output_path/name).read_bytes()).hexdigest())
        except Exception as exc:
            # Never persist vendor errors, authentication payloads or tokens.
            message = str(exc).lower()
            denied_permission = any(k in message for k in ['权限', 'permission', '没有访问', '无权'])
            row.update(status='permission_denied' if denied_permission else 'request_failed',
                       error_type=type(exc).__name__)
            if denied_permission:
                denied.add(spec['endpoint'])
        row['seconds'] = time.perf_counter()-started
        receipts.append(row)
        (output_path/'receipt.json').write_text(json.dumps({'requests': receipts,
            'calls': sum(r['calls'] for r in receipts), 'production_changed': False,
            'credential_disclosed': False, 'permission_purchased': False},
            ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'statuses': [r['status'] for r in receipts],
                      'calls': sum(r['calls'] for r in receipts)}))


if __name__ == '__main__':
    main()
