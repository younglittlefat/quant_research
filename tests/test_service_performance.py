import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from engineering import limited_replay
from engineering import service_performance as benchmark
from quant_research_backtest_service.protocol import ServiceError
from quant_research_backtest_service.worker import RUNNERS
from test_backtest_service import ACCOUNTS, TEST_BUILD, ArchiveFixture, QueueFixture, make_worker, plan


class BenchmarkQueue(QueueFixture):
    def result_for(self, run_id, principal):
        job = self.get(run_id)
        assert job['principal'] == principal and job['state'] == 'succeeded'
        return job['attestation']


@pytest.mark.parametrize('consumer_loses_archive', (False, True))
def test_loopback_client_retrieves_and_independently_verifies(tmp_path, monkeypatch, consumer_loses_archive):
    from quant_research_backtest_service import api as service_api

    requests = []
    approved = plan()
    queue = BenchmarkQueue()
    worker, api = make_worker(tmp_path, approved, queue)
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'fixture-previous-token')
    monkeypatch.setattr(benchmark, 'STATUS_POLL_SECONDS', .01)
    consumer = ArchiveFixture(worker.archive.archive_root)
    consumer.sizes = worker.archive.sizes
    archive_calls = []
    original_dispatch, original_resolve = api.dispatch, consumer.resolve_many

    def dispatch(method, path, authorization, raw_body):
        requests.append((method, path))
        return original_dispatch(method, path, authorization, raw_body)

    def resolve(digests):
        archive_calls.append(tuple(digests))
        return {} if consumer_loses_archive and len(archive_calls) == 2 else original_resolve(digests)

    def replay(execution, output):
        (output / 'example.txt').write_bytes(b'synthetic fixture')
        return {'complete': True}

    def verify(execution, output, result):
        return {'audit_version': 'fixture-v1', 'accounts': [{**ACCOUNTS[0], 'computation_id': '4' * 64,
                                                           'evidence': ['example.txt']}], 'evaluation': {'passing': 1}}

    monkeypatch.setattr(api, 'dispatch', dispatch)
    monkeypatch.setattr(consumer, 'resolve_many', resolve)
    monkeypatch.setitem(RUNNERS, 'historical', lambda archive, build: (replay, verify))
    constructor = service_api.HTTPServer
    auth = 'test_' + 'a' * 32
    if consumer_loses_archive:
        with pytest.raises(ServiceError, match='bundle_member_readback_failed'):
            benchmark._http_service(api, worker, approved, auth, consumer)
    else:
        result, manifest, stages = benchmark._http_service(api, worker, approved, auth, consumer)
        assert result['state'] == 'succeeded' and manifest['accounts'][0]['computation_id'] == '4' * 64
        assert 0 < stages['consumer_readback'] < stages['submit_through_consumer']
        assert len(archive_calls) == 2
    assert requests[0] == ('POST', '/runs')
    assert all(method == 'GET' and path == '/runs/' + queue.job['run_id'] for method, path in requests[1:-1])
    assert requests[-1] == ('GET', '/runs/' + queue.job['run_id'] + '/result')
    assert service_api.HTTPServer is constructor and os.environ['QR_BACKTEST_TOKEN'] == 'fixture-previous-token'


def test_frozen_baseline_consumer_reads_every_member(tmp_path, monkeypatch):
    output = tmp_path / 'output'
    output.mkdir()
    archive = ArchiveFixture(tmp_path / 'archive')
    consumer = ArchiveFixture(archive.archive_root)
    consumer.sizes = archive.sizes
    original_resolve = consumer.resolve_many
    read = []

    def resolve(digests):
        result = original_resolve(digests)
        read.extend(result)
        return result

    def stage(phase, capsule, path, *args, **kwargs):
        assert kwargs['install_src'] == tmp_path / 'previous-release' / 'src'
        (path / f'{phase}.txt').write_bytes(phase.encode('ascii'))
        return {'accounts': ACCOUNTS} if phase == 'historical-verify' else {'replayed': True}

    monkeypatch.setattr(benchmark, '_run_stage', stage)
    monkeypatch.setattr(consumer, 'resolve_many', resolve)
    args = SimpleNamespace(baseline_src=tmp_path / 'frozen-git-src', baseline_adapter=tmp_path / 'previous-release')
    _, _, objects, stages = benchmark._baseline(archive, args,
                                                plan(), output, consumer=consumer)
    assert set(read) == {entry['sha256'] for entry in objects.values()}
    assert stages['archive_readback'] > 0 and stages['consumer_readback'] > 0


def test_performance_rejects_verified_book_reuse_and_path_overlap(tmp_path, monkeypatch):
    from quant_research.core import nas_paths

    checkpoint = tmp_path / 'tests'
    install = tmp_path / 'install'
    metadata = {'archive_root': str(checkpoint / 'active')}
    monkeypatch.setattr(nas_paths, 'resolved_nas_unc', lambda path: str(path))
    assert benchmark._check_output(checkpoint / 'measurement', install, metadata)
    with pytest.raises(RuntimeError, match='archive or worker directory'):
        benchmark._check_output(checkpoint / 'active' / 'measurement', install, metadata)
    with pytest.raises(RuntimeError, match='verified book reuse'):
        benchmark._check_plan(plan(execution={'verified_reuse': {'root': 'already-verified'}}), TEST_BUILD)


@pytest.mark.skipif(os.name != 'nt', reason='Windows job accounting')
def test_job_guard_records_child_cpu_and_actual_commit(tmp_path):
    target = tmp_path / 'target.py'
    target.write_text('import subprocess, sys\nsubprocess.run([sys.executable, "-c", "sum(range(3000000))"], '
                      'check=True, creationflags=subprocess.CREATE_NO_WINDOW)\n', encoding='ascii')
    receipt = tmp_path / 'resources.json'
    limit = 256 * 2**20
    assert limited_replay.run_limited(target, [], limit_bytes=limit, minimum_available_bytes=0, receipt_path=receipt) == 0
    resources = json.loads(receipt.read_bytes())
    assert resources['status'] == 'applied' and 0 < resources['peak_job_commit_bytes'] <= limit
    assert resources['job_cpu']['processes'] >= 2
    assert resources['job_cpu']['user_seconds'] + resources['job_cpu']['kernel_seconds'] > 0
