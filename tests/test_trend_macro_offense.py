"""Synthetic boundaries for the frozen Round 80 macro offense rules."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_macro_offense as macro
from quant_research_signals.trend_growth import NINE_SYMBOLS


GOLD = '518880.SH'
NONFERROUS = '159980.SZ'
ENERGY = '159981.SZ'


def _values(n=420, formation=399):
    dates = pd.bdate_range('2024-01-02', periods=n)
    prices = pd.DataFrame(10., index=dates, columns=NINE_SYMBOLS)
    fact_names = ('term_ratio', 'prior_peak_ratio', 'real_yield_change',
                  'nominal_yield_change', 'breakeven_change', 'insurance_vix',
                  'realized_vol21')
    facts = pd.DataFrame(np.nan, index=dates[formation:formation + 1], columns=fact_names)
    return {'prices': prices,
            'amount': pd.DataFrame(100., index=dates, columns=NINE_SYMBOLS),
            'observed': pd.DataFrame(True, index=dates, columns=NINE_SYMBOLS),
            'sessions': dates[formation:formation + 2],
            'decision_dates': dates[formation:formation + 1],
            'macro_facts': facts}


def _slope(values, code, daily):
    values['prices'][code] = 10. * np.exp(daily * np.arange(len(values['prices'])))


def _held(rule, values):
    calc = rule(values, role='probe')
    rows = calc.targets['probe'].loc[values['decision_dates']]
    return [row[row.gt(0)].to_dict() for _, row in rows.iterrows()]


def _parent_gold(values, growth=.004, sp500=.002, gold=.003):
    _slope(values, macro.GROWTH, growth)
    _slope(values, macro.SP500, sp500)
    _slope(values, GOLD, gold)


def test_all_fifteen_names_nine_slots_and_20_session_clock():
    slugs = ('term_lead', 'relative_only', 'term_sp500',
             'panic_release', 'panic_sp500', 'recent_positive',
             'real_discount', 'nominal_discount', 'price_growth126',
             'inflation_cyclicals', 'inflation_equal', 'cyclical_price',
             'insurance_premium', 'premium_sp500', 'growth_price63')
    assert len(macro.MACRO_RULES) == len(slugs) == 15
    assert tuple(fn.__name__ for fn in macro.MACRO_RULES) == tuple(f'trend_macro_{s}' for s in slugs)
    values = _values()
    _parent_gold(values)
    for fn in macro.MACRO_RULES:
        calc = fn(values, role='probe')
        assert list(calc.targets['probe'].columns) == list(NINE_SYMBOLS)
        assert calc.targets['probe'].loc[values['decision_dates'][0]].sum() <= 1
    values['decision_dates'] = values['sessions'][1:]
    with pytest.raises(ValueError, match='formation dates'):
        _held(macro.trend_macro_term_lead, values)


def test_term_price_relative_and_same_day_sp500_even_when_sp500_negative():
    values = _values()
    _parent_gold(values, sp500=-.002)
    t = values['decision_dates'][0]
    values['macro_facts'].at[t, 'term_ratio'] = .9
    assert _held(macro.trend_macro_term_lead, values) == [{macro.GROWTH: 1.}]
    assert _held(macro.trend_macro_relative_only, values) == [{macro.GROWTH: 1.}]
    assert _held(macro.trend_macro_term_sp500, values) == [{macro.SP500: 1.}]
    values['macro_facts'].at[t, 'term_ratio'] = 1.
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_term_sp500, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_relative_only, values) == [{macro.GROWTH: 1.}]
    values['macro_facts'].at[t, 'term_ratio'] = np.nan
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]
    values['macro_facts'].at[t, 'term_ratio'] = 0.
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]
    values['macro_facts'].at[t, 'term_ratio'] = .9
    _slope(values, macro.SP500, .004)
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]


def test_panic_requires_current_normal_and_prior_inversion_including_equality():
    values = _values()
    _parent_gold(values, sp500=-.002)
    t = values['decision_dates'][0]
    values['macro_facts'].at[t, 'term_ratio'] = .99
    values['macro_facts'].at[t, 'prior_peak_ratio'] = 1.
    assert _held(macro.trend_macro_panic_release, values) == [{macro.GROWTH: 1.}]
    assert _held(macro.trend_macro_panic_sp500, values) == [{macro.SP500: 1.}]
    values['macro_facts'].at[t, 'prior_peak_ratio'] = .999
    assert _held(macro.trend_macro_panic_release, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_recent_positive, values) == [{macro.GROWTH: 1.}]
    values['macro_facts'].at[t, 'prior_peak_ratio'] = 1.2
    values['macro_facts'].at[t, 'term_ratio'] = 1.
    assert _held(macro.trend_macro_panic_release, values) == [{GOLD: 1.}]
    values['macro_facts'].at[t, 'term_ratio'] = .99
    values['macro_facts'].at[t, 'prior_peak_ratio'] = np.inf
    assert _held(macro.trend_macro_panic_release, values) == [{GOLD: 1.}]


def test_real_nominal_price_controls_share_paired_rate_validity():
    values = _values()
    _parent_gold(values)
    t = values['decision_dates'][0]
    facts = values['macro_facts']
    facts.at[t, 'real_yield_change'] = -.1
    facts.at[t, 'nominal_yield_change'] = .2
    assert _held(macro.trend_macro_real_discount, values) == [{macro.GROWTH: 1.}]
    assert _held(macro.trend_macro_nominal_discount, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_price_growth126, values) == [{macro.GROWTH: 1.}]
    facts.at[t, 'real_yield_change'] = .1
    facts.at[t, 'nominal_yield_change'] = -.2
    assert _held(macro.trend_macro_real_discount, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_nominal_discount, values) == [{macro.GROWTH: 1.}]
    facts.at[t, 'real_yield_change'] = np.nan
    assert _held(macro.trend_macro_nominal_discount, values) == [{GOLD: 1.}]
    facts.at[t, 'real_yield_change'] = -.1
    facts.at[t, 'nominal_yield_change'] = np.inf
    assert _held(macro.trend_macro_real_discount, values) == [{GOLD: 1.}]
    facts.at[t, 'nominal_yield_change'] = 0.
    facts.at[t, 'real_yield_change'] = 0.
    assert _held(macro.trend_macro_real_discount, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_nominal_discount, values) == [{GOLD: 1.}]


def test_inflation_first_equal_price_and_lexicographic_tie():
    values = _values()
    _parent_gold(values, gold=.005)
    _slope(values, NONFERROUS, .004)
    _slope(values, ENERGY, .003)
    t = values['decision_dates'][0]
    values['macro_facts'].at[t, 'real_yield_change'] = -.1
    values['macro_facts'].at[t, 'nominal_yield_change'] = .2
    values['macro_facts'].at[t, 'breakeven_change'] = .3
    assert _held(macro.trend_macro_inflation_cyclicals, values) == [{NONFERROUS: 1.}]
    assert _held(macro.trend_macro_inflation_equal, values) == [{NONFERROUS: .5, ENERGY: .5}]
    values['macro_facts'].at[t, 'breakeven_change'] = 0.
    assert _held(macro.trend_macro_inflation_cyclicals, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_cyclical_price, values) == [{NONFERROUS: 1.}]
    values['macro_facts'].at[t, 'breakeven_change'] = .3
    values['macro_facts'].at[t, 'real_yield_change'] = np.nan
    assert _held(macro.trend_macro_inflation_cyclicals, values) == [{GOLD: 1.}]
    values['macro_facts'].at[t, 'real_yield_change'] = -.1
    _slope(values, ENERGY, .004)
    assert _held(macro.trend_macro_inflation_cyclicals, values) == [{NONFERROUS: 1.}]
    values['observed'].at[values['prices'].index[350], NONFERROUS] = False
    assert _held(macro.trend_macro_inflation_cyclicals, values) == [{ENERGY: 1.}]
    assert _held(macro.trend_macro_inflation_equal, values) == [{ENERGY: 1.}]


def test_insurance_decimal_volatility_equality_and_sp500_control():
    values = _values()
    _parent_gold(values, sp500=-.002)
    t = values['decision_dates'][0]
    values['macro_facts'].at[t, 'insurance_vix'] = .25
    values['macro_facts'].at[t, 'realized_vol21'] = .2
    assert _held(macro.trend_macro_insurance_premium, values) == [{macro.GROWTH: 1.}]
    assert _held(macro.trend_macro_premium_sp500, values) == [{macro.SP500: 1.}]
    values['macro_facts'].at[t, 'insurance_vix'] = .2
    assert _held(macro.trend_macro_insurance_premium, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_growth_price63, values) == [{macro.GROWTH: 1.}]
    values['macro_facts'].at[t, 'realized_vol21'] = np.nan
    assert _held(macro.trend_macro_insurance_premium, values) == [{GOLD: 1.}]
    values['macro_facts'].at[t, 'realized_vol21'] = -.1
    assert _held(macro.trend_macro_insurance_premium, values) == [{GOLD: 1.}]


def test_missing_observed_price_blocks_only_own_price_window_and_future_cannot_leak():
    values = _values()
    _parent_gold(values, sp500=.002)
    t = values['decision_dates'][0]
    facts = values['macro_facts']
    facts.loc[t] = [.9, 1.1, -.1, -.2, .1, .25, .2]
    baseline = {fn.__name__: _held(fn, values) for fn in macro.MACRO_RULES}
    assert baseline['trend_macro_term_lead'] == [{macro.GROWTH: 1.}]
    assert baseline['trend_macro_inflation_cyclicals'] == [{GOLD: 1.}]
    later = deepcopy(values)
    later['prices'].loc[later['prices'].index[400]:] *= 100.
    later['macro_facts'].loc[later['prices'].index[400]] = [100., 100., 100., 100.,
                                                           100., 100., 100.]
    later['macro_facts'].sort_index(inplace=True)
    assert {fn.__name__: _held(fn, later) for fn in macro.MACRO_RULES} == baseline
    values['observed'].at[values['prices'].index[350], macro.GROWTH] = False
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_price_growth126, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_recent_positive, values) == [{macro.GROWTH: 1.}]
    values['observed'].at[values['prices'].index[397], macro.GROWTH] = False
    assert _held(macro.trend_macro_recent_positive, values) == [{GOLD: 1.}]


def test_missing_macro_row_falls_back_and_malformed_panel_rejected():
    values = _values()
    _parent_gold(values)
    values['macro_facts'] = values['macro_facts'].iloc[0:0]
    assert _held(macro.trend_macro_term_lead, values) == [{GOLD: 1.}]
    assert _held(macro.trend_macro_relative_only, values) == [{macro.GROWTH: 1.}]
    values['macro_facts'] = pd.DataFrame({'term_ratio': [.9]}, index=values['decision_dates'])
    with pytest.raises(ValueError, match='invalid macro facts'):
        _held(macro.trend_macro_term_lead, values)
