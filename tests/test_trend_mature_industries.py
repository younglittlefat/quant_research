"""Synthetic counterexamples for the frozen Round 81 mature-industry rules."""

from copy import deepcopy

import numpy as np
import pandas as pd
import pytest

from quant_research_signals import trend_mature_industries as mature


GOLD = '518880.SH'
NONFERROUS = '512400.SH'
ARMY = ('512560.SH', '512660.SH', '512680.SH', '512810.SH')


def _values(n=420, formation=399):
    dates = pd.bdate_range('2024-01-02', periods=n)
    return {
        'prices': pd.DataFrame(10., index=dates, columns=mature.SYMBOLS),
        'amount': pd.DataFrame(100., index=dates, columns=mature.SYMBOLS),
        'observed': pd.DataFrame(True, index=dates, columns=mature.SYMBOLS),
        'sessions': dates[formation:formation + 2],
        'decision_dates': dates[formation:formation + 1],
        'industry_groups': {key: list(group) for key, group in mature.INDUSTRY_GROUPS.items()},
    }


def _slope(values, code, daily):
    values['prices'][code] = 10. * np.exp(daily * np.arange(len(values['prices'])))


def _held(fn, values):
    result = fn(values, role='probe')
    return [row[row.gt(0)].to_dict() for _, row in
            result.targets['probe'].loc[values['decision_dates']].iterrows()]


def _gold_parent(values):
    _slope(values, GOLD, .005)


def _joiner(values, code, *, old=-.004, new=.008, baseline=.002):
    dates = values['prices'].index
    end = dates.get_loc(values['decision_dates'][0])
    logp = baseline * np.arange(len(dates), dtype=float)
    anchor = logp[end - 40]
    for pos in range(end - 39, end + 1):
        logp[pos] = (anchor + old * (pos - end + 40) if pos <= end - 20
                     else anchor + 20 * old + new * (pos - end + 20))
    values['prices'][code] = 10. * np.exp(logp)


def test_exports_fixed_pool_group_validation_and_clock():
    slugs = ('chip_relay', 'relay_nasdaq', 'chip_price', 'breadth_joiners',
             'diffusion_leader', 'sector_before_equity', 'early_csi300',
             'early_basket', 'directional_turnover', 'flow_price',
             'unweighted_direction', 'stable_segments', 'seg_price',
             'seg_lump', 'passive25', 'industry10')
    assert tuple(fn.__name__ for fn in mature.MATURE_RULES) == tuple(f'trend_mature_{s}' for s in slugs)
    assert len(mature.SYMBOLS) == 25 and mature.SYMBOLS[:9] == mature.NINE_SYMBOLS
    assert mature.SYMBOLS[9:] == tuple(sorted(mature.INDUSTRY_SYMBOLS))
    values = _values()
    for fn in mature.MATURE_RULES:
        assert list(fn(values, role='probe').targets['probe'].columns) == list(mature.SYMBOLS)
    broken = _values()
    broken['industry_groups']['H30184.CSI'] = ['512400.SH']
    with pytest.raises(ValueError, match='industry index members'):
        _held(mature.trend_mature_chip_relay, broken)
    reordered = _values()
    reordered['industry_groups']['399967.SZ'].reverse()
    assert _held(mature.trend_mature_industry10, reordered) == _held(
        mature.trend_mature_industry10, _values())
    broken = _values()
    broken['decision_dates'] = broken['sessions'][1:]
    with pytest.raises(ValueError, match='formation dates'):
        _held(mature.trend_mature_chip_relay, broken)


def test_chip_relay_nonoverlap_and_same_date_nasdaq_control():
    values = _values()
    _gold_parent(values)
    _slope(values, mature.GROWTH, .002)
    _slope(values, mature.CSI300, .001)
    _slope(values, mature.CHIP, .003)
    assert _held(mature.trend_mature_chip_relay, values) == [{mature.CHIP: 1.}]
    assert _held(mature.trend_mature_relay_nasdaq, values) == [{mature.GROWTH: 1.}]
    assert _held(mature.trend_mature_chip_price, values) == [{mature.CHIP: 1.}]
    # Missing only in the upstream 64-close window blocks relay, not chip price.
    t = values['prices'].index.get_loc(values['decision_dates'][0])
    values['observed'].iat[t - 25, values['prices'].columns.get_loc(mature.GROWTH)] = False
    assert _held(mature.trend_mature_chip_relay, values) == [{GOLD: 1.}]
    assert _held(mature.trend_mature_chip_price, values) == [{mature.CHIP: 1.}]
    values['observed'].iat[t - 25, values['prices'].columns.get_loc(mature.GROWTH)] = True
    values['observed'].iat[t - 100, values['prices'].columns.get_loc(mature.CHIP)] = False
    assert _held(mature.trend_mature_chip_relay, values) == [{GOLD: 1.}]
    assert _held(mature.trend_mature_chip_price, values) == [{GOLD: 1.}]


def test_breadth_increase_new_joiners_and_group_weight_not_peer_count():
    values = _values()
    _gold_parent(values)
    _slope(values, NONFERROUS, .006)  # Old leader stays positive.
    _joiner(values, mature.CHIP)
    for code in ARMY[:2]:
        _joiner(values, code)
    assert _held(mature.trend_mature_breadth_joiners, values) == [{
        mature.CHIP: .5, **{code: .125 for code in ARMY}}]
    assert _held(mature.trend_mature_diffusion_leader, values) == [{NONFERROUS: 1.}]
    # A newly listed/unfinished peer cannot manufacture a new group.
    values['observed'].iat[350, values['prices'].columns.get_loc(mature.CHIP)] = False
    for code in ARMY:
        values['observed'].iat[350, values['prices'].columns.get_loc(code)] = False
    assert _held(mature.trend_mature_breadth_joiners, values) == [{GOLD: 1.}]


