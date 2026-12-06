"""Verify signed four-lane research fixtures or rerun one on an isolated Rust service."""
import argparse
import json
from contextlib import ExitStack, contextmanager
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from types import SimpleNamespace

import pandas as pd
import pyarrow.parquet as pq
from quant_research.core.experiment import canonical_hash
from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.jobs import MySQLJobs
from ops.backtest_service.admit_research_orders import prepare
from ops.backtest_service.compare_signed_books import compare_table
from ops.backtest_service.compare_trend_execution_cost import account_rows, issued_round
from ops.backtest_service.review_order_cashflows import review
from quant_research_backtest_service import dividend_first_round, dividend_search
from quant_research_backtest_service.trend_round import LIVE_DAILY_SLIPPAGE
from quant_research_signal_runtime.dividend_search_review import recalculate


REFERENCE = 'rust-complete-research-a3f093fe3f0c'
# Source installation, frozen study or strategy, signed reference run, number of funded cells.
CASES = {
    'trend': ('rust-complete-research-c71c3baaeefa', 'db0a3314a96b9829fce0e161606dc5443f5d62c78fedcaa0a4e3f37736857319',
              '9f7aa2153cec420987010884eddb855b', 66),
    'fire': ('rust-complete-research-07c6149357b9', 'f7eeca62b85f79436ea7af5d64c203b836d345f765f55e5ecaeddb24820bc027',
             '563cd1e2b60e47c8aa4ebab43162cc3c', 26),
    'aer': ('rust-complete-research-a0014f38f398', '791ecff5e2c5bed0aae3d4c566ba0b04fec307fc4d8bf1a0da9c1559bf90e003',
            '124a8949a4594770bb662e91af6d44f6', 9),
    'dividend': ('rust-complete-research-a0014f38f398', '6af07fc049040b6acc0bdc9d358d304185b35b057dcda82236fa65b780981a2c',
                 'c6ab95cc8ffc4433a8dfb9b349632c62', 12),
}


def financial_tables(manifest):
    result = {}
    for row in manifest['accounts']:
        key = tuple(row[k] for k in ('role', 'cohort', 'scenario'))
        prefix = row['computation_id'] + '/'
        if key in result:
            raise ValueError(f'Duplicate signed account {key}')
        result[key] = {}
        for ref in row['evidence']:
            if ref['path'].startswith((prefix, 'accounts/' + prefix)) and ref['path'].endswith('.parquet'):
                name = Path(ref['path']).name
                if name in result[key]:
                    raise ValueError(f'Ambiguous signed table {key} {name}')
                result[key][name] = ref
        if not result[key]:
            raise ValueError(f'Missing signed financial tables for {key}')
    return result


def compare(reference, observed, expected_cells):
    _, old, old_files = reference
    _, new, new_files = observed
    a, b = financial_tables(old), financial_tables(new)
    assert a.keys() == b.keys() and len(a) == expected_cells
    count = 0
    for account in a:
        assert a[account].keys() == b[account].keys(), account
        for name, ref in a[account].items():
            other = b[account][name]
            check = compare_table(name, ref, other, old_files, new_files, None)
            assert check['status'] in ('same_signed_bytes', 'same_values'), (account, check)
            if check['status'] == 'same_values':
                old_schema = pq.read_schema(old_files[ref['path']])
                new_schema = pq.read_schema(new_files[other['path']])
                assert old_schema.equals(new_schema, check_metadata=True), (account, name, old_schema, new_schema)
            count += 1
    for field in ('comparisons', 'stress_reference', 'activity', 'trend_attribution'):
        if field in old['evaluation']:
            assert old['evaluation'][field] == new['evaluation'][field], field
    return count


def workload(case, manifest, files):
    order_table = {'trend': 'fills', 'aer': 'order_ledger', 'fire': 'orders', 'dividend': 'orders'}[case]
    counts = {'account_days': 0, 'order_rows': 0}
    sizes = {}
    for tables in financial_tables(manifest).values():
        for metric, table in [('account_days', 'daily_equity'), ('order_rows', order_table)]:
            ref = tables[table+'.parquet']
            digest = ref['sha256']
            if digest not in sizes:
                sizes[digest] = pq.read_metadata(files[ref['path']]).num_rows
            counts[metric] += sizes[digest]
    return counts


