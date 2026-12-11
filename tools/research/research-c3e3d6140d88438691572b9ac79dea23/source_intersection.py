"""No-rank capacity audit for proposed FIRE66 source/control intersections."""
from pathlib import Path
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-c3e3d6140d88438691572b9ac79dea23'
OUT = ROOT / 'artifacts/research-sessions' / RUN
PRIOR = ROOT / 'tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py'
spec = importlib.util.spec_from_file_location('fire65_shared_source', PRIOR)
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def cap(p):
    return int(p.groupby('industry').size().clip(upper=2).sum())


def event_codes(market, events, day, eligible):
    cal = market.calendar
    ev = events[events.ts_code.isin(eligible) & events.cash_per_share.gt(0) &
                events.record_date.notna() & events.ex_date.notna() &
                events.pay_date.notna() & events.record_date.le(events.ex_date) &
                events.ex_date.le(events.pay_date) & events.pay_date.lt(day) &
                events.pay_date.ge(day-pd.Timedelta(days=3*366))]
    split = events[events.share_ratio.ne(0) & events.ex_date.notna()]
    by_split = {c: g for c, g in split.groupby('ts_code')}
    codes = set()
    for code, group in ev.groupby('ts_code'):
        j = market.code_index.get(code)
        if j is None:
            continue
        count = 0
        for e in group.itertuples():
            i = market.day_index.get(e.ex_date)
            if i is None or i+20 >= len(cal) or cal[i+20] >= day:
                continue
            sh = by_split.get(code)
            if sh is not None and ((sh.ex_date.gt(e.ex_date)) & (sh.ex_date.le(cal[i+20]))).any():
                continue
            p0, p20 = market.arrays['close'][i,j], market.arrays['close'][i+20,j]
            if np.isfinite(p0) and np.isfinite(p20) and p0>0 and p20>0:
                count += 1
        if count>=2:
            codes.add(code)
    return codes


def main():
    a = FIRERound6(Context(source.f64.SNAPSHOTS, initial_cash=1e6))
    ev = source.actions(a.market)
    frame = source.source_frame(a, ev)
    grids, sampled = source.adjusted_prices(a)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    rows=[]
    for day in days:
        p=source.f64._common_pool(frame,day)
        undated=ev[ev.share_ratio.ne(0) & ev.ex_date.isna() &
                   (ev.record_date.lt(day) | ev.pay_date.lt(day) |
                    ev.share_available_date.le(day))]
        today=ev[ev.share_ratio.ne(0) & ev.ex_date.eq(day)]
        p=p[~p.ts_code.isin(set(undated.ts_code)|set(today.ts_code))]
        p=p[p.close_price.gt(0) & p.close_price.mul(100).le(49000.)].copy()
        annual=source._annual_cash(p,day,ev)
        strict=annual[annual.close_price.mul(100).le(39000.)].copy()
        if len(sampled[sampled<=day])>=25:
            price25=source._price_grid(annual,day,grids,sampled,ev,split_only=True)
            price25=price25[price25.close_price.mul(100).le(39000.)].copy()
            source._price_grid(annual,day,grids,sampled,ev,split_only=False)
        else:
            price25=strict
        event=event_codes(a.market,ev,day,set(p.ts_code))
        event_pool=p[p.ts_code.isin(event)]
        if len(sampled[sampled<=day])>=25:
            event_pool=source._price_grid(event_pool,day,grids,sampled,ev,split_only=True)
        rows.append({'formation':str(day.date()),
                     'budget_cash_price_common':len(price25),
                     'budget_cash_price_capacity':cap(price25),
                     'cadence_pool':len(annual), 'cadence_capacity':cap(annual),
                     'event_recovery_price_pool':len(event_pool),
                     'event_recovery_capacity':cap(event_pool),
                     'initial_lot_39000_pool':len(strict),
                     'initial_lot_39000_capacity':cap(strict),
                     'warmup':len(sampled[sampled<=day])<25})
        print(day.date(),len(price25),len(annual),len(event_pool),flush=True)
    data={'schema':'fire66_source_intersection_v1','run_id':RUN,
          'rows':rows,'returns_observed':False,'targets_generated':False,
          'source':'FIRE65 SHA-frozen source adapters on formation-visible statement and paid actions, native price grid and raw daily close; conservative same-day/undated split exclusion.',
          'bounds':'Strict common input counts, no ranking/target/fill/power. Current vendor action vintage does not certify first PIT; initial close lot cap does not guarantee later execution.'}
    path=OUT/'source-intersection-v1.json'
    assert not path.exists()
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)


if __name__=='__main__':
    main()
