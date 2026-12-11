"""Read-only independent full-pool formula reconstruction and actual target check."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.session import reference
from study import adapter,OUT,REPORT,ROOT

a=adapter();raw=a.feature_frame().copy();test=a.source_frame
age=(raw.formation_date-raw.end_date).dt.days;mask=age.ge(0)&age.le(550)&raw.available_at.le(raw.formation_date)
assets=raw.total_assets.mask(raw.total_assets<=0)
receipts=raw.accounts_receiv+raw.inventories-raw.acct_payable.fillna(raw.accounts_pay)
sales=raw.revenue.fillna(raw.total_revenue).mask(lambda s:s<=0)
op=raw.operate_profit.mask(raw.operate_profit<=1000000)
debt=(raw.total_assets*raw.debt_to_assets*.01).mask(lambda s:s<=1000000)
expected={'working_risk':(-receipts/assets),'operating_margin':raw.operate_profit/sales,'cash_conversion':raw.n_cashflow_act/op,
 'low_turnover':-raw.turnover_rate,'low_beta':-raw.beta120,'low_vol':-raw.vol120,
 'debt_cash':(raw.n_cashflow_act-raw.c_pay_acq_const_fiolta)/debt,
 'self_funded_capex':(raw.n_cashflow_act-raw.c_pay_acq_const_fiolta)/assets}
for k in expected:expected[k]=expected[k].mask(~mask).replace([np.inf,-np.inf],np.nan)
margins=pd.DataFrame({k:expected[k] for k in ['operating_margin','cash_conversion']})
ranks=margins.groupby(raw.formation_date).rank(pct=True)
expected['cash_margin']=ranks.min(axis=1).mask(margins.isna().any(axis=1))
for k,v in expected.items():
 pd.testing.assert_series_equal(v,test[k],check_names=False,rtol=1e-12,atol=1e-14)
 assert v[~mask].isna().all()
rows=[];cache=RunStore(OUT/'campaign/_accounts')
for rp in sorted((OUT/'campaign/bank_fire_cashflow/items').glob('*/result.json')):
 result=read_json(rp);key=list(a.keys)[int(rp.parent.name.split('-')[-1])-1]
 for role,direction in a.target_directions.items():
  ref=result['accounts'][role];book,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
  real=book['frozen_targets'];expected_targets,_=a.targets(key,direction)
  pd.testing.assert_frame_equal(real,expected_targets,check_exact=True)
  stock=real[~real.ts_code.isin(['511010.SH','511260.SH'])].merge(raw[['formation_date','ts_code','available_at','end_date']],on=['formation_date','ts_code'],suffixes=('','_native'),validate='one_to_one')
  days=(stock.formation_date-stock.end_date).dt.days
  assert days.between(0,550).all() and stock.available_at_native.le(stock.formation_date).all()
  rows.append({'item':rp.parent.name,'role':role,'account_id':ref['account_id'],'stock_targets':len(stock),'max_age_days':int(days.max()),'stale_or_future':0,'actual_frozen_targets_equal':True})
result={'status':'passed','full_pool_rows':len(raw),'invalid_source_rows':int((~mask).sum()),'fields':list(expected),'ranks_reconstructed_after_mask':True,'actual_roles':rows,'source_identities':a.sources,'study_ref':reference(ROOT/'tools/research'/OUT.name/'study.py')}
p=REPORT/'receipts'/('source-acceptance-'+str(len(rows))+'.json');assert not p.exists();write_json(p,result);print(json.dumps({'full_pool':len(raw),'actual_roles':len(rows),'stock_targets':sum(r['stock_targets'] for r in rows)}))
