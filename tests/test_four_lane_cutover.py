import os
from pathlib import Path
import shutil
import sys
import subprocess
from types import SimpleNamespace

import pytest

from ops.backtest_service import routing
from ops.backtest_service.legacy_service import LegacyPlans
from quant_research.continuity import cli, order_service
from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.protocol import ServiceError


@pytest.mark.parametrize('lane', sorted(routing.RUST_LANES))
def test_daily_dispatch_and_legacy_refusal(lane, monkeypatch):
    ledger = SimpleNamespace(central_lane=lane)
    data = dict(trial_id='trial', definition_sha256='a' * 64, idempotency_key='request')
    monkeypatch.setattr(order_service, 'submit', lambda selected, **request: (selected, request))
    assert cli.dispatch_data(SimpleNamespace(action='run'), ledger, data) == (ledger, data)
    with pytest.raises(EvidenceError, match='admitted Rust'):
        cli.dispatch_data(SimpleNamespace(action='run'), ledger, {'trial_id': 'legacy'})
    registry = SimpleNamespace(get=lambda *_: {'lane': lane})
    with pytest.raises(ServiceError, match='lane_uses_rust_orders'):
        LegacyPlans(registry).get('trial', 'definition', 'research')
    assert not order_service.uses_orders(SimpleNamespace(central_lane=lane, fixture_id='offline'))
    with pytest.raises(EvidenceError, match='frozen Rust order plan'):
        order_service.reject_legacy_dispatch(ledger)


def test_shared_installation_continues_other_lanes(tmp_path, monkeypatch):
    lane = 'financial_sector_tactical_allocation'
    plan = {'lane': lane}
    assert LegacyPlans(SimpleNamespace(get=lambda *_: plan)).get('trial', 'definition', 'research') == plan
    assert not order_service.uses_orders(SimpleNamespace(central_lane=lane))
    native = tmp_path / 'releases' / 'new'
    native.mkdir(parents=True)
    (native / 'qr-backtest.exe').touch()
    old = tmp_path / 'releases' / 'old'
    (tmp_path / 'active-release.txt').write_text(str(old))
    (tmp_path / 'active-release-four-lane.txt').write_text(str(native))
    args = ['submit', '--trial-id', 'trial', '--definition-sha256', 'a' * 64]
    monkeypatch.setattr(routing, 'plan_lane', lambda release, _: lane if release == old else None)
    assert routing.route(tmp_path, args) == old
    monkeypatch.setattr(routing, 'plan_lane', lambda release, _: 'trend_following' if release == old else None)
    with pytest.raises(ValueError, match='requires Rust'):
        routing.route(tmp_path, args)
    monkeypatch.setattr(routing, 'plan_lane', lambda *_: None)
    assert routing.route(tmp_path, args) == native
    assert routing.route(tmp_path, ['submit-orders']) == native


def test_research_submission_binds_installed_plan_to_current_task(tmp_path, monkeypatch):
    from quant_research_backtest_service.protocol import PlanRegistry
    build = 'f' * 64
    plan = dict(lane='adaptive_etf_rotation', task_id='original-task', build_sha256=build,
                execution={'formation_contract': 'aer_reconstruction'})
    (tmp_path / 'plans').mkdir()
    (tmp_path / 'installation.json').write_text('{"build_sha256":"' + build + '"}')
    from quant_research_backtest_service import daily
    monkeypatch.setattr(daily, 'daily_release', lambda: tmp_path)
    monkeypatch.setattr(PlanRegistry, 'get', lambda *args: plan)
    monkeypatch.setattr(daily, 'request', lambda *args, **kwargs: pytest.fail('unexpected dispatch'))
    for lane, task in [('trend_following', 'original-task'), ('adaptive_etf_rotation', 'another-task')]:
        with pytest.raises(ValueError, match='differs from active lane'):
            routing.research_submit(lane, task, 'trial', 'a' * 64, 'key')


