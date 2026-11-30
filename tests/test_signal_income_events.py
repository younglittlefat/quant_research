"""Separate historical payment/share clocks and isolated formation state."""
import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal, assert_series_equal

from quant_research_signals.fire import PaidCashHistory, ex_date_paid_features, paid_yield, retained_sleeves


def test_shared_payment_history_keeps_prices_dates_and_month_buckets_independent():
    first, second = pd.to_datetime(['2024-06-03', '2024-06-04'])
    actions = pd.DataFrame([
        ('A', '2023-04-01', '2023-05-01', None, 2., 0.),
        ('A', '2024-01-01', '2024-03-02', None, 4., 0.),
        ('A', '2024-06-01', None, '2024-06-03', 0., 1.),
    ], columns=['ts_code', 'record_date', 'pay_date', 'share_available_date', 'cash_per_share', 'share_ratio'])
    for column in ('record_date', 'pay_date', 'share_available_date'):
        actions[column] = pd.to_datetime(actions[column])
    history = PaidCashHistory(actions)
    frame = pd.DataFrame({'ts_code': ['A', 'A'], 'formation_date': [first, second], 'close_price': [10., 20.]})
    amounts, profiles = history.profiles(frame, dates=[first, second])
    assert amounts.paid_cash_3y.tolist() == [6., 3.]
    assert amounts.paid_cash_prior_1y.tolist() == [2., 1.]
    assert amounts.paid_yield_1y.tolist() == [.4, .1]
    assert profiles[first, 'A'][2] == .4
    assert profiles[second, 'A'][2] == .1
    twice = frame.assign(close_price=frame.close_price * 2)
    other, other_profiles = history.profiles(twice, dates=[first])
    assert other.paid_yield_1y.iloc[0] == other_profiles[first, 'A'][2] == .2
    assert pd.isna(other.paid_yield_1y.iloc[1])


def test_paid_cash_adjusts_for_issued_shares_even_when_their_cash_is_future():
    day = pd.Timestamp('2024-06-03')
    frame = pd.DataFrame({'formation_date': [day], 'ts_code': ['stock'], 'close_price': [10.]})
    events = pd.DataFrame([
        {'ts_code': 'stock', 'record_date': '2024-01-01', 'pay_date': '2024-01-05',
         'share_available_date': '2024-01-05', 'cash_per_share': 2., 'share_ratio': 0.},
        {'ts_code': 'stock', 'record_date': '2024-02-01', 'pay_date': '2025-01-01',
         'share_available_date': '2024-02-05', 'cash_per_share': 100., 'share_ratio': 1.},
    ])
    for name in ('record_date', 'pay_date', 'share_available_date'):
        events[name] = pd.to_datetime(events[name])
    actual = paid_yield(frame, events, start=str(day.date()), end=str(day.date()))
    assert actual.iloc[0] == .1
    # Neither future cash nor future share issuance can change today's value.
    future = events.iloc[[1]].copy()
    future.share_available_date = day
    assert_series_equal(actual, paid_yield(frame, pd.concat([events, future]), start=day, end=day))


def test_ex_date_and_available_date_keep_their_own_cash_and_share_clocks():
    day = pd.Timestamp('2024-06-03')
    year_ago = day - pd.Timedelta(days=365)
    codes = ['A', 'B', 'C', 'D', 'E']
    frame = pd.DataFrame({'ts_code': codes, 'formation_date': day, 'close_price': 10.,
                          'end_date': day, 'available_at': day, 'momentum': .7})
    off_grid = frame.iloc[[0]].assign(formation_date=day+pd.Timedelta(days=1), paid_cash_1y=99.)
    frame = pd.concat([frame, off_grid], ignore_index=True)
    rows = [(code, year_ago, year_ago, year_ago, year_ago, 8., 0.) for code in codes]
    rows.extend([
        # Shares on the record date do not adjust that payment. A payment on day is future.
        ('A', year_ago, year_ago, day, year_ago, 100., 1.),
        ('A', day, day-pd.Timedelta(days=1), day, day, 0., 3.),
        # A bad old payment invalidates the three-year available-date recipe only.
        ('B', pd.NaT, year_ago, year_ago-pd.Timedelta(days=3), year_ago, 1., 0.),
        ('C', day, year_ago, day, year_ago, 0., -1.),
        # The ex-date recipe rejects a settled payment whose ex date is unknown.
        ('D', year_ago, pd.NaT, year_ago, year_ago, 1., 0.),
        # Missing float share ratios are skipped in the historical ex-date product.
        ('E', year_ago, year_ago, day, year_ago, 0., np.nan),
    ])
    actions = pd.DataFrame(rows, columns=['ts_code', 'record_date', 'ex_date', 'pay_date',
                                         'share_available_date', 'cash_per_share', 'share_ratio'])
    available = paid_yield(frame, actions, start=day, end=day)
    economic = ex_date_paid_features(frame, actions, dates=[day])
    np.testing.assert_equal(available.to_numpy(), [.8, np.nan, np.nan, .9, np.nan, np.nan])
    np.testing.assert_equal(economic.paid_cash_1y.to_numpy(), [2., 8., np.nan, np.nan, 8., 99.])
    assert economic.loc[0, 'paid_price_common'] == .2
    assert economic.loc[0, 'momentum_price_common'] == .7


def income_fixture():
    records = []
    for day in pd.to_datetime(['2024-06-03', '2024-08-30']):
        for i in range(60):
            records.append({'formation_date': day, 'ts_code': f'stock{i:03}', 'industry': str(i//5),
                'available_at': pd.Timestamp('2024-04-01'), 'end_date': pd.Timestamp('2023-12-31'),
                'prior57_income_detail_visible': pd.Timestamp('2023-04-01'),
                'revenue': 100., 'total_revenue': np.nan, 'prior57_income_detail_revenue': 100.,
                'prior57_income_detail_total_revenue': np.nan, 'operate_profit': 10.,
                'prior57_income_detail_operate_profit': 12. if day.month == 8 else 8.,
                'paid_price_common': (i%7+1)/100, 'momentum_price_common': (i%11+1)/100,
                'circ_mv': 1e5+i**2, 'adv20': 2e7+i**3, 'beta120': .5+(i%13)/10,
                'vol120': .1+(i%17)/100, 'payout': .5})
    frame = pd.DataFrame(records)
    template = pd.DataFrame([{'formation_date': day, 'ts_code': code, 'target_weight': weight,
        'available_at': day, 'industry': 'government_fund'} for day in frame.formation_date.unique()
        for code, weight in [('511010.SH', .175), ('511260.SH', .075)]])
    actions = pd.DataFrame({'pay_date': pd.to_datetime([]), 'ts_code': pd.Series([], dtype=str),
                            'cash_per_share': pd.Series([], dtype=float)})
    return frame, actions, template


def test_retention_resets_per_call_and_future_formations_do_not_change_history():
    frame, actions, template = income_fixture()
    first, states = retained_sleeves(frame, actions, template, role='candidate')
    again, repeated = retained_sleeves(frame, actions, template, role='candidate')
    assert_frame_equal(first, again)
    assert states == repeated
    assert states[1]['removed_old_count'] == 5
    assert states[1]['fallback_full_pool'] is True
    assert not states[0]['overlap'] and len(states[0]['income']) == len(states[0]['price']) == 5
    prior = frame.formation_date.min()
    prefix, _ = retained_sleeves(frame[frame.formation_date.eq(prior)], actions,
                                 template[template.formation_date.eq(prior)], role='candidate')
    assert_frame_equal(first[first.formation_date.eq(prior)].reset_index(drop=True), prefix)
