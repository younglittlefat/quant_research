"""Persist only formation-date source features after checking source visibility."""
from pathlib import Path
import importlib.util
import json
import hashlib

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39'
PRIOR=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec=importlib.util.spec_from_file_location('fire55_source_dependency',PRIOR)
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
a=FIRERound6(Context(old.SNAPSHOTS,initial_cash=1e6))
f=old.features(a)
snap=a.context.snapshot('stocks')
for table,fields in [
    ('indicator',['roe','bps']),
    ('balance_detail',['contract_liab','adv_receipts','fix_assets','total_assets']),
    ('income_detail',['revenue','total_revenue','operate_profit','oper_cost','total_cogs'])]:
    current=stocks.annual_source(snap,table,fields)
    for field in fields:
        if field not in f: f=f.merge(current[['ts_code','end_date',field]],on=['ts_code','end_date'],how='left',validate='many_to_one')
    prev=old._previous(snap,table,fields,'prior57_'+table)
    f=f.merge(prev,on=['ts_code','end_date'],how='left',validate='many_to_one')
extra=snap.table('formation_features')[['ts_code','formation_date','pb']].copy()
extra.formation_date=pd.to_datetime(extra.formation_date)
f=f.merge(extra,on=['ts_code','formation_date'],how='left',validate='one_to_one')
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
days=days[(days>='2022-01-04')&(days<='2025-12-31')]
g=f[f.formation_date.isin(days)].copy().reset_index(drop=True)
asset_age=(g.formation_date-g.end_date).dt.days
valid=g.available_at.le(g.formation_date)&asset_age.between(0,550)
for col in ['prior57_indicator_visible','prior57_balance_detail_visible','prior57_income_detail_visible']:
    g[col]=pd.to_datetime(g[col])

rev=g.revenue.combine_first(g.total_revenue)
old_rev=g.prior57_income_detail_revenue.combine_first(g.prior57_income_detail_total_revenue)
advance=g.contract_liab.combine_first(g.adv_receipts)
old_advance=g.prior57_balance_detail_contract_liab.combine_first(g.prior57_balance_detail_adv_receipts)
old_asset=g.prior_balance_total_assets.where(g.prior_balance_total_assets.gt(0))
old_fixed=g.prior_balance_fix_assets.where(g.prior_balance_fix_assets.gt(0))
visible_income=g.prior57_income_detail_visible.le(g.formation_date)
visible_balance=g.prior57_balance_detail_visible.le(g.formation_date)
visible_indicator=g.prior57_indicator_visible.le(g.formation_date)
liquid=valid&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
nonfin=~g.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
base=liquid&nonfin&old_asset.notna()&rev.gt(1e6)&old_rev.gt(1e6)
inc=base&visible_income&g.operate_profit.notna()&g.prior57_income_detail_operate_profit.notna()&g.oper_cost.notna()&g.prior57_income_detail_oper_cost.notna()
book=liquid&g.paid_yield_1y.gt(0)&g.pb.gt(0)&g.roe.notna()&g.prior57_indicator_roe.notna()&visible_indicator
customer=base&visible_income&visible_balance&advance.notna()&old_advance.notna()
fixed=base&visible_income&visible_balance&old_fixed.notna()&g.fix_assets.notna()
g['f57_revenue']=rev;g['f57_prior_revenue']=old_rev
g['f57_customer_advance']=advance;g['f57_prior_customer_advance']=old_advance
g['f57_source_liquid']=liquid;g['f57_source_nonfinancial']=nonfin
g['f57_income_two_year']=inc;g['f57_roe_two_year']=book
g['f57_customer_two_year']=customer;g['f57_fixed_two_year']=fixed

counts={}
for name,mask in {
    'liquid':liquid,'income_two_year':inc,'book_roe_two_year':book,
    'book_roe_improving':book&g.roe.gt(0)&g.roe.gt(g.prior57_indicator_roe),
    'customer_two_year':customer,
    'customer_advance_growth':customer&advance.gt(old_advance)&rev.gt(old_rev),
    'fixed_two_year':fixed,
    'fixed_asset_sales_growth':fixed&g.fix_assets.gt(old_fixed)&rev.gt(old_rev),
}.items():
    per=mask.groupby(g.formation_date).sum()
    counts[name]={'total':int(mask.sum()),'min_per_formation':int(per.min()),'max_per_formation':int(per.max())}
assert g[['ts_code','formation_date']].duplicated().sum()==0
OUT.mkdir(parents=True,exist_ok=True)
dest=OUT/'source-frame-v2.parquet'; audit=OUT/'source-checkpoint-audit-v2.json'
assert not dest.exists() and not audit.exists()
g.to_parquet(dest,index=False)
sha=hashlib.sha256(dest.read_bytes()).hexdigest()
audit.write_text(json.dumps({'kind':'source_only','target_generation_called':False,'returns_observed':False,
    'run_id':'research-1794955741af479ebd122f6c96d10f39',
    'rows':len(g),'formation_dates':[str(x.date()) for x in days],
    'repair_of':{'failure':'target-preflight-failure.json','prior_source_frame':'source-frame.parquet',
                 'reason':'prior source frame selected 60-session decisions and stocks.targets selected every 12th again, violating 60-session cadence'},
    'source_frame_sha256':sha,'counts':counts,
    'timing':'all current tables use same fiscal end and stock build max-visible next-session availability; prior tables individually checked against formation',
    'units':{'annual_income':'CNY flow per fiscal year','assets_and_customer_advance':'CNY stock at year-end',
             'roe':'percent source units','paid_yield':'dimensionless historical paid CNY per current share / raw price',
             'pb':'dimensionless formation-date price/book proxy'},
    'limitations':['annual_source latest current vintage; not first-publication PIT',
                   'indicator.bps missing in raw and annual rows; cannot infer share dilution',
                   'customer advances are obligations, not collected spendable shareholder cash'],
},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'sha256':sha,'rows':len(g),'counts':counts},ensure_ascii=False))
