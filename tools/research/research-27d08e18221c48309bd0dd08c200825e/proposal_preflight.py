"""FIRE61 source/eligibility audit before targets or returns."""
from pathlib import Path
import importlib.util
import json

import pandas as pd

from quant_research.adapters.storage import Snapshot, write_json

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-27d08e18221c48309bd0dd08c200825e"
OUT = ROOT / "artifacts/research-sessions" / RUN / "proposal-preflight.json"
F55 = ROOT / "tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py"
SOURCE = Path("D:/bt_shared_data/quant_research/round5-fire-snapshots-v3/stocks")


def main():
    spec = importlib.util.spec_from_file_location("fire55_source_only", F55)
    f55 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(f55)
    a = f55.FIRERound6(f55.Context(f55.SNAPSHOTS, initial_cash=1e6))
    f = f55.features(a)
    days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    assert len(days) == 17
    raw = Snapshot(SOURCE).table("dividend").copy()
    for col in ("ann_date", "end_date"):
        raw[col] = pd.to_datetime(raw[col], format="%Y%m%d", errors="coerce")
    raw["cash_div_tax"] = pd.to_numeric(raw.cash_div_tax, errors="coerce")
    first = (raw[raw.div_proc.eq("预案") & raw.ann_date.notna()]
             .sort_values(["ts_code", "end_date", "ann_date"], kind="stable")
             .drop_duplicates(["ts_code", "end_date"], keep="first"))
    out = []
    old_income = []
    old_date = None
    actions = pd.DataFrame(a.market.actions).drop_duplicates("event_id").copy()
    for col in ("pay_date", "ex_date"):
        actions[col] = pd.to_datetime(actions[col], errors="coerce")
    for day in days:
        g = f[f.formation_date.eq(day)].copy()
        ok = (g.paid_price_common.notna() & g.momentum_price_common.notna()
              & g[["circ_mv", "adv20", "beta120", "vol120"]].notna().all(axis=1)
              & g.circ_mv.gt(0) & g.adv20.gt(1e7) & g.payout.gt(0))
        pool = g[ok].copy()
        pool = pool[pool.groupby("industry").ts_code.transform("size").ge(4)].copy()
        pool["income_score"] = f55.stocks.residual_score(pool, pool.paid_price_common)
        active = first[(first.ann_date < day) & ((day-first.end_date).dt.days.between(0,550))]
        latest = (active.sort_values(["ts_code", "end_date", "ann_date"], kind="stable")
                  .drop_duplicates("ts_code", keep="last").set_index("ts_code"))
        fresh = latest[latest.cash_div_tax.gt(0) & latest.ann_date.ge(day-pd.Timedelta(days=180))]
        common_codes = set(pool.ts_code)
        annual = first[first.end_date.dt.month.eq(12) & first.end_date.dt.day.eq(31)]
        current_annual = annual[(annual.ann_date < day) & ((day-annual.end_date).dt.days.between(0,550))]
        current_annual = (current_annual.sort_values(["ts_code", "end_date", "ann_date"], kind="stable")
                          .drop_duplicates("ts_code", keep="last"))
        prior = annual[["ts_code", "end_date", "cash_div_tax"]].copy()
        prior.end_date += pd.DateOffset(years=1)
        joined = current_annual.merge(prior, on=["ts_code", "end_date"], how="left", suffixes=("", "_prior"))
        zero = set(joined.loc[joined.cash_div_tax.eq(0) & joined.cash_div_tax_prior.gt(0), "ts_code"])
        base_income = []
        industries = {}
        for row in pool.sort_values(["income_score", "ts_code"], ascending=[False, True]).itertuples():
            if industries.get(row.industry, 0) >= 2:
                continue
            base_income.append(row.ts_code)
            industries[row.industry] = industries.get(row.industry, 0) + 1
            if len(base_income) == 5:
                break
        new_ann = set()
        if old_date is not None:
            events = first[(first.ann_date >= old_date) & (first.ann_date < day) & first.cash_div_tax.gt(0)]
            new_ann = set(events.ts_code) & common_codes
        admitted = (set(old_income) | new_ann) & common_codes
        out.append({"formation_date": str(day.date()), "common_pool": len(pool),
                    "fresh_first_positive_in_common": len(set(fresh.index) & common_codes),
                    "zero_annual_in_common": len(zero & common_codes),
                    "zero_annual_in_base_income_five": len(zero & set(base_income)),
                    "zero_base_income_codes": sorted(zero & set(base_income)),
                    "new_positive_proposals_in_common_since_prior": len(new_ann),
                    "old_income_still_legal": len(set(old_income) & common_codes),
                    "event_admitted_total": len(admitted), "event_fallback_needed": old_date is not None and len(admitted) < 5})
        old_date = day
        old_income = base_income
    result = {"formation_count": len(days), "rows": out, "returns_observed": False, "targets_generated": False}
    write_json(OUT, result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
