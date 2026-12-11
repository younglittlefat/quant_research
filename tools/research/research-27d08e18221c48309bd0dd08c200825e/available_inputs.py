"""FIRE61 read-only input coverage check before target generation."""
from pathlib import Path
import importlib.util
import json

import numpy as np
import pandas as pd

from quant_research.adapters.storage import write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-27d08e18221c48309bd0dd08c200825e"
OUT = ROOT / "artifacts/research-sessions" / RUN / "available-inputs.json"
F55 = ROOT / "tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py"


def main():
    spec = importlib.util.spec_from_file_location("fire55_source_only", F55)
    old = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(old)
    adapter = old.FIRERound6(old.Context(old.SNAPSHOTS, initial_cash=1e6))
    frame = old.features(adapter)
    dates = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    dates = dates[(dates >= "2022-01-04") & (dates <= "2025-12-31")][::12]
    selected = frame[frame.formation_date.isin(dates)].copy()
    valid = (selected.available_at.le(selected.formation_date) &
             (selected.formation_date - selected.end_date).dt.days.between(0, 550) &
             selected.circ_mv.gt(0) & selected.adv20.gt(1e7) &
             selected[["beta120", "vol120"]].notna().all(axis=1))
    counts = []
    for day, group in selected.groupby("formation_date"):
        ok = valid.loc[group.index]
        counts.append({"date": str(pd.Timestamp(day).date()), "legal_liquid": int(ok.sum()),
                       "paid_1y_positive": int((ok & group.paid_yield_1y.gt(0)).sum()),
                       "paid_two_year_positive": int((ok & group.paid_cash_prior_1y.gt(0) & group.paid_cash_1y.gt(0)).sum()),
                       "price_momentum": int((ok & group.momentum.notna()).sum())})
    bond = []
    for day in dates:
        window = adapter.market.calendar[adapter.market.calendar <= day][-61:]
        rec = {"date": str(day.date()), "sessions": len(window)}
        for code in old.BONDS:
            prices = np.array([adapter.market.quote(t, code)["close"] for t in window], dtype=float)
            rec[code] = {"positive_finite_closes": int((np.isfinite(prices) & (prices > 0)).sum()),
                         "minimum_close": float(np.nanmin(prices)), "maximum_close": float(np.nanmax(prices))}
        bond.append(rec)
    actions = pd.DataFrame(adapter.market.actions).drop_duplicates("event_id")
    bond_actions = actions[actions.ts_code.isin(old.BONDS)]
    result = {"source_identity": adapter.sources, "formation_count": len(dates),
              "formation_coverage": counts, "bond_windows": bond,
              "bond_action_counts": bond_actions.groupby("ts_code").size().to_dict(),
              "bond_payment_dates": {code: [str(x) for x in bond_actions.loc[bond_actions.ts_code.eq(code), "pay_date"]]
                                      for code in old.BONDS},
              "payment_unit": "normalized cash_per_share is CNY per entitlement share; F55 history adjusts only share issues already available before formation",
              "returns_observed": False, "targets_generated": False}
    write_json(OUT, result)
    print(json.dumps({"formation_count": len(dates),
                      "min_legal_liquid": min(x["legal_liquid"] for x in counts),
                      "min_paid_positive": min(x["paid_1y_positive"] for x in counts),
                      "min_paid_two_year": min(x["paid_two_year_positive"] for x in counts),
                      "bond_action_counts": result["bond_action_counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
