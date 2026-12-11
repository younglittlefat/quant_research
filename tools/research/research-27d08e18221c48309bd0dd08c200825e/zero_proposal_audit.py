"""Read-only annual zero-proposal event count before deciding a strategy."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import Snapshot, write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-27d08e18221c48309bd0dd08c200825e"
OUT = ROOT / "artifacts/research-sessions" / RUN / "zero-proposal-audit.json"
SOURCE = Path("D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks")


def main():
    snapshot = Snapshot(SOURCE)
    rows = snapshot.table("dividend").copy()
    frame = snapshot.table("formation_features")[["formation_date", "ts_code"]].copy()
    for col in ("ann_date", "end_date"):
        rows[col] = pd.to_datetime(rows[col], format="%Y%m%d", errors="coerce")
    rows.cash_div_tax = pd.to_numeric(rows.cash_div_tax, errors="coerce")
    first = rows[rows.div_proc.eq("预案") & rows.ann_date.notna() & rows.end_date.notna()].copy()
    first = first.sort_values(["ts_code", "end_date", "ann_date"], kind="stable")
    first = first.drop_duplicates(["ts_code", "end_date"], keep="first")
    annual = first[first.end_date.dt.month.eq(12) & first.end_date.dt.day.eq(31)].copy()
    prior = annual[["ts_code", "end_date", "ann_date", "cash_div_tax"]].copy()
    prior.end_date += pd.DateOffset(years=1)
    prior = prior.rename(columns={"ann_date": "prior_ann_date", "cash_div_tax": "prior_cash"})
    paired = annual.merge(prior, on=["ts_code", "end_date"], how="left", validate="one_to_one")
    paired["event"] = paired.cash_div_tax.eq(0) & paired.prior_cash.gt(0) & paired.prior_ann_date.lt(paired.ann_date)
    days = pd.DatetimeIndex(sorted(pd.to_datetime(frame.formation_date).unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    coverage = []
    for day in days:
        codes = set(frame.loc[pd.to_datetime(frame.formation_date).eq(day), "ts_code"])
        prior180 = paired[paired.event & paired.ann_date.between(day-pd.Timedelta(days=180), day-pd.Timedelta(days=1))]
        known = paired[paired.ann_date.lt(day) & (day-paired.end_date).dt.days.between(0, 550)]
        known = known.sort_values(["ts_code", "end_date", "ann_date"], kind="stable").drop_duplicates("ts_code", keep="last")
        coverage.append({"formation_date": str(day.date()), "issuer_count": len(codes),
                         "new_annual_zero_after_positive": len(codes & set(prior180.ts_code)),
                         "latest_annual_zero_after_positive": len(codes & set(known.loc[known.event, "ts_code"]))})
    result = {"source_identity": snapshot.identity, "definition": "First proposal-stage annual fiscal cash_div_tax == 0 following immediately prior annual first proposal > 0, both individually dated before formation; zero is explicit, not missing. The new-event count uses prior 180 days; the persistent-state count uses latest visible fiscal period within 550 days. No later implementation/status filter.",
              "annual_first_proposal_rows": len(annual), "paired_zero_events": int(paired.event.sum()),
              "formation_coverage": coverage, "returns_observed": False, "targets_generated": False}
    write_json(OUT, result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
