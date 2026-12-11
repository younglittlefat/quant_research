"""FIRE68 bond opening liquidity and price source probe, before targets/returns."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
RUN = "research-c5ede6d6e26342ce89d883fe4368189f"
PRIOR = ROOT / "tools/research/research-0938b891320f4b1d9956864889b27917/policy.py"
spec = importlib.util.spec_from_file_location("fire67_for_bond_probe", PRIOR)
prior = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prior)


def main():
    adapter = FIRERound6(Context(prior.f64.SNAPSHOTS, initial_cash=1e6))
    market = adapter.market
    frame = prior.source_frame(adapter, prior.actions(market))
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= "2022-01-04") & (days <= "2025-12-31")][::12]
    assert len(days) == 17
    rows = []
    for day in days:
        end = market.day_index[day]
        idx = np.arange(end - 59, end + 1)
        entry = {"formation": str(day.date()), "lookback_sessions": 60, "bonds": {}}
        for code in prior.BONDS:
            j = market.code_index[code]
            op = market.arrays['open'][idx, j]
            adv = market.arrays['adv20'][idx, j]
            volume = market.arrays['volume'][idx, j]
            reference = market.arrays['pre_close'][idx, j]
            lots = np.floor(adv * .01 / op / 100.) * 100.
            good = (np.isfinite(op) & (op > 0) & np.isfinite(adv) & (adv > 0) &
                    np.isfinite(volume) & (volume > 0) & np.isfinite(reference) &
                    (reference > 0) & (np.abs(op / reference - 1) < .095) &
                    (lots >= 100))
            for row, i in enumerate(idx):
                if (market.calendar[i], code) in market.suspensions:
                    good[row] = False
            entry['bonds'][code] = {"executable_days": int(good.sum()),
                "min_lot_capacity": float(np.nanmin(lots[good])) if good.any() else None,
                "q10_sale_value_cny": float(np.nanquantile(lots[good] * op[good], .1)) if good.any() else None,
                "median_sale_value_cny": float(np.nanmedian(lots[good] * op[good])) if good.any() else None}
        rows.append(entry)
        print(entry, flush=True)
    out = ROOT / 'artifacts/research-sessions' / RUN / 'bond-source-probe-v2.json'
    assert not out.exists()
    out.write_text(json.dumps({"schema": "fire68_bond_source_probe_v2", "rows": rows,
        "returns_observed": False, "targets_generated": False,
        "meaning": "1% ADV at 100-share open lot; excludes blocked days from value quantiles but counts them as failed execution days. No forecast of future fill."}, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(out, flush=True)


if __name__ == '__main__':
    main()
