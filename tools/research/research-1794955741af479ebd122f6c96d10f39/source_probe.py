"""FIRE57 source-only audit. This module never calls targets or accounts."""
from pathlib import Path
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'artifacts/research-sessions/research-1794955741af479ebd122f6c96d10f39/source-probe.json'
OLD = ROOT / 'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
spec = importlib.util.spec_from_file_location('fire55_for_source_only', OLD)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)
a = FIRERound6(Context(prior.SNAPSHOTS, initial_cash=1e6))
f = prior.features(a)
snap = a.context.snapshot('stocks')
annual = {}
for table, columns in {
    'indicator':['bps','roe','roa','assets_to_eqt','tr_yoy','netprofit_yoy'],
    'income_detail':['revenue','total_revenue','operate_profit','oper_cost','total_cogs','n_income_attr_p'],
    'balance_detail':['total_assets','accounts_receiv','inventories','acct_payable','accounts_pay'],
}.items():
    this = stocks.annual_source(snap,table,columns)
    annual[table] = this
    added = this.rename(columns={table+'_visible':table+'_visible_extra'})
    if table == 'indicator':
        f = f.merge(added,on=['ts_code','end_date'],how='left',validate='many_to_one')
    prev = prior._previous(snap,table,columns,'prior57_'+table)
    f = f.merge(prev,on=['ts_code','end_date'],how='left',validate='many_to_one')
extra = snap.table('formation_features')[['ts_code','formation_date','pb','pe_ttm']].copy()
extra.formation_date = pd.to_datetime(extra.formation_date)
f = f.merge(extra,on=['ts_code','formation_date'],how='left',validate='one_to_one')
days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
g = f[f.formation_date.isin(days)].copy()
valid = g.available_at.le(g.formation_date) & (g.formation_date-g.end_date).dt.days.between(0,550)
liquid = valid & g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1) & g.circ_mv.gt(0) & g.adv20.gt(1e7) & g.payout.gt(0)
nonfinancial = ~g.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
visible = {k:g[k].le(g.formation_date) for k in ['prior57_indicator_visible','prior57_income_detail_visible','prior57_balance_detail_visible']}
rev = g.revenue.combine_first(g.total_revenue)
oldrev = g.prior57_income_detail_revenue.combine_first(g.prior57_income_detail_total_revenue)
oper = g.operate_profit
oldoper = g.prior57_income_detail_operate_profit
cost = g.oper_cost
oldcost = g.prior57_income_detail_oper_cost
income2 = visible['prior57_income_detail_visible'] & rev.gt(0) & oldrev.gt(0) & oper.notna() & oldoper.notna() & cost.notna() & oldcost.notna()
book2 = visible['prior57_indicator_visible'] & g.bps.gt(0) & g.prior57_indicator_bps.gt(0) & g.pb.gt(0)
src = {
    'run_id':'research-1794955741af479ebd122f6c96d10f39','kind':'source_only',
    'target_generation_called':False,'accounts_called':False,'returns_observed':False,
    'forming_dates':[str(x.date()) for x in days], 'source_rows':len(g),
    'annual_table_rows':{k:len(v) for k,v in annual.items()},
    'fields':{},'pools':{},'range':{},'units':{
        'financial_statements':'CNY source values; current-vintage historical rows, not original-first-publication proof',
        'total_mv':'10,000 CNY','raw_price':'CNY per current share','bps':'CNY per reported share',
        'pb':'dimensionless formation-date market-to-book proxy'},
    'limitations':['Financial annual_source selects latest announced revision, so first-publication PIT is not certified.',
        'No direct total-share history or issuance/repurchase cash flow in snapshot; total_mv/raw_close only implies formation current shares.',
        'Corporate action table can adjust old cash per share for disclosed share events but cannot identify all financing dilution.']}
for name,series in {'liquid':liquid,'nonfinancial_liquid':liquid&nonfinancial,
    'income_two_year':liquid&nonfinancial&income2,
    'book_per_share_two_year':liquid&nonfinancial&book2,
    'paid_book_two_year':liquid&nonfinancial&book2&g.paid_yield_1y.gt(0),
    'relative_pb_paid':liquid&g.pb.gt(0)&g.paid_yield_1y.gt(0)}.items():
    per = series.groupby(g.formation_date).sum()
    src['pools'][name]={'total':int(series.sum()),'min_per_formation':int(per.min()),'max_per_formation':int(per.max())}
for name,series in {
    'available_at':g.available_at,'fiscal_end':g.end_date,'paid_yield_1y':g.paid_yield_1y,
    'revenue':rev,'prior_revenue':oldrev,'operate_profit':oper,'prior_operate_profit':oldoper,
    'oper_cost':cost,'prior_oper_cost':oldcost,'bps':g.bps,'prior_bps':g.prior57_indicator_bps,
    'pb':g.pb,'total_mv':g.total_mv,'raw_price':g.close_price,'roe':g.roe,
    'prior_visible_income':g.prior57_income_detail_visible,'prior_visible_indicator':g.prior57_indicator_visible,
}.items():
    src['fields'][name]={'non_null':int(series.notna().sum()),'min_per_formation':int(series.notna().groupby(g.formation_date).sum().min())}
    if pd.api.types.is_numeric_dtype(series):
        v=series.replace([np.inf,-np.inf],np.nan).dropna()
        src['range'][name]={'min':float(v.min()) if len(v) else None,'median':float(v.median()) if len(v) else None,'max':float(v.max()) if len(v) else None}
src['timing']={'formation_after_current_source':bool(valid[liquid].all()),
    'prior_income_visible_before_formation':bool(visible['prior57_income_detail_visible'][liquid&income2].all()),
    'prior_indicator_visible_before_formation':bool(visible['prior57_indicator_visible'][liquid&book2].all()),
    'fiscal_age_max_days':int((g.formation_date-g.end_date)[liquid].dt.days.max()),
    'source_announced_lag':'availability is next trading session after max statement visible date'}
OUT.parent.mkdir(parents=True,exist_ok=True)
assert not OUT.exists()
OUT.write_text(json.dumps(src,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'source_rows':len(g),'pools':src['pools'],'timing':src['timing']},ensure_ascii=False))
