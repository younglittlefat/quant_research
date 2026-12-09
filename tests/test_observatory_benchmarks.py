import pytest

from quant_research_observatory.benchmarks import BenchmarkStore, CATALOG


def rows():
    return [(c['code'], d, v, factor) for c in CATALOG
            for d, v, factor in [('20200102', 100., 1.), ('20200103', 50., 2.), ('20200106', 55., 2.)]]


def test_same_calendar_adjustment_and_metrics():
    b = BenchmarkStore(store=object()); b.load_rows(rows())
    result = b.for_dates(['2020-01-02', '2020-01-03', '2020-01-06'])
    for item in result['items']:
        assert item['metrics']['total_return'] == pytest.approx(.1)
        assert item['metrics']['sessions'] == 3
        assert item['metrics']['max_drawdown'] == 0
        assert item['metrics']['annual_return'] == pytest.approx(1.1**84-1)
    assert result['nav'][1]['treasury'] == 1.


def test_no_fill_no_duplicate_cache_mutation_and_revision_invalidation():
    b = BenchmarkStore(store=object()); b.load_rows(rows())
    dates = ['2020-01-02', '2020-01-03', '2020-01-06']
    original = b.for_dates(dates)
    dirty = b.for_dates(dates); dirty['items'][0]['metrics']['total_return'] = 9
    assert b.for_dates(dates) == original
    changed = rows(); changed[-1] = (*changed[-1][:2], 60., 2.)
    b.load_rows(changed)
    assert b.for_dates(dates)['items'][-1]['metrics']['total_return'] != original['items'][-1]['metrics']['total_return']
    assert b.for_dates(dates + ['2020-01-07'])['items'][0]['status'] == 'unavailable'
    assert b.for_dates([dates[0], dates[0]])['status'] == 'unavailable'
    with pytest.raises(ValueError): b.load_rows(rows() + rows()[:1])


def test_provider_precision_is_uniform_and_missing_factor_never_uses_db_fallback():
    b = BenchmarkStore(store=object())
    evidence = {'factors': {c['code']: {'2020-01-02': 1.0121, '2020-01-03': 1.0121}
                            for c in CATALOG}, 'halts': {}, 'source': {'source_revision': 'full-precision'}}
    raw = [(c['code'], day, 100., factor) for c in CATALOG
           for day, factor in [('20200102', 1.012), ('20200103', None), ('20200106', 1.012)]]
    b.load_rows(raw, evidence=evidence)
    result = b.for_dates(['2020-01-02', '2020-01-03'])
    assert all(item['metrics']['total_return'] == 0 for item in result['items'])
    assert all(item['status'] == 'unavailable' for item in b.for_dates(
        ['2020-01-02', '2020-01-03', '2020-01-06'])['items'])


def test_only_documented_halt_can_value_an_existing_holding():
    b = BenchmarkStore(store=object())
    evidence = {'factors': {'513100.SH': {'2022-01-12': 1., '2022-01-13': 1., '2022-01-14': 5.0019}},
        'halts': {'513100.SH': {'2022-01-13': {'previous_session': '2022-01-12'}}},
        'source': {'source_revision': 'official-halt'}}
    raw = [('513100.SH', '20220112', 5.192, 1.), ('513100.SH', '20220114', 1.015, 5.002)]
    b.load_rows(raw, evidence=evidence)
    result = b.for_dates(['2022-01-12', '2022-01-13', '2022-01-14'])
    assert result['nav'][1]['nasdaq100'] == 1.
    item = result['items'][2]
    assert item['valuation_only_dates'] == ['2022-01-13']
    assert item['metrics']['total_return'] == pytest.approx(1.015 * 5.0019 / 5.192 - 1)
    assert b.for_dates(['2022-01-13', '2022-01-14'])['items'][2]['status'] == 'unavailable'
    assert b.for_dates(['2022-01-12', '2022-01-14', '2022-01-17'])['items'][2]['status'] == 'unavailable'
    with pytest.raises(ValueError, match='contradicts'):
        b.load_rows(raw + [('513100.SH', '20220113', 1.0384, 1.)], evidence=evidence)