def test_nonstock_parent_only_full_switch_and_same_day_controls():
    values = _values()
    _gold_parent(values)
    _slope(values, mature.CSI300, -.001)
    _slope(values, mature.CHIP, .004)
    _slope(values, NONFERROUS, .002)
    assert _held(mature.trend_mature_sector_before_equity, values) == [{mature.CHIP: 1.}]
    assert _held(mature.trend_mature_early_csi300, values) == [{mature.CSI300: 1.}]
    assert _held(mature.trend_mature_early_basket, values) == [{mature.CHIP: .5, NONFERROUS: .5}]
    # If stocks become the slow parent, this mechanism does not activate.
    for code in ('510300.SH', '159920.SZ', '513520.SH', '513500.SH'):
        _slope(values, code, .01)
    result = _held(mature.trend_mature_sector_before_equity, values)[0]
    assert mature.CHIP not in result and NONFERROUS not in result


def test_equal_group_scores_choose_frozen_index_lexicographically():
    values = _values()
    _gold_parent(values)
    _slope(values, mature.CHIP, .003)
    _slope(values, NONFERROUS, .003)
    assert _held(mature.trend_mature_sector_before_equity, values) == [{NONFERROUS: 1.}]
    assert _held(mature.trend_mature_stable_segments, values) == [{NONFERROUS: 1.}]


def test_directional_amount_vs_price_and_unweighted_days():
    values = _values()
    _gold_parent(values)
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    for code, positives, up, down, up_amount, down_amount in (
        (mature.CHIP, 30, .01, -.003, 500., 100.),
        (NONFERROUS, 50, .006, -.005, 100., 1000.),
    ):
        logp = .001 * np.arange(len(values['prices']), dtype=float)
        anchor = logp[end - 63]
        for offset in range(1, 64):
            increment = up if offset <= positives else down
            anchor += increment
            logp[end - 63 + offset] = anchor
            values['amount'].iat[end - 63 + offset, values['amount'].columns.get_loc(code)] = (
                up_amount if offset <= positives else down_amount)
        values['prices'][code] = 10. * np.exp(logp)
    assert _held(mature.trend_mature_directional_turnover, values) == [{mature.CHIP: 1.}]
    assert _held(mature.trend_mature_flow_price, values) == [{NONFERROUS: 1.}]
    assert _held(mature.trend_mature_unweighted_direction, values) == [{NONFERROUS: 1.}]
    # Shared complete-amount gate: a missing amount removes that group in all three.
    values['amount'].iat[end - 25, values['amount'].columns.get_loc(mature.CHIP)] = np.nan
    assert _held(mature.trend_mature_directional_turnover, values) == [{GOLD: 1.}]
    assert _held(mature.trend_mature_flow_price, values) == [{GOLD: 1.}]
    assert _held(mature.trend_mature_unweighted_direction, values) == [{NONFERROUS: 1.}]


def test_six_nonoverlap_segments_choose_stable_vs_price_and_lump():
    values = _values()
    end = values['prices'].index.get_loc(values['decision_dates'][0])
    _slope(values, mature.CHIP, .003)
    logp = .0001 * np.arange(len(values['prices']), dtype=float)
    anchor = logp[end - 20]
    for pos in range(end - 19, end + 1):
        logp[pos] = anchor + .025 * (pos - end + 20)
    values['prices'][NONFERROUS] = 10. * np.exp(logp)
    assert _held(mature.trend_mature_stable_segments, values) == [{mature.CHIP: 1.}]
    assert _held(mature.trend_mature_seg_price, values) == [{NONFERROUS: 1.}]
    assert _held(mature.trend_mature_seg_lump, values) == [{NONFERROUS: 1.}]
    values['observed'].iat[end - 120, values['prices'].columns.get_loc(mature.CHIP)] = False
    assert _held(mature.trend_mature_stable_segments, values) == [{NONFERROUS: 1.}]


def test_passive_slots_group_budget_missing_and_future_data_no_leak():
    values = _values()
    day = values['decision_dates'][0]
    values['observed'].at[day, mature.CHIP] = False
    assert _held(mature.trend_mature_passive25, values) == [
        {code: 1 / 25 for code in mature.SYMBOLS if code != mature.CHIP}]
    target = _held(mature.trend_mature_industry10, values)[0]
    assert mature.CHIP not in target and sum(target.values()) == pytest.approx(.9)
    assert target['512560.SH'] == pytest.approx(.025)
    values = _values()
    _gold_parent(values)
    _slope(values, mature.GROWTH, .002)
    _slope(values, mature.CSI300, .001)
    _slope(values, mature.CHIP, .003)
    original = {fn.__name__: _held(fn, values) for fn in mature.MATURE_RULES}
    future = deepcopy(values)
    future['prices'].loc[future['prices'].index[400]:] *= 100.
    future['amount'].loc[future['prices'].index[400]:] = 1e9
    assert {fn.__name__: _held(fn, future) for fn in mature.MATURE_RULES} == original
