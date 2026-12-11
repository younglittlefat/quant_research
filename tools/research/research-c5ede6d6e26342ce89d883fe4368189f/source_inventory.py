"""FIRE68 pretarget inventory; reads source fields only, never targets or accounts."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-c5ede6d6e26342ce89d883fe4368189f"
OUT = ROOT / "artifacts/research-sessions" / RUN
PRIOR = ROOT / "tools/research/research-0938b891320f4b1d9956864889b27917/policy.py"
spec = importlib.util.spec_from_file_location("fire67_source_for_fire68", PRIOR)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def main():
    adapter = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    events = prior.actions(adapter.market)
    frame = prior.source_frame(adapter, events)
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    assert len(days) == 17
    fields = [
        "paid_yield_1y", "cashflow_visible", "p_cash_visible",
        "prior_p_cash_visible", "available_at", "end_date",
        "p_cash_c_fr_sale_sg", "prior_p_cash_c_fr_sale_sg",
        "accounts_receiv", "inventories", "n_cashflow_act",
        "n_cashflow_inv_act", "n_cashflow_fin_act", "c_pay_acq_const_fiolta",
        "total_assets", "total_liab", "monetary_cap", "close_price",
    ]
    rows = []
    for day in days:
        p = prior._base_pool(frame, day, events)
        actual = {k: int(p[k].notna().sum()) if k in p else None for k in fields}
        e = events[(events.pay_date.lt(day)) & events.cash_per_share.gt(0)]
        by_cash = e.groupby("ts_code").size()
        paid = p.ts_code.map(by_cash).fillna(0)
        rows.append({"formation": str(day.date()), "base_pool": len(p),
                     "base_capacity_two_per_industry": int(p.groupby("industry").size().clip(upper=2).sum()),
                     "field_nonnull": actual, "positive_paid_event_stock_count": int((paid > 0).sum())})
        print(rows[-1], flush=True)
    result = {"schema": "fire68_source_inventory_v1", "run_id": RUN,
              "returns_observed": False, "targets_generated": False,
              "formation_count": len(days), "frame_columns": list(frame.columns),
              "rows": rows,
              "limitations": ["A nonnull field is not a legal joint pool or certified first-publication PIT.",
                              "Actual lookback, disclosure age, units and 100-share execution need direction-specific audits."]}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "source-inventory-v1.json"
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf8")
    print(path, flush=True)


if __name__ == "__main__":
    main()
