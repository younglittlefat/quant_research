from copy import deepcopy
from pathlib import Path

from fastapi.testclient import TestClient
import pandas as pd
import pytest

from quant_research.lanes.adapters import REGISTRY
from quant_research_observatory.app import DashboardService, create_app, normalized_nav
from quant_research_observatory.benchmarks import BenchmarkStore


class Reader:
    store = object()
    def build_snapshot(self):
        raise OSError('Unavailable source with private connection details')


def service():
    return DashboardService(reader=Reader(), benchmarks=BenchmarkStore(object()),
                            live_loader=lambda: {'strategies': []})


def test_refresh_coalesces_submissions_and_unlocks_after_failed_read(monkeypatch):
    """28fe1a5a: one queued refresh, even at boot or with a slow data source."""
    from quant_research_observatory import app
    svc = service()
    jobs, now = [], [0.]
    monkeypatch.setattr(app.time, 'monotonic', lambda: now[0])
    monkeypatch.setattr(svc._worker, 'submit', jobs.append)
    try:
        assert svc.refresh() is True and jobs == [svc._refresh]
        assert svc.refresh() is False
        now[0] = 20.
        assert svc.refresh() is False and len(jobs) == 1
        jobs.pop()()  # Reader.build_snapshot raises before publication.
        assert 'refresh' not in svc._pending and svc._error
        assert svc.refresh() is True
        jobs.pop()()
        now[0] = 34.999
        assert svc.refresh() is False and not jobs
        now[0] = 35.
        assert svc.refresh() is True and len(jobs) == 1
    finally:
        svc.close()


def test_executor_refusal_does_not_reserve_a_refresh(monkeypatch):
    svc = service()
    def refused(callback):
        raise RuntimeError('executor unavailable')
    jobs = []
    try:
        monkeypatch.setattr(svc._worker, 'submit', refused)
        with pytest.raises(RuntimeError, match='executor unavailable'):
            svc.refresh()
        monkeypatch.setattr(svc._worker, 'submit', jobs.append)
        assert svc.refresh() is True and jobs == [svc._refresh]
    finally:
        svc.close()


def test_initial_unknown_not_fabricated_and_read_only_routes():
    svc = service()
    with TestClient(create_app(svc, start=False)) as client:
        body = client.get('/api/overview').json()
        assert body['stats'] == {} and body['generated_at'] is None
        assert {lane['id'] for lane in body['lanes']} == set(REGISTRY)
        assert all(not lane['stats'] for lane in body['lanes'])
        assert client.get('/api/lanes/trend_following').status_code == 503
        assert client.post('/api/refresh', headers={'Origin': 'https://external.invalid'}).status_code == 403
        assert client.get('/', headers={'Host': 'external.invalid'}).status_code == 400
        assert client.get('/api/strategies/unknown/../../pyproject.toml').status_code == 404
        assert client.get('/static/../../pyproject.toml').status_code == 404
        assert client.get('/').status_code == 200
        assert client.post('/api/trade').status_code == 404


def test_registered_dividend_lane_is_available_in_a_loaded_snapshot():
    from test_observatory_data import fixture_index

    svc = service()
    svc._snapshot = {**fixture_index(), 'source_revision': 'one', 'generated_at': 'today', 'source': {}}
    with TestClient(create_app(svc, start=False)) as client:
        overview = client.get('/api/overview').json()
        assert {lane['id'] for lane in overview['lanes']} == set(REGISTRY)
        response = client.get('/api/lanes/a_share_dividend_income')
        assert response.status_code == 200
        assert response.json()['strategies'] == []


def test_refresh_error_retains_last_success_and_does_not_leak_exception():
    svc = service()
    original = {'source_revision': 'original', 'generated_at': 'yesterday'}
    svc._snapshot = deepcopy(original)
    svc._pending.add('refresh')
    svc._refresh()
    assert svc._snapshot == original
    assert not svc._pending
    assert 'private' not in svc._error
    svc.close()


def test_nav_compounds_actual_returns_and_rejects_invalid_calendar():
    dates, curve = normalized_nav(pd.DataFrame({'date': ['2020-01-02','2020-01-03'],
                                                'daily_return': [-.001, .10], 'nav': [99.9, 209.89]}))
    # NAV money can contain a capital flow; recorded returns are the authority.
    assert curve == pytest.approx([.999, 1.0989])
    assert dates == ['2020-01-02','2020-01-03']
    for frame in [pd.DataFrame({'date': ['2020-01-02'] * 2, 'daily_return': [0., .1]}),
                  pd.DataFrame({'date': dates, 'daily_return': [0., float('nan')]}),
                  pd.DataFrame({'date': dates[::-1], 'daily_return': [0., .1]})]:
        with pytest.raises(ValueError):
            normalized_nav(frame)


def test_selected_period_never_inherits_continuous_metrics():
    from test_observatory_data import fixture_index, LANE
    svc = service()
    svc._snapshot = {**fixture_index(), 'source_revision': 'one', 'generated_at': 'today', 'source': {}}
    svc._snapshot['strategies'][0].update(metrics={'annual_return': .50}, qualified=True)
    view = svc.lane(LANE, 'cash_start_2022')
    assert view['strategies'][0]['metrics']['annual_return'] is None
    assert view['strategies'][0]['qualified'] is None
    assert view['loading'] is False
    assert not svc._pending
    svc.close()
