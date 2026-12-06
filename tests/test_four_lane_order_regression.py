"""Fast contracts for the engineering runner and its signed-table consumer."""
import json

import pytest

from engineering import four_lane_order_regression as runner
from quant_research.core.experiment import canonical_hash


def test_failed_attempts_and_retries_are_included_in_client_wall():
    t = [0.]
    clock = runner.RunClock(lambda: t[0])
    with pytest.raises(OSError):
        with clock.stage('submit'):
            t[0] += 60
            raise OSError('response lost')
    t[0] += 3
    with clock.stage('submit'):
        with pytest.raises(ValueError, match='Overlapping'):
            with clock.stage('worker'):
                pass
        t[0] += 280
    report = clock.report()
    assert report['wall_seconds'] == 343 and report['other_seconds'] == 3
    assert [(s['seconds'], s['succeeded']) for s in report['client_stages']] == [(60, False), (280, True)]
    assert report['worker_cpu_seconds'] is None and report['peak_worker_rss_bytes'] is None


def events(rows):
    for n, (state, seconds) in enumerate(rows):
        value = dict(sequence=n, state=state, stage_seconds=seconds)
        yield n, canonical_hash(value), json.dumps(value)


def test_worker_timer_preserves_failed_cost_and_unknown_stages():
    rows = list(events([('queued', None), ('replaying', None), ('verifying', 4.), ('verification_failed', 9.)]))
    assert runner.worker_stages(rows) == dict(replay=4, audit=9, seal=None)
    success = list(events([('verifying', 4.), ('sealing', 9.), ('succeeded', 3.), ('succeeded', None)]))
    assert runner.worker_stages(success) == dict(replay=4, audit=9, seal=3)
    for bad in [rows[1:], rows[::-1], [(0, '0'*64, rows[0][2])]]:
        with pytest.raises(ValueError, match='sequence or digest'):
            runner.worker_stages(bad)


@pytest.mark.parametrize('failure', ['prepare-orders', 'submit', 'replay_failed', 'verification_failed',
                                     'seal_failed', 'verify'])
def test_four_lane_public_client_never_consumes_failed_result(monkeypatch, tmp_path, failure):
    monkeypatch.setattr(runner, 'prepare', lambda args: tmp_path/'spec.json')
    monkeypatch.setattr(runner.time, 'sleep', lambda _: None)
    commands = []
    terminal = failure.endswith('failed')

    def client(command, *args):
        commands.append(command)
        if command == failure:
            raise ValueError(failure)
        if command == 'prepare-orders':
            return {'definition_sha256': '1'*64}
        if command == 'submit':
            return {'state': 'queued', 'run_id': 'r', 'created_at': '2000-01-01T00:00:00+00:00'}
        if command == 'status':
            return {'state': failure if terminal else 'succeeded'}
        raise AssertionError(command)

    clock = runner.RunClock()
    with pytest.raises((ValueError, AssertionError), match=failure):
        runner.fresh('trend', tmp_path, tmp_path, 'a'*64, tmp_path, client, 'fixture', False, clock)
    if terminal:
        assert commands == ['prepare-orders', 'submit', 'status']
    assert clock.report()['client_stages'][-1]['succeeded'] is False


def test_signed_matrix_rejects_duplicate_roles_tables_and_missing_books():
    a = dict(role='candidate', cohort='continuous', scenario='normal', computation_id='q',
             evidence=[dict(path='accounts/q/nav.parquet')])
    assert set(runner.financial_tables({'accounts': [a]})) == {('candidate','continuous','normal')}
    for rows, reason in [([a, a], 'Duplicate signed account'),
                         ([dict(a, evidence=a['evidence']*2)], 'Ambiguous signed table'),
                         ([dict(a, evidence=[dict(path='outside/nav.parquet')])], 'Missing signed')]:
        with pytest.raises(ValueError, match=reason):
            runner.financial_tables({'accounts': rows})


def test_verified_existing_job_cannot_count_as_a_fresh_speed_measurement(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, 'prepare', lambda args: tmp_path/'spec')
    def client(command, *args):
        if command == 'prepare-orders':
            return {'definition_sha256': '2'*64}
        if command == 'submit':
            return {'state': 'succeeded', 'run_id': 'old', 'created_at': '2000-01-01T00:00:00+00:00'}
        assert command == 'verify'
    args = ('fire', tmp_path, tmp_path, '2'*64, tmp_path, client, 'fixture')
    with pytest.raises(ValueError, match='reused an earlier job'):
        runner.fresh(*args, True, runner.RunClock())
    assert runner.fresh(*args, False, runner.RunClock()) == ('old', True)


def test_empty_signed_parquet_cannot_hide_a_schema_metadata_change(tmp_path):
    import hashlib
    import pyarrow as pa
    import pyarrow.parquet as pq
    def fixture(version):
        path = tmp_path/(version+'.parquet')
        schema = pa.schema([('cash', pa.float64())], metadata={b'unit': version.encode()})
        pq.write_table(pa.Table.from_pylist([], schema=schema), path)
        ref = dict(path='q/cash.parquet', bytes=path.stat().st_size, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        account = dict(role='base', cohort='continuous', scenario='normal', computation_id='q', evidence=[ref])
        return {}, dict(accounts=[account], evaluation={}), {ref['path']:path}
    a, b = fixture('yuan'), fixture('cents')
    assert runner.compare(a, a, 1) == 1
    with pytest.raises(AssertionError, match='cash.parquet'):
        runner.compare(a, b, 1)


def test_c889_fresh_fixture_recreates_its_registered_process_once():
    env = {'PYTHONHASHSEED':'0', 'SCOPE':'keep'}
    admitted = runner.frozen_process_env('aer', True, env)
    assert admitted['PYTHONHASHSEED'] == '20261020' and admitted['SCOPE'] == 'keep'
    assert all(admitted[name] == '1' for name in
               ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    assert runner.frozen_process_env('aer', True, admitted) is None
    assert runner.frozen_process_env('aer', False, env) is None
    assert runner.frozen_process_env('trend', True, env) is None
