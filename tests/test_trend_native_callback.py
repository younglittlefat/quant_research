from contextlib import nullcontext
from hashlib import sha256
from types import ModuleType, SimpleNamespace
import sys

import numpy as np
import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime.trend_native_callback import (
    _MEMORY_ENGINE, _cluster_returns, _market_score, _memoized_market, native_decisions,
)


@pytest.fixture
def native_modules(monkeypatch, tmp_path):
    namespace = 'etf_trend_following_v2.src'
    packages = {}
    for suffix in ('etf_trend_following_v2', namespace, namespace + '.signal_pipeline',
                   namespace + '.signal_pipeline.entry', namespace + '.scoring', namespace + '.clustering',
                   namespace + '.data_loader'):
        parent, _, name = suffix.rpartition('.')
        module = packages[suffix] = ModuleType(suffix)
        module.__file__ = str(tmp_path / 'frozen.zip' / (name + '.py'))
        monkeypatch.setitem(sys.modules, suffix, module)
        if parent:
            setattr(packages[parent], name, module)
    return packages[namespace]


@pytest.fixture
def market_file(tmp_path):
    path = tmp_path / 'new-market' / 'etf' / 'A.SZ.csv'
    path.parent.mkdir(parents=True)
    return path


def frozen_market(tmp_path, path, prices):
    frame = pd.DataFrame({key: prices for key in ('open', 'high', 'low', 'close')},
                         index=pd.date_range('2024-03-03', periods=len(prices)))
    frame.to_csv(path)
    return {'root': str(tmp_path), 'engine': str(tmp_path / 'frozen.zip'), 'engine_sha256': _MEMORY_ENGINE,
            'new_market_identity': {path.name: sha256(path.read_bytes()).hexdigest()}}


@pytest.mark.parametrize('sort_keys', [True, False])
def test_memory_callback_materializes_each_snapshot_in_the_original_order(
        native_modules, tmp_path, sort_keys, market_file):
    entry = native_modules.signal_pipeline.entry
    entry.PortfolioSnapshot = SimpleNamespace
    entry.load_config = lambda path: {'source': path}
    entry._load_execution_policy_config = lambda path, config: {}
    entry._load_universe_symbols = lambda config: ['A', 'B']
    entry._load_portfolio_snapshot = lambda **kwargs: pytest.fail('snapshot must stay in memory')
    native_modules.scoring.calculate_momentum_score = lambda *args: None
    native_modules.clustering.calculate_returns = lambda *args: None
    runtime = frozen_market(tmp_path, market_file, [10., 20., 30., 40.])
    calls = []

    def original_prices(symbol, data_dir, start_date=None, end_date=None, use_adj=True):
        calls.append((start_date, end_date))
        return pd.read_csv(market_file, index_col=0, parse_dates=True)

    native_modules.data_loader.load_single_etf = original_prices

    def frozen_run(*, config_path, as_of_date, dry_run, strategy_id):
        assert dry_run and strategy_id == 'deployed'
        account = entry._load_portfolio_snapshot(portfolio_snapshot=None, as_of_date=as_of_date)
        prices = native_modules.data_loader.load_single_etf(
            'A.SZ', str(market_file.parent.parent), '2024-03-04', as_of_date, use_adj=False)
        assert prices.index[0] == pd.Timestamp('2024-03-04')
        assert prices.index[-1] == pd.Timestamp(as_of_date)
        assert prices.close.iloc[0] == 20.0
        prices.loc[:, 'close'] = -1.
        observed = {'day': account.as_of_date, 'cash': account.cash, 'symbols': list(account.holdings)}
        account.holdings.clear()
        account.metadata['execution_policy_history'].append('private to the native result')
        return {'result': observed}

    entry.run_daily_signal = frozen_run
    boundary = SimpleNamespace(load_engine=lambda runtime: frozen_run, normalize=lambda value: value,
                               config_for=lambda runtime, scratch, vintage: scratch / 'config.json',
                               cached_scans=lambda *args: nullcontext(), STRATEGY='deployed', write=None)
    initial = {'as_of_date': '2024-03-04', 'cash': 100_000, 'total_value': 100_000, 'holdings': {},
               'metadata': {'execution_policy_history': []}}
    held = {**initial, 'as_of_date': '2024-03-05', 'cash': 81_900,
            'holdings': {'B': {'shares': 600}, 'A': {'shares': 400}}}
    with native_decisions(runtime, boundary, tmp_path, 'new', sort_snapshot_keys=sort_keys) as decide:
        assert decide(initial['as_of_date'], initial) == {'day': '2024-03-04', 'cash': 100_000, 'symbols': []}
        assert decide(held['as_of_date'], held) == {
            'day': '2024-03-05', 'cash': 81_900, 'symbols': ['A', 'B'] if sort_keys else ['B', 'A'],
        }
        assert decide(initial['as_of_date'], initial)['symbols'] == []
    assert list(held['holdings']) == ['B', 'A'] and held['metadata']['execution_policy_history'] == []
    assert not (tmp_path / 'portfolio.json').exists()
    assert calls == [(None, None)]


