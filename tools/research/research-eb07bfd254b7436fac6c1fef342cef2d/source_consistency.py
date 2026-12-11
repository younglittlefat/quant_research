"""Source-only fiscal, availability, units, and candidate-pool feasibility checks."""
from pathlib import Path
import hashlib
import json

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d'
FRAME=OUT/'source-frame.parquet'
g=pd.read_parquet(FRAME)
days=pd.DatetimeIndex(sorted(g.formation_date.unique()))[::12]
g=g[g.formation_date.isin(days)].copy()
base=g.f57_source_liquid&g.f57_source_nonfinancial&g.available_at.le(g.formation_date)&(g.formation_date-g.end_date).dt.days.between(0,550)
cash=base&g.p_cash_available.le(g.formation_date)&g.prior_p_cash_available.le(g.formation_date)
balance=base&g.p_balance_available.le(g.formation_date)&g.prior_p_balance_available.le(g.formation_date)
income=base&g.f57_income_two_year&g.prior57_income_detail_visible.le(g.formation_date)
sales=cash&income&g.p_cash_c_fr_sale_sg.gt(0)&g.prior_p_cash_c_fr_sale_sg.gt(0)&g.f57_revenue.gt(0)&g.f57_prior_revenue.gt(0)&g.prior_balance_total_assets.gt(0)
due=balance&g.p_balance_money_cap.gt(0)&g.p_balance_st_borr.notna()&g.p_balance_non_cur_liab_due_1y.notna()&g.p_balance_total_assets.gt(0)
payroll=cash&g.p_cash_c_fr_sale_sg.gt(0)&g.p_cash_c_paid_to_for_empl.notna()&g.p_cash_c_paid_for_taxes.notna()&g.p_cash_n_cashflow_act.notna()
supplier=cash&g.p_cash_c_fr_sale_sg.gt(0)&g.p_cash_c_paid_goods_s.notna()&g.prior_p_cash_c_paid_goods_s.notna()&g.prior_p_cash_c_fr_sale_sg.gt(0)

def stats(mask):
    p=mask.groupby(g.formation_date).sum()
    v=g[mask]
    counted=v.groupby(['formation_date','industry']).ts_code.transform('size').ge(4)
    within=v[counted].groupby('formation_date').size().reindex(days,fill_value=0)
    return {'rows':int(mask.sum()),'min_per_day':int(p.min()),'max_per_day':int(p.max()),
            'min_after_industry_four':int(within.min()),'max_after_industry_four':int(within.max())}

def compare(a,b,mask):
    x=g.loc[mask&a.notna()&b.notna()]
    rel=(a.loc[x.index]-b.loc[x.index]).abs()/b.loc[x.index].abs().clip(lower=1)
    return {'paired':len(x),'different_gt_1e_8':int(rel.gt(1e-8).sum()),
            'max_relative_difference':float(rel.max()) if len(rel) else None}

out={'kind':'source_only','target_generation_called':False,'returns_observed':False,
 'frame_sha256':hashlib.sha256(FRAME.read_bytes()).hexdigest(),
 'pools':{name:stats(mask) for name,mask in {'base':base,'two_year_receipts_sales':sales,
    'maturity_money_and_obligations':due,'operating_payments':payroll,'supplier_cash_spread_two_year':supplier}.items()},
 'same_fiscal_end':{'current_cash':int((g.p_cash_available.le(g.formation_date)&g.end_date.notna()).sum()),
                    'current_balance':int((g.p_balance_available.le(g.formation_date)&g.end_date.notna()).sum()),
                    'prior_cash_matching_previous_calendar_year':int((g.prior_p_cash_fiscal_end.eq(g.end_date-pd.DateOffset(years=1))).sum()),
                    'prior_balance_matching_previous_calendar_year':int((g.prior_p_balance_fiscal_end.eq(g.end_date-pd.DateOffset(years=1))).sum())},
 'provider_vs_snapshot':{
    'operating_cashflow':compare(g.p_cash_n_cashflow_act,g.n_cashflow_act,base),
    'total_assets':compare(g.p_balance_total_assets,g.total_assets,base),
    'receivables':compare(g.p_balance_accounts_receiv,g.accounts_receiv,base)},
 'missing_due_state':{'short_borrowing_absent':int((balance&g.p_balance_st_borr.isna()).sum()),
                     'due_one_year_absent':int((balance&g.p_balance_non_cur_liab_due_1y.isna()).sum()),
                     'short_borrowing_reported_zero':int((balance&g.p_balance_st_borr.eq(0)).sum()),
                     'due_one_year_reported_zero':int((balance&g.p_balance_non_cur_liab_due_1y.eq(0)).sum())},
 'units':'Tushare cashflow/balance figures and old snapshot financial figures are CNY; compare same fields before using mixed inputs. Missing remains NaN, not zero.',
 'vintage':'Latest source revision and old snapshot visible dates can match but do not establish original first-publication PIT.'}
dest=OUT/'source-consistency.json'
assert not dest.exists()
dest.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
