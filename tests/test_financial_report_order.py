from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_research.lanes import stocks


def _snapshot(*, older_report_late=False):
    codes = [f'{i:06}.SZ' for i in range(32)]
    rows = []
    for code in codes:
        for year in [2018, 2019]:
            announcement = '2020-04-02' if older_report_late and year == 2018 else '2020-03-31'
            rows.append({'ts_code': code, 'end_date': f'{year}-12-31',
                         'ann_date': announcement, 'f_ann_date': announcement,
                         'report_type': '1', 'update_flag': '1',
                         'total_assets': 100. if year == 2018 else 200.,
                         'n_cashflow_act': 10. if year == 2018 else 60.})
    reports = pd.DataFrame(rows)
    fields = ['accounts_receiv', 'inventories', 'contract_liab', 'adv_receipts',
              'notes_payable', 'acct_payable', 'accounts_pay', 'fix_assets', 'cip',
              'intan_assets', 'revenue', 'total_revenue', 'operate_profit',
              'n_income_attr_p', 'oper_cost', 'total_cogs', 'rd_exp', 'n_income',
              'c_pay_acq_const_fiolta', 'debt_to_assets', 'profit_dedt']
    for name in fields:
        reports[name] = 1.
    formed = pd.DataFrame({'ts_code': codes, 'formation_date': pd.Timestamp('2020-04-06'),
                           'industry': 'sector', 'industry_name': 'sector', 'circ_mv': 1000.,
                           'adv20': 50_000_000., 'beta120': 1., 'vol120': .2,
                           'turnover_rate': 1., 'pit_name': 'Company',
                           'listed_date': pd.Timestamp('2010-01-01'), 'payout': 1.,
                           'close_price': 10.})
    formed['formation_date'] = formed.formation_date.astype('datetime64[ns]')
    return SimpleNamespace(table=lambda name: formed.copy() if name == 'formation_features' else reports.copy())


@pytest.mark.parametrize('older_report_late', [False, True])
def test_latest_known_fiscal_report_wins_same_day_and_late_older_reports(older_report_late):
    frame = stocks.build(_snapshot(older_report_late=older_report_late),
                         pd.bdate_range('2020-03-30', '2020-04-08'))
    assert len(frame) == 32
    assert frame.end_date.eq(pd.Timestamp('2019-12-31')).all()
    assert frame.source_ann_date.eq(pd.Timestamp('2020-03-31')).all()
    assert frame.available_at.eq(pd.Timestamp('2020-04-01')).all()
    np.testing.assert_array_equal(frame.total_assets, np.full(32, 200.))
    np.testing.assert_array_equal(frame.cash_distribution, np.full(32, 60. / 10_000_000.))