def review_dividend(plan, manifest, files):
    formation = pd.read_parquet(files['research/formation.parquet'])
    keys = ('role', 'cohort', 'scenario')
    bindings = {tuple(r[k] for k in keys): r for r in plan['execution']['accounts']}
    for row in manifest['accounts']:
        key = {k: row[k] for k in keys}
        ref = bindings[tuple(key.values())]['input_ref']
        account = json.loads(files['inputs/' + ref['sha256'] + '.json'].read_bytes())['account']
        calendar = pd.DatetimeIndex(account['sessions'])
        prefix = row['computation_id'] + '/'
        books = {name: pd.read_parquet(files[prefix + name + '.parquet']) for name in dividend_first_round.TABLES}
        audit = json.loads(files[prefix + 'audit.json'].read_bytes())
        original = dividend_search.evaluate(key, books, formation.loc[formation.role == row['role']], calendar)
        assert original['status'] == audit['status'] and original['metrics'].keys() == audit['metrics'].keys()
        for metric, value in original['metrics'].items():
            other = audit['metrics'][metric]
            if isinstance(value, float):
                assert abs(other-value) < 1e-7, (key, metric)
            else:
                assert value == other, (key, metric)
        start,end = dividend_first_round.bounds(row['cohort'])
        recalculate(books, account['initial_cash'], audit['metrics'], calendar[(calendar>=start) & (calendar<=end)])


class RunClock:
    """Non-overlapping public-client spans, including failed calls. Child processes are separate."""
    def __init__(self, now=time.perf_counter):
        self.now = now
        self.start = now()
        self.spans = []
        self.active = False

    @contextmanager
    def stage(self, name):
        if self.active:
            raise ValueError('Overlapping client stages')
        self.active = True
        start = self.now()
        ok = False
        try:
            yield
            ok = True
        finally:
            self.spans.append(dict(stage=name, seconds=self.now()-start, succeeded=ok))
            self.active = False

    def report(self):
        wall = self.now()-self.start
        residual = wall-sum(s['seconds'] for s in self.spans)
        if self.active or not math.isfinite(residual) or residual < -1e-8:
            raise ValueError('Inconsistent service timing')
        return dict(wall_seconds=wall, client_stages=self.spans, other_seconds=max(residual, 0.),
                    worker_cpu_seconds=None, peak_worker_rss_bytes=None)


def worker_stages(events):
    phases = {'verifying': 'replay', 'replay_failed': 'replay',
              'sealing': 'audit', 'verification_failed': 'audit',
              'succeeded': 'seal', 'seal_failed': 'seal'}
    durations = dict.fromkeys(('replay', 'audit', 'seal'))
    for i, (number, digest, body) in enumerate(events):
        event = json.loads(body)
        if number != i or event['sequence'] != i or canonical_hash(event) != digest:
            raise ValueError('Worker timing event sequence or digest differs')
        duration = event['stage_seconds']
        if duration is not None:
            if type(duration) not in (float, int) or not math.isfinite(duration) or duration < 0:
                raise ValueError('Invalid worker duration')
            phase = phases[event['state']]
            durations[phase] = (durations[phase] or 0) + duration
    return durations


def read_worker_stages(settings, run):
    jobs = MySQLJobs(CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root']),
                     settings['environment'])
    with jobs.store.connection() as con, con.cursor() as cursor:
        cursor.execute(f'SELECT event_no,sha256,body FROM {jobs.event_table} '
                       'WHERE environment=%s AND run_id=%s ORDER BY event_no', (jobs.environment, run))
        return worker_stages(cursor.fetchall())


def fresh(case, release, source, digest, output, client, trial, measured, clock):
    trend = case == 'trend'
    with clock.stage('form'):
        spec = prepare(SimpleNamespace(source_release=source, release=release, output=output,
            order_trial=trial, trial_id='engineering-five-of-nine-r85-2026' if trend else None,
            definition_sha256=digest if trend else None, formed_study_sha256=None if trend else digest,
            candidate=None, cohort=None))
    with clock.stage('register'):
        registered = client('prepare-orders', '--spec', str(spec))
    submitted_at = datetime.now(timezone.utc)
    with clock.stage('submit'):
        result = client('submit', '--trial-id', trial, '--definition-sha256', registered['definition_sha256'],
                        '--idempotency-key', trial + '-' + registered['definition_sha256'])
    run = result['run_id']
    reused = datetime.fromisoformat(result['created_at']) < submitted_at
    if measured and reused:
        raise ValueError('Timing requires a new trial and run; this submission reused an earlier job')
    with clock.stage('wait_for_worker'):
        while result['state'] in ('queued', 'replaying', 'verifying', 'sealing'):
            time.sleep(5)
            result = client('status', run)
        assert result['state'] == 'succeeded', result
    with clock.stage('verify_tables'):
        client('verify', run, trial, registered['definition_sha256'], '--tables')
    return run, reused


