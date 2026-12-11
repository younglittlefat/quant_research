"""FIRE66 revised source audit: full years and uncontaminated past price episodes."""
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
spec = importlib.util.spec_from_file_location('fire65_event_v2_source', PRIOR)
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)

def main():
    adapter = FIRERound6(Context(source.f64.SNAPSHOTS, initial_cash=1e6))
    ev = source.actions(adapter.market)
    frame = source.source_frame(adapter, ev)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    cal = adapter.market.calendar
    pos = ev[ev.cash_per_share.gt(0) & ev.record_date.notna() & ev.ex_date.notna() &
             ev.pay_date.notna() & ev.record_date.le(ev.ex_date) & ev.ex_date.le(ev.pay_date)]
    by_code = {c:g for c,g in pos.groupby('ts_code')}
    by_action = {c:g for c,g in ev.groupby('ts_code')}
    rows = []
    for day in days:
        pool = source.f64._common_pool(frame, day)
        undated = ev[ev.share_ratio.ne(0) & ev.ex_date.isna() &
                     (ev.record_date.lt(day) | ev.pay_date.lt(day) | ev.share_available_date.le(day))]
        today = ev[ev.share_ratio.ne(0) & ev.ex_date.eq(day)]
        pool = pool[~pool.ts_code.isin(set(undated.ts_code) | set(today.ts_code))]
        pool = pool[pool.close_price.gt(0) & pool.close_price.mul(100).le(49000.)]
        years = (day.year-3, day.year-2, day.year-1)
        cadence = set(); recovery = set(); recovery_n = 0; tax_relevant = set()
        for code in pool.ts_code:
            g = by_code.get(code)
            if g is None: continue
            past = g[g.pay_date.lt(day)]
            # At most one distribution per pay day for the gap statistic.
            pay_days = pd.DatetimeIndex(sorted(past.pay_date.unique()))
            full = pay_days[pay_days.year.isin(years)]
            if all((full.year == year).any() for year in years) and len(pay_days) >= 3:
                cadence.add(code)
            if len(past) and past.ex_date.max() >= day - pd.DateOffset(years=1):
                tax_relevant.add(code)
            actions = by_action[code]
            count = 0
            for e in past.itertuples():
                if e.ex_date not in adapter.market.day_index: continue
                i = adapter.market.day_index[e.ex_date]
                if i+20 >= len(cal) or cal[i+20] >= day: continue
                # Same action row cannot contaminate itself; any other cash ex or
                # any split strictly inside this interval invalidates the episode.
                others = actions[actions.event_id.ne(e.event_id)]
                interval = others.ex_date.gt(e.ex_date) & others.ex_date.le(cal[i+20])
                if ((interval) & (others.cash_per_share.gt(0) | others.share_ratio.ne(0))).any():
                    continue
                j = adapter.market.code_index.get(code)
                if j is None: continue
                p0 = adapter.market.arrays['close'][i,j]
                p20 = adapter.market.arrays['close'][i+20,j]
                if np.isfinite(p0) and np.isfinite(p20) and p0>0 and p20>0:
                    count += 1
            if count >= 2:
                recovery.add(code); recovery_n += count
        rows.append({'formation':str(day.date()), 'pool':int(len(pool)),
                     'three_full_year_pay_issuers':len(cadence),
                     'two_uncontaminated_recovery_issuers':len(recovery),
                     'recovery_episodes':recovery_n,
                     'past_year_ex_cash_issuers':len(tax_relevant),
                     'cadence_industry_capacity':int(pool[pool.ts_code.isin(cadence)].groupby('industry').size().clip(upper=2).sum()),
                     'recovery_industry_capacity':int(pool[pool.ts_code.isin(recovery)].groupby('industry').size().clip(upper=2).sum())})
        print(day.date(),len(cadence),len(recovery),flush=True)
    result={'schema':'fire66_event_source_inventory_v2','run_id':RUN,'formations':rows,
            'returns_observed':False,'targets_generated':False,
            'correction':'v1 split check compared existence on separate rows; v2 checks one row inside interval and also excludes other cash ex dates. v2 cadence requires payment in each of three full calendar years, collapsing pay dates.',
            'tax_scope':'past-year ex-cash issuers are only source possibility, not an actual tax-lot or account-intervention count; FIFO acquisitions and forced sales require account audit.',
            'scope':'source only; current vendor action revisions are not certified first-publication PIT.'}
    path=OUT/'event-inventory-v2.json'
    assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)

if __name__=='__main__': main()