def test_read_retired_queue_keeps_original_principal_and_disclosure(tmp_path, monkeypatch):
    from hashlib import sha256
    from ops.backtest_service import legacy_service
    from quant_research_backtest_service.api import BacktestAPI
    from quant_research_backtest_service.protocol import require
    run = 'a' * 32
    credential = 'b' * 32
    def result_for(requested, principal):
        require((requested, principal) == (run, 'owner'), 'result_restricted', 403)
        return {'original': run}
    jobs = SimpleNamespace(result_for=result_for)
    api = BacktestAPI(jobs, None, {p: sha256(secret.encode()).hexdigest()
                                   for p, secret in [('owner', credential), ('other', 'c' * 32)]})
    monkeypatch.setattr(legacy_service, 'service', lambda _: api)
    monkeypatch.setenv('QR_BACKTEST_TOKEN', credential)
    assert legacy_service.historical_read(tmp_path, 'result', run) == {'original': run}
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'c' * 32)
    with pytest.raises(ServiceError, match='result_restricted'):
        legacy_service.historical_read(tmp_path, 'result', run)
    monkeypatch.setenv('QR_BACKTEST_TOKEN', 'd' * 32)
    with pytest.raises(ServiceError, match='authentication_required'):
        legacy_service.historical_read(tmp_path, 'result', run)

@pytest.mark.parametrize('failure,fallback', [
    (None, False), (('run_not_available', 404), True), (('result_restricted', 403), False),
    (('service_unavailable', 503), False), (('service_http_error', 404), False)])
def test_default_read_only_falls_back_for_unknown_run(tmp_path, monkeypatch, failure, fallback):
    native, old = tmp_path/'native', tmp_path/'old'
    (tmp_path/'active-release.txt').write_text(str(old))
    monkeypatch.setattr(routing, 'daily_release', lambda _: native)
    calls = []
    def read(release, action, run_id):
        calls.append((release, action, run_id))
        if release == native and failure:
            raise ServiceError(*failure)
        return {'run_id': run_id}
    monkeypatch.setattr(routing, 'request', read)
    if failure and not fallback:
        with pytest.raises(ServiceError, match=failure[0]):
            routing.read_default(tmp_path, 'result', 'run')
    else:
        assert routing.read_default(tmp_path, 'result', 'run') == (old if fallback else native, {'run_id':'run'})
    assert calls == [(native, 'result', 'run')] + ([(old, 'result', 'run')] if fallback else [])


@pytest.mark.skipif(os.name != 'nt', reason='Windows toolchain launcher')
def test_offline_toolchain_launches_from_installed_directory(tmp_path):
    install = tmp_path/'QuantResearch/Toolchains/rust-1.100.1-msvc'
    compiler = install/'toolchain/bin/cargo.exe'
    compiler.parent.mkdir(parents=True)
    shutil.copyfile(os.environ['COMSPEC'], compiler)
    launcher = Path(__file__).resolve().parents[1]/'ops/backtest_service/cargo.cmd'
    env = {k:v for k,v in os.environ.items() if k.upper() != 'CARGO_HOME'}
    env.update(LOCALAPPDATA=str(tmp_path), VSCMD_VER='fixture')
    output = subprocess.check_output([str(launcher), '/d', '/c', 'set', 'CARGO_HOME'], cwd=tmp_path, env=env, text=True)
    assert output.strip() == 'CARGO_HOME=' + str(install/'cargo-home')


def test_archived_launcher_loads_without_the_current_python_package(tmp_path):
    import json
    script = Path(__file__).resolve().parents[1]/'ops/backtest_service/legacy_service.py'
    program = "import json,runpy,sys; print(json.dumps(sorted(runpy.run_path(sys.argv[1])['RUST_LANES'])))"
    actual = subprocess.check_output([sys.executable, '-I', '-S', '-c', program, str(script)], cwd=tmp_path)
    assert json.loads(actual) == sorted(routing.RUST_LANES)
