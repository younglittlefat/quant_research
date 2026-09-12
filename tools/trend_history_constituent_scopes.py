"""Freeze original/recent constituent scopes and query missing original warmup sources."""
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
    require(not out.exists(), 'constituent scopes already exist')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started, records, receipts = time.perf_counter(), {}, []
    try:
        from common.mysql_manager import MySQLManager
        from scripts.research.trend_following import trend_iter34_pledge_cascade_features as i34
        from scripts.research.trend_following import trend_iter35_cyq_migration_features as i35
        from scripts.research.trend_following import trend_iter36_organizational_capital_features as i36
        context_ref = ref(PREP / 'constituent-context-v1/context.json')
        snapshot_ref = ref(PREP / 'constituent-source-snapshot-v1/snapshot.json')
        original_ref = ref(PREP / 'constituent-original-sources-v1/sources.json')
        source = read_json(verify_ref(context_ref, ROOT))
        snapshot = read_json(verify_ref(snapshot_ref, ROOT))
        original = read_json(verify_ref(original_ref, ROOT))
        context = pd.read_pickle(verify_ref(source['context_ref'], ROOT))
        coverage = pd.read_parquet(verify_ref(source['mapping_coverage_ref'], ROOT))
        calendar_ref = ref(PREP / 'constituent-source-snapshot-v1/001-calendar.parquet')
        dates = pd.read_parquet(verify_ref(calendar_ref, ROOT)).trade_date
        calendar = pd.DatetimeIndex(pd.to_datetime(dates.astype(str), format='%Y%m%d'))
        calendar = calendar[calendar >= '2018-01-01']
        old_calendar_ref = original['families']['I36']['records']['organizational_capital_source_audit']['copied_ref']
        original_calendar = pd.DatetimeIndex(read_json(verify_ref(old_calendar_ref, ROOT))['calendar'])
        require(calendar[calendar <= original_calendar[-1]].equals(original_calendar), 'original stock market calendar differs')
        required_by_source = dict(market=set(), pledge=set(), cyq=set())
        universes = {}
        for family, native in [('I34', i34), ('I35', i35), ('I36', i36)]:
            if family != 'I36':
                path = native.BACKFILL_ROOT / ('pledge_constituent_universe.csv' if family == 'I34' else 'cyq_constituent_universe.csv')
                universe = pd.read_csv(path, dtype={'ts_code': str})
                universe.to_parquet(out / f'{family}-original-universe.parquet', index=False)
                universes[family] = dict(original_ref=ref(path), copied_ref=ref(out / f'{family}-original-universe.parquet'))
                universe_codes = set(universe.ts_code.astype(str))
            else:
                universe_codes = set()
            old_parent_ref = ref(PREP / ('constituent-formula-prefix-v1' if family == 'I34' else 'constituent-formula-prefix-v2') / family / 'original-parent.parquet')
            old_formations = pd.DatetimeIndex(pd.read_parquet(verify_ref(old_parent_ref, ROOT)).formation_date)
            for scope, formations in [('original', old_formations), ('recent', pd.DatetimeIndex(context['formations']))]:
                scoped = dict(context)
                scoped['formations'] = formations
                scoped['constituent_rows'] = context['constituent_rows'].loc[context['constituent_rows'].formation_date.isin(formations)].copy()
                scoped['constituents'] = sorted(scoped['constituent_rows'].con_code.astype(str).unique())
                scoped['weights'] = context['weights'].loc[context['weights'].trade_date.le(formations[-1])].copy()
                cov = coverage.loc[coverage.formation_date.isin(formations)].copy()
                cal = original_calendar if scope == 'original' else calendar
                if family != 'I34':
                    scoped, cov = i35._restrict_constituent_context(scoped, cov, native._contract().INDEX_CODES)
                    if family == 'I35':
                        scoped = i35._extend_constituent_context(scoped, i35._previous_formation_grid(formations, cal))
                    scoped, cov = i35._neutralize_pure_structural_non_a_etfs(scoped, cov)
                required = {str(c) for c in scoped['constituents'] if pd.Series([str(c)]).str.fullmatch(r'\d{6}\.(SH|SZ|BJ)').iloc[0]}
                missing = sorted(required - universe_codes) if family != 'I36' else []
                if scope == 'original':
                    require(not missing, family + ' original required codes absent from frozen universe')
                # I34's residual market depends on the entire frozen backfill universe.
                required_by_source['market'].update(universe_codes if family == 'I34' else required)
                if family == 'I34':
                    required_by_source['pledge'].update(universe_codes)
                if family == 'I35':
                    required_by_source['cyq'].update(required)
                name = f'{family}-{scope}'
                pd.to_pickle(scoped, out / f'{name}-context.pkl')
                cov.to_parquet(out / f'{name}-coverage.parquet', index=False)
                records[name] = dict(context_ref=ref(out / f'{name}-context.pkl'), coverage_ref=ref(out / f'{name}-coverage.parquet'),
                    old_parent_ref=old_parent_ref, required_codes=sorted(required), source_calendar=[str(d.date()) for d in cal],
                    original_universe_missing_codes=missing, official_formations=[str(d.date()) for d in formations],
                    status='original_scope_reconstructed' if scope == 'original' else 'recent_scope_preparation_universe_and_monthly_coverage_not_admitted')
        covered = set(snapshot['codes'])
        requests = []
        for label, codes in required_by_source.items():
            missing = sorted(codes - covered)
            template = next(r for r in snapshot['records'] if r['label'] == label)
            for offset in range(0, len(missing), 125):
                chunk = missing[offset:offset + 125]
                columns = template['sql'].split(' FROM ')[0].removeprefix('SELECT ')
                table = template['sql'].split(' FROM ')[1].split(' WHERE ')[0]
                sql = f'SELECT {columns} FROM {table} WHERE ts_code IN (' + ','.join(['%s'] * len(chunk)) + ')'
                params = list(chunk)
                if label != 'pledge':
                    sql += ' AND trade_date BETWEEN %s AND %s ORDER BY ts_code,trade_date'
                    params += ['20150101' if label == 'market' else '20180101', '20260908']
                requests.append(dict(label=label, sql=sql, params=params))
        plan = dict(records=records, universe_refs=universes, source_refs=[context_ref, snapshot_ref, original_ref, calendar_ref, old_calendar_ref],
            requests=requests, code_refs=[ref(out / Path(__file__).name), ref(i34.__file__), ref(i35.__file__), ref(i36.__file__)],
            boundary='Original scopes preserve frozen code universes, original formation grid and source calendar. Recent memberships outside the original backfill universe and missing August/September weight queries are explicit pending source-contract checks, never silently admitted. Supplement queries cover actual missing original/warmup codes only.')
        write_json(out / 'plan.json', plan)
        manager = MySQLManager(initialize_schema=False)
        with manager.get_connection() as connection, connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            for request in requests:
                begin = time.perf_counter()
                cursor.execute(request['sql'], tuple(request['params']))
                frame = pd.DataFrame(list(cursor.fetchall()), columns=[c[0] for c in cursor.description])
                path = out / f'{len(receipts) + 1:03d}-{request["label"]}.parquet'
                frame.to_parquet(path, index=False)
                receipts.append(dict(**request, source_ref=ref(path), rows=len(frame), seconds=time.perf_counter() - begin))
                write_json(out / 'query-receipts.json', receipts)
                print(dict(query=len(receipts), label=request['label'], rows=len(frame)), flush=True)
            connection.rollback()
        write_json(out / 'preparation.json', dict(status='constituent_scopes_and_warmup_sources_frozen_not_formula_admission',
            plan_ref=ref(out / 'plan.json'), records=records, supplement_records=receipts, universe_refs=universes,
            mysql_queries=len(receipts), provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started))
        print(dict(status='complete', queries=len(receipts), missing_universe={k:len(v['original_universe_missing_codes']) for k,v in records.items()}), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), mysql_queries=len(receipts), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
