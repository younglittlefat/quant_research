"""Inspect actual recent source horizons without running candidate accounts."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import json
import shutil
import time

import pandas as pd

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.adaptive_etf_rotation import adaptive_etf_rotation_iter140_unlock_holdertrade_contracts as holder
    from scripts.research.trend_following import trend_iter09_constituent_event_absorption_state_transition as i09
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    out = Path(args.out)
    assert not out.exists()
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    tables = {
        'block_event': ('research_adaptive_etf_iter138_block_trade_event', 'trade_date'),
        'share_float_announcement': ('small_cap_opt03_share_float', 'ann_date'),
        'stock_panel': ('research_stock_daily_panel', 'trade_date'),
        'index_weight': ('index_weight', 'trade_date'),
        'repo': ('tushare_repo_daily', 'trade_date'),
        'future_holding': ('tushare_fut_holding', 'trade_date'),
        'future_daily': ('tushare_fut_daily', 'trade_date'),
    }
    manager = MySQLManager(initialize_schema=False)
    results, requests = {}, []
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for name, (table, field) in tables.items():
                sql = f'SELECT LEFT({field},6) AS period_key,COUNT(*) AS rows_count,MIN({field}) AS first_date,MAX({field}) AS last_date,COUNT(DISTINCT ts_code) AS symbol_count FROM {table} WHERE {field} BETWEEN %s AND %s GROUP BY LEFT({field},6) ORDER BY period_key'
                if table == 'index_weight':
                    sql = sql.replace('DISTINCT ts_code', 'DISTINCT index_code')
                if table == 'tushare_fut_holding':
                    sql = sql.replace('DISTINCT ts_code', 'DISTINCT mapping_ts_code')
                cursor.execute(sql, ['20251201', '20260908'])
                values = list(cursor.fetchall())
                results[name] = values
                requests.append(dict(name=name, sql=sql, params=['20251201', '20260908'], rows=len(values)))
                (out / 'query-results.json').write_text(json.dumps(dict(results=results, requests=requests), ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')
                print(json.dumps(dict(table=table, last_date=max((r['last_date'] for r in values), default=None), months=len(values)), default=str), flush=True)
        connection.rollback()
    local = {}
    for name, path in [('holder_cache', holder.HOLDER_CACHE), ('holder_query_ledger', holder.HOLDER_LEDGER), ('holder_coverage', holder.HOLDER_COVERAGE)]:
        reference = file_ref(path)
        frame = pd.read_csv(path, dtype=str, low_memory=False)
        destination = out / path.name
        shutil.copyfile(path, destination)
        require_hash = file_ref(destination)['sha256'] == reference['sha256']
        assert require_hash
        detail = dict(source_ref=reference, frozen_ref=file_ref(destination), rows=len(frame), columns=list(frame.columns))
        if name == 'holder_cache':
            detail['last_announcement_date'] = frame.ann_date.max()
        elif name == 'holder_query_ledger':
            detail.update(last_query_end=frame.query_end.max(), status_counts=frame.status.value_counts().to_dict(),
                          unresolved_row_caps=int((frame.split_reason.notna() & ~frame.split_reason.eq('row_cap')).sum()))
        else:
            detail['records'] = frame.to_dict('records')
        local[name] = detail
    body = dict(status='coverage_metadata_only_not_admitted', results=results, local_sources=local,
        query_receipts=requests, code_refs=[file_ref(__file__), file_ref(i09.__file__), file_ref(holder.__file__)],
        retrieved_at=datetime.now(timezone.utc).isoformat(), seconds=time.perf_counter()-started,
        provider_api_calls=0, candidate_returns_computed=0,
        boundary='Monthly row counts inspect actual existing coverage, not completeness or zero-event periods. '
                 'A frozen holder-query ledger stops at its explicit coverage end. No trailing zeros, forward-filled event state, '
                 'source admission or candidate NAV is created. Definition-specific consumed fields and source queries must be recovered before extending each formula.')
    (out / 'inventory.json').write_text(json.dumps(body, ensure_ascii=False, indent=2, default=str)+'\n', encoding='utf-8')
    print(json.dumps(dict(status=body['status'], seconds=body['seconds'], holder_coverage=local['holder_coverage']['records']), ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
