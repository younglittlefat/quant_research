"""FIRE69 small-lot dual sleeve and payroll direction source-only audit."""
from source_audit import ROOT,RUN,OUT,old,financial_pool,capacity,size
import pandas as pd
from quant_research.adapters.storage import write_json
f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
rows=[]
for day in days:
    p=old.prior._base_pool(f,day,ev);q=financial_pool(p,day)
    cash=old.f65._annual_cash(p,day,ev)
    small=q[q.ts_code.isin(cash.ts_code)&(q.close_price*100<=23000.)]
    cols=['fin_c_fr_sale_sg','prior_fin_c_fr_sale_sg','fin_c_paid_to_for_empl','prior_fin_c_paid_to_for_empl']
    payroll=q[q[cols].notna().all(axis=1)&q.fin_c_fr_sale_sg.gt(0)&q.prior_fin_c_fr_sale_sg.gt(0)&q.fin_c_paid_to_for_empl.ge(0)&q.prior_fin_c_paid_to_for_empl.ge(0)]
    row={'formation':str(day.date()),'dual_23000_lot':size(small),'payroll_common':size(payroll),'source_timestamp_legal':bool(payroll.fin_available.le(day).all()&payroll.prior_fin_available.lt(day).all()),'fields_missing_are_excluded':True}
    assert len(small)>=40 and capacity(small)>=10 and len(payroll)>=40 and capacity(payroll)>=10,row
    rows.append(row);print(row,flush=True)
write_json(OUT/'source-supplement-v1.json',{'run_id':RUN,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'rows':rows,'sleeve_lot':'25000 nominal*92% reserve investable=23000 CNY per 100-share formation mark; next open native fills still audited','payroll_units':'same-fiscal annual CNY consolidated customers cash receipts and cash paid to employees, not salaries accrued or parent distributable cash; exact adjacent fiscal annual current vendor versions','source_history':'FIRE59-02 full listed operating-payment level; FIRE58-04 partial employee/tax level. This new delta has no certified first PIT or independent confirmation.'})
