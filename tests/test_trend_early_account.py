"""Engineering fixtures only: no historical candidate outcome is computed here."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

import numpy as np
import pandas as pd
from backtesting import Backtest, Strategy

from trend_early_account import replay_native, audit_native


def fixture(n=14, price=10.):
    dates=pd.bdate_range('2020-01-02',periods=n)
    quotes=pd.DataFrame(dict(trade_date=dates,ts_code='TEST.SZ',open=price,
        high=price*1.03,low=price*.97,close=price,pre_close=price,volume_shares=1000000.))
    signal=quotes.rename(columns={k:k.title() for k in ['open','high','low','close']}).set_index('trade_date')
    signal['Volume']=quotes.volume_shares.to_numpy()
    return dates,quotes,signal[['Open','High','Low','Close','Volume']]


class Once(Strategy):
    def init(self):
        pass
    def next(self):
        if len(self.data)==2:
            self.buy(size=.9)


class ExitOnce(Once):
    def next(self):
        super().next()
        if len(self.data)==6 and self.position:
            self.position.close()


class Tagged(Strategy):
    def init(self):
        pass
    def next(self):
        if len(self.data)==2:
            self.buy(size=500,tag='core')
            self.buy(size=300,tag='capture')
        if len(self.data)==6:
            for trade in self.trades:
                if trade.tag=='capture':
                    trade.close()
        if len(self.data)==8:
            self.position.close()


class EarlyAccountTests(unittest.TestCase):
    def test_buy_hold_first_close_halt_retry_and_delayed_open(self):
        dates,q,s=fixture()
        q['valuation_only']=False
        q.loc[1,'valuation_only']=True
        for delay,expected_fill_day in [(1,dates[2]),(2,dates[2])]:
            tables,checked=replay_native(None,{},s,q,[],dates,initial_cash=5000.,delay=delay,policy_kind='buy_hold')
            filled=tables['fills'].query('fill_quantity > 0')
            self.assertEqual(len(filled),1)
            self.assertEqual(filled.trade_date.iloc[0],str(expected_fill_day.date()))
            self.assertEqual(filled.fill_quantity.iloc[0],400)
            self.assertEqual(checked['status'],'passed')
            bad=deepcopy(tables)
            bad['native_orders'].loc[0,'tag']='altered_control'
            with self.assertRaises(AssertionError):audit_native(bad,q,[],s)

    def test_buy_hold_preserves_empty_schema_and_insufficient_cash(self):
        dates,q,s=fixture()
        tables,checked=replay_native(None,{},s,q,[],dates,initial_cash=50.,policy_kind='buy_hold')
        self.assertTrue(tables['daily_account'].reported_nav.eq(50.).all())
        self.assertTrue(tables['fills'].fill_quantity.eq(0).all())
        self.assertEqual(checked['status'],'passed')
        empty,_=replay_native(None,{},s.iloc[:0],q,[],dates,initial_cash=50.,policy_kind='buy_hold')
        self.assertIn('order_id',empty['native_orders'])
        self.assertEqual(len(empty['native_orders']),0)

    def run_fixture(self, cls=Once, *, initial_cash=10000., delay=1, exclusive=True, quotes=None, signal=None, events=None):
        dates,q,s=fixture()
        q=q if quotes is None else quotes
        s=s if signal is None else signal
        return replay_native(cls,{},s,q,events or [],dates,initial_cash=initial_cash,
            delay=delay,exclusive_orders=exclusive)

    def test_open_gap_sizes_at_execution_price_and_delayed_path(self):
        dates,q,s=fixture()
        q.loc[2,['open','close','pre_close']]=[12.,12.,12.]
        q.loc[2,['high','low']]=[12.4,11.6]
        first,audit=self.run_fixture(quotes=q,signal=s)
        second,_=self.run_fixture(quotes=q,signal=s,delay=2)
        self.assertEqual(first['fills'].fill_quantity.tolist(),[700])
        self.assertEqual(second['fills'].fill_quantity.tolist(),[800])
        self.assertEqual(first['fills'].trade_date.iloc[0],str(dates[2].date()))
        self.assertEqual(audit['status'],'passed')

    def test_tiny_sleeve_cannot_buy_fractional_lot(self):
        tables,_=self.run_fixture(initial_cash=500.)
        self.assertEqual(tables['fills'].fill_quantity.tolist(),[0])
        self.assertTrue(tables['daily_account'].reported_nav.eq(500.).all())

    def test_prelisting_sleeve_keeps_cash_without_inventing_quotes(self):
        dates,q,s=fixture()
        q['listed_date']=dates[5];q['pre_inception']=q.trade_date<dates[5]
        q.loc[:4,['open','high','low','close','pre_close']]=np.nan
        tables,_=self.run_fixture(quotes=q,signal=s.iloc[5:])
        self.assertTrue(tables['daily_account'].reported_nav.iloc[:7].eq(10000.).all())
        self.assertEqual(tables['fills'].trade_date.tolist(),[str(dates[7].date())])
        self.assertTrue(tables['positions'].close.iloc[:5].isna().all())
        cash_only,_=replay_native(Once,{},s.iloc[0:0],q.iloc[:4],[],dates[:4],initial_cash=5000.)
        self.assertTrue(cash_only['daily_account'].reported_nav.eq(5000.).all())
        self.assertTrue(cash_only['fills'].empty)

    def test_halt_cancels_order_and_does_not_make_position(self):
        _,q,s=fixture()
        q['valuation_only']=False
        q.loc[2,'valuation_only']=True
        tables,_=self.run_fixture(quotes=q,signal=s)
        self.assertEqual(tables['fills'].reason.tolist(),['conservative_daily_bar_guard'])
        self.assertEqual(tables['positions'].position_after.sum(),0)

    def test_split_and_dividend_preserve_entitlement_after_exit(self):
        dates,q,s=fixture()
        ex=str(dates[4].date());pay=str(dates[9].date())
        q.loc[4:,['open','close','pre_close']]=5.
        q.loc[4:,'high']=5.2;q.loc[4:,'low']=4.8
        events=[dict(symbol='TEST.SZ',kind='split',ex_date=ex,share_ratio=2.,rounding='exact_integer'),
            dict(symbol='TEST.SZ',kind='cash_dividend',record_date=str(dates[3].date()),
                ex_date=ex,pay_date=pay,cash_per_share=.1)]
        tables,_=self.run_fixture(ExitOnce,quotes=q,signal=s,events=events)
        self.assertEqual(tables['fills'].fill_quantity.tolist(),[800,-1600])
        self.assertAlmostEqual(tables['daily_account'].receivables.iloc[6],80.)
        self.assertAlmostEqual(tables['daily_account'].settlement_cashflow.iloc[9],80.)
        self.assertAlmostEqual(tables['daily_account'].receivables.iloc[9],0.)

    def test_exclusive_order_keeps_native_cancellation_semantics(self):
        tables,_=self.run_fixture(Tagged)
        self.assertEqual(tables['fills'].fill_quantity.tolist(),[300,-300])
        self.assertEqual(tables['native_orders'].iloc[0].status,'cancelled_by_strategy')

    def test_mixed_source_split_ratios_roundtrip_and_metadata_audit(self):
        from trend_funded_packages import BookWriter, load_book
        dates,q,s=fixture()
        events=[dict(symbol='TEST.SZ',kind='split',ex_date=str(dates[4].date()),
                share_ratio='1.003',rounding='ceiling_integer'),
            dict(symbol='TEST.SZ',kind='split',ex_date=str(dates[7].date()),
                share_ratio=2,rounding='exact_integer'),
            dict(symbol='TEST.SZ',kind='cash_dividend',record_date=str(dates[8].date()),
                ex_date=str(dates[9].date()),pay_date=str(dates[11].date()),cash_per_share=.1)]
        tables,checked=self.run_fixture(quotes=q,signal=s,events=events)
        self.assertEqual(tables['corporate_actions'].share_ratio.tolist(),['1.003','2','1','1'])
        with TemporaryDirectory() as folder:
            writer=BookWriter(Path(folder)/'book.zip',dict(purpose='mixed_ratio_fixture'))
            restored=writer.add('fixture','normal',tables,{},checked)
            self.assertEqual(audit_native(restored,q,events,s),checked)
            reference=writer.finish(dict(status='passed'))
            with zipfile.ZipFile(reference['path']) as archive:
                restored,_=load_book(archive,'fixture','normal',expected_identity={})
            self.assertEqual(audit_native(restored,q,events,s),checked)
        for column,value in [('share_ratio','1.003000000000001'),('rounding','floor_integer')]:
            bad=deepcopy(restored);bad['corporate_actions'].loc[0,column]=value
            with self.assertRaises(AssertionError):audit_native(bad,q,events,s)

    def test_separate_tags_and_split_rounding_total_account(self):
        dates,q,s=fixture()
        ratio=1.003
        q.loc[4:,['open','close','pre_close']]=10./ratio
        q.loc[4:,'high']=10.4/ratio;q.loc[4:,'low']=9.6/ratio
        events=[dict(symbol='TEST.SZ',kind='split',ex_date=str(dates[4].date()),
            share_ratio=ratio,rounding='ceiling_integer')]
        tables,_=self.run_fixture(Tagged,quotes=q,signal=s,events=events,exclusive=False)
        self.assertEqual(tables['positions'].position_after.iloc[4],803)
        self.assertEqual(tables['fills'].fill_quantity.tolist(),[500,300,-300,-503])
        self.assertEqual(tables['positions'].position_after.iloc[-1],0)

    def test_no_terminal_fill_formed_from_final_close(self):
        class Terminal(Strategy):
            def init(self): pass
            def next(self):
                if len(self.data)==13:self.buy(size=.9)
        tables,_=self.run_fixture(Terminal,delay=2)
        self.assertTrue(tables['fills'].empty)
        self.assertEqual(tables['native_orders'].status.tolist(),['pending'])

    def test_tampering_cash_intents_and_fills_is_rejected(self):
        dates,q,s=fixture()
        tables,_=self.run_fixture()
        broken=deepcopy(tables);broken['daily_account'].loc[5,'cash_after']+=1
        with self.assertRaises(AssertionError):audit_native(broken,q,[],s)
        broken=deepcopy(tables);broken['fills'].loc[0,'requested_quantity']+=100
        with self.assertRaises(AssertionError):audit_native(broken,q,[],s)
        broken=deepcopy(tables);broken['fills'].loc[0,'formation_date']=str(dates[0].date())
        with self.assertRaises(AssertionError):audit_native(broken,q,[],s)

    def test_all_native_families_synthetic_causal_runtime(self):
        from strategies.catalog import load_strategy_class
        dates,q,s=fixture(n=450)
        t=np.arange(len(q));price=10*np.exp(.0005*t+.10*np.sin(t/15)+.015*np.sin(t/2))
        q['close']=price;q['open']=np.r_[price[0],price[:-1]]
        q['pre_close']=q.open;q['high']=np.maximum(q.open,q.close)*1.001
        q['low']=np.minimum(q.open,q.close)*.999
        for col in ['Open','High','Low','Close']:s[col]=q[col.lower()].to_numpy()
        names=['macd_cross','supertrend','aroon_trend','aroon_hybrid','donchian_breakout',
            'kama_cross','macd_supertrend_router','macd_supertrend_sleeve_mix']
        for name in names:
            with self.subTest(name=name):
                cls=load_strategy_class(name)
                tables,audit=replay_native(cls,dict(allow_short=False) if hasattr(cls,'allow_short') else {},
                    s,q,[],dates,initial_cash=5000.)
                self.assertEqual(audit['status'],'passed')
                prefix,_=replay_native(cls,dict(allow_short=False) if hasattr(cls,'allow_short') else {},
                    s.iloc[:300],q.iloc[:300],[],dates[:300],initial_cash=5000.)
                pd.testing.assert_frame_equal(tables['daily_account'].iloc[:300].reset_index(drop=True),prefix['daily_account'])
                self.assertGreater(len(tables['native_orders']),0)
                # At ample funding, compare the complete original native
                # position/indicator state calls under the same frozen params.
                native_trace=[]
                class Traced(cls):
                    def next(self):
                        native_trace.append((len(self.data),bool(self.position)))
                        super().next()
                bt=Backtest(s,Traced,cash=1000000.,commission=.0003,
                    exclusive_orders=True,finalize_trades=False)
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter('ignore',UserWarning)
                    bt.run()
                expected=native_trace[:-1]
                native_trace.clear()
                replay_native(Traced,{},s,q,[],dates,initial_cash=1000000.)
                self.assertEqual(expected,native_trace)


if __name__=='__main__':
    unittest.main()
