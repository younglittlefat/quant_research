"""Read-only original progress checks for the remaining native lane tasks.

This invokes the unchanged delivery.progress and period_coverage functions.
It cannot publish, execute accounts, change a session or adopt closure counts.
Large outputs and original snapshots must remain on NAS.
"""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import time
from unittest.mock import patch

from validate_round13_aer_preparation import read, reference, save
from round13_fixture_storage import ReadOnlyProduction
from quant_research.adapters import central
from quant_research.continuity import central_ledger, delivery, period_coverage as pc, session
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


TASKS = {
    'FIRE': ('bank_fire_cashflow', 'research-period-fire-20261009', 1576),
    'trend': ('trend_following', 'research-period-trend-20261006', 344),
    'stocks': ('equity_market_neutral', 'research-period-emn-20261006', 120),
    'FSTA': ('financial_sector_tactical_allocation', 'research-period-fsta-20261006', 128),
}


class ReadOnlyLedger(central_ledger.MySQLResearchLedger):
    @contextmanager
    def _transaction(self):
        with self.store.connection() as connection, connection.cursor() as cursor:
            yield cursor

    def _save(self, *args, **kwargs):
        raise AssertionError('Original progress audit cannot write the ledger')


def audit(root, label):
    workspace = Path.cwd()
    assert resolved_nas_unc(root) is not None and not root.exists()
    root.mkdir(parents=True)
    save(root / 'invocation.json', dict(
        command='unchanged delivery.progress(materialized authoritative task, state, workspace)',
        lane=label, started_at=datetime.now().astimezone().isoformat(),
        code_ref=reference(__file__), original_progress_ref=reference(delivery.__file__),
        metadata_only_driver=True, financial_calls_authorized=False,
        automatic_retry=False, local_projection_writes=False))
    production = ReadOnlyProduction()
    lane, run_id, denominator = TASKS[label]
    started = time.perf_counter()
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        ledger = ReadOnlyLedger(lane, workspace=workspace, store=production)
        status = ledger.status()
        body, revision = production.get('research_session', lane + '/' + run_id)
        assert body['lane'] == lane and body['run_id'] == run_id
        assert canonical_hash(body) == revision
        body_ref = save(root / 'original-compact-session.json', body)
        state_ref = save(root / 'original-ledger-status.json', status)
        plan = pc.load_plan(body['period_plan_ref'], workspace, lane=lane, started_at=body['started_at'])
        ids, _ = pc.load_scope(body, plan[0], workspace)
        assert len(ids) * len(pc.cohorts(plan[0])) == denominator
        print(json.dumps(dict(lane=label, phase='original_progress_started',
                              native_definitions=len(ids), denominator=denominator), ensure_ascii=False), flush=True)
        materialized = session.materialize_session_body(body, workspace)
        progress_started = time.perf_counter()
        original_inspect = delivery.inspect_comparison
        returned = 0

        def observed_inspect(*args, **kwargs):
            nonlocal returned
            result = original_inspect(*args, **kwargs)
            returned += 1
            if returned % 10 == 0:
                print(json.dumps(dict(lane=label, original_inspections_returned=returned,
                    registered_comparisons=len(materialized['comparisons']),
                    elapsed_progress_seconds=time.perf_counter()-progress_started)), flush=True)
            return result  # The original tuple and every field are unchanged.

        with patch.object(delivery, 'inspect_comparison', observed_inspect):
            result = delivery.progress(materialized, status['state'], workspace, store=production)
        progress_seconds = time.perf_counter() - progress_started
        raw_ref = save(root / 'original-task-progress.json', result)
        after, after_revision = production.get('research_session', lane + '/' + run_id)
        assert after == body and after_revision == revision and ledger.status() == status
    coverage = result['period_coverage']
    assert coverage['planned'] == denominator
    summary = dict(schema='round13_original_lane_progress_readonly', lane=label,
        status='original_progress_returned', source_version=status['state']['active_version'],
        body_ref=body_ref, ledger_ref=state_ref, production_session_revision=revision,
        raw_progress_ref=raw_ref, planned=denominator, completed=coverage['completed'],
        remaining=len(coverage['missing_cohorts']), coverage_errors=coverage.get('errors', []),
        accepted_data_exceptions=coverage.get('accepted_data_exceptions', []),
        progress_seconds=progress_seconds, wall_seconds=time.perf_counter()-started,
        production_SQL_writes=0, financial_calls=0, new_PUBLIC_calls=0,
        normal_samples_added=0, adopted_to_status=False)
    save(root / 'audit-summary.json', summary)
    print(json.dumps(summary, ensure_ascii=False), flush=True)


