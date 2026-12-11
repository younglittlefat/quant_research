"""Restore EMN42's actual non-mainboard quotes without altering the v3 source.

Read-only MySQL queries use the existing credential mechanism.  Existing native
EMN52 quote units, suspension rules and lagged ADV construction are preserved.
This creates inputs only, never a research result or a new lane ledger.
"""
from pathlib import Path
import json
import shutil

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, write_json

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/round6-emn'
V3 = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks')
DEST = Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks')
HOLDINGS_SHA = 'a295501eb3106f30f04b21b2dd9c945eddb13f8c0d24c07e693625942c186c94'


def query(store, sql, params):
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(sql, params)
        return pd.DataFrame(cursor.fetchall(), columns=[c[0] for c in cursor.description])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if (DEST/'manifest.json').exists():
        snapshot = Snapshot(DEST)
        print(json.dumps({'status': 'reused', 'identity': snapshot.identity, 'root': str(DEST)}))
        return
    store = CentralStore()
    source = Snapshot(V3)
    holdings = pd.read_csv(store.resolve(HOLDINGS_SHA))
    holdings = holdings[holdings.item_id.eq('EMN42-B1')].copy()
    wanted = set(holdings.ts_code)
    existing = pd.concat([source.table('quotes'), source.table('quote_supplement')], ignore_index=True)
    missing = sorted(wanted - set(existing.ts_code))
    assert len(wanted) == 500 and len(missing) == 213
    assert all(code.startswith(('300', '301', '688', '689')) for code in missing)
    # Freeze exact missing instruments/window before examining any strategy return.
    plan = {'base_id': 'EMN42-B1', 'source_target_sha256': HOLDINGS_SHA,
            'source_snapshot_identity': source.identity, 'missing_symbols': missing,
            'query_start': '20240201', 'query_end': '20260421',
            'cohort_start': '2024-03-26', 'cohort_end': '2026-04-21',
            'initial_cash': 1_000_000, 'slot_limit': 50,
            'new_strategy_results': False,
            'units': 'raw prices CNY; volume retains provider hands; ADV20 CNY = lagged 20 observed sessions amount(thousand CNY)*1000',
            'limitation': 'current retained provider vintage, not first-publication certification'}
    write_json(OUT/'source-plan.json', plan)
    placeholders = ','.join(['%s']*len(missing))
    quotes = query(store, f'''SELECT d.ts_code,d.trade_date,d.open_price AS open,d.close_price AS close,
           d.pre_close,d.volume,d.amount,l.up_limit,l.down_limit
           FROM instrument_daily d LEFT JOIN stk_limit l ON d.ts_code=l.ts_code AND d.trade_date=l.trade_date
           WHERE d.data_type='stock' AND d.ts_code IN ({placeholders})
           AND d.trade_date BETWEEN %s AND %s ORDER BY d.ts_code,d.trade_date''',
           [*missing, plan['query_start'], plan['query_end']])
    suspensions = query(store, f'''SELECT ts_code,trade_date,suspend_type,suspend_timing FROM suspend_d
           WHERE ts_code IN ({placeholders}) AND trade_date BETWEEN %s AND %s
           ORDER BY ts_code,trade_date''', [*missing, plan['query_start'], plan['query_end']])
    for name, frame in [('raw_quotes', quotes), ('raw_suspensions', suspensions)]:
        frame.to_parquet(OUT/(name+'.parquet'), index=False)
    for name in ['open','close','pre_close','volume','amount','up_limit','down_limit']:
        quotes[name] = pd.to_numeric(quotes[name], errors='coerce')
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    suspensions.trade_date = pd.to_datetime(suspensions.trade_date)
    assert not quotes.duplicated(['ts_code','trade_date']).any()
    assert set(quotes.ts_code) == set(missing)
    calendar = pd.DatetimeIndex(sorted(quotes.trade_date.unique()))
    present = set(zip(quotes.ts_code, quotes.trade_date))
    halt_rows = []
    for code, events in suspensions.groupby('ts_code'):
        state = False
        known = None
        groups = dict(tuple(events.sort_values('trade_date').drop_duplicates(['trade_date','suspend_type']).groupby('trade_date')))
        for day in calendar:
            for row in groups.get(day, pd.DataFrame()).itertuples():
                if row.suspend_type == 'S':
                    state = True; known = day
                elif row.suspend_type == 'R':
                    state = False
            if state and (code, day) not in present:
                halt_rows.append({'ts_code':code,'trade_date':day,'open':np.nan,'close':np.nan,
                    'pre_close':np.nan,'volume':0.,'amount':0.,'up_limit':np.nan,'down_limit':np.nan,
                    'suspension_source_date':known})
    if halt_rows:
        quotes = pd.concat([quotes, pd.DataFrame(halt_rows)], ignore_index=True)
    quotes = quotes.sort_values(['ts_code','trade_date'])
    quotes['adv20'] = quotes.groupby('ts_code').amount.transform(lambda x:x.rolling(20,min_periods=10).mean().shift(1))*1000
    quotes['is_suspended'] = quotes.volume.fillna(0).eq(0)
    quotes = quotes[quotes.trade_date.between('2024-03-25','2026-04-21')].reset_index(drop=True)
    old_supplement = source.table('quote_supplement')
    combined = pd.concat([old_supplement, quotes], ignore_index=True)
    assert not combined.duplicated(['ts_code','trade_date']).any()
    assert not set(quotes.ts_code) & set(existing.ts_code)
    DEST.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((V3/'manifest.json').read_text(encoding='utf8'))
    for name, entry in manifest['entries'].items():
        destination = DEST/entry['file']
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(V3/entry['file'], destination)
        assert file_hash(destination) == entry['sha256']
    combined.to_parquet(DEST/'quote_supplement.parquet', index=False)
    manifest['entries']['quote_supplement'] = {'file':'quote_supplement.parquet',
        'sha256':file_hash(DEST/'quote_supplement.parquet'), 'rows':len(combined), 'columns':list(combined),
        'source_quote_ref':{'path':str(OUT/'raw_quotes.parquet'),'sha256':file_hash(OUT/'raw_quotes.parquet')},
        'source_suspension_ref':{'path':str(OUT/'raw_suspensions.parquet'),'sha256':file_hash(OUT/'raw_suspensions.parquet')},
        'inherited_supplement_ref':source.manifest['entries']['quote_supplement']}
    manifest['round6_emn_recovery'] = {'source_plan':plan, 'parent_identity':source.identity,
        'new_quote_rows':len(quotes), 'halt_rows_added':len(halt_rows),
        'preserved_v3_corporate_action_adjudications':True}
    write_json(DEST/'manifest.json',manifest)
    restored = Snapshot(DEST)
    receipt = {'status':'input_restored_not_account_admitted','root':str(DEST), 'identity':restored.identity,
        'base_symbols':500, 'new_symbols':213,'new_quote_rows':len(quotes),'halt_rows_added':len(halt_rows),
        'raw_quote_rows':len(pd.read_parquet(OUT/'raw_quotes.parquet')),
        'snapshot_manifest_sha256':file_hash(DEST/'manifest.json'), 'new_accounts':0}
    write_json(OUT/'source-recovery.json',receipt)
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
