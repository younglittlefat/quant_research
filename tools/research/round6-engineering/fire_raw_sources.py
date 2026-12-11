"""Capture the precise restored FIRE target universe from existing central raw tables."""
from pathlib import Path
from datetime import datetime, timezone
import json
import argparse
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/research-efficiency-round6/fire-2026-raw'
TARGETS = ROOT/'artifacts/research-efficiency-round6/fire-2026-inputs/legacy-runtime/context-recovery-v2/expanded-targets.parquet'


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--codes', nargs='+')
    parser.add_argument('--out')
    args = parser.parse_args()
    if args.out: OUT = Path(args.out)
    OUT.mkdir(parents=True, exist_ok=True)
    if (OUT/'receipt.json').exists(): raise RuntimeError('Original capture exists; reuse its exact bytes.')
    codes = sorted(args.codes or pd.read_parquet(TARGETS).ts_code.unique())
    plan = {'target_ref': {'path': str(TARGETS), 'sha256': file_hash(TARGETS)},
            'codes': codes, 'start': '20180101', 'end': '20260918',
            'scope': 'Raw source capture and coverage only, not source admission or returns.',
            'current_provider_vintage': True, 'observed_at_utc': datetime.now(timezone.utc).isoformat()}
    write_json(OUT/'plan.json', plan)
    marks = ','.join(['%s']*len(codes))
    tables = {
        'quotes': f"SELECT * FROM instrument_daily WHERE ts_code IN ({marks}) AND data_type IN ('stock','etf') AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date",
        'limits': f"SELECT * FROM stk_limit WHERE ts_code IN ({marks}) AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date",
        'suspensions': f"SELECT * FROM suspend_d WHERE ts_code IN ({marks}) AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date",
        'stock_dividends': f"SELECT * FROM stock_dividend WHERE ts_code IN ({marks}) AND ex_date BETWEEN %s AND %s ORDER BY ts_code,ex_date,end_date",
        'fund_dividends': f"SELECT * FROM fund_dividend WHERE ts_code IN ({marks}) AND ex_date BETWEEN %s AND %s ORDER BY ts_code,ex_date,base_year",
    }
    store = CentralStore(); refs = {}; coverage = []
    for name, sql in tables.items():
        with store.connection() as con, con.cursor() as cursor:
            cursor.execute(sql, [*codes, plan['start'], plan['end']])
            frame = pd.DataFrame(cursor.fetchall(), columns=[c[0] for c in cursor.description])
        path = OUT/(name+'.parquet'); frame.to_parquet(path, index=False)
        pd.testing.assert_frame_equal(frame.reset_index(drop=True), pd.read_parquet(path), check_exact=True)
        refs[name] = {'path': str(path), 'sha256': file_hash(path), 'rows': len(frame), 'query': sql}
        if name == 'quotes':
            for code, group in frame.groupby('ts_code'):
                coverage.append({'code': code, 'rows': len(group), 'first': str(group.trade_date.min()),
                                 'last': str(group.trade_date.max()),
                                 'duplicate_dates': int(group.trade_date.duplicated().sum()),
                                 'zero_volume_rows': int(pd.to_numeric(group.volume).fillna(0).eq(0).sum())})
    write_json(OUT/'receipt.json', {'scope': plan['scope'], 'refs': refs, 'quote_coverage': coverage,
        'production_changed': False, 'returns_computed': False})
    print(json.dumps({'rows': {k:v['rows'] for k,v in refs.items()}, 'quote_coverage': coverage}, ensure_ascii=False))


if __name__ == '__main__': main()
