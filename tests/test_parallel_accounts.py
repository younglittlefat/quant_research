"""Independent accounts replayed in parallel processes keep identical books and references."""
import json
import os

import pandas as pd
import pytest

import parallel_accounts_fixture as fixture
from quant_research import runner
from quant_research.adapters.storage import RunStore
from quant_research.core.experiment import EvidenceError, canonical_hash


def _jobs(adapter, count=4):
    targets = pd.DataFrame({'formation_date': pd.to_datetime(['2024-01-01']*2), 'ts_code': ['A', 'B'],
                            'target_weight': [0.5, 0.5]})
    details = {'receipt': pd.DataFrame({'formation_date': pd.to_datetime(['2024-01-01']), 'source_qualified': [2]}),
               'decisions': [pd.Timestamp('2024-01-01')]}
    jobs = []
    for index in range(count):
        cost, delay = 1.+index, 1+index % 2
        identity = runner.account_identity(adapter, targets, details, cost=cost, delay=delay, withdrawal=False,
                                           computation_files={'lanes/fixture.py': 'f'*64})
        jobs.append({'account_id': canonical_hash(identity), 'identity': identity, 'targets': targets,
                     'details': details, 'cost': cost, 'delay': delay, 'withdrawal': False})
    return jobs


def test_parallel_replay_matches_the_serial_books_and_uses_a_worker():
    adapter = fixture.TinyAdapter()
    jobs = _jobs(adapter)
    with runner.AccountWorkers(2, initializer=fixture.init, initargs=(100.0,)) as workers:
        results = runner.compute_accounts_parallel(adapter, jobs, workers)
    assert set(results) == {job['account_id'] for job in jobs}
    pids = {pid for *_, pid in results.values()}
    assert any(pid != os.getpid() for pid in pids), 'the first job always goes to the worker'
    for job in jobs:
        _, serial, serial_audit, _ = runner._replay_account(adapter, job)
        tables, audit, seconds, _ = results[job['account_id']]
        pd.testing.assert_frame_equal(tables['daily_equity'], serial['daily_equity'], check_exact=True)
        assert audit == serial_audit and seconds >= 0


def test_a_worker_with_other_inputs_stops_the_whole_set():
    adapter = fixture.TinyAdapter()
    with pytest.raises(EvidenceError, match='parallel account worker inputs differ'):
        with runner.AccountWorkers(2, initializer=fixture.init, initargs=(200.0,)) as workers:
            runner.compute_accounts_parallel(adapter, _jobs(adapter, 3), workers)
    for count in (1, runner.ACCOUNT_PROCESS_LIMIT+1, 2.0):
        with pytest.raises(EvidenceError, match='parallel accounts use 2 to'):
            runner.AccountWorkers(count, initializer=fixture.init, initargs=(100.0,))
    with pytest.raises(EvidenceError, match='started account workers'):
        runner.compute_accounts_parallel(adapter, _jobs(adapter, 2), {'count': 2})


def test_precomputed_books_keep_the_serial_write_readback_and_reference(tmp_path):
    adapter = fixture.TinyAdapter()
    job = _jobs(adapter, 1)[0]
    arguments = dict(cost=job['cost'], delay=job['delay'], withdrawal=False)
    serial_daily, serial_ref = runner.execute_account(adapter, RunStore(tmp_path/'serial'), RunStore(tmp_path/'e1'),
        job['account_id'], job['identity'], job['targets'], job['details'], **arguments)
    _, tables, audit, seconds = runner._replay_account(adapter, job)
    parallel_daily, parallel_ref = runner.execute_account(adapter, RunStore(tmp_path/'parallel'), RunStore(tmp_path/'e2'),
        job['account_id'], job['identity'], job['targets'], job['details'], **arguments,
        precomputed=(tables, audit, seconds, 4242))
    assert parallel_ref == serial_ref and parallel_ref['cache_origin'] == 'computed' and not parallel_ref['reused']
    pd.testing.assert_frame_equal(parallel_daily['daily_equity'], serial_daily['daily_equity'], check_exact=True)
    events = [json.loads(line) for path in (tmp_path/'e2').glob('events*.jsonl')
              for line in path.read_text(encoding='utf-8').splitlines()]
    assert any(row.get('phase') == 'account_parallel_replay_and_audit' and row.get('worker_pid') == 4242 for row in events)
    assert not any(row.get('stage') == 'account_replay_and_audit' for row in events)


def test_campaign_rejects_unclear_or_recovery_parallel_options(tmp_path):
    with pytest.raises(EvidenceError, match='started by the caller'):
        runner._run_campaign(fixture.TinyAdapter(), tmp_path, account_workers={'count': 2, 'prepare': []})
    with runner.AccountWorkers(2, initializer=fixture.init, initargs=(100.0,)) as workers:
        with pytest.raises(EvidenceError, match='original serial path'):
            runner._run_campaign(fixture.TinyAdapter(), tmp_path, execution_recovery_ref={'path': 'x', 'sha256': 'y'},
                                 account_workers=workers)


def test_a_worker_that_cannot_prepare_reports_why():
    adapter = fixture.TinyAdapter()
    with pytest.raises(EvidenceError, match='worker preparation failed'):
        with runner.AccountWorkers(2, ({'entrypoint': {}}, {}, '.', 'candidate')) as workers:
            runner.compute_accounts_parallel(adapter, _jobs(adapter, 3), workers)