def frozen_process_env(case, fresh, env):
    if case == 'aer' and fresh:
        # C889's admitted batch includes the Python hash probe and numerical thread counts.
        expected = dict(PYTHONHASHSEED='20261020', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
                        MKL_NUM_THREADS='1', NUMEXPR_NUM_THREADS='1')
        if any(env.get(key) != value for key, value in expected.items()):
            return {**env, **expected}
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=CASES)
    parser.add_argument('--release', type=Path, help='Override the daily Rust service with an isolated installation')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--run', help='Existing run on this installation (read only)')
    group.add_argument('--fresh-output', type=Path, help='New directory for an operator formation; requires a running service and worker')
    parser.add_argument('--order-trial', help='Distinct trial for a fresh timing sample')
    parser.add_argument('--max-wall-seconds', type=float, help='Budget from operator formation through signed readback')
    parser.add_argument('--profile-output', type=Path, help='New Windows engineering directory for client RSS and host CPU/SMB samples')
    args = parser.parse_args()
    if args.max_wall_seconds is not None and not (args.fresh_output and args.order_trial
            and math.isfinite(args.max_wall_seconds) and args.max_wall_seconds > 0):
        parser.error('A positive wall-clock budget requires --fresh-output and a unique --order-trial')
    if args.profile_output and (os.name != 'nt' or not args.fresh_output or not args.order_trial):
        parser.error('Profiling requires Windows, --fresh-output and a unique --order-trial')
    child_env = frozen_process_env(args.case, args.fresh_output, os.environ)
    if child_env is not None:
        raise SystemExit(subprocess.call([sys.executable, '-B', __file__, *sys.argv[1:]], env=child_env))
    from ops.backtest_service.routing import daily_release
    release = args.release.resolve(strict=True) if args.release else daily_release()
    config = json.loads((release/'installation.json').read_bytes())
    assert config['environment'] == 'engineering'
    source, digest, original_run, count = CASES[args.case]
    reference = issued_round(release.parent/REFERENCE, original_run, runner='historical')
    if args.fresh_output:
        env = dict(os.environ, QR_BACKTEST_EXPECT_SUBMIT_BUILD=config['build_sha256'])
        env.pop('QR_BACKTEST_INSTANCE', None)
        if args.release:
            env['QR_BACKTEST_RELEASE_NAME'] = release.name
        else:
            env.pop('QR_BACKTEST_RELEASE_NAME', None)
        script = Path(__file__).resolve().parents[2]/'ops/backtest_service/client.ps1'
        def client(*arguments):
            command = [shutil.which('pwsh') or 'powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), *arguments]
            return json.loads(subprocess.check_output(command, env=env))
        with ExitStack() as observations:
            if args.profile_output:
                if __package__:
                    from .service_performance import _observe
                else:
                    from service_performance import _observe
                from quant_research_signal_runtime.observation import observe_process
                args.profile_output.mkdir(parents=True, exist_ok=False)
                observations.enter_context(_observe(args.profile_output, Path(config['archive_root']).anchor, 0))
                observations.enter_context(observe_process(output=args.profile_output/'client-tree.json'))
            clock = RunClock()
            try:
                run, reused = fresh(args.case, release, release.parent/source, digest, args.fresh_output, client,
                                    args.order_trial or 'four-lane-regression-' + args.case,
                                    args.max_wall_seconds is not None or bool(args.profile_output), clock)
            finally:
                timing = clock.report()
                print(json.dumps(timing), flush=True)
        elapsed = None if reused else timing['wall_seconds']
    else:
        run, elapsed = args.run, None
    observed = reference if release.name == REFERENCE and run == original_run else issued_round(release, run, runner='historical')
    if (args.fresh_output and args.release is None) or config.get('receipt_schema') == 'qr-backtest-result-v2':
        assert observed[1]['schema'] == config['receipt_schema'] == 'qr-backtest-result-v2' and 'key_id' not in observed[1]
        assert {'public_key_hex', 'key_file', 'audit_key_file', 'key_id'}.isdisjoint(config)
    cells = observed[1]['accounts']
    tables = compare(reference, observed, count)
    if args.case == 'trend':
        account_rows(observed[1], observed[2], LIVE_DAILY_SLIPPAGE)
        for row in cells:
            path = 'accounts/' + row['computation_id'] + '/manifest.json'
            identity = json.loads(observed[2][path].read_bytes())['identity']
            assert canonical_hash(identity) == row['computation_id']
    elif args.case == 'dividend':
        review_dividend(*observed)
    if args.case in ('fire', 'aer'):
        review(release, run, observed[0]['trial_id'], observed[0]['definition_sha256'])
    if args.case == 'aer':
        proof = json.loads(observed[2]['research/formation_ref.json'].read_bytes())
        assert proof['c889_base']['native_base_ref'] == json.loads(
            reference[2]['research/formation_ref.json'].read_bytes())['c889_base']['native_base_ref']
    print(json.dumps(dict(run_id=run, accounts=len(cells), tables=tables, wall_seconds=elapsed,
                          mode=('fresh_run' if elapsed is not None else 'signed_readback'),
                          workload=workload(args.case, observed[1], observed[2]),
                          cache_state='uncontrolled',
                          worker_stage_seconds=read_worker_stages(config, run),
                          environment=config['environment'], build_sha256=config['build_sha256'],
                          artifact=observed[1]['artifact_ref'])))
    if args.max_wall_seconds is not None and elapsed > args.max_wall_seconds:
        raise SystemExit(f'Full verified run took {elapsed:.2f}s; budget {args.max_wall_seconds:.2f}s')


if __name__ == '__main__':
    main()
