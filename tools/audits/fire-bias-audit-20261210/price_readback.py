"""Compare original first-day FIRE buys with independently stored daily opening quotes."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
import json
from pathlib import Path

import pandas as pd

from quant_research_observatory.data import ObservatoryData


def first_buys(reader, row, verified):
    cid = row['comparison_id']
    book = verified[cid]
    result = reader._json(row['result_ref'])
    aid, role = book['account_id'], book['role']
    if 'service' in book:
        tables = result['service_supersession']['account_refs'][role]['tables']
    else:
        review = json.loads(reader.resolve_ref(row['economic_review_ref']).read_bytes())
        tables = {Path(ref['path']).stem: ref for ref in review.get('account_refs', [])
                  if Path(ref['path']).parent.name == aid}
    orders = pd.read_parquet(reader.resolve_ref(tables['orders']))
    filled = orders[orders.fill_quantity.gt(0)]
    if filled.empty:
        return {'comparison_id': cid, 'strategy_id': row['candidate_id'], 'matches': [], 'note': '无买入成交'}
    day = pd.Timestamp(filled.trade_date.min())
    buys = filled[filled.trade_date.eq(day)]
    matches = []
    with reader.store.connection() as con, con.cursor() as cur:
        codes = tuple(buys.ts_code.unique())
        cur.execute('SELECT ts_code,open_price,close_price,pre_close FROM instrument_daily '
                    'WHERE trade_date=%s AND ts_code IN %s', (day.strftime('%Y%m%d'), codes))
        quotes = {k: (float(o), float(c), float(pc) if pc else None)
                  for k, o, c, pc in cur.fetchall() if o and c}
    for o in buys.itertuples():
        if o.ts_code in quotes:
            opening, close, prior = quotes[o.ts_code]
            matches.append(dict(code=o.ts_code, day=day.date().isoformat(), fill_price=float(o.execution_price),
                                market_open=opening, market_close=close, pre_close=prior,
                                order_quantity=float(o.requested_quantity), fill_quantity=float(o.fill_quantity)))
    return dict(comparison_id=cid, strategy_id=row['candidate_id'], account_id=aid, result_sha256=book['result_sha256'],
                orders_sha256=tables['orders']['sha256'], buys=len(buys), matches=matches)


def sample(reader, row, *, verified):
    try:
        return first_buys(reader, row, verified)
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        return dict(comparison_id=row['comparison_id'], strategy_id=row['candidate_id'], error=str(exc))


if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    scope = json.loads((root / 'scope.json').read_bytes())
    verified = {r['comparison_id']: r for r in json.loads((root / 'result-readback.json').read_bytes())}
    first = {}
    for row in sorted(scope['comparisons'], key=lambda r: (r['cohort'] != 'continuous', r['comparison_id'])):
        entry = verified[row['comparison_id']]
        if entry.get('account_id') and row['status'] == 'completed':
            key = row['candidate_id'], entry['computation_files'].get('markets/cash_account.py'), 'service' in entry
            first.setdefault(key, row)
    probe = partial(sample, ObservatoryData(), verified=verified)
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(probe, first.values()))
    (root / 'price-readback.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    print(Counter('error' if 'error' in r else 'quoted' if r['matches'] else 'no quote' for r in rows))
