"""Funded CNY aggregation and persisted book integrity, using synthetic prices."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
import zipfile

import numpy as np
import pandas as pd

from trend_early_account import replay_native,audit_native
from trend_funded_packages import BookWriter,load_book,aggregate_books,audit_aggregate


def sleeve(cash,last):
    dates=pd.bdate_range('2000-01-03',periods=5)
    price=np.array([10.,10.,10.,10.,last])
    q=pd.DataFrame(dict(trade_date=dates,ts_code='SYNTHETIC',open=price,close=price,
        high=price*1.02,low=price*.98,pre_close=price,volume_shares=1e6))
    signal=pd.DataFrame(dict(Open=price,High=price*1.02,Low=price*.98,Close=price,Volume=1e6),index=dates)
    tables,checked=replay_native(None,{},signal,q,[],dates,initial_cash=cash,policy_kind='buy_hold')
    return tables,checked,q,signal


class FundedPackageTests(unittest.TestCase):
    def test_currency_sum_and_same_symbol_separate_minimum_fees(self):
        a,_,_,_=sleeve(10000.,11.)
        b,_,_,_=sleeve(90000.,11.)
        books=[('a',a),('b',b)]
        tables,checked=aggregate_books(books)
        self.assertAlmostEqual(tables['daily_account'].reported_nav.iloc[-1],
            a['daily_account'].reported_nav.iloc[-1]+b['daily_account'].reported_nav.iloc[-1])
        self.assertNotAlmostEqual(tables['daily_account'].nav.iloc[-1],
            (a['daily_account'].nav.iloc[-1]+b['daily_account'].nav.iloc[-1])/2.,places=6)
        self.assertEqual(len(tables['fills'].query('fill_quantity != 0')),2)
        self.assertEqual(checked['status'],'passed')
        bad=deepcopy(tables);bad['daily_account'].loc[2,'cash_after']+=1.
        with self.assertRaises(AssertionError):audit_aggregate(bad,books)

    def test_zip_bytes_reload_and_tampered_table_rejection(self):
        tables,checked,q,signal=sleeve(100000.,11.)
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'books.zip';writer=BookWriter(path,dict(test='synthetic'))
            identity=dict(test='synthetic',initial_cash=100000.)
            restored=writer.add('window','normal',tables,identity,checked)
            self.assertEqual(audit_native(restored,q,[],signal),checked)
            writer.finish(dict(status='synthetic'))
            with zipfile.ZipFile(path) as archive:
                loaded,record=load_book(archive,'window','normal',expected_identity=identity)
                self.assertEqual(audit_native(loaded,q,[],signal),checked)
                content={n:archive.read(n) for n in archive.namelist()}
            key=next(k for k in content if k.endswith('/daily_account.parquet'))
            content[key]=b'tampered'
            bad=Path(folder)/'bad.zip'
            with zipfile.ZipFile(bad,'w') as archive:
                for name,data in content.items():archive.writestr(name,data)
            with zipfile.ZipFile(bad) as archive:
                with self.assertRaises(AssertionError):load_book(archive,'window','normal')


if __name__=='__main__':unittest.main()
