"""Verify the four actual FIRE fund action histories through the existing provider."""
from pathlib import Path
from datetime import datetime, timezone
import json
import argparse
import sys
import pandas as pd
from quant_research.adapters.storage import file_hash, write_json

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'artifacts/research-efficiency-round6/fire-2026-raw/provider'


def main():
    global OUT
    parser = argparse.ArgumentParser()
    parser.add_argument('--codes', nargs='+', default=['511010.SH','511260.SH','511270.SH','518880.SH'])
    parser.add_argument('--out')
    args = parser.parse_args()
    if args.out: OUT = Path(args.out)
    sys.path.insert(0, 'D:/git/backtesting')
    from scripts.research.bank_fire_cashflow.fire_iter39_prepare import provider
    client = provider()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for code in args.codes:
        path = OUT/(code+'-fund_div.json')
        if not path.exists():
            try:
                frame = client.fund_div(ts_code=code)
                write_json(path, {'endpoint':'fund_div','params':{'ts_code':code},
                    'observed_at_utc':datetime.now(timezone.utc).isoformat(),
                    'rows':len(frame),'data':json.loads(frame.to_json(orient='records',force_ascii=False))})
            except Exception as exc:
                write_json(path.with_suffix('.failure.json'), {'endpoint':'fund_div','ts_code':code,
                    'error_type':type(exc).__name__,'observed_at_utc':datetime.now(timezone.utc).isoformat()})
                raise
        body = json.loads(path.read_text(encoding='utf-8'))
        rows.append({'path':str(path),'sha256':file_hash(path),'rows':body['rows'],
                     'latest_ex':max((r.get('ex_date') or '' for r in body['data']), default=None)})
    write_json(OUT/'receipt.json', {'source_documentation':'https://tushare.pro/document/2?doc_id=120',
        'units':'div_cash is CNY per share; base_unit is total reference fund shares in ten-thousands, not a dividend divisor.',
        'refs':rows,'qualification':'Current retained provider versions; no first-publication assertion.'})
    print(json.dumps(rows))


if __name__ == '__main__': main()
