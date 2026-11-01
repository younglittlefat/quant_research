"""A new formula cannot use price observations after its decision window."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals.holdouts import relative_path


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
