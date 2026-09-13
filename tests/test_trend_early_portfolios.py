"""Persisted funded portfolio identities and explicit blocked horizons."""
from copy import deepcopy
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import pandas as pd

from trend_early_definitions import file_ref
from trend_history_early_worker import calculate
from trend_history_early_portfolios import aggregate,dynamic
from trend_funded_packages import load_book
from trend_family_fixture import fixture


class EarlyPortfolioTests(unittest.TestCase):
    def test_child_identity_and_original_funding_multiplicity(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);specs,dates,_,_,_=fixture(periods=7)
            quotes=specs[0]['quotes'];quotes['opening_halt']=quotes['full_session_halt']=False
            quotes.to_parquet(root/'quotes.parquet',index=False)
            specs[0]['signal_bars'].to_parquet(root/'signal.parquet')
            (root/'events.json').write_text('[]',encoding='utf-8')
            source=dict(symbol='TEST.SH',quotes_ref=file_ref(root/'quotes.parquet'),signal_ref=file_ref(root/'signal.parquet'))
            spec=dict(sleeve_key='exact',symbol='TEST.SH',initial_cash=50000.,policy='frozen hold')
            cohort=dict(window_id='synthetic',formation_start=str(dates[0].date()),start_date=str(dates[1].date()),
                end_date=str(dates[-1].date()),expected_return_sessions=len(dates)-1)
            request=dict(kind='hold',specification=spec,events_ref=file_ref(root/'events.json'),
                native_code_identity='synthetic',computation_identity='synthetic',dates=[str(d.date()) for d in dates])
            child=calculate(request,source,[cohort],package_path=root/'child.zip')
            record=dict(definition_id='SYNTHETIC',allocation_policy=None,
                sleeves=[dict(component_id=c,symbol='TEST.SH',initial_cash=50000.,sleeve_key='unused',buy_hold_sleeve_key='exact') for c in ['a','b']])
            request.update(record=record,portfolio_role='funding_matched_hold',cohorts=[cohort],children={'exact':child['package_ref']})
            workload=dict(unique_buy_hold_sleeves=[spec],sources=[source])
            result=aggregate(request,workload,package_path=root/'portfolio.zip')
            self.assertEqual(result['summary']['accounts'],3)
            with zipfile.ZipFile(root/'child.zip') as arc:small,_=load_book(arc,'synthetic','normal')
            with zipfile.ZipFile(root/'portfolio.zip') as arc:combined,_=load_book(arc,'synthetic','normal')
            pd.testing.assert_series_equal(combined['daily_account'].reported_nav,
                small['daily_account'].reported_nav*2,check_names=False)
            self.assertEqual(set(combined['sleeve_accounts'].sleeve_id),{'a|TEST.SH','b|TEST.SH'})
            # The original same-pool hold control funds each symbol once. It
            # must not inherit the family's two separate minimum-lot buffers.
            whole=dict(spec,sleeve_key='pool',initial_cash=100000.)
            whole_request=dict(request,specification=whole)
            whole_result=calculate(whole_request,source,[cohort],package_path=root/'whole.zip')
            record['pool_buy_hold_sleeves']=[dict(component_id='original_equal_weight_pool',symbol='TEST.SH',
                initial_cash=100000.,buy_hold_sleeve_key='pool')]
            pool_request=dict(request,portfolio_role='buy_hold',children={'pool':whole_result['package_ref']})
            workload['unique_buy_hold_sleeves'].append(whole)
            aggregate(pool_request,workload,package_path=root/'pool.zip')
            with zipfile.ZipFile(root/'pool.zip') as arc:pool,_=load_book(arc,'synthetic','normal')
            self.assertEqual(combined['positions'].position_after.iloc[-1],9800)
            self.assertEqual(pool['positions'].position_after.iloc[-1],9900)
            altered=deepcopy(request);altered['computation_identity']='different'
            with self.assertRaises(AssertionError):aggregate(altered,workload,package_path=root/'rejected.zip')

    def test_dynamic_archive_keeps_blocked_cohort_without_account(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);specs,dates,base,policy,flow=fixture(periods=10)
            for spec in specs:spec['quotes']['opening_halt']=spec['quotes']['full_session_halt']=False
            flow.index.name='trade_date';flow.reset_index().to_parquet(root/'flow.parquet',index=False)
            cohort=dict(window_id='ready',formation_start=str(dates[0].date()),start_date=str(dates[1].date()),
                end_date=str(dates[-1].date()),expected_return_sessions=len(dates)-1)
            blocked=dict(cohort,window_id='blocked')
            scopes=dict(records=[dict(cohort=cohort,status='prepared_for_scoped_admission',state_ref=file_ref(root/'flow.parquet')),
                dict(cohort=blocked,status='blocked_source_semantics',reasons=['explicit synthetic missing source'])])
            (root/'scopes.json').write_text(json.dumps(scopes),encoding='utf-8')
            record=dict(definition_id='SYNTHETIC-DYNAMIC',allocation_policy=policy,
                components=[dict(component_id=c,weight=w) for c,w in base.items()])
            request=dict(record=record,portfolio_role='dynamic_native',dates=[str(d.date()) for d in dates],
                cohorts=[cohort,blocked],workload_ref={'fixture':True},native_code_identity='synthetic',computation_identity='synthetic')
            gate=dict(family_flow_scopes_ref=file_ref(root/'scopes.json'),ready_definition_cohorts={'SYNTHETIC-DYNAMIC':['ready']})
            with patch('trend_history_early_portfolios.native_specs',return_value=specs):
                result=dynamic(request,{},gate,package_path=root/'dynamic.zip')
            self.assertEqual(result['summary']['accounts'],3)
            self.assertEqual(result['summary']['blocked_accounts'],3)
            with zipfile.ZipFile(root/'dynamic.zip') as arc:
                self.assertEqual(set(json.loads(arc.read('manifest.json'))['accounts']),{'ready/normal','ready/cost','ready/delay'})
                self.assertFalse(any('blocked/' in name for name in arc.namelist()))


if __name__=='__main__':unittest.main()
