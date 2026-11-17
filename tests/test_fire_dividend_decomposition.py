"""Counterexamples for retained fiscal cash, share units and funded policies."""
import copy

import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from quant_research_signals import fire, fire_dividend as div
from quant_research_signals.model import SignalError


def event(code, end, cash, publication, record, ex, *, pay=None, stock=0., listed=None):
    return {'ts_code': code, 'end_date': pd.Timestamp(end), 'cash_div_tax': cash,
            'cash_div': cash/2, 'div_proc': '实施', 'ann_date': pd.Timestamp(publication)-pd.Timedelta(days=30),
            'imp_ann_date': pd.Timestamp(publication), 'record_date': pd.Timestamp(record),
            'ex_date': pd.Timestamp(ex), 'pay_date': pd.Timestamp(pay or ex),
            'stk_div': stock, 'div_listdate': pd.Timestamp(listed) if listed else pd.NaT}


def inputs():
    days = pd.bdate_range('2018-01-01', '2022-01-31')
    rows = []
    for code in ['A', 'B']:
        rows.extend([event(code, '2018-12-31', 1., '2019-06-03', '2019-06-05', '2019-06-06'),
            event(code, '2019-12-31', 1., '2020-06-01', '2020-06-03', '2020-06-04'),
            event(code, '2020-06-30', .4, '2020-09-01', '2020-09-03', '2020-09-04'),
            event(code, '2020-12-31', .6, '2021-06-01', '2021-06-03', '2021-06-04')])
    daily = pd.DataFrame([{'trade_date': day, 'ts_code': code, 'close': 10.,
                          'pb': 1., 'dv_ttm': 10., 'amount': 1e8}
                          for day in days for code in ['A', 'B']])
    return {'calendar': days, 'formation_dates': pd.to_datetime([
        '2020-06-30', '2021-05-31', '2021-06-01', '2021-06-04', '2021-06-30', '2021-07-30']),
        'bank_daily': daily, 'bank_dividends': pd.DataFrame(rows),
        'bank_listed': pd.DataFrame({'ts_code': ['A', 'B'], 'list_date': pd.to_datetime(['2010-01-01']*2)}),
        'base_targets': pd.DataFrame([{'formation_date': day, 'ts_code': code, 'target_weight': weight}
            for day in days for code, weight in [('A', .3), ('B', .2), ('BOND', .35)]])}


def feature(values, day='2021-06-30', code='A'):
    return div.fiscal_dividend_features(values)['bank_features'].set_index(['formation_date', 'ts_code']).loc[(day, code)]


def test_fiscal_total_survives_annual_to_interim_final_switch_and_duplicate_stages():
    values = inputs()
    expected = feature(values)
    assert expected.cash_year == 1.
    assert expected.cash_prior == 1.
    assert expected.cash_growth == 0.
    assert expected.anchor_date == pd.Timestamp('2020-06-04')
    assert expected.cash_restored == 1.
    duplicates = values['bank_dividends'].copy()
    duplicates.ann_date += pd.Timedelta(days=10)
    values['bank_dividends'] = pd.concat([values['bank_dividends'], duplicates], ignore_index=True)
    observed = feature(values)
    assert observed.cash_year == expected.cash_year
    assert observed.cash_growth == expected.cash_growth
    assert observed.cash_restored == expected.cash_restored
    assert observed.fiscal_yield == .1


@pytest.mark.parametrize('bad_cash', [np.nan, .8])
def test_unknown_or_conflicting_cash_excludes_bank_year_without_zero_fill(bad_cash):
    values = inputs()
    conflict = values['bank_dividends'].iloc[[3]].copy()
    conflict.cash_div_tax = bad_cash
    values['bank_dividends'] = pd.concat([values['bank_dividends'], conflict], ignore_index=True)
    observed = feature(values)
    assert observed.fiscal_year == 2020
    assert np.isnan(observed.cash_year)
    assert np.isnan(observed.cash_growth)
    assert observed.decomposition_reason == 'unknown_or_conflicting_gross_cash'
    assert feature(values, code='B').cash_year == 1.


