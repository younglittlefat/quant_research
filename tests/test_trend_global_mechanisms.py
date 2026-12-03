"""Funded target contracts for the global ETF trend mechanisms."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_global_breakout as breakout
from quant_research_signals import trend_global_equity_budget as budget
from quant_research_signals import trend_global_rotation as rotation
from quant_research_signals.trend_eight_universe import EIGHT_SYMBOLS
from quant_research_signals.trend_holding_shortfall import trend_joint_holding_shortfall
from quant_research_signals.trend_spiral import SYMBOLS


def market():
    dates = pd.bdate_range('2017-01-01', periods=480)
    time = np.arange(len(dates))
    drift = (.08, .16, -.05, .19, .12, -.10, .20, .30)
    prices = pd.DataFrame({symbol: 10 * np.exp(drift[i] * time / 252
                          + .012 * np.sin(.47 * time + i)) for i, symbol in enumerate(EIGHT_SYMBOLS)},
                          index=dates)
    amount = pd.DataFrame(1e6, index=dates, columns=EIGHT_SYMBOLS)
    sessions = dates[-62:]
    def inputs(symbols):
        return {'sessions': sessions, 'decision_dates': sessions[:-1:20],
                'prices': prices.loc[:, list(symbols)].copy(), 'amount': amount.loc[:, list(symbols)].copy(),
                'observed': prices.loc[:, list(symbols)].notna()}
    return dict(inputs(EIGHT_SYMBOLS), seven_values=inputs(SYMBOLS))


def weights(func, values):
    return func(values, role='test').targets['test'].loc[values['decision_dates']]


def test_exact_equal_trends_cannot_create_relative_breakouts():
    time = np.arange(150)
    starts = [1.23, 2.34, 3.45, 4.56, 5.67, 6.78, 7.89, 8.91]
    prices = pd.DataFrame((1.01 ** time)[:, None] * starts, columns=EIGHT_SYMBOLS)
    assert not breakout._relative_channels(prices).any().any()
    original = breakout._relative_channels(prices)
    prices.loc[120:, EIGHT_SYMBOLS[-1]] *= 1.03
    modified = breakout._relative_channels(prices)
    pd.testing.assert_frame_equal(original.iloc[:120], modified.iloc[:120])
    assert modified.loc[120, EIGHT_SYMBOLS[-1]]


@pytest.mark.parametrize('candidate, controls', [
    (rotation.trend_global_class_strength, [rotation.trend_global_class_equal, rotation.trend_global_class_winner]),
    (breakout.trend_global_relative_breakout, [breakout.trend_global_relative_equal, breakout.trend_global_gross_leader]),
    (rotation.trend_global_downside_pair, [rotation.trend_global_raw_class_pair, rotation.trend_global_downside_two]),
    (rotation.trend_global_challenger, [rotation.trend_global_reselect, rotation.trend_global_hold_positive]),
])
def test_matched_capital_and_formation_clock(candidate, controls):
    values = market()
    main = weights(candidate, values)
    assert list(main.columns) == list(EIGHT_SYMBOLS)
    assert np.all(main.to_numpy() >= 0)
    gross = main.sum(axis=1).to_numpy()
    assert np.all(np.isclose(gross, 0) | np.isclose(gross, 1))
    for control in controls:
        other = weights(control, values)
        np.testing.assert_allclose(other.sum(axis=1), gross, rtol=0, atol=1e-12)


def test_full_cohort_tail_parent_is_reused_and_extra_leg_has_a_funding_source():
    values = market()
    parent = weights(trend_joint_holding_shortfall, values['seven_values'])
    for func in (budget.trend_global_us_substitution, budget.trend_global_us_unconditional,
                 budget.trend_global_asia_substitution):
        result = weights(func, values)
        np.testing.assert_allclose(result.sum(axis=1), parent.sum(axis=1), rtol=0, atol=1e-10)
        pd.testing.assert_frame_equal(result.loc[:, list(SYMBOLS[3:])], parent.loc[:, list(SYMBOLS[3:])])
        assert np.all(result.to_numpy() < .1875 + 1e-12)
        assert np.all(result.to_numpy() >= 0)
