"""Direction source audit only: no rank, target or account."""
from source_inventory import ROOT,RUN,OUT,old
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json

def financial_pool(p,day):
    prev=p.end_date-pd.DateOffset(years=1)
    cols=['fin_n_cashflow_act','fin_c_pay_acq_const_fiolta','prior_fin_n_cashflow_act','prior_fin_c_pay_acq_const_fiolta','total_assets','prior64_balance_total_assets']
    v=(p.f57_source_nonfinancial & ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') & p[cols].notna().all(axis=1) & p.total_assets.gt(0) & p.prior64_balance_total_assets.gt(0) & p.fin_c_pay_acq_const_fiolta.ge(0) & p.prior_fin_c_pay_acq_const_fiolta.ge(0) & p.fin_visible.le(day) & p.fin_available.le(day) & p.prior_fin_visible.lt(day) & p.prior_fin_available.lt(day) & p.balance_detail_visible.le(day) & p.prior64_balance_visible.lt(day) & p.prior_fin_fiscal_end.eq(prev) & p.prior64_balance_fiscal_end.eq(prev) & p.available_at.le(day) & (day-p.end_date).dt.days.between(0,550))
    return p[v].copy()

def capacity(p):return int(p.groupby('industry').size().clip(upper=2).sum())
def size(p):return {'stocks':len(p),'industry_capacity_two':capacity(p)}

def main():
    a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
    f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    adjusted,sampled=old.adjusted_prices(a)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    exc=old.prior._exclusions(ev);rows=[]
    for day in days:
        p=old.prior._base_pool(f,day,ev);q=financial_pool(p,day)
        cash=old.f65._annual_cash(p,day,ev)
        joint=q[q.ts_code.isin(cash.ts_code)].copy()
        idx,js,valid,gap,intra,daily=old.prior._history(a.market,p,day,120,exc)
        counts=valid.sum(axis=0);neg=np.sum(daily<0,axis=0);pos=np.sum(daily>0,axis=0)
        priced=p[(counts>=90)&(neg>=20)&(pos>=20)].copy()
        fincols=['fin_c_recp_cap_contrib','prior_fin_c_recp_cap_contrib','fin_c_recp_borrow','prior_fin_c_recp_borrow','fin_proc_issue_bonds','prior_fin_proc_issue_bonds']
        funded=q[q[fincols].notna().all(axis=1)&q[fincols].ge(0).all(axis=1)].copy()
        denom=(funded.fin_n_cashflow_act.clip(lower=0)+funded.prior_fin_n_cashflow_act.clip(lower=0)+funded[fincols].sum(axis=1))
        funded=funded[denom>0]
        row={'formation':str(day.date()),'filing_floor':size(q),'cash_floor_joint':size(joint),'native_history_common':size(priced),'equity_funding_common':size(funded),'native_window':{'start':str(a.market.calendar[a.market.day_index[day]-119].date()),'end':str(day.date()),'sessions':120,'minimum_nonaction_valid':int(counts[(counts>=90)&(neg>=20)&(pos>=20)].min()),'negative_and_positive_min':20},'fiscal_years':sorted(set(q.end_date.dt.year.astype(int))),'financial_visible_legal':bool((q.fin_available<=day).all() and (q.prior_fin_available<day).all()),'lot_cap_cny':43000.}
        rows.append(row);print(row,flush=True)
    write_json(OUT/'source-audit-v2.json',{'run_id':RUN,'schema':'fire69_pretarget_source_audit_v2','targets_generated':False,'rankings_generated':False,'returns_observed':False,'formations':len(days),'rows':rows,'units':{'financial':'CNY annual consolidated statements; contribution capital includes subsidiary/minority inflows, not certified parent dilution','price':'CNY per share; native volume inspected in market loader; impact proxy uses close*volume in native unit uniformly','cash':'CNY per historical old share, economic ex-date share-adjusted, actual pay_date strictly before formation'},'pit':'known source available dates and annual<=550 day age; current vendor revision, no first-PIT certificate','source_refs':a.sources,'correction':'v1 source-only probe failed before any target/account; tuple history API corrected; v1 script and stdout preserved'})

if __name__=='__main__':main()
