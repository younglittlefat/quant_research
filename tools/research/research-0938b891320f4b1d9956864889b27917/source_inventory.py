"""FIRE67 pretarget source inventory. No targets or account returns are read."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-0938b891320f4b1d9956864889b27917"
OUT = ROOT / "artifacts/research-sessions" / RUN
PRIOR = ROOT / "tools/research/research-c3e3d6140d88438691572b9ac79dea23/policy.py"
spec = importlib.util.spec_from_file_location("fire66_source_for_fire67_inventory", PRIOR)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def quote_window(market, code, indices, exclusions):
    j = market.code_index.get(code)
    if j is None:
        return None
    op = market.arrays["open"][indices, j]
    cl = market.arrays["close"][indices, j]
    pc = market.arrays["close"][indices - 1, j]
    vo = market.arrays["volume"][indices, j]
    pv = market.arrays["volume"][indices - 1, j]
    ok = (np.isfinite(op) & np.isfinite(cl) & np.isfinite(pc) &
          np.isfinite(vo) & np.isfinite(pv) & (op > 0) & (cl > 0) &
          (pc > 0) & (vo > 0) & (pv > 0))
    ok &= np.array([(market.calendar[i], code) not in market.suspensions and
                    (market.calendar[i-1], code) not in market.suspensions and
                    (market.calendar[i], code) not in exclusions for i in indices], dtype=bool)
    return np.log(op[ok] / pc[ok]), np.log(cl[ok] / op[ok]), np.log(cl[ok] / pc[ok]), indices[ok]


def event_counts(market, events, code, day):
    years = {day.year - 3, day.year - 2, day.year - 1}
    ev = events[(events.ts_code == code) & events.cash_per_share.gt(0) &
                events.record_date.notna() & events.ex_date.notna() &
                events.pay_date.notna() & events.pay_date.lt(day) &
                events.record_date.le(events.ex_date) & events.ex_date.le(events.pay_date) &
                events.pay_date.dt.year.isin(years)].copy()
    by_year = set(ev.pay_date.dt.year)
    eligible_lags = [float((e.pay_date - e.ex_date).days) for e in ev.itertuples()
                     if (e.pay_date - e.ex_date).days >= 0]
    clean_payoff = 0
    actions = events[events.ts_code == code]
    for e in ev.itertuples():
        ex_i = market.day_index.get(e.ex_date)
        if ex_i is None or ex_i < 1:
            continue
        between = actions[(actions.ex_date.gt(e.ex_date)) &
                          (actions.ex_date.le(e.pay_date)) &
                          (actions.cash_per_share.gt(0) | actions.share_ratio.ne(0))]
        if not between.empty:
            continue
        pay_indices = np.flatnonzero(market.calendar <= e.pay_date)
        if len(pay_indices) == 0:
            continue
        pay_i = int(pay_indices[-1])
        if pay_i < ex_i:
            continue
        j = market.code_index.get(code)
        if j is None:
            continue
        vals = market.arrays["close"][[ex_i - 1, pay_i], j]
        if not (np.isfinite(vals).all() and (vals > 0).all()):
            continue
        if any((market.calendar[k], code) in market.suspensions for k in (ex_i - 1, pay_i)):
            continue
        clean_payoff += 1
    return len(eligible_lags), len(by_year), clean_payoff


def main():
    a = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    market = a.market
    events = prior.actions(market)
    frame = prior.source_frame(a, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    assert len(days) == 17
    exclusions = {(pd.Timestamp(e.ex_date), e.ts_code) for e in events.itertuples()
                  if pd.notna(e.ex_date) and (e.cash_per_share > 0 or e.share_ratio != 0)}
    rows = []
    for day in days:
        p = prior._base_pool(frame, day, events, lot_cap=43000.)
        end = market.day_index[day]
        gap_indices = np.arange(end - 59, end + 1)
        month_indices = np.arange(end - 239, end + 1)
        counts = {k: [] for k in ("gap_repair", "payoff", "peer_tail", "month_start", "pay_lag")}
        for code in p.ts_code:
            gap = quote_window(market, code, gap_indices, exclusions)
            if gap is not None:
                g, h, d, valid = gap
                if len(valid) >= 45 and int((g < 0).sum()) >= 8:
                    counts["gap_repair"].append(code)
            ev_n, ev_years, payoff_n = event_counts(market, events, code, day)
            if payoff_n >= 2:
                counts["payoff"].append(code)
            if ev_n >= 3 and ev_years == 3:
                counts["pay_lag"].append(code)
            tail = quote_window(market, code, month_indices, exclusions)
            if tail is not None:
                g, h, d, valid = tail
                if len(valid) >= 180:
                    counts["peer_tail"].append(code)
                month_starts = {market.calendar[i] for i in month_indices
                                if i == 0 or market.calendar[i-1].month != market.calendar[i].month}
                start_idx = [n for n, i in enumerate(valid) if market.calendar[i] in month_starts]
                if len(valid) >= 180 and len(start_idx) >= 9:
                    counts["month_start"].append(code)
        entry = {"formation": str(day.date()), "base_pool": int(len(p)), "by_direction": {}}
        for key, names in counts.items():
            q = p[p.ts_code.isin(names)]
            entry["by_direction"][key] = {"stocks": int(len(q)),
                "industry_capacity_at_two_each": int(q.groupby("industry").size().clip(upper=2).sum())}
        rows.append(entry)
        print(entry, flush=True)
    summary = {key: {"min_stocks": min(x["by_direction"][key]["stocks"] for x in rows),
                     "min_industry_capacity": min(x["by_direction"][key]["industry_capacity_at_two_each"] for x in rows)}
               for key in rows[0]["by_direction"]}
    result = {"schema": "fire67_source_inventory_v1", "run_id": RUN,
              "upstream_policy_sha256": hashlib.sha256(PRIOR.read_bytes()).hexdigest(),
              "formation_count": len(days), "rows": rows, "summary": summary,
              "returns_observed": False, "targets_generated": False,
              "scope": "Source eligibility only. Historical feature prices inspected; no candidate account returns.",
              "limitation": "Vendor revision is not certified first-publication PIT; observed past pay dates do not establish future announced pay dates."}
    path = OUT / "source-inventory-v1.json"
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("wrote", path, flush=True)


if __name__ == "__main__":
    main()
