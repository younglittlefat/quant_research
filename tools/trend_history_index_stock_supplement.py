"""Reuse frozen I22 stock history and query only genuinely new event constituents."""
from pathlib import Path
import argparse
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'artifacts/trend-history-capital-v1/input-preparation-final'


def main(context_path, out):
    require(not out.exists(), 'index stock supplement exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, receipts = time.perf_counter(), []
    try:
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        context_ref, old_ref = ref(context_path), ref(PREP / 'index-reconstitution-stock-snapshot-v1/snapshot.json')
        context, old = [read_json(verify_ref(r, ROOT)) for r in [context_ref, old_ref]]
        require(context['status'] == 'monthly_index_queries_and_original_mapping_prepared_not_formula_admission', 'new index mapping is not prepared')
        missing = context['missing_index_stock_snapshot_codes']
        require(set(missing) == set(context['new_event_constituents']) - set(old['codes']), 'new I22 source scope changed')
        for record in old['records']:
            verify_ref(record['source_ref'], ROOT)
        if missing:
            manager = MySQLManager(initialize_schema=False)
            with manager.get_connection() as connection, connection.cursor() as cursor:
                cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
                for chunk in native._chunks(missing, 150):
                    sql = 'SELECT ts_code, trade_date, open_price, high_price, low_price, close_price, amount, adj_factor FROM instrument_daily WHERE data_type = %s AND ts_code IN (' + ','.join(['%s'] * len(chunk)) + ') AND trade_date BETWEEN %s AND %s ORDER BY ts_code, trade_date'
                    params = ('stock', *chunk, native.SOURCE_START, '20260908')
                    begin = time.perf_counter()
                    cursor.execute(sql, params)
                    frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                    path = out / f'query-{len(receipts) + 1:03d}.parquet'
                    frame.to_parquet(path, index=False)
                    receipts.append(dict(sql=sql, params=list(params), rows=len(frame), source_ref=ref(path), seconds=time.perf_counter() - begin))
                    write_json(out / 'query-receipts.json', receipts)
                    print(dict(query=len(receipts), rows=len(frame)), flush=True)
                connection.rollback()
        write_json(out / 'snapshot.json', dict(status='index_stock_source_snapshot_not_recent_admission', context_ref=context_ref,
            prior_snapshot_ref=old_ref, records=old['records'] + receipts, codes=sorted(set(old['codes']) | set(missing)),
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__)], original_observation_start=native.SOURCE_START, requested_end='20260908',
            mysql_queries=len(receipts), reused_queries=len(old['records']), provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='Reuse the actual prior twelve raw-query snapshots by hash; only new monthly-event constituents receive the same original full-history query. Missing observations stay visible to the original feature coverage rule. Source/query completion does not certify historical first-publication timing.'))
        print(dict(queries=len(receipts), reused_queries=len(old['records']), new_codes=len(missing)), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), mysql_queries=len(receipts), provider_calls=0,
            candidate_returns_computed=0, seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--context', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    main(Path(args.context), Path(args.out))
