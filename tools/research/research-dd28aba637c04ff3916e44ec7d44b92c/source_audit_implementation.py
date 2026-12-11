"""Exact FIRE63 source masks on the final input frame; no rankings or targets."""
from pathlib import Path
import importlib.util
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).parent
spec=importlib.util.spec_from_file_location('fire63_study_source_only',HERE/'study.py')
study=importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def main():
    a=FIRERound6(Context(study.SNAPSHOTS,initial_cash=1e6))
    actions=study._actions(a.market)
    assert actions.event_id.is_unique
    active_shares=actions[actions.share_ratio.ne(0)]
    assert active_shares.share_ratio.gt(-1).all()
    f=study._feature_frame(a,actions)
    raw=a.context.snapshot('stocks').table('formation_features')
    raw=raw[['ts_code','formation_date','adjusted_close']].copy()
    raw.formation_date=pd.to_datetime(raw.formation_date)
    prices=raw.pivot(index='formation_date',columns='ts_code',values='adjusted_close')
    formation_days=pd.DatetimeIndex(sorted(prices.index))
    days=pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    assert len(days)==17
    rows=[]
    for day in days:
        pool=study._common_pool(f,day)
        nonfin=study._nonfinancial(pool)
        rec={'formation':str(day.date()),'common':len(pool),'nonfinancial':len(nonfin)}
        dates=formation_days[formation_days<=day][-25:]
        if len(dates)==25:
            grid=prices.loc[dates,pool.ts_code]
            keep=(grid.notna()&grid.gt(0)).all(axis=0)
            valid=grid.loc[:,keep]
            log=np.diff(np.log(valid.to_numpy(dtype=float)),axis=0)
            sd=np.std(log,axis=0,ddof=1)
            rec['conditional_joint_loss']=int((np.isfinite(sd)&(sd>0)).sum())
            bond=study._bond_log_grid(a.market,actions,dates)
            rec['bond_negative_segments']=int((bond<0).sum())
        else:
            rec['conditional_joint_loss']=0
            rec['bond_negative_segments']=0
        q=nonfin
        mask=(q[['fin_c_fr_sale_sg','revenue','prior_balance_total_assets']].notna().all(axis=1)
              &q.fin_available.le(day)&q.available_at.le(day)&q.prior_balance_visible.lt(day)
              &q.fin_c_fr_sale_sg.gt(0)&q.revenue.gt(0)&q.prior_balance_total_assets.gt(0))
        rec['customer_cash_accrual']=int(mask.sum())
        years={day.year-1,day.year-2,day.year-3}
        paid=actions[actions.cash_per_share.gt(0)&actions.pay_date.lt(day)
                     &actions.pay_date.dt.year.isin(years)
                     &actions.record_date.notna()&actions.record_date.lt(day)
                     &actions.ex_date.notna()&actions.ex_date.lt(day)]
        by_year={year:set(paid.loc[paid.pay_date.dt.year.eq(year),'ts_code']) for year in years}
        all_three=set.intersection(*by_year.values())
        rec['payment_season']=int(pool.loc[pool.close_price.gt(0),'ts_code'].isin(all_three).sum())
        season=set()
        for e in paid.itertuples():
            if study._next_anniversary(e.pay_date,day)<=day+pd.Timedelta(days=90):
                season.add(e.ts_code)
        rec['payment_season_nonzero']=int(pool.ts_code.isin(all_three & season).sum())
        q=nonfin
        mask=(q[['cip','prior63_balance_cip','fix_assets','prior63_balance_fix_assets',
                 'prior63_balance_total_assets']].notna().all(axis=1)
              &q.prior63_balance_visible.lt(day)&q.available_at.le(day)
              &q.prior63_balance_total_assets.gt(0))
        rec['construction_cowave']=int(mask.sum())
        positive=mask&(q.fix_assets-q.prior63_balance_fix_assets).gt(0)&(q.prior63_balance_cip-q.cip).gt(0)
        rec['construction_joint_positive']=int(positive.sum())
        rec['construction_positive_max_selectable']=int(q.loc[positive].groupby('industry').size().clip(upper=2).sum())
        mask=(q[['fin_n_cashflow_act','fin_c_pay_acq_const_fiolta',
                 'fin_c_prepay_amt_borr','fin_c_recp_borrow','prior_balance_total_assets']].notna().all(axis=1)
              &q.fin_available.le(day)&q.prior_balance_visible.lt(day)
              &q.prior_balance_total_assets.gt(0)
              &q.fin_c_pay_acq_const_fiolta.ge(0)&q.fin_c_prepay_amt_borr.ge(0)
              &q.fin_c_recp_borrow.ge(0))
        rec['listed_repayment_gap']=int(mask.sum())
        rows.append(rec)
    result={'kind':'final-input-source-masks','source_frame_sha256':study.FRAME_SHA,
            'paid_recomputed_on_final_frame':True,'event_ids_unique':True,
            'returns_observed':False,'targets_generated':False,'formations':rows,
            'minimums':{k:min(r[k] for r in rows) for k in rows[0] if k!='formation'},
            'active_minimums':{'conditional_joint_loss':min(r['conditional_joint_loss'] for r in rows[2:]),
                               'bond_negative_segments':min(r['bond_negative_segments'] for r in rows[2:])}}
    study.OUT.mkdir(parents=True,exist_ok=True)
    write_json(study.OUT/'source-audit-implementation.json',result)
    print(json.dumps({'minimums':result['minimums'],'active_minimums':result['active_minimums']},
                     ensure_ascii=False,indent=2))


if __name__=='__main__':main()
