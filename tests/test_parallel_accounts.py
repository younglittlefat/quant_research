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
    with pytest.raises(EvidenceError, match='parent and one worker'):
        runner.AccountWorkers(3, initializer=fixture.init, initargs=(100.0,))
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
