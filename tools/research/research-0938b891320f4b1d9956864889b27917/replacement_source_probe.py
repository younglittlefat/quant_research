"""Pretarget viability for inventory monetization and two distinct execution risks."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from source_inventory import RUN, OUT, prior
from quant_research.lanes import stocks
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6


def longest_negative_run(values):
    best = now = 0
    for x in values:
        now = now + 1 if np.isfinite(x) and x < 0 else 0
        best = max(best, now)
    return best


def main():
    a = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    market = a.market
    events = prior.actions(market)
    frame = prior.source_frame(a, events)
    prev = prior.f64.f55._previous(a.context.snapshot("stocks"), "balance_detail",
                                   ["inventories"], "prior67_inventory")
    frame = frame.merge(prev, on=["ts_code", "end_date"], how="left", validate="many_to_one")
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    ex_actions = {(pd.Timestamp(e.ex_date), e.ts_code) for e in events.itertuples()
                  if pd.notna(e.ex_date) and (e.cash_per_share > 0 or e.share_ratio != 0)}
    rows = []
    for day in days:
        p = prior._base_pool(frame, day, events, lot_cap=43000.)
        valid_accounting = (p.f57_source_nonfinancial &
            ~p.industry_name.fillna("").str.contains("银行|证券|保险|多元金融") &
            p.prior67_inventory_visible.le(day) & p.balance_detail_visible.le(day) &
            p.p_cash_visible.le(day) & p.prior_p_cash_visible.le(day) &
            p.prior67_inventory_inventories.notna() & p.inventories.notna() &
            p.p_cash_c_fr_sale_sg.notna() & p.prior_p_cash_c_fr_sale_sg.notna() &
            p.prior_balance_total_assets.gt(0) &
            p.prior_p_cash_available.lt(day) & p.p_cash_available.le(day))
        acct = p[valid_accounting]
        end = market.day_index[day]
        idx = np.arange(end - 239, end + 1)
        assert idx[0] >= 1 and idx[-1] < len(market.calendar), (day, idx[0], idx[-1])
        js = np.asarray([market.code_index[c] for c in p.ts_code], dtype=int)
        close = market.arrays["close"][idx[:, None], js[None, :]]
        prev_close = market.arrays["close"][(idx - 1)[:, None], js[None, :]]
        raw = np.where((close > 0) & (prev_close > 0), np.log(close / prev_close), np.nan)
        median = np.nanmedian(raw, axis=1)
        stress = np.isfinite(median) & (median <= np.nanquantile(median, .25))
        op = market.arrays["open"][idx[:, None], js[None, :]]
        volume = market.arrays["volume"][idx[:, None], js[None, :]]
        adv20 = market.arrays["adv20"][idx[:, None], js[None, :]]
        up = market.arrays["up_limit"][idx[:, None], js[None, :]]
        down = market.arrays["down_limit"][idx[:, None], js[None, :]]
        exe = (np.isfinite(op) & (op > 0) & np.isfinite(volume) & (volume > 0) &
               np.isfinite(adv20) & (adv20 > 0) & np.isfinite(up) & np.isfinite(down) &
               (op < up - 1e-6) & (op > down + 1e-6))
        for col, code in enumerate(p.ts_code):
            for row, i in enumerate(idx):
                if (market.calendar[i], code) in market.suspensions:
                    exe[row, col] = False
                if (market.calendar[i], code) in ex_actions:
                    raw[row, col] = np.nan
        stress_rate = exe[stress].mean(axis=0)
        general_rate = exe.mean(axis=0)
        run_lengths = np.asarray([longest_negative_run(raw[:, j]) for j in range(len(p))])
        sufficient = np.isfinite(raw).sum(axis=0) >= 180
        rates = stress_rate[sufficient]
        full_rates = general_rate[sufficient]
        lengths = run_lengths[sufficient]
        row = {"formation": str(day.date()), "source_pool": int(len(p)),
               "accounting_pool": int(len(acct)),
               "accounting_industry_capacity": int(acct.groupby("industry").size().clip(upper=2).sum()),
               "history_240_valid_pool": int(sufficient.sum()),
               "stress_sessions": int(stress.sum()),
               "stress_executable_rate_unique": int(len(np.unique(rates))),
               "stress_executable_rate_all_one_fraction": float(np.mean(rates == 1)),
               "general_executable_rate_unique": int(len(np.unique(full_rates))),
               "longest_loss_run_unique": int(len(np.unique(lengths))),
               "longest_loss_run_min_median_max": [int(lengths.min()), float(np.median(lengths)), int(lengths.max())]}
        rows.append(row)
        print(row, flush=True)
    result = {"schema": "fire67_replacement_source_probe_v1", "run_id": RUN,
              "rows": rows, "returns_observed": False, "targets_generated": False,
              "limitation": "Stress market median is from the then-available formation pool; historical execution block proxy uses native open/volume/ADV/limit/suspension, and does not guarantee future reserve-refill fills. Longest negative run is a raw-price descriptive feature with corporate-action ex dates removed."}
    path = OUT / "replacement-source-probe-v1.json"
    assert not path.exists()
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print("wrote", path, flush=True)


if __name__ == "__main__":
    main()
