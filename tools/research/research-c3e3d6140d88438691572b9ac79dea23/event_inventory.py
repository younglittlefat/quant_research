"""FIRE66 event age and post-ex source availability, without ranking or targets."""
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
spec = importlib.util.spec_from_file_location('fire65_event_source', PRIOR)
source = importlib.util.module_from_spec(spec)
spec.loader.exec_module(source)


def main():
    a = FIRERound6(Context(source.f64.SNAPSHOTS, initial_cash=1e6))
    ev = source.actions(a.market)
    f = source.source_frame(a, ev)
    days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    cal = a.market.calendar
    positive = ev[ev.cash_per_share.gt(0) & ev.record_date.notna() &
                  ev.ex_date.notna() & ev.pay_date.notna() &
                  ev.record_date.le(ev.ex_date) & ev.ex_date.le(ev.pay_date)]
    by_code = {c: g.sort_values('pay_date') for c, g in positive.groupby('ts_code')}
    split = ev[ev.share_ratio.ne(0) & ev.ex_date.notna()]
    by_split = {c: g for c, g in split.groupby('ts_code')}
    rows = []
    for day in days:
        pool = source.f64._common_pool(f, day)
        undated = ev[ev.share_ratio.ne(0) & ev.ex_date.isna() &
                     (ev.record_date.lt(day) | ev.pay_date.lt(day) |
                      ev.share_available_date.le(day))]
        today = ev[ev.share_ratio.ne(0) & ev.ex_date.eq(day)]
        pool = pool[~pool.ts_code.isin(set(undated.ts_code) | set(today.ts_code))]
        pool = pool[pool.close_price.gt(0) & pool.close_price.mul(100).le(49000.)]
        cadence_codes = set()
        recovery_codes = set()
        recovery_events = 0
        for code in pool.ts_code:
            g = by_code.get(code)
            if g is None:
                continue
            past = g[g.pay_date.lt(day) & g.pay_date.ge(day-pd.Timedelta(days=3*366))]
            if len(past) >= 3 and past.pay_date.dt.year.nunique() >= 3:
                cadence_codes.add(code)
            valid_recovery = 0
            for e in past.itertuples():
                if e.ex_date not in a.market.day_index:
                    continue
                i = a.market.day_index[e.ex_date]
                if i+20 >= len(cal) or cal[i+20] >= day:
                    continue
                splits = by_split.get(code)
                if splits is not None and splits.ex_date.gt(e.ex_date).any() and splits.ex_date.le(cal[i+20]).any():
                    continue
                j = a.market.code_index.get(code)
                if j is None:
                    continue
                p0 = a.market.arrays['close'][i, j]
                p20 = a.market.arrays['close'][i+20, j]
                if np.isfinite(p0) and np.isfinite(p20) and p0 > 0 and p20 > 0:
                    valid_recovery += 1
            if valid_recovery >= 2:
                recovery_codes.add(code)
                recovery_events += valid_recovery
        rows.append({'formation': str(day.date()), 'pool': int(len(pool)),
                     'three_payment_cadence_issuers': len(cadence_codes),
                     'two_recovery_episode_issuers': len(recovery_codes),
                     'recovery_episodes_among_two_episode_issuers': recovery_events,
                     'cadence_industry_capacity': int(pool[pool.ts_code.isin(cadence_codes)].groupby('industry').size().clip(upper=2).sum()),
                     'recovery_industry_capacity': int(pool[pool.ts_code.isin(recovery_codes)].groupby('industry').size().clip(upper=2).sum())})
        print(day.date(), len(cadence_codes), len(recovery_codes), flush=True)
    result = {'schema': 'fire66_event_source_inventory_v1', 'run_id': RUN,
              'formations': rows, 'returns_observed': False, 'targets_generated': False,
              'event_count': int(len(ev)),
              'cadence': 'Past settled cash only, record/ex/pay dates valid and prior to formation. At least three events in three prior years; source count does not validate a forecast.',
              'recovery': 'Twenty native trading-session raw-close interval begins on historical ex-date, ends before formation, excludes intervening share splits; source count only. Current vendor revision cannot certify first-release PIT.',
              'scope': 'No candidate score, target, account result, or benefit calculation.'}
    path = OUT / 'event-inventory-v1.json'
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    print(path, flush=True)


if __name__ == '__main__':
    main()
