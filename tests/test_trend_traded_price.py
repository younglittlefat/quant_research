"""Synthetic, no admitted source or account data."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals.model import SignalError
from quant_research_signals.trend_spiral import SYMBOLS
from quant_research_signals.trend_traded_price import (
    traded_price_close_mean_target,
    traded_price_daily_equal_target,
    traded_price_pooled_target,
    trend_traded_price_close_mean,
    trend_traded_price_daily_equal,
    trend_traded_price_pooled,
)


def traded_view():
    dates = pd.bdate_range('2020-01-01', periods=63)
    raw = pd.DataFrame(10., index=dates, columns=SYMBOLS)
    price = raw.copy()
    volume = pd.DataFrame(10., index=dates, columns=SYMBOLS)
    amount = volume * 10.
    # The first leg has cheap high-volume days and dear low-volume days.
    # A factor change models an adjusted-price-scale break without an account.
    code = SYMBOLS[0]
    raw.loc[dates[31]:, code] = 12.
    price.loc[dates[31]:, code] = 14.4
    volume.loc[dates[31]:, code] = 1.
    amount.loc[dates[31]:, code] = 20.
    returns = price.pct_change(fill_method=None).fillna(0.)
    sigma = pd.DataFrame(.10, index=dates, columns=SYMBOLS)
    return {'prices': price, 'raw_close': raw, 'amount': amount,
            'volume_shares': volume, 'observed': pd.DataFrame(True, index=dates, columns=SYMBOLS),
            'returns': returns, 'sigma': sigma}, dates[-1]


def test_adjusted_pooled_price_differs_from_equal_day_control():
    view, day = traded_view()
    pooled, p = traded_price_pooled_target(view, day)
    equal, e = traded_price_daily_equal_target(view, day)
    closing, c = traded_price_close_mean_target(view, day)
    code = SYMBOLS[0]
    assert p['level'][code] < view['prices'].loc[day, code] < e['level'][code]
    assert pooled[code] > 0 and equal[code] == 0 and closing[code] > 0
    assert p['selected'] == c['selected'] == [code]
    assert e['selected'] == []
    f = view['prices'][code] / view['raw_close'][code]
    expected = view['amount'][code].sum() / (view['volume_shares'][code] / f).sum()
    equal_expected = ((view['amount'][code] / view['volume_shares'][code]) * f).mean()
    assert abs(p['level'][code] - expected) < 1e-12
    assert abs(e['level'][code] - equal_expected) < 1e-12


def test_adjustment_scale_and_amount_volume_units_do_not_change_targets():
    view, day = traded_view()
    original, facts = traded_price_pooled_target(view, day)
    scaled = dict(view)
    scaled['prices'] = view['prices'] * 2.
    scaled['amount'] = view['amount'] * 1000.
    scaled['volume_shares'] = view['volume_shares'] * 1000.
    target, changed = traded_price_pooled_target(scaled, day)
    pd.testing.assert_series_equal(target, original)
    assert changed['selected'] == facts['selected']
    assert abs(changed['level'][SYMBOLS[0]] - 2 * facts['level'][SYMBOLS[0]]) < 1e-10


def test_missing_trade_observation_and_strict_equality():
    view, day = traded_view()
    code = SYMBOLS[0]
    missing = dict(view)
    missing['amount'] = view['amount'].copy()
    missing['amount'].iloc[-2, 0] = np.nan
    for rule in (traded_price_pooled_target, traded_price_daily_equal_target,
                 traded_price_close_mean_target):
        target, trace = rule(missing, day)
        assert target[code] == 0 and code not in trace['ready']
    flat = dict(view)
    flat['prices'] = pd.DataFrame(10., index=view['prices'].index, columns=SYMBOLS)
    flat['raw_close'] = flat['prices'].copy()
    flat['amount'] = pd.DataFrame(100., index=view['prices'].index, columns=SYMBOLS)
    flat['volume_shares'] = pd.DataFrame(10., index=view['prices'].index, columns=SYMBOLS)
    for rule in (traded_price_pooled_target, traded_price_daily_equal_target,
                 traded_price_close_mean_target):
        target, _ = rule(flat, day)
        assert target.sum() == 0


def test_exact_fraction_fallback_keeps_strict_tiny_breakouts_and_breakdowns():
    view, day = traded_view()
    flat = dict(view)
    flat['prices'] = pd.DataFrame(10., index=view['prices'].index, columns=SYMBOLS)
    flat['raw_close'] = flat['prices'].copy()
    flat['amount'] = pd.DataFrame(100., index=view['prices'].index, columns=SYMBOLS)
    flat['volume_shares'] = pd.DataFrame(10., index=view['prices'].index, columns=SYMBOLS)
    for move, expected in ((np.inf, True), (-np.inf, False)):
        case = dict(flat)
        case['prices'] = flat['prices'].copy()
        case['prices'].loc[day, SYMBOLS[0]] = np.nextafter(10., move)
        doubled = dict(case)
        doubled['prices'] = case['prices'] * 2.
        for rule in (traded_price_pooled_target, traded_price_daily_equal_target,
                     traded_price_close_mean_target):
            original, _ = rule(case, day)
            twice, _ = rule(doubled, day)
            assert bool(original[SYMBOLS[0]] > 0) is expected
            assert bool(twice[SYMBOLS[0]] > 0) is expected
            assert original.iloc[1:].eq(0).all() and twice.iloc[1:].eq(0).all()


def test_traded_price_entrypoints_validate_extra_panel_alignment():
    dates = pd.bdate_range('2020-01-01', periods=262)
    trend = 10 * np.exp(.0005 * np.arange(len(dates)) +
                        .0002 * np.sin(np.arange(len(dates)) / 5))
    prices = pd.DataFrame({code: trend * (1 + .01 * i)
                           for i, code in enumerate(SYMBOLS)}, index=dates)
    amount = pd.DataFrame(1000., index=dates, columns=SYMBOLS)
    values = {'prices': prices, 'amount': amount, 'raw_close': prices.copy(),
              'volume_shares': amount / prices,
              'observed': pd.DataFrame(True, index=dates, columns=SYMBOLS),
              'sessions': dates, 'decision_dates': dates[:-1:20]}
    functions = (trend_traded_price_pooled, trend_traded_price_daily_equal,
                 trend_traded_price_close_mean)
    for function in functions:
        result = function(values, role='synthetic')
        assert result.decisions.equals(dates[:-1:20])
        assert result.targets['synthetic'].index.equals(dates)
        assert result.targets['synthetic'].sum(axis=1).le(.75 + 1e-10).all()
    invalid = dict(values)
    invalid['volume_shares'] = values['volume_shares'][list(reversed(SYMBOLS))]
    with pytest.raises(SignalError, match='does not align'):
        trend_traded_price_pooled(invalid, role='synthetic')
