"""FIRE58 source-only minimum pool checks; no targets, orders, or returns."""
from pathlib import Path
import hashlib
import json

import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d'
FRAME=OUT/'source-frame-v2.parquet'
f=pd.read_parquet(FRAME)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()))[::12]
g=f[f.formation_date.isin(days)].copy()
base=g.f57_source_liquid&g.f57_source_nonfinancial&g.available_at.le(g.formation_date)&(g.formation_date-g.end_date).dt.days.between(0,550)
old_assets=g.prior_p_balance_total_assets
inc2=base&g.p_income_available.le(g.formation_date)&g.prior_p_income_available.le(g.formation_date)
cash2=base&g.p_cash_available.le(g.formation_date)&g.prior_p_cash_available.le(g.formation_date)
bal2=base&g.p_balance_available.le(g.formation_date)&g.prior_p_balance_available.le(g.formation_date)
rev=g.p_income_revenue.combine_first(g.p_income_total_revenue)
prev_rev=g.prior_p_income_revenue.combine_first(g.prior_p_income_total_revenue)
sales_growth=inc2&cash2&bal2&old_assets.gt(0)&prev_rev.gt(1e6)&rev.ge(prev_rev*1.05)&g.p_cash_c_fr_sale_sg.gt(0)&g.prior_p_cash_c_fr_sale_sg.gt(0)&g.p_income_oper_cost.notna()&g.prior_p_income_oper_cost.notna()
oblig=g.p_balance_st_borr+g.p_balance_non_cur_liab_due_1y
debt=base&g.p_balance_available.le(g.formation_date)&g.p_balance_money_cap.gt(0)&g.p_balance_total_assets.gt(0)&g.p_balance_st_borr.notna()&g.p_balance_non_cur_liab_due_1y.notna()&oblig.gt(.01*g.p_balance_total_assets)
pay=g.p_cash_c_fr_sale_sg
payroll=base&g.p_cash_available.le(g.formation_date)&pay.gt(0)&g.p_cash_c_paid_to_for_empl.ge(0)&g.p_cash_c_paid_for_taxes.ge(0)&g.p_balance_total_assets.gt(0)&g.p_balance_available.le(g.formation_date)
supplier=base&cash2&bal2&old_assets.gt(0)&g.p_cash_c_fr_sale_sg.gt(g.prior_p_cash_c_fr_sale_sg)&g.prior_p_cash_c_fr_sale_sg.gt(0)&g.p_cash_c_paid_goods_s.ge(0)&g.prior_p_cash_c_paid_goods_s.ge(0)&g.p_cash_n_cashflow_act.notna()&g.prior_p_cash_n_cashflow_act.notna()
old_income=g.paid_price_common.notna()&g.momentum_price_common.notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
uniform_income=g.f57_source_liquid&g.available_at.le(g.formation_date)&(g.formation_date-g.end_date).dt.days.between(0,550)&g.p_income_available.le(g.formation_date)&g.prior_p_income_available.le(g.formation_date)
margin=uniform_income&rev.gt(0)&prev_rev.gt(0)&g.p_income_operate_profit.gt(0)&g.prior_p_income_operate_profit.notna()&(g.p_income_operate_profit/rev).ge(g.prior_p_income_operate_profit/prev_rev)
strict=old_income&margin

def stat(mask):
    per=mask.groupby(g.formation_date).sum().reindex(days,fill_value=0)
    chosen=g[mask]
    ind=chosen.groupby(['formation_date','industry']).ts_code.transform('size').ge(4)
    per_ind=chosen[ind].groupby('formation_date').size().reindex(days,fill_value=0)
    return {'rows':int(mask.sum()),'min_per_day':int(per.min()),'max_per_day':int(per.max()),
            'min_after_industry_four':int(per_ind.min()),'max_after_industry_four':int(per_ind.max()),
            'first_day_after_industry_four':int(per_ind.iloc[0])}

out={'kind':'source_only','target_generation_called':False,'accounts_called':False,'returns_observed':False,
     'frame_sha256':hashlib.sha256(FRAME.read_bytes()).hexdigest(),
     'pools':{name:stat(mask) for name,mask in {'old_paid_price':old_income,'uniform_margin':strict,
        'receipts_sales_growth':sales_growth,'near_maturity_financing':debt,'operating_cash_payments':payroll,
        'supplier_cash_spread':supplier}.items()},
     'limitations':['Pool counts establish feasible source rows, not selected targets, fills, performance, or power.',
        'Gross receipts, procurement, payroll and tax are cash flow categories but not distributable cash.',
        'Missing borrowing and due-within-one-year fields are excluded rather than set to zero.']}
dest=OUT/'candidate-source-pools-v2.json'
assert not dest.exists()
dest.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
