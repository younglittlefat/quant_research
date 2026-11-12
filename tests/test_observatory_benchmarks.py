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
