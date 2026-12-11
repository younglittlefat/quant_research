"""FIRE66-03 exact source intersection: full years, clean pre/post 20-day episodes."""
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
spec=importlib.util.spec_from_file_location('fire65_event_v3_source',PRIOR)
source=importlib.util.module_from_spec(spec);spec.loader.exec_module(source)

def main():
    adapter=FIRERound6(Context(source.f64.SNAPSHOTS,initial_cash=1e6))
    market=adapter.market; ev=source.actions(market)
    frame=source.source_frame(adapter,ev)
    dates=pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    dates=dates[(dates>='2022-01-04')&(dates<='2025-12-31')][::12]
    positive=ev[ev.cash_per_share.gt(0)&ev.record_date.notna()&ev.ex_date.notna()&
                ev.pay_date.notna()&ev.record_date.le(ev.ex_date)&ev.ex_date.le(ev.pay_date)]
    by_code={c:g for c,g in positive.groupby('ts_code')}
    by_action={c:g for c,g in ev.groupby('ts_code')}
    rows=[]
    for day in dates:
        pool=source.f64._common_pool(frame,day)
        undated=ev[ev.share_ratio.ne(0)&ev.ex_date.isna()&
                   (ev.record_date.lt(day)|ev.pay_date.lt(day)|ev.share_available_date.le(day))]
        today=ev[ev.share_ratio.ne(0)&ev.ex_date.eq(day)]
        pool=pool[~pool.ts_code.isin(set(undated.ts_code)|set(today.ts_code))]
        pool=pool[pool.close_price.gt(0)&pool.close_price.mul(100).le(49000.)]
        years=(day.year-3,day.year-2,day.year-1)
        chosen=set();episodes=0
        for code in pool.ts_code:
            group=by_code.get(code)
            if group is None:continue
            group=group[group.pay_date.lt(day)&group.pay_date.dt.year.isin(years)]
            actions=by_action[code]
            n=0
            for e in group.itertuples():
                i=market.day_index.get(e.ex_date)
                # Pre interval [ex-21,ex-1] and post [ex,ex+20], both 20 returns.
                if i is None or i<21 or i+20>=len(market.calendar):continue
                if market.calendar[i+20]>=day:continue
                lo=market.calendar[i-21];before=market.calendar[i-1];after=market.calendar[i+20]
                # Eliminate any other positive cash or split ex action in both price intervals.
                other=actions[actions.event_id.ne(e.event_id)]
                contaminated=(other.ex_date.gt(lo)&other.ex_date.le(after)&
                              (other.cash_per_share.gt(0)|other.share_ratio.ne(0))).any()
                if contaminated:continue
                j=market.code_index.get(code)
                if j is None:continue
                prices=market.arrays['close'][[i-21,i-1,i,i+20],j]
                if not (np.isfinite(prices).all() and (prices>0).all()):continue
                n+=1
            if n>=2:chosen.add(code);episodes+=n
        selected=pool[pool.ts_code.isin(chosen)]
        rows.append({'formation':str(day.date()),'full_year_window':list(years),
                     'source_pool':int(len(pool)),'two_clean_pre_post_episodes_issuers':len(chosen),
                     'episodes':episodes,'industry_capacity':int(selected.groupby('industry').size().clip(upper=2).sum())})
        print(day.date(),len(chosen),episodes,flush=True)
    result={'schema':'fire66_event_source_inventory_v3','run_id':RUN,'formations':rows,
            'returns_observed':False,'targets_generated':False,
            'scope':'Counts only issuers with two historical settled positive-cash events in the preceding three full calendar years; pre ex 20-session and post ex 20-session endpoint raw quotes valid, no other economic ex action in either. Candidate/control/current price scores not computed. Current vendor action vintage not first-publication PIT.'}
    path=OUT/'event-inventory-v3.json';assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)

if __name__=='__main__':main()
