import copy
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import pandas as pd

from quant_research.markets import etf_account as native
from trend_framework_account import audit, replay
from trend_funded_packages import BookWriter, load_book


class FrameworkCostTests(unittest.TestCase):
    def inputs(self, *, price=10., weight=.5):
        dates = pd.bdate_range('2026-01-05', periods=5)
        targets = pd.DataFrame({'510300.SH': [weight, 0., 0., 0., 0.]}, index=dates)
        quotes = {k: pd.DataFrame(price if k != 'volume' else 10000000., index=dates, columns=targets.columns)
                  for k in ['open', 'close', 'pre_close', 'volume']}
        session = dict(clock='scheduled_0930', eligible=quotes['open'].notna(),
                       valuation_open=quotes['open'].copy(), valuation_close=quotes['close'].copy())
        actions = dict(dividends=[], splits=[], dividend_share_actions={})
        return targets, quotes, session, actions

    def test_both_sides_exact_slippage_and_delay(self):
        original_fee = native.commission
        for cost, delay in [(1., 1), (2., 1), (1., 2)]:
            targets, quotes, session, actions = self.inputs()
            tables, report = replay(targets, quotes, session, actions, item_id='fixture',
                                    decisions=targets.index[:2], cost=cost, delay=delay)
            fills = tables['fills']
            self.assertEqual(fills.fill_quantity.tolist(), [5000, -5000])
            self.assertAlmostEqual(float(tables['daily_account'].reported_nav.iloc[-1]), 100000 - 30 - 50 * cost, places=7)
            np.testing.assert_allclose(fills.execution_price, [10 * (1 + .0005 * cost), 10 * (1 - .0005 * cost)])
            self.assertEqual(pd.Timestamp(fills.trade_date.iloc[0]), targets.index[delay])
            self.assertEqual(report['status'], 'passed')
        self.assertIs(native.commission, original_fee)
        self.assertEqual(native.commission(5000, 10., 8), 40.)

    def test_minimum_fee_and_opening_halt(self):
        targets, quotes, session, actions = self.inputs(price=1., weight=.01)
        tables, _ = replay(targets, quotes, session, actions, item_id='fixture', decisions=targets.index[:2])
        self.assertEqual(tables['fills'].cost.tolist(), [5., 5.])
        self.assertAlmostEqual(float(tables['daily_account'].reported_nav.iloc[-1]), 99989., places=8)
        session['eligible'].iloc[1, 0] = False
        tables, _ = replay(targets, quotes, session, actions, item_id='fixture', decisions=targets.index[:2])
        self.assertEqual(tables['fills'].fill_quantity.tolist(), [0])
        self.assertEqual(tables['fills'].reason.iloc[0], 'execution_clock_block')

    def test_split_dividend_pay_close_and_corruption(self):
        targets, quotes, session, actions = self.inputs()
        targets.iloc[1:, 0] = .5
        d = [str(x.date()) for x in targets.index]
        actions['splits'] = [dict(event_id='split', ts_code='510300.SH', record_date=d[1], effective_date=d[2],
            known_date=d[0], ratio='1.5', rounding='floor_integer', status='confirmed',
            source_uri='fixture:issuer', source_sha256='a' * 64)]
        actions['dividends'] = [dict(event_id='cash', ts_code='510300.SH', record_date=d[1], ex_date=d[2],
            pay_date=d[3], cash_per_share=.1, status='confirmed', action_type='cash_dividend')]
        actions['dividend_share_actions'] = {'cash': actions['splits'][0]}
        for name in ['open', 'close', 'pre_close']:
            quotes[name].iloc[2:, 0] = 10 / 1.5
        session['valuation_open'] = quotes['open'].copy()
        session['valuation_close'] = quotes['close'].copy()
        tables, report = replay(targets, quotes, session, actions, item_id='fixture', decisions=targets.index[:1])
        daily = tables['daily_account']
        self.assertEqual(daily.receivables.iloc[2], 750.)
        self.assertEqual(daily.receivables.iloc[3], 0.)
        self.assertAlmostEqual(daily.cash_after.iloc[3] - daily.cash_after.iloc[2], 750.)
        self.assertEqual(tables['positions'].position_after.iloc[2], 7500)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fixture.zip'
            writer = BookWriter(path, dict(purpose='engineering_fixture'))
            writer.add('fixture', 'normal', tables, dict(purpose='engineering_fixture'), report)
            writer.finish(dict(status='fixture'))
            with zipfile.ZipFile(path) as archive:
                restored, entry = load_book(archive, 'fixture', 'normal')
            check = audit(restored, quotes, session, pd.DataFrame(actions['dividends']), actions['splits'],
                          actions['dividend_share_actions'], cost=1., delay=1, initial_cash=100000.)
            self.assertEqual(check, report)
            self.assertEqual(entry['audit'], report)
        bad = copy.deepcopy(tables)
        bad['fills'].loc[0, 'cost'] += 1.
        with self.assertRaises(Exception):
            audit(bad, quotes, session, pd.DataFrame(actions['dividends']), actions['splits'],
                  actions['dividend_share_actions'], cost=1., delay=1, initial_cash=100000.)

    def test_source_integer_string_preserves_exact_split_and_rejects_undeclared_rounding(self):
        targets,quotes,session,actions=self.inputs();targets.iloc[1:,0]=.5
        d=[str(x.date()) for x in targets.index]
        event=dict(event_id='integer_split',ts_code='510300.SH',record_date=d[1],effective_date=d[2],
            known_date=d[0],ratio='4',rounding='exact_integer',status='confirmed',
            source_uri='fixture:issuer',source_sha256='a'*64)
        for key in ['open','close','pre_close']:quotes[key].iloc[2:,0]=2.5
        session['valuation_open']=quotes['open'].copy();session['valuation_close']=quotes['close'].copy()
        results=[]
        for ratio in ['4',4]:
            actions['splits']=[dict(event,ratio=ratio)]
            tables,_=replay(targets,quotes,session,actions,item_id='fixture',decisions=targets.index[:1])
            self.assertEqual(tables['positions'].position_after.iloc[2],20000);results.append(tables)
        for name in results[0]:pd.testing.assert_frame_equal(results[0][name],results[1][name],check_exact=True)
        for bad in [dict(event,rounding='unknown'),dict(event,ratio=4.0)]:
            actions['splits']=[bad]
            with self.assertRaises(ValueError):replay(targets,quotes,session,actions,item_id='fixture',decisions=targets.index[:1])


if __name__ == '__main__':
    unittest.main()