def test_verified_evidence_reused_until_manifest_change_or_hourly_check(tmp_path, monkeypatch):
    import hashlib
    from contextlib import nullcontext
    import quant_research_observatory.benchmarks as module
    manifest = tmp_path / 'manifest.json'
    manifest.write_bytes(b'first')
    monkeypatch.setattr(module, 'MANIFEST_PATH', manifest)
    clock = [100.]
    monkeypatch.setattr(module.time, 'monotonic', lambda: clock[0])
    calls = []
    failed = [False]
    def load(store):
        calls.append(1)
        if failed[0]: raise OSError('NAS unavailable')
        return {'factors': {c['code']: {d: 1. for d in ['2020-01-02','2020-01-03','2020-01-06']}
                            for c in CATALOG}, 'halts': {},
                'source': {'source_revision': hashlib.sha256(manifest.read_bytes()).hexdigest()}}
    monkeypatch.setattr(module, 'load_benchmark_evidence', load)
    class Store:
        def connection(self): return nullcontext(self)
        def cursor(self): return nullcontext(self)
        def execute(self, *args): pass
        def fetchall(self): return rows()
    b = BenchmarkStore(Store()); b.refresh()
    dates = ['2020-01-02','2020-01-03','2020-01-06']
    expected = b.for_dates(dates); cached = next(iter(b._cache.values()))
    b.refresh()
    assert len(calls) == 1 and next(iter(b._cache.values())) is cached
    assert b.for_dates(dates) == expected
    manifest.write_bytes(b'changed')
    failed[0] = True
    old_revision = b.source['revision']; old_checked = b._evidence_checked_at
    with pytest.raises(OSError): b.refresh()
    assert b.source['revision'] == old_revision and b._evidence_checked_at == old_checked
    failed[0] = False; b.refresh()
    assert len(calls) == 3 and b.source['revision'] != old_revision
    assert not b._cache
    clock[0] += 3601; failed[0] = True
    with pytest.raises(OSError): b.refresh()
    assert b._evidence_checked_at == old_checked
    failed[0] = False; b.refresh()
    assert len(calls) == 5 and b._evidence_checked_at == clock[0]
    assert b.for_dates(dates)['nav'] == expected['nav']
    assert [v['metrics'] for v in b.for_dates(dates)['items']] == [v['metrics'] for v in expected['items']]


def test_extend_from_db_fills_only_days_after_frozen_evidence_end():
    b = BenchmarkStore(store=object())
    evidence = {
        'factors': {c['code']: {'2020-01-02': 1.0, '2020-01-06': 1.0} for c in CATALOG},
        'halts': {},
        'source': {'source_revision': 'frozen-cutoff'},
    }
    # 2020-01-03 is inside frozen window (missing in evidence -> must NOT fallback)
    # 2020-01-07 is strictly after 2020-01-06 cutoff -> MUST extend from DB factor
    raw = [(c['code'], day, price, factor) for c in CATALOG
           for day, price, factor in [
               ('20200102', 100., 1.0),
               ('20200103', 101., 1.0),
               ('20200106', 102., 1.0),
               ('20200107', 110., 1.0),
           ]]
    b.load_rows(raw, evidence=evidence, extend_from_db=True)
    # Inside-window gap stays unavailable
    assert all(item['status'] == 'unavailable' for item in b.for_dates(['2020-01-02', '2020-01-03', '2020-01-06'])['items'])
    # Post-cutoff extension succeeds cleanly
    extended = b.for_dates(['2020-01-02', '2020-01-06', '2020-01-07'])
    assert all(item['status'] == 'available' for item in extended['items'])
    assert all(item['metrics']['total_return'] == pytest.approx(0.10) for item in extended['items'])
