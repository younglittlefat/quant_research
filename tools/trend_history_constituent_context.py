"""Recover original I06 context and I34's distinct observed-ETF calendar."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'


def main(out):
    require(not out.exists(), 'constituent context already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter06_constituent_expectation_leverage_replacement as native
        input_ref = ref(OUT / 'input-preparation/extended-inputs-v2/extension.json')
        extension = read_json(verify_ref(input_ref, ROOT))
        inputs = pd.read_pickle(verify_ref(extension['new_input_ref'], ROOT))
        folder = PREP / 'extended-margin-targets-v2'
        pool_ref, queries_ref = ref(folder / 'linked_pool_run.json'), ref(folder / 'query-receipts.json')
        pool, queries = read_json(verify_ref(pool_ref, ROOT)), read_json(verify_ref(queries_ref, ROOT))
        used = []
        def read_pool(run_id, name):
            require(run_id == native.iter04.ARCHIVAL_BASE_ROUND_ID and name == 'linked_pool_run.json', 'original pool request changed')
            return pool
        def query(sql, params=()):
            selected = [r for r in queries if ' '.join(r['sql'].split()) == ' '.join(sql.split()) and r['params'] == list(params)]
            require(len(selected) == 1, 'I06 context requested an uncaptured source query')
            used.append(selected[0]['result_ref'])
            return pd.read_parquet(verify_ref(selected[0]['result_ref'], ROOT))
        native.ResearchArtifactRepository = lambda: None
        native.ResearchArtifactReader = lambda unused: SimpleNamespace(read_json=read_pool)
        native.iter04.query_frame = query
        native.OFFICIAL_END = inputs['calendar'][-1].strftime('%Y-%m-%d')
        context, coverage = native.load_constituent_context(inputs)
        pd.to_pickle(context, out / 'context.pkl')
        coverage.to_parquet(out / 'mapping-coverage.parquet', index=False)
        require(len(used) == 1, 'I06 context source count differs')
        source_ref = ref(PREP / 'constituent-original-sources-v1/I34/pledge_detail_source_audit.json')
        old = read_json(verify_ref(source_ref, ROOT))
        symbol = str(inputs['symbols'][0])
        sql = 'SELECT DISTINCT trade_date FROM instrument_daily WHERE ts_code=%s AND trade_date BETWEEN %s AND %s ORDER BY trade_date'
        params = (symbol, '20150101', '20261231')
        manager = MySQLManager(initialize_schema=False)
        with manager.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            cursor.execute(sql, params)
            frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
            connection.rollback()
        frame.to_parquet(out / 'I34-observed-etf-calendar.parquet', index=False)
        calendar = pd.DatetimeIndex(pd.to_datetime(frame.trade_date.astype(str), format='%Y%m%d'))
        require(calendar.is_unique and calendar.is_monotonic_increasing and str(calendar[0].date()) == old['extended_calendar_start'], 'I34 observed calendar beginning differs')
        write_json(out / 'context.json', dict(status='original_context_and_calendar_preparation_not_recent_admission',
            source_refs=[input_ref, pool_ref, queries_ref, source_ref, *used],
            context_ref=ref(out / 'context.pkl'), mapping_coverage_ref=ref(out / 'mapping-coverage.parquet'),
            original_index_source_last_date=str(context['weights'].trade_date.max()),
            observed_etf_calendar_ref=ref(out / 'I34-observed-etf-calendar.parquet'),
            calendar_query=dict(sql=sql, params=list(params), rows=len(frame), symbol=symbol,
                original_start=old['extended_calendar_start'], original_end=old['extended_calendar_end'],
                current_start=str(calendar[0].date()), current_end=str(calendar[-1].date())),
            code_refs=[ref(out / Path(__file__).name), ref(native.__file__), ref(native.iter04.__file__)],
            reused_source_queries=len(used), new_mysql_queries=1, provider_calls=0, candidate_returns_computed=0,
            seconds=time.perf_counter() - started,
            boundary='I06 mapping is reconstructed from exact already captured queries. I34 originally queried observed dates of the first ETF, not the full stock-market calendar. Preserve that distinct source and its original recovered bounds; the original complete date list is not in the recovered audit. Complete later monthly index source coverage and current-to-original feature reconciliation remain required.'))
        print(dict(reused_context_queries=len(used), new_mysql_queries=1, I34_calendar_start=str(calendar[0].date()),
            I34_calendar_end=str(calendar[-1].date()), constituents=len(context['constituents'])), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
