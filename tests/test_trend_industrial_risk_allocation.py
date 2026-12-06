"""Synthetic checks for the Round 88 funding and closed-window comparisons."""

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_conditional_confirmation as previous
from quant_research_signals import trend_industrial_risk_allocation as rules
from quant_research_signals import trend_listed_industries as listed


Q = listed.FUTURE_CHEMICAL
GOLD = previous.GOLD
SP500 = previous.SP500
CSI300 = listed.CSI300


def _market():
    dates = pd.bdate_range(end='2020-01-06', periods=430)
    prices = pd.DataFrame(10., index=dates, columns=listed.SYMBOLS)
    return {'prices': prices, 'amount': prices * 100., 'observed': prices.notna(),
            'sessions': dates[-3:], 'decision_dates': dates[-3:-2],
            'industry_groups': {key: list(group) for key, group in listed.INDUSTRY_GROUPS.items()}}


def _returns(values, code, returns):
    values['prices'][code] = 10. * np.exp(np.cumsum(np.broadcast_to(returns, len(values['prices']))))


def _formation(values):
    return values['prices'].index.get_loc(values['decision_dates'][0])


def _formed(function, values):
    result = function(values)
    role = next(iter(result.targets))
    weights = result.targets[role].loc[values['decision_dates'][0]]
    return weights[weights.gt(0)].to_dict(), result.details[role]['formation_trace'].iloc[0]


def _set_equity_and_gold(values, equity=.002, gold=.003):
    for code in (*previous.LOCAL_EQUITY, *previous.OVERSEAS_EQUITY):
        _returns(values, code, equity)
    _returns(values, GOLD, gold)


def test_unhedged_replacement_preserves_hedged_dates_and_cash_control_matches_trigger():
    values = _market()
    _set_equity_and_gold(values)
    _returns(values, Q, .006)
    actual, trace = _formed(rules.trend_unhedged_regional_sleeves, values)
    assert trace['replacement_sleeves'] == ('L', 'O', 'G')
    assert actual == pytest.approx({Q: .5, GOLD: 1/6,
                                    **dict.fromkeys(previous.LOCAL_EQUITY, 1/12),
                                    **dict.fromkeys(previous.OVERSEAS_EQUITY, 1/18)})
    assert _formed(rules.trend_unhedged_half_cash_control, values)[0] == {Q: .5}
    # Even a currently ineligible sleeve needs full observed price coverage.
    values['observed'].loc[values['prices'].index[-65], GOLD] = False
    for function in (rules.trend_unhedged_regional_sleeves, rules.trend_unhedged_half_cash_control):
        assert _formed(function, values)[0] == {Q: 1.}

    values['observed'][GOLD] = True
    _returns(values, Q, np.where(np.arange(len(values['prices'])) % 2, -.004, .012))
    for function in (rules.trend_unhedged_regional_sleeves, rules.trend_unhedged_half_cash_control):
        assert _formed(function, values)[0] == {Q: .5, GOLD: .5}


@pytest.mark.parametrize('hedge_exists', [False, True])
def test_holding_path_budget_binds_segment_peaks_and_fixed_shares(hedge_exists):
    values = _market()
    _set_equity_and_gold(values, equity=.001, gold=.004)
    day = _formation(values)
    count = len(values['prices'])
    returns = np.where(np.arange(count) % 2, -.010, .016) if hedge_exists else np.full(count, .003)
    starts = list(range(day - 240, day, 20))
    for start in starts:
        returns[start + 1] = -.13
        returns[start + 2] = .17
    _returns(values, Q, returns)
    weights, facts = _formed(rules.trend_commodity_holding_drawdown_budget, values)
    endpoint, endpoint_facts = _formed(rules.trend_commodity_holding_endpoint_control, values)
    assert facts['selected_hedge'] == (GOLD if hedge_exists else None)
    assert weights[Q] == .25 and endpoint[Q] == .75
    assert facts['holding_loss_over_limit'] and not endpoint_facts['holding_loss_over_limit']
    assert sum(weights.values()) == pytest.approx(1.)
    if hedge_exists:
        assert weights[GOLD] == .75
    else:
        assert weights[GOLD] == .25
    values['observed'].loc[values['prices'].index[day - 210], Q] = False
    target = {Q: .5, GOLD: .5} if hedge_exists else {Q: 1.}
    assert _formed(rules.trend_commodity_holding_drawdown_budget, values)[0] == target


def test_two_block_relative_lag_uses_shared_boundary_and_equal_region_budgets():
    values = _market()
    _set_equity_and_gold(values, equity=.003, gold=.004)
    day = _formation(values)
    returns = np.full(len(values['prices']), .001)
    _returns(values, Q, returns)
    expected = {Q: .25, GOLD: .375, **dict.fromkeys(previous.LOCAL_EQUITY, .09375),
                **dict.fromkeys(previous.OVERSEAS_EQUITY, .0625)}
    for function in (rules.trend_commodity_two_block_relative_limit, rules.trend_commodity_recent_relative_control):
        assert _formed(function, values)[0] == pytest.approx(expected)

    returns[day - 39:day - 19] = .007
    _returns(values, Q, returns)
    assert _formed(rules.trend_commodity_two_block_relative_limit, values)[0] == {Q: 1.}
    assert _formed(rules.trend_commodity_recent_relative_control, values)[0] == pytest.approx(expected)
    values['observed'].loc[values['prices'].index[day - 80], GOLD] = False
    assert _formed(rules.trend_commodity_recent_relative_control, values)[0] == {Q: 1.}


