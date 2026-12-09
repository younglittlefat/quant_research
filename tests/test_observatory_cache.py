"""Unit tests for local SQLite projection cache and incremental refresh."""
import hashlib
import json
from pathlib import Path

from quant_research_observatory.app import DashboardService
from quant_research_observatory.benchmarks import BenchmarkStore
from quant_research_observatory.cache import ProjectionDiskCache
from quant_research_observatory.data import ObservatoryData, LANE_NAMES, project_index


def _write_ref(root: Path, name: str, payload: dict) -> dict:
    path = root / name
    raw = json.dumps(payload).encode('utf-8')
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest()}


def _make_comparison(cid: str, res_ref: dict, lane: str = 'trend_following') -> dict:
    return {
        'lane': lane,
        'comparison_id': f'cmp:{cid}',
        'candidate_id': cid,
        'item_id': cid,
        'name': cid,
        'cohort': 'continuous',
        'status': 'completed',
        'economic_review': True,
        'start': '2020-01-02',
        'end': '2026-12-07',
        'initial_cash': 100000.0,
        'base_role': 'base',
        'result_ref': res_ref,
    }


def test_disk_cache_roundtrip_and_schema_reset(tmp_path):
    db = tmp_path / 'obs.sqlite3'
    cache = ProjectionDiskCache(db)
    try:
        cache.put_results({'k1': {'metrics_available': True, 'metrics': {'annual_return': 0.12}}})
        cache.put_market('m1', [{'id': 'csi300', 'metrics': {'annual_return': 0.05}}])
        cache.save_snapshot({'source_revision': 'rev1', 'lanes': []}, index_token='tok1')

        assert cache.get_results(['k1', 'missing']) == {'k1': {'metrics_available': True, 'metrics': {'annual_return': 0.12}}}
        assert cache.get_market('m1') == [{'id': 'csi300', 'metrics': {'annual_return': 0.05}}]
        loaded = cache.load_snapshot()
        assert loaded['source_revision'] == 'rev1'
        assert loaded['index_token'] == 'tok1'

        # Simulate outdated schema version -> reopening must cleanly reset tables
        cache._con.execute("UPDATE cache_meta SET v = 'old_v0' WHERE k = 'schema_version'")
        cache._con.commit()
    finally:
        cache.close()

    reopened = ProjectionDiskCache(db)
    try:
        assert reopened.get_results(['k1']) == {}
        assert reopened.get_market('m1') is None
        assert reopened.load_snapshot() is None
    finally:
        reopened.close()


def test_hydrate_metrics_hits_disk_cache_and_only_fetches_new_shas(tmp_path):
    db = tmp_path / 'obs.sqlite3'
    ref_a = _write_ref(tmp_path, 'a.json', {
        'account_metrics': {'candidate': {'annual_return': 0.11, 'max_drawdown': -0.10, 'total_return': 0.80, 'sharpe': 1.1, 'sessions': 1000}},
    })
    ref_b = _write_ref(tmp_path, 'b.json', {
        'account_metrics': {'candidate': {'annual_return': 0.15, 'max_drawdown': -0.12, 'total_return': 1.10, 'sharpe': 1.3, 'sessions': 1000}},
    })
    ref_c = _write_ref(tmp_path, 'c.json', {
        'account_metrics': {'candidate': {'annual_return': 0.20, 'max_drawdown': -0.09, 'total_return': 1.50, 'sharpe': 1.6, 'sessions': 1000}},
    })
    bad_ref = {'path': str(tmp_path / 'missing.json'), 'sha256': '0' * 64}

    cache = ProjectionDiskCache(db)
    try:
        # First cold run: A, B, and missing bad_ref
        repo1 = ObservatoryData(store=object(), disk_cache=cache)
        read_calls = []
        orig_proj = repo1._result_projection
        def counted_proj(row):
            read_calls.append(row['candidate_id'])
            return orig_proj(row)
        repo1._result_projection = counted_proj

        snap1 = {'comparisons': [_make_comparison('A', ref_a), _make_comparison('B', ref_b), _make_comparison('BAD', bad_ref)],
                 'strategies': [], 'lanes': [], 'tasks': [], 'unmatched_deliveries': [], 'legacy': [], 'source': {}}
        repo1.hydrate_metrics(snap1)
        assert set(read_calls) == {'A', 'B', 'BAD'}
        assert snap1['source']['disk_cache_hits'] == 0
        assert snap1['source']['disk_cache_misses'] == 3

        # Second run (new ObservatoryData instance simulating restart) with A, B (cached), C (new), BAD (was failed -> must retry)
        repo2 = ObservatoryData(store=object(), disk_cache=cache)
        read_calls2 = []
        orig_proj2 = repo2._result_projection
        def counted_proj2(row):
            read_calls2.append(row['candidate_id'])
            return orig_proj2(row)
        repo2._result_projection = counted_proj2

        snap2 = {'comparisons': [_make_comparison('A', ref_a), _make_comparison('B', ref_b),
                                 _make_comparison('C', ref_c), _make_comparison('BAD', bad_ref)],
                 'strategies': [], 'lanes': [], 'tasks': [], 'unmatched_deliveries': [], 'legacy': [], 'source': {}}
        repo2.hydrate_metrics(snap2)
        assert 'A' not in read_calls2
        assert 'B' not in read_calls2
        assert set(read_calls2) == {'C', 'BAD'}
        assert snap2['source']['disk_cache_hits'] == 2
        assert snap2['source']['disk_cache_misses'] == 2
        by_cid = {r['candidate_id']: r for r in snap2['comparisons']}
        assert by_cid['A']['metrics']['annual_return'] == 0.11
        assert by_cid['C']['metrics']['annual_return'] == 0.20
    finally:
        cache.close()


