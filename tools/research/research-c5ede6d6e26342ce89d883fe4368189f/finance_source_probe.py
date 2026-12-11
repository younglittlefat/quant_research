"""Pre-return finance-statement common-pool counts for replacing infeasible 04."""
import importlib.util
import json
from pathlib import Path
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c5ede6d6e26342ce89d883fe4368189f'
PRIOR=ROOT/'tools/research/research-0938b891320f4b1d9956864889b27917/policy.py'
spec=importlib.util.spec_from_file_location('fire67_for_finance_probe',PRIOR)
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)

def main():
    a=FIRERound6(Context(prior.f64.SNAPSHOTS,initial_cash=1e6))
    ev=prior.actions(a.market); f=prior.source_frame(a,ev)
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    cols=['fin_n_cash_flows_fnc_act','fin_n_incr_cash_cash_equ',
          'fin_n_cashflow_act','fin_c_pay_acq_const_fiolta',
          'fin_c_recp_borrow','fin_proc_issue_bonds','fin_c_prepay_amt_borr']
    rows=[]
    for day in days:
        p=prior._base_pool(f,day,ev)
        p=p[p.f57_source_nonfinancial & ~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融') & p.fin_visible.le(day) & p.fin_available.le(day) & p.total_assets.gt(0)]
        vals={}
        for name,needed in {'cash_change_and_finance':['fin_n_incr_cash_cash_equ','fin_n_cash_flows_fnc_act'],
                            'cfo_capex_finance':['fin_n_cashflow_act','fin_c_pay_acq_const_fiolta','fin_n_cash_flows_fnc_act'],
                            'cash_change_and_three_debt':['fin_n_incr_cash_cash_equ','fin_c_recp_borrow','fin_proc_issue_bonds','fin_c_prepay_amt_borr']}.items():
            q=p[p[needed].notna().all(axis=1)]
            vals[name]={'stocks':len(q),'industry_capacity':int(q.groupby('industry').size().clip(upper=2).sum())}
        rows.append({'formation':str(day.date()),'base_nonfinancial':len(p),
                     'nonnull':{c:int(p[c].notna().sum()) for c in cols},'joint':vals})
        print(rows[-1],flush=True)
    out=ROOT/'artifacts/research-sessions'/RUN/'finance-source-probe-v1.json'
    assert not out.exists()
    out.write_text(json.dumps({'rows':rows,'returns_observed':False,'targets_generated':False},ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(out,flush=True)

if __name__=='__main__':main()
