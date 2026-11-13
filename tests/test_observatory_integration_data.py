"""Offline integration checks; no database, NAS scan or account replay."""
from copy import deepcopy

import pandas as pd
import pytest

from quant_research.core.evaluation import metrics as research_metrics
from quant_research_observatory.app import DashboardService, normalized_nav
from quant_research_observatory.benchmarks import BenchmarkStore, CATALOG
from quant_research_observatory.data import LANE_NAMES, metrics
from quant_research_observatory.live import classify_live


LANE = 'trend_following'


class OfflineReader:
    store = object()

    def __init__(self):
        self.available = False
        self.hydrated = []
        self.detail_reads = 0

    def build_snapshot(self):
        return {'source_revision': 'unchanged-head', 'generated_at': '2026-11-12T00:00:00Z',
                'source': {'query_cost': {}}, 'stale': False, 'error': None, 'comparisons': [],
                'strategies': [], 'lanes': [], 'activity': [], 'stats': {}}

    def hydrate_metrics(self, snapshot, *, lane, cohort):
        self.hydrated.append((lane, cohort))
        return snapshot

    def strategy_detail(self, snapshot, lane, cid, cohort):
        self.detail_reads += 1
        values = metrics()
        values['annual_return'] = .1 if self.available else None
        return {'lane': lane, 'strategy': {'id': cid}, 'metrics': values, 'base_metrics': metrics(),
                'comparisons': [], 'selected': None, 'account_refs': {},
                'stale': snapshot['stale'], 'error': snapshot['error']}


class OfflineBenchmarks:
    source = {'revision': 'same-prices'}

    def refresh(self):
        return None

    def for_dates(self, dates):
        return {'items': [], 'nav': []}


@pytest.fixture
def service():
    svc = DashboardService(reader=OfflineReader(), benchmarks=OfflineBenchmarks(),
                           live_loader=lambda: {'status': 'available', 'strategies': []})
    svc._snapshot = svc.reader.build_snapshot()
    yield svc
    svc.close()


def test_trade_date_nav_preserves_first_session_loss_and_matches_original_metrics():
    frame = pd.DataFrame({'trade_date': pd.to_datetime(['2020-01-02', '2020-01-03', '2020-01-06']),
                          'daily_return': [-.001, .10, -.02], 'nav_cny': [999., 2098.9, 2056.922]})
    days, nav = normalized_nav(frame)
    original = research_metrics(frame.daily_return)
    assert days == ['2020-01-02', '2020-01-03', '2020-01-06']
    assert nav[0] == .999
    assert nav[-1] - 1 == pytest.approx(original['total_return'])
    assert nav[-1] ** (252 / len(days)) - 1 == pytest.approx(original['annual_return'])


def test_benchmark_uses_exact_account_dates_and_does_not_fill_missing_dates():
    bench = BenchmarkStore(store=object())
    dates = ['2020-01-02', '2020-01-03', '2020-01-06']
    rows = [(entry['code'], day, close, 1.) for entry in CATALOG
            for day, close in zip(dates, [100., 110., 99.])
            if not (entry['id'] == 'nasdaq100' and day == dates[1])]
    bench.load_rows(rows)
    result = bench.for_dates(dates)
    items = {x['id']: x for x in result['items']}
    assert items['nasdaq100']['status'] == 'unavailable'
    assert items['nasdaq100']['metrics'] is None
    assert all('nasdaq100' not in point for point in result['nav'])
    assert items['csi300']['metrics']['total_return'] == pytest.approx(-.01)
    assert [p['date'] for p in result['nav']] == dates


def test_lane_broker_evidence_does_not_match_an_unrelated_candidate():
    # The live classifier only asserts broker strategy identity, never a CID.
    state = classify_live({'strategy_id': 'daily-trend', 'enabled': True, 'signal_level': 'production_signal'},
                          {'source': 'ths_portfolio_sync', 'ledger_scope': 'other-strategy', 'ledger_trade_count': 4})
    assert state['confirmed_trade_history'] is False
    assert state['status'] == 'configured'


def test_unknown_execution_attempt_is_not_false():
    state = classify_live({'strategy_id': 'daily-trend', 'enabled': True}, execution=None)
    assert state['execution_status'] is None
    assert state['execution_attempted'] is None


def test_detail_cache_reflects_refresh_failure(service):
    assert service.detail(LANE, 'candidate')['stale'] is False
    service._error = '来源读取失败'
    result = service.detail(LANE, 'candidate')
    assert result['stale'] is True
    assert result['error'] == '来源读取失败'


def test_same_revision_refresh_retries_detail_that_had_unavailable_bytes(service):
    first = service.detail(LANE, 'candidate')
    assert first['metrics']['annual_return'] is None
    service.reader.available = True
    service._refresh()
    second = service.detail(LANE, 'candidate')
    assert second['metrics']['annual_return'] == .1
    assert service.reader.detail_reads == 2


def test_failed_market_reference_does_not_block_research_metrics(service):
    def unavailable():
        raise OSError('synthetic market source failure')
    service.benchmarks.refresh = unavailable
    service._refresh()
    assert service.reader.hydrated == [(None, 'continuous')]
    assert service._loaded == {(lane, 'continuous') for lane in LANE_NAMES}


def test_same_revision_refresh_retries_failed_period_projection(service):
    service._loaded = {(lane, 'continuous') for lane in LANE_NAMES}
    service._snapshot['comparisons'] = [{'lane': LANE, 'cohort': 'continuous',
                                       'metrics_error': 'temporarily inaccessible source'}]
    service._refresh()
    assert (None, 'continuous') in service.reader.hydrated


def test_refresh_does_not_mutate_published_snapshot_and_status_is_read_only(service):
    from fastapi.testclient import TestClient
    from quant_research_observatory.app import create_app
    original = service._snapshot
    saved = deepcopy(original)
    before = service.status()
    # This test exercises publication isolation, without market-reference work.
    def hydrate(snapshot, **kwargs):
        snapshot['strategies'].append({'id': 'new'})
    service.reader.hydrate_metrics = hydrate
    service._refresh()
    assert original == saved
    assert service._snapshot['strategies'] == [{'id': 'new'}]
    assert service.status()['view_revision'] != before['view_revision']
    with TestClient(create_app(service, start=False)) as client:
        for _ in range(3):
            response = client.get('/api/status')
            assert response.json() == service.status()
            assert response.headers['cache-control'] == 'no-store'
            assert len(response.content) < 512
        assert not service._pending
    other = DashboardService(reader=OfflineReader(), benchmarks=OfflineBenchmarks())
    assert other.status()['view_revision'] != before['view_revision']
    other.close()