def test_taxed_cash_is_never_gross_fallback_and_missing_year_is_not_zero():
    values = inputs()
    values['bank_dividends'].loc[3, 'cash_div_tax'] = np.nan
    values['bank_dividends'].loc[3, 'cash_div'] = 100.
    assert np.isnan(feature(values).cash_year)
    values = inputs()
    values['bank_dividends'] = values['bank_dividends'].drop(index=1)
    assert np.isnan(feature(values).cash_prior)
    assert np.isnan(feature(values).cash_growth)


def test_zero_nan_cash_keeps_independent_known_stock_unit_path():
    rows = [event('A', '2020-12-31', amount, '2021-06-01', '2021-06-03',
                  '2021-06-04', stock=.1, listed='2021-06-07') for amount in [0., np.nan]]
    for row in rows:
        row['publication'] = row['imp_ann_date']
    events = div._visible_events(rows, pd.Timestamp('2021-06-04'))
    assert len(events) == 1
    assert events[0]['cash_reason'] == 'unknown_or_conflicting_gross_cash'
    assert div._share_factor(events, pd.Timestamp('2021-06-03'), pd.Timestamp('2021-06-04')) == 1.1
    events[0]['ex_date'] = pd.NaT
    assert np.isnan(div._share_factor(events, pd.Timestamp('2021-06-03'), pd.Timestamp('2021-06-04')))


def test_pre_calendar_closure_is_not_clamped_to_first_price():
    values = inputs()
    cutoff = pd.Timestamp('2020-06-05')
    values['calendar'] = values['calendar'][values['calendar'] >= cutoff]
    values['bank_daily'] = values['bank_daily'].loc[values['bank_daily'].trade_date.ge(cutoff)]
    observed = feature(values)
    assert pd.isna(observed.anchor_date)
    assert np.isnan(observed.cash_growth)


def test_stale_fiscal_year_cannot_be_carried_forever():
    values = inputs()
    day = pd.Timestamp('2024-06-28')
    values['calendar'] = values['calendar'].union(pd.DatetimeIndex([day]))
    values['formation_dates'] = pd.DatetimeIndex([day])
    latest = values['bank_daily'].loc[values['bank_daily'].trade_date.eq(values['bank_daily'].trade_date.max())].copy()
    latest.trade_date = day
    values['bank_daily'] = pd.concat([values['bank_daily'], latest], ignore_index=True)
    observed = feature(values, day=str(day.date()))
    assert observed.fiscal_year == 2020
    assert observed.decomposition_reason == 'stale_completed_fiscal_year'
    assert np.isnan(observed.cash_growth)


def test_floor_requires_exact_third_year_without_searching_older_payouts():
    values = inputs()
    values['bank_dividends'].loc[values['bank_dividends'].end_date.eq('2018-12-31'), 'end_date'] = pd.Timestamp('2017-12-31')
    prepared = div.fiscal_dividend_features(values)['bank_features']
    observed = prepared.loc[prepared.formation_date.eq('2021-06-30')].set_index('ts_code')
    assert observed.cash_growth.eq(0).all()
    assert observed.cash_prior2.isna().all()
    assert div._floor_score(observed).empty
    assert div._floor_level_score(observed).empty
    assert len(div._level_score(observed)) == 2


def test_effective_date_conflict_is_rejected_but_missing_duplicate_date_is_merged():
    values = inputs()
    duplicate = values['bank_dividends'].iloc[[3]].copy()
    duplicate.pay_date = pd.NaT
    values['bank_dividends'] = pd.concat([values['bank_dividends'], duplicate], ignore_index=True)
    assert feature(values).cash_year == 1.
    values['bank_dividends'].loc[len(values['bank_dividends'])-1, 'pay_date'] = pd.Timestamp('2021-06-07')
    with pytest.raises(SignalError, match='ambiguous effective dates'):
        feature(values)


