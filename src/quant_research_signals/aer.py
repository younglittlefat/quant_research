"""Two source-specific mechanisms composed with the same Base risk operators.

Source qualification stays explicit; neither source implies original-vintage PIT.
"""
import json
import numpy as np
import pandas as pd


def claims(values):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import risk_windows, base_overlay
    base, releases = values["base"], values["releases"]
    equity, bond = "513500.SH", "511260.SH"
    columns = ["initial_ma4_sa_current", "initial_ma4_sa_prior", "initial_ma4_sa_change"]
    require({equity, bond} <= set(base.columns), "predefined claims carrier absent")
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing,
            "release clock not unique/ordered")
    require(releases.release_date.is_unique, "duplicate release")
    roles = ("information", "fixed_us")
    outputs = {r: base.copy()*0. for r in roles}
    records, previous = [], None
    cutoffs = base.index+pd.Timedelta(hours=23, minutes=59)
    positions = releases.available_at.searchsorted(cutoffs, side="right")-1
    for i, (date, risk, seen) in enumerate(risk_windows(base, values["returns"], values["observed"])):
        b = base.loc[date].to_numpy(float)
        cutoff = cutoffs[i]
        visible = releases.iloc[[positions[i]]] if positions[i] >= 0 else releases.iloc[:0]
        row = {"formation_date": date, "source_changed": False, "warmup_base_fallback": False}
        ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
                 and not seen.isna().any().any() and bool(seen[[equity, bond]].all().all())
                 and len(visible) == 1 and np.isfinite(visible[columns].to_numpy(float)).all()
                 and visible.available_at.max() >= cutoff-pd.Timedelta(days=21))
        if not ready:
            for role in roles:
                outputs[role].loc[date] = b
            previous = None
            row["warmup_base_fallback"] = True
        else:
            source = visible.iloc[-1]
            change = float(source.initial_ma4_sa_change)
            selected = {"us_fraction": float(change < 0), "published_ma4_change_claims": change,
                        "reported_ma4_current_claims": float(source.initial_ma4_sa_current),
                        "reported_ma4_prior_claims": float(source.initial_ma4_sa_prior),
                        "source_available_at": source.available_at, "source_release_date": source.release_date,
                        "initial_week_end": source.initial_week_end, "source_sha256": source.source_sha256}
            row.update(selected)
            row["source_changed"] = previous != selected["source_sha256"]
            previous = selected["source_sha256"]
            row["source_age_days"] = (cutoff-selected["source_available_at"]).total_seconds()/86400
            allocations = {r: [(equity, p), (bond, 1.-p)] for r, p in
                           [("information", selected["us_fraction"]), ("fixed_us", .5)]}
            targets, facts = base_overlay(b, base.columns, risk.cov().to_numpy(), allocations)
            row.update(facts)
            for role in roles:
                outputs[role].loc[date] = targets[role]
        records.append(row)
    receipt = pd.DataFrame(records)
    return Calculation(outputs, base.index, {r: receipt.copy() for r in roles},
                       values.get("implementation", {}), {"scope": "conditional retained claims releases"})


def cash_eligible(rows, schedules, calendar, date):
    from quant_research_signals.model import require
    where = calendar.get_loc(date)
    if where+1 == len(calendar):
        return rows.iloc[:0].copy()
    entry = calendar[where+1]
    cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize("Asia/Shanghai")
    keep = []
    for index, row in rows.iterrows():
        require(row.schedule_id in schedules, "schedule missing")
        schedule = schedules[row.schedule_id]
        clock = pd.Timestamp(schedule["conditional_available_at"])
        require(clock.tzinfo is not None, "naive source clock")
        if clock > cutoff:
            continue
        require(row.share_unit_and_clock_ready and row.observed_quote, "unit or price not qualified")
        require(np.isfinite(row.cash_to_raw_close) and row.cash_to_raw_close > 0, "invalid declared cash ratio")
        require(all(pd.Timestamp(c["conditional_available_at"]) <= cutoff for c in json.loads(row.basis_clocks)), "future unit basis")
        if entry <= pd.Timestamp(schedule["record_date"]) and entry < pd.Timestamp(schedule["ex_date"]):
            keep.append(index)
    return rows.loc[keep]


def announced_cash(values):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import risk_windows, base_overlay
    base, active, schedules = values["base"], values["active"], values["schedules"]
    calendar = pd.DatetimeIndex(values["calendar"])
    require(calendar.is_unique and calendar.is_monotonic_increasing and base.index.isin(calendar).all(), "invalid calendar")
    require(not active.duplicated(["formation_date", "code", "schedule_id"]).any(), "duplicate active schedule")
    require(set(active.code) <= set(base.columns), "cash carrier absent")
    groups = {day: group for day, group in active.groupby("formation_date", sort=False)}
    roles = ("information", "equal_announced")
    outputs = {r: base.copy()*0. for r in roles}
    records = []
    for date, history, marks in risk_windows(base, values["returns"], values["observed"]):
        b = base.loc[date].to_numpy(float)
        rows = cash_eligible(groups.get(date, active.iloc[:0]), schedules, calendar, date)
        codes = sorted(set(rows.code))
        ready = len(history) == 63 and np.isfinite(history.to_numpy()).all() and marks.index.equals(history.index)
        ready = bool(ready and codes and not marks[codes].isna().any().any() and marks[codes].all().all())
        row = {"formation_date": date, "eligible_codes": json.dumps(codes),
               "eligible_schedule_ids": json.dumps(sorted(rows.schedule_id)), "eligible_count": len(codes),
               "risk_ready": ready, "base_fallback": not ready,
               "conditional_scope": "Retained schedules only; no active observation is not proof of no real event."}
        if not ready:
            for role in roles:
                outputs[role].loc[date] = b
        else:
            amounts = rows.groupby("code").cash_to_raw_close.sum().reindex(codes)
            require(np.isfinite(amounts.to_numpy()).all() and (amounts > 0).all(), "invalid cash basket")
            allocations = {"information": list((amounts/amounts.sum()).items()),
                           "equal_announced": list(pd.Series(1./len(codes), index=codes).items())}
            targets, facts = base_overlay(b, base.columns, history.cov().to_numpy(), allocations)
            row["base_exante_vol"] = facts.pop("base_exante_vol")
            row["declared_cash_ratios"] = json.dumps(amounts.to_dict(), sort_keys=True)
            row.update(facts)
            for role in roles:
                outputs[role].loc[date] = targets[role]
        records.append(row)
    receipt = pd.DataFrame(records)
    return Calculation(outputs, base.index, {r: receipt.copy() for r in roles},
                       values.get("implementation", {}), {"scope": "conditional retained announced schedules"})
