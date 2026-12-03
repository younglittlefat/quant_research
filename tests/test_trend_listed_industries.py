"""Synthetic counterexamples for the frozen Round 82 listed-industry rules."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_listed_industries as listed
from quant_research_signals.trend_mature_industries import SYMBOLS as MATURE_SYMBOLS


GOLD = '518880.SH'
AI = ('512930.SH', '515070.SH')
FIVE_G = '515050.SH'


def _values(n=430, formation=399):
    dates = pd.bdate_range('2024-01-02', periods=n)
    return {
        'prices': pd.DataFrame(10., index=dates, columns=listed.SYMBOLS),
        'amount': pd.DataFrame(100., index=dates, columns=listed.SYMBOLS),
        'observed': pd.DataFrame(True, index=dates, columns=listed.SYMBOLS),
        'sessions': dates[formation:formation + 2],
        'decision_dates': dates[formation:formation + 1],
        'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()},
    }


def _log(values, code, log_values):
    values['prices'][code] = 10. * np.exp(log_values)


def _slope(values, code, daily):
    _log(values, code, daily * np.arange(len(values['prices'])))


def _piece(values, code, old, recent):
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    t = np.arange(len(values['prices']))
    logp = old * t.astype(float)
    logp[end - 19:] = old * (end - 20) + recent * (t[end - 19:] - end + 20)
    _log(values, code, logp)


def _held(fn, values):
    result = fn(values, role='probe')
    return [row[row.gt(0)].to_dict() for _, row in
            result.targets['probe'].loc[values['decision_dates']].iterrows()]


def _gold(values):
    _slope(values, GOLD, .006)


def test_registry_pool_validation_passives_and_future_invariance():
    slugs = ('prior_strength', 'present_strength', 'skip_unconfirmed',
             'residual_leader', 'raw_recent', 'unit_beta',
             'downstream_relay', 'relay_upstream', 'relay_one', 'relay_independent',
             'relative_new_high', 'break_leader', 'break_market', 'absolute_high',
             'metal_equity', 'cyclical_parent', 'metal_unconfirmed',
             'passive29', 'industry13')
    assert tuple(fn.__name__ for fn in listed.LISTED_RULES) == tuple(f'trend_listed_{s}' for s in slugs)
    assert len(listed.SYMBOLS) == 29 and len(listed.INDUSTRY_GROUPS) == 13
    assert listed.SYMBOLS[:25] == MATURE_SYMBOLS
    assert listed.SYMBOLS[25:] == ('512930.SH', '515050.SH', '515070.SH', '515880.SH')
    assert set(listed.SYMBOLS[9:]) == set(listed.INDUSTRY_SYMBOLS)
    values = _values()
    _gold(values)
    original = {fn.__name__: _held(fn, values) for fn in listed.LISTED_RULES}
    future = deepcopy(values)
    future['prices'].loc[future['prices'].index[400]:] *= 100.
    assert {fn.__name__: _held(fn, future) for fn in listed.LISTED_RULES} == original
    values['observed'].at[values['decision_dates'][0], listed.CHIP] = False
    assert _held(listed.trend_listed_passive29, values)[0] == {
        code: 1 / 29 for code in listed.SYMBOLS if code != listed.CHIP}
    grouped = _held(listed.trend_listed_industry13, values)[0]
    assert listed.CHIP not in grouped and sum(grouped.values()) == pytest.approx(12 / 13)
    assert grouped['512560.SH'] == pytest.approx(1 / 52)
    broken = _values()
    broken['industry_groups']['930713.CSI'] = [FIVE_G]
    with pytest.raises(ValueError, match='industry index members'):
        _held(listed.trend_listed_prior_strength, broken)


def test_skipped_old_strength_vs_present_and_recent_gate():
    values = _values()
    _gold(values)
    _slope(values, GOLD, .001)
    _piece(values, listed.CHIP, .003, .0001)
    _piece(values, listed.METAL, .0028, .010)
    assert _held(listed.trend_listed_prior_strength, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_present_strength, values) == [{listed.METAL: 1.}]
    assert _held(listed.trend_listed_skip_unconfirmed, values) == [{listed.CHIP: 1.}]
    # Current leader may have nonpositive skipped old strength, but cannot
    # create a control holding date on its own.
    _piece(values, '512200.SH', -.002, .04)
    assert _held(listed.trend_listed_prior_strength, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_present_strength, values) == [{'512200.SH': 1.}]
    alone = _values()
    _gold(alone)
    _piece(alone, '512200.SH', -.002, .04)
    assert _held(listed.trend_listed_present_strength, alone) == [{GOLD: 1.}]
    _piece(values, listed.CHIP, .003, -.001)
    assert _held(listed.trend_listed_prior_strength, values) == [{listed.METAL: 1.}]
    assert _held(listed.trend_listed_skip_unconfirmed, values) == [{listed.CHIP: 1.}]
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    values['observed'].iat[end - 146, values['prices'].columns.get_loc(listed.CHIP)] = False
    assert _held(listed.trend_listed_skip_unconfirmed, values) == [{listed.METAL: 1.}]
    tie = _values()
    _slope(tie, GOLD, .001)
    _slope(tie, listed.CHIP, .003)
    _slope(tie, listed.METAL, .003)
    assert _held(listed.trend_listed_prior_strength, tie) == [{listed.METAL: 1.}]


def test_beta_estimated_before_recent_window_and_matched_controls():
    values = _values()
    _gold(values)
    t = np.arange(len(values['prices']))
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    market = .002 * t + .01 * np.sin(.5 * t)
    market[end - 19:] = market[end - 20] + .004 * (t[end - 19:] - end + 20)
    _log(values, listed.CSI300, market)
    chip = 2 * market.copy()
    metal = .5 * market.copy()
    chip[end - 19:] = chip[end - 20] + .01 * (t[end - 19:] - end + 20)
    metal[end - 19:] = metal[end - 20] + .007 * (t[end - 19:] - end + 20)
    _log(values, listed.CHIP, chip)
    _log(values, listed.METAL, metal)
    assert _held(listed.trend_listed_residual_leader, values) == [{listed.METAL: 1.}]
    assert _held(listed.trend_listed_raw_recent, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_unit_beta, values) == [{listed.CHIP: 1.}]
    values['observed'].iat[end - 83, values['prices'].columns.get_loc(listed.CSI300)] = False
    assert _held(listed.trend_listed_residual_leader, values) == [{GOLD: 1.}]
    flat_market = _values()
    _gold(flat_market)
    _slope(flat_market, listed.CHIP, .003)
    assert _held(listed.trend_listed_residual_leader, flat_market) == [{GOLD: 1.}]


def test_upstream_to_two_distinct_downstream_groups_and_independent_control():
    values = _values()
    _gold(values)
    _slope(values, listed.CHIP, .003)
    for code in AI:
        _slope(values, code, .004)
    _slope(values, FIVE_G, .003)
    assert _held(listed.trend_listed_downstream_relay, values) == [{
        AI[0]: .25, AI[1]: .25, FIVE_G: .5}]
    assert _held(listed.trend_listed_relay_upstream, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_relay_one, values) == [{AI[0]: .5, AI[1]: .5}]
    assert _held(listed.trend_listed_relay_independent, values) == [{
        AI[0]: .25, AI[1]: .25, FIVE_G: .5}]
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    values['observed'].iat[end - 25, values['prices'].columns.get_loc(listed.CHIP)] = False
    assert _held(listed.trend_listed_downstream_relay, values) == [{GOLD: 1.}]
    assert _held(listed.trend_listed_relay_independent, values) == [{
        AI[0]: .25, AI[1]: .25, FIVE_G: .5}]


def test_relative_high_without_absolute_high_and_market_cohort():
    values = _values()
    _gold(values)
    _piece(values, listed.CSI300, .002, -.001)
    _piece(values, listed.CHIP, .003, -.0002)
    assert _held(listed.trend_listed_relative_new_high, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_break_leader, values) == [{listed.CHIP: 1.}]
    assert _held(listed.trend_listed_break_market, values) == [{listed.CSI300: 1.}]
    assert _held(listed.trend_listed_absolute_high, values) == [{GOLD: 1.}]
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    values['observed'].iat[end - 252, values['prices'].columns.get_loc(listed.CHIP)] = False
    assert _held(listed.trend_listed_relative_new_high, values) == [{GOLD: 1.}]


def test_metal_equity_exact_cyclical_parent_and_confirmation():
    values = _values()
    _gold(values)
    _slope(values, listed.FUTURE_METAL, .004)
    _slope(values, listed.FUTURE_CHEMICAL, .001)
    _slope(values, listed.METAL, .005)
    assert _held(listed.trend_listed_metal_equity, values) == [{listed.METAL: 1.}]
    assert _held(listed.trend_listed_cyclical_parent, values) == [{listed.FUTURE_METAL: 1.}]
    assert _held(listed.trend_listed_metal_unconfirmed, values) == [{listed.METAL: 1.}]
    _slope(values, listed.FUTURE_CHEMICAL, .004)
    assert _held(listed.trend_listed_cyclical_parent, values) == [{listed.FUTURE_METAL: 1.}]
    _piece(values, listed.METAL, .005, -.001)
    assert _held(listed.trend_listed_metal_equity, values) == [{listed.FUTURE_METAL: 1.}]
    assert _held(listed.trend_listed_metal_unconfirmed, values) == [{listed.METAL: 1.}]
    _slope(values, listed.FUTURE_CHEMICAL, .006)
    assert _held(listed.trend_listed_metal_equity, values) == [{listed.FUTURE_CHEMICAL: 1.}]
    assert _held(listed.trend_listed_metal_unconfirmed, values) == [{listed.FUTURE_CHEMICAL: 1.}]