def test_implementation_visibility_and_payment_do_not_backfill_earlier_formations():
    values = inputs()
    values['bank_dividends'].loc[3, 'pay_date'] = pd.Timestamp('2021-07-01')
    prepared = div.fiscal_dividend_features(values)['bank_features'].set_index(['formation_date', 'ts_code'])
    assert prepared.loc[('2021-06-01', 'A'), 'fiscal_year'] == 2019
    assert prepared.loc[('2021-06-30', 'A'), 'fiscal_year'] == 2019
    assert prepared.loc[('2021-07-30', 'A'), 'fiscal_year'] == 2020
    proposal = values['bank_dividends'].iloc[[3]].copy()
    proposal.div_proc, proposal.cash_div_tax = '预案', 100.
    values['bank_dividends'] = pd.concat([values['bank_dividends'], proposal], ignore_index=True)
    assert feature(values, day='2021-07-30').cash_year == 1.


def test_cash_and_stock_same_day_use_record_share_basis_and_remove_cash_mechanics():
    values = inputs()
    values['bank_dividends'] = values['bank_dividends'].drop(index=[2, 6]).reset_index(drop=True)
    final = values['bank_dividends'].end_date.eq('2020-12-31')
    values['bank_dividends'].loc[final, ['cash_div_tax', 'stk_div']] = [1., 1.]
    values['bank_dividends'].loc[final, 'div_listdate'] = pd.Timestamp('2021-06-07')
    values['bank_daily'].loc[values['bank_daily'].trade_date.ge('2021-06-04'), 'close'] = 4.5
    observed = feature(values, day='2021-06-04')
    assert observed.cash_year == .5
    assert observed.cash_prior == .5
    assert observed.cash_prior2 == .5
    assert observed.anchor_close == 5.
    assert observed.cash_growth == 0.
    assert observed.cash_restored == .5
    assert observed.cash_restored_discount == 0.
    assert observed.price_channel == pytest.approx(-np.log(.9))
    assert np.log(observed.fiscal_yield)-np.log(observed.cash_prior/observed.anchor_close) == pytest.approx(
        observed.cash_growth+observed.price_channel)


def test_anchor_and_current_price_require_exact_source_day():
    values = inputs()
    values['bank_daily'] = values['bank_daily'].loc[~(
        values['bank_daily'].ts_code.eq('A') & values['bank_daily'].trade_date.eq('2020-06-04'))]
    observed = feature(values)
    assert observed.anchor_date == pd.Timestamp('2020-06-04')
    assert np.isnan(observed.cash_growth)
    assert observed.decomposition_reason == 'missing_exact_price_or_share_unit'
    values = inputs()
    values['bank_daily'] = values['bank_daily'].loc[~(
        values['bank_daily'].ts_code.eq('A') & values['bank_daily'].trade_date.eq('2021-06-30'))]
    assert np.isnan(feature(values).cash_growth)


def test_future_append_and_physical_prefix_preserve_past_and_inputs():
    values = inputs()
    before = copy.deepcopy(values)
    actual = div.fiscal_dividend_features(values)['bank_features']
    assert_frame_equal(values['bank_daily'], before['bank_daily'])
    assert_frame_equal(values['bank_dividends'], before['bank_dividends'])
    future = values['bank_dividends'].iloc[[3]].copy()
    future.ann_date, future.imp_ann_date = pd.Timestamp('2021-08-01'), pd.Timestamp('2021-08-02')
    future.cash_div_tax = 99.
    values['bank_dividends'] = pd.concat([values['bank_dividends'], future], ignore_index=True)
    values['bank_daily'].loc[values['bank_daily'].trade_date.gt('2021-07-30'), 'close'] = 1000.
    assert_frame_equal(div.fiscal_dividend_features(values)['bank_features'], actual)
    prefix = copy.deepcopy(before)
    cutoff = pd.Timestamp('2021-06-30')
    prefix['calendar'] = prefix['calendar'][prefix['calendar'] <= cutoff]
    prefix['formation_dates'] = prefix['formation_dates'][prefix['formation_dates'] <= cutoff]
    prefix['bank_daily'] = prefix['bank_daily'].loc[prefix['bank_daily'].trade_date.le(cutoff)]
    prefix['bank_dividends'] = prefix['bank_dividends'].loc[prefix['bank_dividends'].imp_ann_date.lt(cutoff)]
    expected = actual.loc[actual.formation_date.le(cutoff)].reset_index(drop=True)
    assert_frame_equal(div.fiscal_dividend_features(prefix)['bank_features'], expected)


