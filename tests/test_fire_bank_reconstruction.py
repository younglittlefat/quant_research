"""Financial invariants for bank selection funded inside the actual FIRE Base."""
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import fire


def inputs():
    days = pd.bdate_range('2020-01-01', periods=100)
    codes = ['A', 'B', 'C']
    daily = pd.DataFrame([{'trade_date': day, 'ts_code': code, 'close': 10.+j,
                          'amount': 1000.*(j+1), 'pb': 2.**j, 'dv_ttm': 2.+j+i*(j+1)/100}
                         for i, day in enumerate(days) for j, code in enumerate(codes)])
    base = pd.DataFrame([{'formation_date': day, 'ts_code': code, 'target_weight': weight}
                        for day in days for code, weight in [('A', .30), ('B', .20), ('BOND', .25)]])
    listed = pd.DataFrame({'ts_code': codes, 'list_date': [days[0], days[0], days[80]]})
    daily = daily.loc[daily.trade_date.ge(daily.ts_code.map(listed.set_index('ts_code').list_date))]
    div = pd.DataFrame({'ts_code': ['A']*3, 'ann_date': [days[1], days[65], days[70]],
                        'cash_div_tax': [1., np.nan, 9.], 'cash_div': [np.nan, .5, np.nan]})
    return {'calendar': days, 'formation_dates': days[[65, 70, 85]], 'bank_daily': daily,
            'bank_listed': listed, 'bank_dividends': div, 'base_targets': base}


def test_visible_next_session_and_no_unlisted_bank():
    values = inputs()
    frame = fire.bank_selection_features(values)['bank_features'].set_index(['formation_date', 'ts_code'])
    days = values['calendar']
    assert (days[70], 'C') not in frame.index
    assert frame.loc[(days[65], 'A'), 'div_cash_4'] == 1.
    assert frame.loc[(days[70], 'A'), 'div_cash_4'] == 1.5
    assert frame.loc[(days[85], 'A'), 'div_cash_4'] == 10.5
    # A later announcement and later prices cannot affect an earlier formation.
    changed = inputs()
    changed['bank_dividends'].loc[2, 'cash_div_tax'] = 900.
    changed['bank_daily'].loc[changed['bank_daily'].trade_date > days[70], 'dv_ttm'] = 999.
    new = fire.bank_selection_features(changed)['bank_features'].set_index(['formation_date', 'ts_code'])
    pd.testing.assert_frame_equal(frame.loc[days[70]], new.loc[days[70]])


def test_original_log_pb_and_clipped_scores():
    f = pd.DataFrame({'pb': [1., 2., 16.], 'dv_ttm': [2., 4., 8.], 'dv_ttm_lag60': [1., 1., 1.]})
    z = lambda x: (x-x.mean())/x.std(ddof=0)
    expected = z(f.dv_ttm-f.dv_ttm_lag60)+z(f.dv_ttm)-.3*z(np.log(f.pb))
    pd.testing.assert_series_equal(fire.bank_dividend_momentum_score(f), expected)
    f.loc[0, 'dv_ttm_lag60'] = np.nan
    assert 0 not in fire.bank_dividend_momentum_score(f).index
    d = pd.DataFrame({'close': [1.]*50, 'div_cash_4': [0.]*49+[1000.], 'div_stability_4': [0.]*49+[1.]})
    assert fire.bank_announced_dividend_score(d).iloc[-1] == 4.5


@pytest.mark.parametrize('mechanism,budget', [(fire.dividend_momentum_banks, .1), (fire.announced_dividend_banks, .2)])
def test_preserves_base_cash_nonbanks_and_bank_gross(mechanism, budget):
    values = fire.bank_selection_features(inputs())
    start, end = values['calendar'][68], values['calendar'][-1]
    result = mechanism(values, start=start, end=end)
    assert all(pd.Timestamp(row['signal_start']) >= values['calendar'][67]
               for row in result.role_implementation.values())
    for role, frame in result.targets.items():
        wide = frame.pivot(index='formation_date', columns='ts_code', values='target_weight')
        np.testing.assert_allclose(wide[['A', 'B', 'C']].sum(axis=1), .5, atol=1e-12)
        np.testing.assert_array_equal(wide.BOND, .25)
        np.testing.assert_allclose(wide.sum(axis=1), .75, atol=1e-12)
        assert result.receipts[role].reallocated_budget.max() == budget
        assert wide.C.loc[wide.index < values['calendar'][80]].eq(0).all()
    # Low bank exposure caps funding; zero exposure creates no bank position.
    for gross in (.05, 0.):
        low = {**values, 'base_targets': values['base_targets'].copy()}
        low['base_targets'].loc[low['base_targets'].ts_code.isin(['A', 'B']), 'target_weight'] *= gross/.5
        out = mechanism(low, start=start, end=end)
        for role, receipt in out.receipts.items():
            assert receipt.reallocated_budget.max() == gross


def test_zero_momentum_keeps_base_for_all_controls():
    values = fire.bank_selection_features(inputs())
    frame = values['bank_features'].copy()
    frame[['dv_ttm', 'dv_ttm_lag60', 'pb']] = 1.
    values['bank_features'] = frame
    result = fire.dividend_momentum_banks(values, start=values['calendar'][68], end=values['calendar'][-1])
    assert all(receipt.reallocated_budget.eq(0).all() for receipt in result.receipts.values())


def test_top8_positive_rule_and_d1_liquidity_tie():
    scores = pd.Series([9., 8., 7., 6., 5., -1., -2., -3., -4.], index=list('ABCDEFGHI'))
    assert fire._momentum_bank_selection(pd.DataFrame(), scores) == list('ABCDE')
    scores.loc['E'] = -0.5
    assert len(fire._momentum_bank_selection(pd.DataFrame(), scores)) == 8
    f = pd.DataFrame({'amount_ma20': range(11)}, index=list('ABCDEFGHIJK'))
    selected = fire._announced_bank_selection(f, pd.Series(0., index=f.index))
    assert selected == list('KJIHGFEDCB')
