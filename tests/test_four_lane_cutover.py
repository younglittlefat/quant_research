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
    monkeypatch.setattr(routing, 'daily_release', lambda: tmp_path)
    monkeypatch.setattr(PlanRegistry, 'get', lambda *args: plan)
    monkeypatch.setattr(routing.subprocess, 'check_output', lambda *args, **kwargs: pytest.fail('unexpected dispatch'))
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