def test_late_implementation_with_earlier_board_date_does_not_enter_new_features():
    values = inputs()
    late = values['bank_dividends'].iloc[[3]].copy()
    late.ann_date, late.imp_ann_date = pd.Timestamp('2021-05-01'), pd.Timestamp('2021-08-02')
    late.cash_div_tax = 99.
    original = div.fiscal_dividend_features(values)['bank_features']
    values['bank_dividends'] = pd.concat([values['bank_dividends'], late], ignore_index=True)
    changed = div.fiscal_dividend_features(values)['bank_features']
    legacy = {'div_cash_4', 'div_stability_4'}
    columns = [field for field in original if field not in legacy]
    assert_frame_equal(changed[columns], original[columns], check_exact=True)
    # The preserved D1 parent deliberately retains its earlier-announcement
    # rule; these columns are never read by the new decomposition policies.
    assert not changed.div_cash_4.equals(original.div_cash_4)


def test_old_features_and_legacy_calculations_remain_exact():
    values = inputs()
    old = fire.bank_selection_features(values)
    new = div.fiscal_dividend_features(values)
    assert_frame_equal(old['bank_features'], new['bank_features'][old['bank_features'].columns])
    for mechanism in [fire.announced_dividend_banks, fire.dividend_momentum_banks]:
        a = mechanism(old, start='2021-06-07', end='2021-07-30')
        b = mechanism(new, start='2021-06-07', end='2021-07-30')
        for role in a.targets:
            assert_frame_equal(a.targets[role], b.targets[role])
            assert_frame_equal(a.receipts[role], b.receipts[role])
        assert a.role_implementation == b.role_implementation


def test_named_scores_are_economically_different_and_ties_are_code_ordered():
    frame = pd.DataFrame({'cash_growth': [.2, .1, -.1], 'growth_contribution': [.01, .03, -.02],
        'fiscal_yield': [.05, .04, .1], 'anchor_close': [10.]*3,
        'cash_restored_discount': [-.1, .2, .3], 'cash_floor_yield': [.03, .04, np.nan]},
        index=pd.Index(['B', 'A', 'C'], name='ts_code'))
    assert div._growth_score(frame).idxmax() == 'B'
    assert div._contribution_score(frame).idxmax() == 'A'
    assert div._uncut_income_score(frame).idxmax() == 'B'
    assert div._uncut_discount_score(frame).idxmax() == 'A'
    assert div._floor_score(frame).idxmax() == 'A'
    assert div._level_score(frame).idxmax() == 'C'
    assert div._floor_level_score(frame).index.tolist() == ['B', 'A']
    assert div._top_ten(frame, pd.Series([-1., -1., -2.], index=['B', 'A', 'C'])) == ['A', 'B', 'C']


@pytest.mark.parametrize('mechanism', [div.dividend_growth_banks, div.dividend_growth_contribution_banks,
    div.uncut_income_banks, div.uncut_discount_banks, div.dividend_floor_banks, div.level_income_banks])
def test_every_policy_preserves_daily_base_bank_budget_and_empty_set(mechanism):
    values = div.fiscal_dividend_features(inputs())
    result = mechanism(values, start='2021-06-07', end='2021-07-30')
    for role, targets in result.targets.items():
        banks = targets.loc[targets.ts_code.isin(['A', 'B'])].groupby('formation_date').target_weight.sum()
        np.testing.assert_allclose(banks, .5, rtol=0, atol=1e-15)
        assert targets.loc[targets.ts_code.eq('BOND'), 'target_weight'].eq(.35).all()
        receipt = result.receipts[role]
        assert receipt.reallocated_budget.between(0., .2).all()
        assert receipt.loc[receipt.formation_date.ge('2021-06-04'), 'reallocated_budget'].eq(.2).all()
    values['bank_features']['cash_growth'] = np.nan
    empty = mechanism(values, start='2021-06-07', end='2021-07-30')
    for role, targets in empty.targets.items():
        assert targets.loc[targets.ts_code.eq('A'), 'target_weight'].eq(.3).all()
        assert targets.loc[targets.ts_code.eq('B'), 'target_weight'].eq(.2).all()
        assert empty.receipts[role].reallocated_budget.eq(0).all()
