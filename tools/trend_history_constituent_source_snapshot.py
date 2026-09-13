"""Freeze actual I34-I36 loader columns, reusing the already captured I06 map."""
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


def main(out):
    require(not out.exists(), 'constituent source snapshot already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, receipts = time.perf_counter(), []
    try:
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter34_pledge_cascade_features as i34
        from scripts.research.trend_following import trend_iter35_cyq_migration_features as i35
        from scripts.research.trend_following import trend_iter36_organizational_capital_features as i36
        mapping_ref = ref(PREP / 'extended-margin-targets-v2/constituent-mapping.parquet')
        mapping = pd.read_parquet(verify_ref(mapping_ref, ROOT))
        plan_ref = ref(PREP / 'recent-source-request-plan-v4.json')
        plan = read_json(verify_ref(plan_ref, ROOT))
        codes = set(mapping.con_code.astype(str))
        for item in plan['requests']:
            if item['endpoint'] in {'cyq_perf', 'pledge_detail', 'stk_rewards'} and item['params'].get('ts_code'):
                codes.update(item['params']['ts_code'].split(','))
        codes = sorted(c for c in codes if pd.Series([c]).str.fullmatch(r'\d{6}\.(SH|SZ|BJ)').iloc[0])
        parent_ref = ref(PREP / 'extended-learning-targets-v2/consumed-parent-targets.parquet')
        formations = pd.DatetimeIndex(pd.read_parquet(verify_ref(parent_ref, ROOT)).formation_date)
        fields = dict(
            market=('research_stock_daily_panel', ['ts_code', 'trade_date', 'adjusted_close', 'close_price', 'volume', 'circ_mv',
                'ret_20', 'ret_60', 'volatility_20', 'turnover_ma20']),
            cyq=(i35.CANONICAL_TABLE, ['ts_code', 'trade_date', 'cost_15pct', 'cost_50pct', 'cost_85pct', 'winner_rate', 'source_kind']),
            pledge=('stock_pledge_detail', ['source_row_hash', 'ts_code', 'ann_date', 'holder_name', 'pledge_amount', 'start_date', 'end_date',
                'is_release', 'release_date', 'pledgor', 'holding_amount', 'pledged_amount', 'p_total_ratio', 'h_total_ratio', 'is_buyback']),
            managers=(i36.MANAGER_TABLE, ['ts_code', 'ann_date', 'name', 'gender', 'lev', 'title', 'edu', 'national', 'birthday', 'begin_date', 'end_date']),
            rewards=(i36.REWARD_TABLE, ['ts_code', 'ann_date', 'end_date', 'name', 'title', 'reward', 'hold_vol']),
            daily_basic=(i36.DAILY_BASIC_TABLE, ['ts_code', 'trade_date', 'free_share']),
            industry=(i36.INDUSTRY_TABLE, ['ts_code', 'l1_code', 'l1_name', 'in_date', 'out_date']))
        manager = MySQLManager(initialize_schema=False)
        with manager.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            def query(label, sql, params):
                begin = time.perf_counter()
                require(sql.lstrip().startswith('SELECT'), 'snapshot accepts SELECT only')
                cursor.execute(sql, params)
                frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                path = out / f'{len(receipts) + 1:03d}-{label}.parquet'
                frame.to_parquet(path, index=False)
                receipts.append(dict(label=label, sql=sql, params=list(params), rows=len(frame), source_ref=ref(path), seconds=time.perf_counter() - begin))
                write_json(out / 'query-receipts.json', receipts)
                print(dict(query=len(receipts), label=label, rows=len(frame)), flush=True)
                return frame
            calendar_rows = query('calendar', 'SELECT DISTINCT trade_date FROM research_stock_daily_panel WHERE trade_date BETWEEN %s AND %s ORDER BY trade_date', ('20150101', '20260908'))
            calendar = pd.DatetimeIndex(pd.to_datetime(calendar_rows.trade_date.astype(str), format='%Y%m%d'))
            require(calendar.is_unique and calendar.is_monotonic_increasing and formations.isin(calendar).all(), 'market source calendar omits original formations')
            positions = calendar.get_indexer(formations)
            require((positions > 0).all(), 'strict prior source session missing')
            source_dates = calendar[positions - 1].strftime('%Y%m%d').tolist()
            for label, (table, columns) in fields.items():
                for offset in range(0, len(codes), 125):
                    chunk = codes[offset:offset + 125]
                    sql = f'SELECT {",".join(columns)} FROM {table} WHERE ts_code IN (' + ','.join(['%s'] * len(chunk)) + ')'
                    params = list(chunk)
                    if label in {'market', 'cyq'}:
                        sql += ' AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date'
                        params += ['20150101' if label == 'market' else '20180101', '20260908']
                    elif label == 'daily_basic':
                        sql += ' AND trade_date IN (' + ','.join(['%s'] * len(source_dates)) + ') ORDER BY ts_code,trade_date'
                        params += source_dates
                    query(label, sql, tuple(params))
            connection.rollback()
        write_json(out / 'snapshot.json', dict(status='original_constituent_source_columns_frozen_not_formula_or_recent_admission',
            records=receipts, codes=codes, source_refs=[mapping_ref, plan_ref, parent_ref],
            code_refs=[ref(out / Path(__file__).name), ref(i34.__file__), ref(i35.__file__), ref(i36.__file__)],
            provider_calls=0, mysql_queries=len(receipts), candidate_returns_computed=0, seconds=time.perf_counter() - started,
            boundary='Exact source columns used by original I34-I36 loaders. The union is a source superset only; each formula must retain its own index/constituent restrictions. Existing I06 mapping and source41 request identities are reused. These readonly SQL calls are separate later preparation charges, not source41 usage. New monthly index components, provider tails, original consumed-prefix checks and publication-clock limits still require explicit reconciliation.'))
        print(dict(queries=len(receipts), codes=len(codes), seconds=time.perf_counter() - started), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
