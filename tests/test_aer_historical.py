import numpy as np
import pandas as pd

from quant_research_signals.aer_historical import (
    DIVIDEND, FIVE_YEAR, GROWTH, TEN_YEAR, duration_cost_hurdle, style_volatility_regime,
)


def market():
    codes = [FIVE_YEAR, TEN_YEAR, GROWTH, DIVIDEND, '159919.SZ', '510300.SH',
             '512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ',
             '512170.SH', '518880.SH', '515210.SH', '515220.SH', '159920.SZ']
    dates = pd.bdate_range('2024-01-02', periods=65)
    moves = np.where(np.arange(len(dates)) % 2, .02, -.02)
    returns = pd.DataFrame({code: moves for code in codes}, index=dates)
    observed = pd.DataFrame(True, index=dates, columns=codes)
    base = pd.DataFrame(0., index=dates[-3:], columns=codes)
    base['159919.SZ'] = 1.
    return base, returns, observed


def test_duration_keeps_the_incumbent_until_cost_is_covered_then_falls_back_on_missing_history():
    base, returns, observed = market()
    first, switch, missing = base.index
    returns[FIVE_YEAR] = np.where(np.arange(len(returns)) % 2, .0001, .0002)
    returns[TEN_YEAR] = returns[FIVE_YEAR]
    returns.loc[[first, switch], TEN_YEAR] = [-.002, -.008]
    observed.loc[missing, '512480.SH'] = False

    targets, receipts = duration_cost_hurdle(base, returns, observed)
    choices = receipts['information'].set_index('formation_date')
    assert choices.loc[first, 'selected'] == TEN_YEAR
    assert choices.loc[switch, 'selected'] == FIVE_YEAR
    assert choices.loc[missing, 'base_fallback']
    assert targets['information'].loc[first, TEN_YEAR] > 0
    assert targets['information'].loc[switch, FIVE_YEAR] > 0
    for target in targets.values():
        pd.testing.assert_series_equal(target.loc[missing], base.loc[missing], check_exact=True)


def test_low_volatility_matches_fixed_dividend_and_uses_growth_on_a_tie():
    base, returns, observed = market()
    returns[DIVIDEND] = returns[GROWTH] * .1
    targets, receipts = style_volatility_regime(base, returns, observed)
    assert receipts['information']['selected'].eq(DIVIDEND).all()
    pd.testing.assert_frame_equal(targets['information'], targets['fixed_dividend'], check_exact=True)
    returns[DIVIDEND] = returns[GROWTH]
    _, receipts = style_volatility_regime(base, returns, observed)
    assert receipts['information']['selected'].eq(GROWTH).all()
