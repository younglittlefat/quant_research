"""Pretarget event lag and economic-unit diagnostic for FIRE67 directions 02/05."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from source_inventory import ROOT, RUN, OUT, prior
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6


def main():
    a = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    events = prior.actions(a.market)
    frame = prior.source_frame(a, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    valid = events[events.cash_per_share.gt(0) & events.record_date.notna() &
                   events.ex_date.notna() & events.pay_date.notna() &
                   events.record_date.le(events.ex_date) & events.ex_date.le(events.pay_date)]
    by_code = {code: group for code, group in valid.groupby("ts_code", sort=False)}
    rows = []
    for day in days:
        p = prior._base_pool(frame, day, events, lot_cap=43000.)
        year_set = {day.year - 3, day.year - 2, day.year - 1}
        all_lags = []
        entries = []
        for code in p.ts_code:
            group = by_code.get(code)
            if group is None:
                continue
            ev = group[group.pay_date.lt(day) & group.pay_date.dt.year.isin(year_set)]
            if len(ev) < 3 or set(ev.pay_date.dt.year) != year_set:
                continue
            lags = (ev.pay_date - ev.ex_date).dt.days.to_numpy(dtype=float)
            med = float(np.median(lags)); mad = float(np.median(np.abs(lags - med)))
            entries.append((code, len(lags), med, mad, float(np.mean(lags)), int(len(np.unique(lags)))))
            all_lags.extend(lags.tolist())
        frame_lag = pd.DataFrame(entries, columns=("code", "events", "median", "mad", "mean", "unique"))
        if frame_lag.empty:
            row = {"formation": str(day.date()), "eligible_issuers": 0}
        else:
            row = {"formation": str(day.date()), "eligible_issuers": len(frame_lag),
                   "events_min_median_max": [int(frame_lag.events.min()), float(frame_lag.events.median()), int(frame_lag.events.max())],
                   "ex_to_pay_days_median": float(np.median(all_lags)),
                   "ex_to_pay_days_p90": float(np.percentile(all_lags, 90)),
                   "same_ex_pay_fraction": float(np.mean(np.asarray(all_lags) == 0)),
                   "mad_zero_fraction": float(np.mean(frame_lag.mad == 0)),
                   "mad_unique_values": int(frame_lag.mad.nunique()),
                   "all_event_lag_unique_values": int(len(np.unique(all_lags))),
                   "mean_lag_unique_values": int(frame_lag['mean'].nunique()),
                   "top10_overlap_stable_vs_short_mean": int(len(set(frame_lag.sort_values(["mad", "code"]).head(10).code) &
                                                           set(frame_lag.sort_values(["mean", "code"]).head(10).code)))}
        rows.append(row)
        print(row, flush=True)
    result = {"schema": "fire67_pretarget_event_variability_v1", "run_id": RUN,
              "rows": rows, "returns_observed": False, "targets_generated": False,
              "note": "Eligibility uses only completed positive cash events with record<=ex<=pay<formation and three complete pay years. This is source diagnostic, not a portfolio target or payoff claim."}
    path = OUT / "event-variability-v1.json"
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("wrote", path, flush=True)


if __name__ == "__main__":
    main()
