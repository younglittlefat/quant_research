"""FIRE66 source-only opening-gap quote coverage, without scores or targets."""
from pathlib import Path
import importlib.util
import json
import numpy as np
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3e3d6140d88438691572b9ac79dea23'
OUT=ROOT/'artifacts/research-sessions'/RUN
PRIOR=ROOT/'tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py'
spec=importlib.util.spec_from_file_location('fire65_open_pair_source',PRIOR)
source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)

def main():
    adapter=FIRERound6(Context(source.f64.SNAPSHOTS,initial_cash=1e6))
    market=adapter.market; ev=source.actions(market)
    frame=source.source_frame(adapter,ev)
    days=pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days=days[(days>='2022-01-04')&(days<='2025-12-31')][::12]
    exclusions={(pd.Timestamp(r.ex_date),r.ts_code) for r in ev.itertuples() if pd.notna(r.ex_date)
                and (r.cash_per_share>0 or r.share_ratio!=0)}
    rows=[]
    for day in days:
        pool=source.f64._common_pool(frame,day)
        undated=ev[ev.share_ratio.ne(0)&ev.ex_date.isna()&
                   (ev.record_date.lt(day)|ev.pay_date.lt(day)|ev.share_available_date.le(day))]
        today=ev[ev.share_ratio.ne(0)&ev.ex_date.eq(day)]
        pool=pool[~pool.ts_code.isin(set(undated.ts_code)|set(today.ts_code))]
        pool=pool[pool.close_price.gt(0)&pool.close_price.mul(100).le(49000.)]
        end=market.day_index[day]
        idx=np.arange(max(1,end-59),end+1)
        eligible=[]
        count_values=[]
        for r in pool.itertuples():
            code=r.ts_code; j=market.code_index.get(code)
            if j is None: continue
            current_open=market.arrays['open'][idx,j]
            current_close=market.arrays['close'][idx,j]
            previous_open=market.arrays['open'][idx-1,j]
            previous_close=market.arrays['close'][idx-1,j]
            current_volume=market.arrays['volume'][idx,j]
            previous_volume=market.arrays['volume'][idx-1,j]
            valid=(np.isfinite(current_open)&np.isfinite(current_close)&
                   np.isfinite(previous_open)&np.isfinite(previous_close)&
                   np.isfinite(current_volume)&np.isfinite(previous_volume)&
                   (current_open>0)&(current_close>0)&(previous_open>0)&
                   (previous_close>0)&(current_volume>0)&(previous_volume>0))
            valid &= np.array([(market.calendar[i],code) not in market.suspensions and
                               (market.calendar[i-1],code) not in market.suspensions and
                               (market.calendar[i],code) not in exclusions for i in idx],dtype=bool)
            n=int(valid.sum());count_values.append(n)
            if n>=45: eligible.append(code)
        ep=pool[pool.ts_code.isin(eligible)]
        rows.append({'formation':str(day.date()),'formation_included':True,
                     'window_sessions':int(len(idx)),'source_pool':int(len(pool)),
                     'at_least_45_pairs':len(eligible),
                     'industry_capacity':int(ep.groupby('industry').size().clip(upper=2).sum()),
                     'min_valid_pairs':min(count_values) if count_values else 0,
                     'max_valid_pairs':max(count_values) if count_values else 0})
        print(day.date(),len(idx),len(eligible),flush=True)
    result={'schema':'fire66_open_pair_inventory_v1','run_id':RUN,'formations':rows,
            'returns_observed':False,'scores_generated':False,'targets_generated':False,
            'scope':'Only quote coverage and trade-volume/suspension/action-clock legality. Opening and intraday scores are not computed. Calendar formation day included at 23:59; prior close needed. Current vendor prices are not certified PIT.'}
    path=OUT/'open-pair-inventory-v1.json';assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)

if __name__=='__main__':main()