def test_process_count_follows_the_caps_and_measured_memory():
    gib = 1 << 30
    count = lambda pending, **kw: runner.account_process_count(pending, **{
        'allowed': 8, 'cores': 8, 'budget': 4*gib, 'parent_bytes': gib//2, 'worker_bytes': gib//2, **kw})
    assert count(1) == 1 and count(0) == 1
    assert count(21) == 8                                                 # cores and the allowance bind
    assert count(21, allowed=2) == 2 and count(21, cores=3) == 3 and count(5) == 5
    assert count(21, parent_bytes=int(.58*gib), worker_bytes=int(.58*gib)) == 6   # FIRE-sized processes
    assert count(10, parent_bytes=int(2.3*gib), worker_bytes=int(2.3*gib)) == 1   # EMN-sized: stays serial
    assert count(10, worker_bytes=0) == 1                                 # no memory reading: serial


def test_more_than_two_processes_spawn_late_stay_exact_and_are_guarded():
    adapter = fixture.TinyAdapter()
    jobs = _jobs(adapter, 7)
    # A large budget, so the memory of a long test process cannot lower the planned count.
    with runner.AccountWorkers(4, initializer=fixture.init, initargs=(100.0,), start=False, budget=1 << 40) as workers:
        assert workers.check() is None and not workers.pool._processes, 'no worker before the plan'
        results = runner.compute_accounts_parallel(adapter, jobs, workers)
        plan, guard = workers.plan_record, workers.guard
    assert plan['processes'] == min(4, plan['performance_cores']) and plan['prepared_parent_bytes'] > 0
    assert plan['memory_guard']['status'] == 'applied' and plan['memory_guard']['members'] == plan['processes']-1
    assert guard.limit >= plan['prepared_parent_bytes']
    # All planned workers spawned and joined the guard; which of them took jobs depends on start-up order.
    assert any(pid != os.getpid() for *_, pid in results.values())
    for job in jobs:
        _, serial, serial_audit, _ = runner._replay_account(adapter, job)
        tables, audit, _, _ = results[job['account_id']]
        pd.testing.assert_frame_equal(tables['daily_equity'], serial['daily_equity'], check_exact=True)
        assert audit == serial_audit


def test_trial_jobs_name_their_role_in_parent_and_workers():
    adapters = {'a': fixture.TinyAdapter(), 'b': fixture.TinyAdapter()}
    jobs = [dict(job, role='ab'[k % 2]) for k, job in enumerate(_jobs(adapters['a'], 6))]
    with runner.AccountWorkers(3, initializer=fixture.init_roles, initargs=(100.0,), start=False) as workers:
        results = runner.compute_accounts_parallel(adapters, jobs, workers)
    assert set(results) == {job['account_id'] for job in jobs}
    for job in jobs:
        _, serial, _, _ = runner._replay_account(adapters[job['role']], job)
        pd.testing.assert_frame_equal(results[job['account_id']][0]['daily_equity'], serial['daily_equity'], check_exact=True)


def _saved(tmp_path, adapter, count=5):
    store = RunStore(tmp_path/'run')
    jobs = []
    for k, job in enumerate(_jobs(adapter, count)):
        runner.execute_account(adapter, store, RunStore(tmp_path/'events'), job['account_id'], job['identity'],
                               job['targets'], job['details'], cost=job['cost'], delay=job['delay'], withdrawal=False)
        jobs.append({'key': f'role{k}:normal', 'role': 'a', 'account_id': job['account_id'], 'identity': job['identity'],
                     'root': str(store.root), 'targets': job['targets'], 'cost': job['cost']})
    return store, jobs


def test_parallel_audits_match_the_serial_audits_and_use_a_worker(tmp_path):
    adapter = fixture.TinyAdapter()
    store, jobs = _saved(tmp_path, adapter)
    with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(100.0,), start=False) as workers:
        results = runner.audit_accounts_parallel(adapter, jobs, workers)
    assert set(results) == {job['key'] for job in jobs}
    assert any(pid != os.getpid() for *_, pid in results.values())
    for job in jobs:
        tables, _ = store.load_account(job['account_id'], job['identity'], required=True)
        audit, daily, _ = results[job['key']]
        assert audit == adapter.audit(tables, job['targets'], job['cost'])
        pd.testing.assert_frame_equal(daily, tables['daily_equity'], check_exact=True)


def test_parallel_audits_refuse_another_auditor_or_changed_books(tmp_path):
    adapter = fixture.TinyAdapter()
    store, jobs = _saved(tmp_path, adapter)
    with pytest.raises(EvidenceError, match='worker auditor differs'):
        with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(200.0,), start=False) as workers:
            runner.audit_accounts_parallel(adapter, jobs, workers)
    target = next((store.root/'accounts'/jobs[0]['account_id']).glob('daily_equity*'))
    target.write_bytes(target.read_bytes()+b'x')
    with pytest.raises(EvidenceError):
        with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(100.0,), start=False) as workers:
            runner.audit_accounts_parallel(adapter, jobs, workers)


def test_a_probe_worker_sizes_the_plan_from_its_own_measured_memory():
    with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(100.0,), start=False, budget=1 << 40) as workers:
        processes = workers.plan(6, probe={'role': 'a'})
        plan = workers.plan_record
    assert processes == 2 and plan['worker_measured'] and 0 < plan['worker_estimate_bytes']
    assert plan['memory_guard']['status'] == 'applied' and plan['memory_guard']['members'] == 1
    with pytest.raises(EvidenceError, match='account worker preparation failed'):
        with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(100.0,), start=False) as workers:
            workers.plan(6, probe={'role': 'missing'})


def test_no_probe_worker_spawns_when_a_parent_sized_worker_would_not_fit():
    with runner.AccountWorkers(2, initializer=fixture.init_roles, initargs=(100.0,), start=False, budget=1) as workers:
        assert workers.start_probe({'role': 'a'}) is None
        assert workers.plan(6, probe={'role': 'a'}) == 1
        assert not workers.pool._processes and workers.guard is None