def classify(root, label):
    workspace = Path.cwd()
    summary = read(reference(root / 'audit-summary.json'))
    body = read(summary['body_ref'])
    progress = read(summary['raw_progress_ref'])
    coverage = progress['period_coverage']
    lane, _, denominator = TASKS[label]
    production = ReadOnlyProduction()
    with patch.object(central, 'CentralStore', lambda *a, **k: production), central.read_evidence_operation():
        plan = pc.load_plan(body['period_plan_ref'], workspace, lane=lane, started_at=body['started_at'])
        ids, _ = pc.load_scope(body, plan[0], workspace)
        aliases, _ = pc.definition_bindings(body, plan[0], workspace)
        windows = pc.cohorts(plan[0])
        registered = {}
        outside = []
        for spec in body['comparisons']:
            cid = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
            if cid not in ids:
                outside.append(spec['comparison_id'])
                continue
            cohorts = [c for c, days in windows.items()
                       if spec['window'] == dict(start=days[0], end=days[-1])]
            for cohort in cohorts:
                registered.setdefault(cid+'/'+cohort, []).append(spec)
        rows = []
        observed = {r['comparison_id']: r for r in progress['candidates']}
        exceptions = {r['candidate_id']+'/'+r['cohort']: r
                      for r in coverage.get('accepted_data_exceptions', [])}
        for missing in coverage['missing_cohorts']:
            key = missing['candidate_id']+'/'+missing['cohort']
            specs = registered.get(key, [])
            deliveries = [d for d in body['deliveries']
                          if d.get('comparison_id') in {s['comparison_id'] for s in specs}]
            completed = [d for d in deliveries
                         if d['status'] == 'completed' and d.get('result_ref') and d.get('economic_review_ref')]
            if key in exceptions:
                kind = 'evidence_blocked'
                reason = 'Original source/data exception is retained in the denominator, not an executed or closed cell'
            elif completed:
                kind = 'NAS_recoverable'
                reason = 'Original completed delivery is only a retrieval lead; full original account and review readback required'
            elif not specs:
                kind = 'requires_new_M'
                reason = 'No registered comparison for this native definition and exact frozen cohort; full-NI cache lookup still required'
            else:
                kind = 'evidence_blocked'
                reason = 'Registered exact-cohort attempt is incomplete; original attempt and progress errors retained, not a permanent impossibility claim'
            rows.append(dict(**missing, cell_key=key, classification=kind, reason=reason,
                registered_comparisons=specs, deliveries=deliveries,
                original_source_exception=exceptions.get(key),
                original_progress_rows=[observed[s['comparison_id']] for s in specs if s['comparison_id'] in observed]))
    counts = {k: 0 for k in ('NAS_recoverable', 'requires_new_M', 'outside_native_scope', 'evidence_blocked')}
    counts.update(Counter(r['classification'] for r in rows))
    assert len(rows) == len({r['cell_key'] for r in rows})
    assert sum(counts.values()) == denominator - coverage['completed'] == len(rows)
    save(root / 'four-way-classification.json', dict(
        schema='round13_original_lane_missing_four_way_classification', lane=label,
        audit_summary_ref=reference(root / 'audit-summary.json'), planned=denominator,
        original_machine_completed=coverage['completed'], counts=counts, rows=rows,
        outside_scope_historical_comparisons=outside, outside_scope_not_subtracted_from_denominator=True,
        credible_new_M_ETA_seconds=None, uncalibrated_model=True,
        production_SQL_writes=0, financial_calls=0, adopted_to_status=False))
    print(json.dumps(dict(lane=label, original_machine_completed=coverage['completed'],
                         counts=counts, coverage_errors=coverage.get('errors', [])), ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('audit', 'classify'))
    parser.add_argument('--lane', choices=TASKS, required=True)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    (audit if args.command == 'audit' else classify)(args.root, args.lane)


if __name__ == '__main__':
    main()
