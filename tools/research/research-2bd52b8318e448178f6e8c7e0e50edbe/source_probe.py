"""FIRE64 source-only screening; no target rankings or account returns."""
from __future__ import annotations

from pathlib import Path
import importlib.util
import json
import hashlib
import numpy as np
import pandas as pd

from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-2bd52b8318e448178f6e8c7e0e50edbe"
OUT = ROOT / "artifacts/research-sessions" / RUN
OLD = ROOT / "tools/research/research-dd28aba637c04ff3916e44ec7d44b92c/study.py"
spec = importlib.util.spec_from_file_location("fire63_source64", OLD)
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
CURRENT = ROOT / "tools/research" / RUN / "study.py"
current_spec = importlib.util.spec_from_file_location("fire64_executable_source", CURRENT)
current = importlib.util.module_from_spec(current_spec)
current_spec.loader.exec_module(current)


def main() -> None:
    a = FIRERound6(Context(old.SNAPSHOTS, initial_cash=1e6))
    actions = old._actions(a.market)
    # Reuse the exact native-settlement correction applied by the executable
    # study, rather than trusting a precomputed paid-cash column in the frame.
    frame = current._feature_frame(a, actions)
    raw=a.context.snapshot("stocks").table("formation_features")
    raw=raw[["ts_code","formation_date","adjusted_close"]].copy()
    raw.formation_date=pd.to_datetime(raw.formation_date)
    adjusted=raw.pivot(index="formation_date",columns="ts_code",values="adjusted_close")
    formation_days=pd.DatetimeIndex(sorted(adjusted.index))
    for field in ("formation_date", "end_date", "available_at", "fin_available",
                  "prior_fin_available", "prior_fin_fiscal_end", "prior_balance_visible",
                  "prior64_balance_visible", "prior64_balance_fiscal_end"):
        frame[field] = pd.to_datetime(frame[field], errors="coerce")
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    rows = []
    for day in days:
        pool = old._nonfinancial(old._common_pool(frame, day))
        current_year = (pool.end_date.dt.month.eq(12) & pool.end_date.dt.day.eq(31)
                & pool.available_at.le(day) & pool.fin_available.le(day)
                & pool.prior64_balance_visible.lt(day))
        prior_year = pool.end_date - pd.DateOffset(years=1)
        current_year &= pool.prior64_balance_fiscal_end.eq(prior_year)
        assets = pool.prior64_balance_total_assets.gt(0)
        financing = current_year & assets & pool[["fin_n_cashflow_act", "fin_c_pay_acq_const_fiolta",
                                          "fin_n_cash_flows_fnc_act", "fin_c_prepay_amt_borr",
                                          "fin_c_recp_borrow"]].notna().all(axis=1)
        financing &= pool[["fin_c_pay_acq_const_fiolta", "fin_c_prepay_amt_borr",
                           "fin_c_recp_borrow"]].ge(0).all(axis=1)
        investing = current_year & assets & pool[["fin_n_cashflow_act", "fin_c_pay_acq_const_fiolta",
                                         "fin_n_cashflow_inv_act"]].notna().all(axis=1)
        investing &= pool.fin_c_pay_acq_const_fiolta.ge(0)
        prior_cash = pool.prior_fin_fiscal_end.eq(prior_year) & pool.prior_fin_available.lt(day)
        receipts = current_year & prior_cash & assets & pool[["fin_c_fr_sale_sg", "prior_fin_c_fr_sale_sg",
                                         "accounts_receiv", "prior64_balance_accounts_receiv"]].notna().all(axis=1)
        receipts &= pool.fin_c_fr_sale_sg.gt(0) & pool.prior_fin_c_fr_sale_sg.gt(0)
        event_pool = current._record_share_pool(pool, day, a.market, actions)
        paid_anchor = int(event_pool[["candidate_raw", "control_raw", "parent_raw"]].notna().all(axis=1).sum())
        def capacity(group):
            return int(group.groupby("industry").ts_code.size().clip(upper=2).sum())
        capacities={"financing_capacity":capacity(pool[financing]),
                    "investing_capacity":capacity(pool[investing]),
                    "receipts_capacity":capacity(pool[receipts]),
                    "event_capacity":capacity(event_pool[event_pool.candidate_raw.notna()])}
        if day>=pd.Timestamp("2022-07-06"):
            defense=current._priced_pool(current._common_pool(frame,day),day,adjusted,
                                         formation_days,a.market,actions)
            dates=formation_days[formation_days<=day][-25:]
            bond_negative=int((current._bond_log_grid(a.market,actions,dates)<0).sum())
            defense_names=int(len(defense))
            defense_capacity=capacity(defense)
        else:
            bond_negative=None;defense_names=None;defense_capacity=None
        same_day_ex = int(pool.ts_code.isin(set(actions.loc[
            actions.ex_date.eq(day)&(actions.cash_per_share.gt(0)|actions.share_ratio.ne(0)),"ts_code"])).sum())
        rows.append({"formation": str(day.date()), "common_nonfinancial_pool": int(len(pool)),
                     "financing_joint": int(financing.sum()), "investing_joint": int(investing.sum()),
                     "receipts_credit_joint": int(receipts.sum()),
                     "event_record_anchor": paid_anchor, "same_day_ex_excluded": same_day_ex,
                     "defense_names":defense_names,"defense_capacity":defense_capacity,
                     "bond_negative_segments":bond_negative,**capacities})
        print(rows[-1], flush=True)
    result = {"returns_observed": False, "targets_generated": False,
              "source_frame_sha256": old.FRAME_SHA,
              "executable_study_sha256": hashlib.sha256(CURRENT.read_bytes()).hexdigest(),
              "event_anchor_order":"latest record_date,event_id among fully paid cash events",
              "formation_day_ex":"cash/share ex-date equal formation excluded for all four event roles",
              "units": "statement CNY, native cash CNY per record share, prices CNY per share",
              "vintage": "current revised vendor history; original first-PIT unavailable",
              "formations": rows,
              "minimums": {key:min(row[key] for row in rows if row[key] is not None)
                           for key in rows[0] if key != "formation"},
              "native_event_count": len(actions), "native_event_unique": bool(actions.event_id.is_unique)}
    write_json(OUT / "source-audit-final-inputs-v4.json", result)
    print(json.dumps(result["minimums"], ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
