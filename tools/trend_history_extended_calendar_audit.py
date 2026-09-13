"""Separate registered-formation parity from extended-calendar path identity."""
from pathlib import Path
import argparse
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'artifacts/trend-history-capital-v1'
PREP = OUT / 'input-preparation-final'
FOLDERS = ['extended-event-targets-v2', 'extended-margin-targets-v2', 'extended-path-targets-v1',
    'extended-covariance-targets-v4', 'extended-leadlag-targets-v1', 'extended-learning-targets-v2',
    'extended-global-absorption-targets-v3', 'extended-macro-targets-v2', 'extended-accounting-targets-v2']


def main(out):
    require(not out.exists(), 'extended-calendar audit already exists')
    out.mkdir(parents=True)
    shutil.copyfile(__file__, out / Path(__file__).name)
    started = time.perf_counter()
    latest = read_json(OUT / 'corrected-admission37-latest.json')
    gate = read_json(verify_ref(latest['admission_ref'], ROOT))
    policies = {r['definition_id']: r for r in read_json(verify_ref(gate['policy_manifest_ref'], ROOT))['records']}
    selection = read_json(verify_ref(gate['selection_ref'], ROOT))
    runtime = read_json(verify_ref(gate['runtime_ref'], ROOT))
    calendar = pd.DatetimeIndex(runtime['dates'])
    old_calendar = calendar[calendar <= '2025-12-01']
    recent = [c for c in selection['cohorts'] if c['end_date'] > '2025-12-01']
    require(len(recent) == 2 and min(c['formation_start'] for c in recent) == '2025-12-01', 'recent independent cohorts changed')
    records, unmatched, blocked = [], [], []
    folders = [OUT / 'input-preparation/extended-price-targets-v1'] + [PREP / n for n in FOLDERS]
    for folder in folders:
        extension_ref = ref(folder / 'extension.json')
        for record in read_json(verify_ref(extension_ref, ROOT))['records']:
            item = record['definition_id']
            if 'targets_ref' not in record:
                blocked.append(dict(definition_id=item, extension_ref=extension_ref, status=record['status']))
                continue
            if item not in policies:
                unmatched.append(dict(definition_id=item, extension_ref=extension_ref, reason='not_in_corrected37_primary_policy_manifest'))
                continue
            original_ref = policies[item]['targets_ref']
            a = pd.read_parquet(verify_ref(original_ref, ROOT)).set_index('formation_date')
            b = pd.read_parquet(verify_ref(record['targets_ref'], ROOT)).set_index('formation_date')
            require(a.index.difference(b.index).empty, 'original registered formation missing')
            native_delta = np.abs(a.to_numpy() - b.reindex(index=a.index, columns=a.columns).to_numpy())
            require(np.isfinite(native_delta).all() and native_delta.max() <= 1e-10, 'original registered-formation weights differ')
            days = old_calendar[old_calendar >= a.index.min()]
            aa = a.reindex(a.index.union(days)).sort_index().ffill().loc[days]
            bb = b.reindex(b.index.union(days)).sort_index().ffill().reindex(index=days, columns=a.columns)
            delta = np.abs(aa.to_numpy() - bb.to_numpy())
            require(np.isfinite(delta).all(), 'extended daily intention grid incomplete')
            changed = days[(delta > 1e-10).any(axis=1)]
            added = b.index[(b.index >= a.index.min()) & (b.index <= old_calendar[-1])].difference(a.index)
            require(set(added.strftime('%Y-%m-%d')) <= {'2025-11-26', '2025-12-01'}, 'additional historical formation outside identified ending boundary')
            execution_changes = {}
            for delay in [1, 2]:
                positions = days.get_indexer(changed) + delay
                execution_changes[str(delay)] = days[positions[positions < len(days)]].strftime('%Y-%m-%d').tolist()
            initializations = []
            for cohort in recent:
                known = b.index[b.index <= cohort['formation_start']]
                require(len(known), 'recent cohort has no preceding registered extended target')
                initializations.append(dict(window_id=cohort['window_id'], formation_start=cohort['formation_start'],
                    preceding_extended_formation=str(known[-1].date()), initial_cash=100000., initial_holdings='empty'))
            records.append(dict(definition_id=item, extension_ref=extension_ref, original_targets_ref=original_ref,
                extended_targets_ref=record['targets_ref'], maximum_registered_formation_difference=float(native_delta.max()),
                maximum_daily_intention_difference=float(delta.max()), changed_original_daily_intentions=changed.strftime('%Y-%m-%d').tolist(),
                additional_original_horizon_formations=added.strftime('%Y-%m-%d').tolist(),
                changed_scheduled_target_days_by_delay=execution_changes, recent_initializations=initializations,
                old_grid_account_alias_allowed=False, formal_pit_qualification=False))
    write_json(out / 'audit.json', dict(status='extended_grid_boundaries_identified_not_account_admission', records=records,
        unmatched_original_policy_records=unmatched, source_blocked_records=blocked, source_admission_ref=latest['admission_ref'],
        selection_ref=gate['selection_ref'], code_refs=[ref(out / Path(__file__).name)],
        source_queries=0, provider_calls=0, candidate_returns_computed=0, seconds=time.perf_counter() - started,
        execution_policy='The15 original cohorts use their original frozen target calendars and audited batch40 identities. Only the2 independent recent cohorts may consume these separately registered extended calendars after source admission. Never reuse a batch40 account as an extended-grid account.',
        interpretation='Earlier prefix checks compared the original registered formations. The longer calendar can enable2025-11-26, previously omitted near the original ending boundary, and a new terminal2025-12-01 decision. Scheduled orders from the latter fall outside the original account horizon. The former could change old account paths if reused there. Preserve these differences and the original end-dependent timing limitations; no claim of complete daily-history equivalence, prospective evidence or deployment eligibility.'))
    print(dict(records=len(records), changed_daily_intentions=sum(bool(r['changed_original_daily_intentions']) for r in records),
        changed_original_scheduled_paths=sum(bool(r['changed_scheduled_target_days_by_delay']['1']) for r in records), source_blocked=len(blocked)), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    main(Path(parser.parse_args().out))