def test_weaker_half_ranks_regions_independently_of_total_strength():
    values = _market()
    _set_equity_and_gold(values, equity=.0005)
    day = _formation(values)
    for code in rules.REGIONS['L']:
        _returns(values, code, .0025)
    returns = np.full(len(values['prices']), .006)
    returns[day - 62:day + 1] = .001
    for code in rules.REGIONS['U']:
        _returns(values, code, returns)
    actual, trace = _formed(rules.trend_regional_weak_half_leaders, values)
    control, control_trace = _formed(rules.trend_regional_total_momentum_control, values)
    assert trace['selected_regions'] == ('L', 'U')
    assert control_trace['selected_regions'] == ('U', 'L')
    assert all(actual[code] == .375 and control[code] == .125 for code in rules.REGIONS['L'])
    assert all(actual[code] == .125 and control[code] == .375 for code in rules.REGIONS['U'])


def test_high_amount_repair_uses_completed_events_and_fills_a_distinct_region():
    values = _market()
    _set_equity_and_gold(values)
    day = _formation(values)
    event_days = day - np.array([62, 52, 42, 32, 22, 12, 2])
    for code, daily, recovery in ((CSI300, .004, .025), (SP500, .012, .005)):
        returns = np.full(len(values['prices']), daily)
        returns[event_days] = -.020
        returns[event_days + 1] = recovery
        returns[event_days + 2] = -.001
        _returns(values, code, returns)
        values['amount'].loc[values['prices'].index[event_days], code] = 3000.
        # Adjacent down sessions already belong to the first sampled event.
        values['amount'].loc[values['prices'].index[event_days + 2], code] = 4000.
    assert rules._repair_events(values, values['decision_dates'][0], CSI300) == (7, 7)
    assert rules._repair_events(values, values['decision_dates'][0], SP500) == (7, 0)
    candidate, facts = _formed(rules.trend_equity_high_amount_repair, values)
    control, _ = _formed(rules.trend_equity_high_amount_price_control, values)
    assert facts[['event_pool', 'repair_pool']].tolist() == [2, 1]
    assert candidate == {CSI300: .5, SP500: .25, GOLD: .25}
    assert control == {SP500: .5, CSI300: .25, GOLD: .25}
    # The last possible event completes at formation close. A new event needs two more closes.
    values['amount'].iloc[day - 1:, values['amount'].columns.get_loc(SP500)] = 100000.
    values['prices'].iloc[day + 1:, :] *= 10.
    assert _formed(rules.trend_equity_high_amount_repair, values)[0] == candidate
    # An unobserved amount inside the full window excludes the instrument from both event pools.
    values['amount'].loc[values['prices'].index[day - 74], CSI300] = np.nan
    assert _formed(rules.trend_equity_high_amount_repair, values)[0] == {SP500: .75, GOLD: .25}
    values['amount'].loc[values['prices'].index[day - 74], SP500] = np.nan
    for function in (rules.trend_equity_high_amount_repair, rules.trend_equity_high_amount_price_control):
        assert _formed(function, values)[0] == {SP500: .5, CSI300: .25, GOLD: .25}
    _set_equity_and_gold(values, equity=-.001)
    assert _formed(rules.trend_equity_high_amount_repair, values)[0] == {GOLD: .25}


@pytest.mark.parametrize('equities_replace', [False, True])
def test_combination_and_fixed_reserves_apply_original_targets_without_renormalizing(equities_replace):
    values = _market()
    day = _formation(values)
    if equities_replace:
        _set_equity_and_gold(values, equity=.008, gold=.001)
        _returns(values, Q, .004)
    else:
        _set_equity_and_gold(values, equity=.001, gold=.006)
        returns = np.where(np.arange(len(values['prices'])) % 2, -.004, .012)
        returns[day] = .04
        _returns(values, Q, returns)
    jump, _ = _formed(previous.trend_commodity_jump_cash_control, values)
    equity, _ = _formed(previous.trend_cross_region_equity_challenger, values)
    expected = equity if equities_replace else jump
    actual, facts = _formed(rules.trend_equity_and_commodity_jump_cash, values)
    assert actual == expected
    assert facts['allocation_branch'] == ('equity_challenge' if equities_replace else 'commodity_jump_cash')
    assert _formed(rules.trend_equity_and_commodity_jump_cash_95, values)[0] == {
        code: weight * .95 for code, weight in expected.items()}
    assert _formed(rules.trend_commodity_jump_cash_95, values)[0] == {
        code: weight * .95 for code, weight in jump.items()}
    industrial, _ = _formed(rules.trend_commodity_jump_cash_industrial_95, values)
    assert industrial == {**jump, Q: jump[Q] * .95}
    if not equities_replace:
        assert jump == {Q: .25, GOLD: .5}
        assert industrial[GOLD] == .5
        assert sum(industrial.values()) == .7375


def test_industrial_reserve_keeps_a_nonindustrial_mother_target_exactly():
    values = _market()
    _returns(values, Q, .001)
    _returns(values, listed.FUTURE_METAL, .004)
    _returns(values, listed.METAL, .006)
    base, _ = _formed(previous.trend_commodity_jump_cash_control, values)
    assert base == {listed.METAL: 1.}
    assert _formed(rules.trend_commodity_jump_cash_95, values)[0] == {listed.METAL: .95}
    assert _formed(rules.trend_commodity_jump_cash_industrial_95, values)[0] == base