def test_market_memo_validates_new_source_identity_and_retains_the_native_irregular_path(
        native_modules, tmp_path, market_file):
    calls = []
    loader_module = native_modules.data_loader

    def original_prices(symbol, data_dir, start_date=None, end_date=None, use_adj=True):
        calls.append((start_date, end_date))
        return pd.read_csv(market_file, index_col=0, parse_dates=True).loc[start_date:end_date]

    loader_module.load_single_etf = original_prices
    history = {}
    market = str(market_file.parent.parent)
    start, end = '2024-03-03', '2024-03-04'
    first = frozen_market(tmp_path, market_file, [1.0, 2.0, 3.0])
    with _memoized_market(first, history):
        assert loader_module.load_single_etf('A.SZ', market, start, end, False).close.tolist() == [1., 2.]
    revised = frozen_market(tmp_path, market_file, [5.0, 6.0, -1.0])
    with _memoized_market(revised, history):
        for _ in range(2):
            assert loader_module.load_single_etf('A.SZ', market, start, end, False).close.tolist() == [5., 6.]
    assert calls == [(None, None), (start, end), (start, end)]
    assert loader_module.load_single_etf is original_prices
    with pytest.raises(EvidenceError, match='market bytes differ'):
        with _memoized_market(first, {}):
            # The archived universe swallows loader exceptions to skip unavailable symbols.
            try:
                loader_module.load_single_etf('A.SZ', market, start, end, False)
            except EvidenceError:
                pass


def test_market_score_restricts_prices_to_the_requested_prefix():
    score = _market_score(lambda *args: pytest.fail('valid close prefix should use the bounded array'))
    prices = pd.DataFrame({'close': [1., 2., 3., 5., 8., np.nan]}, index=pd.date_range('2024-01-01', periods=6))
    cut = prices.index[-2]
    # The period tail contains closes 2, 3, 5, 8, hence just three returns.
    expected = (8. / 1. - 1.) / (np.log(pd.Series([3./2., 5./3., 8./5.])).std() * np.sqrt(252))
    assert score(prices, cut, [4], [1.]) == expected
    assert np.isnan(score(prices, prices.index[3], [4], [1.]))


def test_cluster_returns_keep_calendar_alignment_and_fall_back_for_missing_prices():
    dates = pd.date_range('2024-01-01', periods=7)
    frames = {'A': pd.DataFrame({'close': [10., 9., 12., 11., 14., 13., 13.]}, index=dates),
              'B': pd.DataFrame({'close': [4., 5., 7., 6., 9., 8.]}, index=dates.delete(4))}
    compute = _cluster_returns(lambda *args: 'original')
    expected = pd.DataFrame({key: frame.close.tail(5).pct_change(fill_method=None).dropna()
                             for key, frame in frames.items()}).ffill(limit=5).dropna()
    pd.testing.assert_frame_equal(compute(frames, 4), expected, check_exact=True)
    frames['B'].iloc[-1, 0] = np.nan
    assert compute(frames, 4) == 'original'