def test_dashboard_service_instant_cold_start_and_incremental_skip(tmp_path):
    db = tmp_path / 'obs.sqlite3'
    token_box = ['tok-v1']
    build_calls = []
    hydrate_calls = []

    class FakeReader:
        store = object()
        readback = None
        disk_cache = None

        def revision_token(self):
            return token_box[0]

        def build_snapshot(self):
            build_calls.append(token_box[0])
            snap = project_index([], [], [], [])
            snap.update(source_revision=f'rev-{token_box[0]}', generated_at='2026-12-09T00:00:00+00:00',
                        source={'errors': [], 'query_cost': {}})
            return snap

        def hydrate_metrics(self, snapshot, **kwargs):
            hydrate_calls.append((token_box[0], kwargs.get('lane'), kwargs.get('cohort')))
            snapshot['source']['metric_status'] = 'continuous_loaded'
            return snapshot

    # 1. First service instance builds & saves snapshot to disk cache
    svc1 = DashboardService(
        workspace=tmp_path,
        reader=FakeReader(),
        benchmarks=BenchmarkStore(object()),
        live_loader=lambda: {'status': 'available', 'strategies': []},
        refresh_seconds=0,
        cache_path=db,
    )
    try:
        svc1._refresh()
        assert len(build_calls) == 1
        assert len(hydrate_calls) == 1
    finally:
        svc1.close()

    # 2. Second service instance (restart) restores snapshot IMMEDIATELY on init
    svc2 = DashboardService(
        workspace=tmp_path,
        reader=FakeReader(),
        benchmarks=BenchmarkStore(object()),
        live_loader=lambda: {'status': 'available', 'strategies': []},
        refresh_seconds=0,
        cache_path=db,
    )
    try:
        assert svc2._snapshot is not None
        assert svc2._snapshot['source_revision'] == 'rev-tok-v1'
        assert {(lane, 'continuous') for lane in LANE_NAMES} <= svc2._loaded

        # Unchanged revision_token -> fast-path skips build_snapshot and hydrate_metrics completely!
        svc2._refresh()
        assert len(build_calls) == 1
        assert len(hydrate_calls) == 1

        # New revision_token -> triggers incremental rebuild & hydration
        token_box[0] = 'tok-v2'
        svc2._refresh()
        assert len(build_calls) == 2
        assert len(hydrate_calls) == 2
        assert svc2._snapshot['source_revision'] == 'rev-tok-v2'

        # Manual force refresh with unchanged token -> still rebuilds
        svc2._force_refresh = True
        svc2._refresh()
        assert len(build_calls) == 3
        assert len(hydrate_calls) == 3
    finally:
        svc2.close()


def test_release_transient_caches_clears_readback_and_result_caches(tmp_path):
    ref_a = _write_ref(tmp_path, 'a.json', {
        'account_metrics': {'candidate': {'annual_return': 0.11, 'max_drawdown': -0.10, 'total_return': 0.80, 'sharpe': 1.1, 'sessions': 1000}},
    })
    repo = ObservatoryData(store=object(), cache_frozen_reads=True)
    snap = {'comparisons': [_make_comparison('A', ref_a)],
            'strategies': [], 'lanes': [], 'tasks': [], 'unmatched_deliveries': [], 'legacy': [], 'source': {}}
    repo.hydrate_metrics(snap)
    assert len(repo._result_cache) > 0
    assert len(repo.readback._entries) > 0

    repo.clear_transient_caches()
    assert len(repo._result_cache) == 0
    assert len(repo._scope_cache) == 0
    assert len(repo.readback._entries) == 0
