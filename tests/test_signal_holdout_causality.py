"""A new formula cannot use price observations after its decision window."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend
from quant_research_signals.trend import relative_path


@pytest.mark.parametrize('model', ['path_efficiency', 'relief_downside', 'relief_direction'])
@pytest.mark.parametrize('arm', ['trend', 'no_trend'])
def test_relative_path_ignores_future_prices(model, arm):
    dates = pd.bdate_range('2020-01-01', periods=180)
    rng = np.random.default_rng(718)
    prices = pd.DataFrame(100*np.exp(rng.normal(.0002, .01, (180, 7)).cumsum(axis=0)), index=dates)
    def evaluate(frame):
        returns = frame.pct_change(fill_method=None)
        values = {'prices': frame, 'returns': returns, 'sessions': dates[84:130],
                  'sigma': returns.rolling(63, min_periods=63).std()*np.sqrt(252),
                  'quotes': pd.DataFrame(columns=['close', 'high', 'low', 'amount_cny'])}
        return relative_path(values, arm=arm, model=model, policy_config_sha256='fixture', source_gate_sha256='fixture')
    before = evaluate(prices)
    changed = prices.copy()
    changed.iloc[130:] *= 100
    after = evaluate(changed)
    pd.testing.assert_frame_equal(before.targets[arm], after.targets[arm], check_exact=True)
    pd.testing.assert_frame_equal(before.details[arm]['formation_trace'], after.details[arm]['formation_trace'], check_exact=True)
    pd.testing.assert_frame_equal(before.receipts[arm], after.receipts[arm], check_exact=True)


@pytest.mark.parametrize('model', ['coloss_budget', 'path_jackknife', 'liquidity_recovery', 'gap_risk', 'close_vwap'])
@pytest.mark.parametrize('arm', ['trend', 'no_trend', 'reverse', 'simple'])
def test_round61_rules_ignore_future_quotes(model, arm):
    dates = pd.bdate_range('2020-01-01', periods=180)
    rng = np.random.default_rng(611)
    codes = [f'C{i}' for i in range(7)]
    close = 100*np.exp(rng.normal(.0002, .01, (180, 7)).cumsum(axis=0))
    opening = close*np.exp(rng.normal(0, .004, (180, 7)))
    volume = rng.integers(1, 9, (180, 7))*1e5
    def evaluate(scale):
        frame = {'close': close.copy(), 'open': opening.copy(), 'volume_shares': volume.copy()}
        for value in frame.values():
            value[130:] *= scale
        quotes = pd.DataFrame({'trade_date': np.repeat(dates, 7), 'ts_code': codes*180, 'source_admitted': True,
                               'close': frame['close'].ravel(), 'open': frame['open'].ravel(),
                               'volume_shares': frame['volume_shares'].ravel(),
                               'adjusted_close': frame['close'].ravel()})
        quotes['amount_cny'] = quotes.volume_shares*(quotes.open+quotes.close)/2
        prices = quotes.pivot(index='trade_date', columns='ts_code', values='adjusted_close')[codes].sort_index()
        returns = prices.pct_change(fill_method=None)
        values = {'quotes': quotes, 'assets': codes, 'prices': prices, 'returns': returns, 'sessions': dates[84:130],
                  'sigma': returns.rolling(63, min_periods=63).std()*np.sqrt(252)}
        return getattr(trend, model)(values, arm=arm, policy_config_sha256='fixture', source_gate_sha256='fixture')
    before, after = evaluate(1.), evaluate(100.)
    pd.testing.assert_frame_equal(before.targets[arm], after.targets[arm], check_exact=True)
    pd.testing.assert_frame_equal(before.details[arm]['formation_trace'], after.details[arm]['formation_trace'], check_exact=True)
    pd.testing.assert_frame_equal(before.receipts[arm], after.receipts[arm], check_exact=True)
