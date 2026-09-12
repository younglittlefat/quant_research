"""Prepare T42 cohort/source scopes without executing candidate accounts."""
from pathlib import Path
import argparse
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes.etf import actions
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'


def main(out):
    require(not out.exists(), 'framework workload already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    try:
        extension_ref = ref(OUT / 'input-preparation/extended-native-targets-v1/extension.json')
        extension = read_json(verify_ref(extension_ref, ROOT))
        original_check_ref = ref(OUT / 'input-preparation/extended-native-targets-v1/nas-original-target-check.json')
        original_check = read_json(verify_ref(original_check_ref, ROOT))
        require(original_check['status'] == 'passed' and len(original_check['checks']) == 45, 'original NAS targets not verified')
        require(original_check['extension_ref'] == extension_ref, 'original target comparison identity differs')
        selection = read_json(verify_ref(extension['selection_ref'], ROOT))
        latest = read_json(OUT / 'corrected-admission37-latest.json')
        admission = read_json(verify_ref(latest['admission_ref'], ROOT))
        runtime = read_json(verify_ref(latest['runtime_ref'], ROOT))
        q = pd.read_parquet(verify_ref(runtime['sources']['quotes'], ROOT))
        q.trade_date = pd.to_datetime(q.trade_date)
        events = read_json(verify_ref(runtime['sources']['events'], ROOT))
        frames = { (r['definition_id'], r['role']): pd.read_parquet(verify_ref(r['targets_ref'], ROOT)).set_index('formation_date') for r in extension['records'] }
        symbols = list(next(iter(frames.values())).columns)
        require(len(symbols) == 42 and all(list(f.columns) == symbols for f in frames.values()), 'framework target universe differs')
        require(set(symbols) <= set(q.ts_code), 'framework execution symbols absent')
        q = q[q.ts_code.isin(symbols)].sort_values(['trade_date', 'ts_code']).copy()
        require(not q.duplicated(['trade_date', 'ts_code']).any(), 'framework quote identity duplicated')
        q.to_parquet(out / 'quotes.parquet', index=False)
        snapshot = Snapshot(verify_ref(extension['snapshot_manifest_ref'], ROOT).parent)
        require(snapshot.identity == extension['snapshot_identity'], 'original feature snapshot changed')
        old_cash, old_split, old_basis = actions(snapshot, symbols)
        old_cash = {(r['ts_code'], r['ex_date']): r for r in old_cash.to_dict('records')}
        old_split = {(r['ts_code'], r['effective_date']): r for r in old_split}
        dividends, splits, basis, action_changes = [], [], {}, []
        for event in events:
            if event['symbol'] not in symbols:
                continue
            key = (event['symbol'], event['ex_date'])
            if event['kind'] == 'cash_dividend':
                old = old_cash.get(key)
                item = {name: event[name] for name in ['record_date', 'ex_date', 'pay_date', 'cash_per_share']}
                item.update(event_id=old['event_id'] if old else event['symbol'] + '_' + event['ex_date'].replace('-', '') + '_cash',
                    ts_code=event['symbol'], status='confirmed', action_type='cash_dividend')
                differences = {name: dict(original=old[name], corrected=item[name]) for name in item if old and item[name] != old[name]}
                if not old or differences:
                    action_changes.append(dict(kind='cash_dividend', key=list(key), original_present=old is not None, differences=differences, corrected_source=event))
                dividends.append(item)
                if event.get('entitlement_basis'):
                    value = dict(event['entitlement_basis'])
                    require(value['status'] == 'confirmed' and value['effective_date'] == event['ex_date'], 'unconfirmed dividend denomination')
                    basis[item['event_id']] = value
                elif old and old['event_id'] in old_basis:
                    require(False, 'original dividend denomination is absent from corrected source')
            else:
                require(event['kind'] == 'split', 'unknown framework corporate action')
                old = old_split.get(key)
                item = dict(old or {})
                item.update(event_id=old['event_id'] if old else event['symbol'] + '_' + event['ex_date'].replace('-', '') + '_share_action',
                    ts_code=event['symbol'], effective_date=event['ex_date'], ratio=event['share_ratio'], rounding=event['rounding'], status='confirmed',
                    source_sha256=event['source_sha256'])
                for field in ['record_date', 'known_date']:
                    item[field] = event.get(field, item.get(field))
                    require(item[field] is not None, 'framework split lacks original source timing: ' + str(key))
                if not old or float(old['ratio']) != float(item['ratio']) or old['record_date'] != item['record_date']:
                    action_changes.append(dict(kind='split', key=list(key), original_present=old is not None, corrected_source=event))
                splits.append(item)
        corrected_keys = {(e['symbol'], e['ex_date']) for e in events if e['symbol'] in symbols}
        missing = (set(old_cash) | set(old_split)) - corrected_keys
        require(not missing, 'original framework corporate action missing from corrected source')
        write_json(out / 'actions.json', dict(dividends=dividends, splits=splits, dividend_share_actions=basis, changes=action_changes,
            corrected_source_ref=runtime['sources']['events'], original_snapshot_ref=extension['snapshot_manifest_ref']))
        calendar = pd.DatetimeIndex(pd.to_datetime(runtime['dates']))
        sources, by_symbol = [], {c: f.set_index('trade_date') for c, f in q.groupby('ts_code')}
        for cohort in selection['cohorts']:
            dates = calendar[(calendar >= cohort['formation_start']) & (calendar <= cohort['end_date'])]
            require(len(dates) == cohort['expected_return_sessions'] + 1, 'framework independent cohort calendar differs')
            issues = []
            for code in symbols:
                rows = by_symbol[code]
                listed = pd.to_datetime(rows.listed_date).dropna().unique()
                require(len(listed) == 1, 'framework listing identity differs')
                required = dates[dates >= listed[0]]
                absent = required.difference(rows.index)
                if len(absent):
                    issues.append(dict(symbol=code, reason='missing_post_listing_quote', dates=absent.strftime('%Y-%m-%d').tolist()))
                observed = rows.reindex(required.intersection(rows.index))
                bad = ~np.isfinite(observed[['open', 'close']].to_numpy(dtype=float)).all(axis=1) | observed[['open', 'close']].le(0).any(axis=1)
                if bad.any():
                    issues.append(dict(symbol=code, reason='missing_declared_valuation', dates=observed.index[bad].strftime('%Y-%m-%d').tolist()))
            sources.append(dict(window_id=cohort['window_id'], source_scope_status='complete_scope_requires_registered_admission' if not issues else 'blocked_source', issues=issues))
        source_by_id = {r['window_id']: r for r in sources}
        records = []
        for record in extension['records']:
            cohorts = []
            for target_scope in record['cohorts']:
                source_scope = source_by_id[target_scope['window_id']]
                ready = target_scope['status'] == 'targets_prepared' and not source_scope['issues']
                cohorts.append(dict(window_id=target_scope['window_id'], status='prepared_not_admitted' if ready else 'blocked_source',
                    target_scope=target_scope, execution_source_scope=source_scope))
            records.append(dict(definition_id=record['definition_id'], role=record['role'], targets_ref=record['targets_ref'],
                original_decision=record['original_decision'], cohorts=cohorts))
        write_json(out / 'preparation.json', dict(status='framework_source_workload_prepared_not_execution_admitted', records=records,
            definitions=15, policies=45, cohort_policies=sum(len(r['cohorts']) for r in records),
            ready_cohort_policies=sum(c['status'] == 'prepared_not_admitted' for r in records for c in r['cohorts']),
            blocked_cohort_policies=sum(c['status'] == 'blocked_source' for r in records for c in r['cohorts']),
            source_scopes=sources, quote_ref=ref(out / 'quotes.parquet'), actions_ref=ref(out / 'actions.json'),
            extension_ref=extension_ref, original_target_check_ref=original_check_ref, parent_admission_ref=latest['admission_ref'],
            runtime_ref=latest['runtime_ref'], selection_ref=extension['selection_ref'], code_refs=[ref(out / Path(__file__).name)],
            candidate_returns_computed=0, source_queries=0, provider_calls=0, seconds=time.perf_counter() - started,
            boundary='Preserve the original feature snapshot, formula and closed judgments. Use corrected official quotes/actions only after scoped execution admission.510190.SH remains globally unadmitted; cohorts containing its unexplained2022-03-02 gap are blocked. Pre-listing days are empty initial holdings, not fabricated market bars. Original daily order-policy and exact common-cost accounting still require adapter admission.'))
        print(dict(policies=45, ready=sum(c['status'] == 'prepared_not_admitted' for r in records for c in r['cohorts']),
            blocked=sum(c['status'] == 'blocked_source' for r in records for c in r['cohorts']), action_changes=len(action_changes)), flush=True)
    except BaseException as exc:
        write_json(out / 'failure.json', dict(type=type(exc).__name__, reason=str(exc), seconds=time.perf_counter() - started))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
