"""Freeze complete one-day AER allocations on the 44-code risk windows."""
import json
import os
from pathlib import Path
import struct

import numpy as np
import pandas as pd

from aer_blas_fixture import bits, pinned, synthetic
from quant_research_signals import aer_historical


def decode(value):
    return struct.unpack(">d", bytes.fromhex(value))[0]


plan_dir = Path(os.environ["LOCALAPPDATA"]) / "QuantResearch/BacktestEngineering/releases/aer-reconstruction-02/plans"
plan = json.loads((plan_dir / "e451cb8c82e6c1d9527a8a85b822dc8bde2a8fd44c7aba11475b96bdc166fdb2.json").read_bytes())
formation = json.loads(pinned(plan["execution"]["formation_ref"]))
codes = formation["math_codes"]
fixture = json.loads(Path(__file__).with_name("aer_blas_fixture.json").read_bytes())
dates = pd.bdate_range("2023-01-02", periods=63)
cases = []
for index, source in enumerate(fixture["cases"]):
    if source["layout"] != "column":
        continue
    rows = (synthetic(source["seed"], 44) if "seed" in source
            else [[decode(x) for x in row] for row in source["rows_bits"]])
    risk = pd.DataFrame(np.array(rows, dtype=np.float64, order="F"), index=dates, columns=codes)
    base_values = np.random.default_rng(20261205 + index).uniform(0.0, 1.0, len(codes))
    base_values = base_values / base_values.sum() * 0.9
    base = pd.DataFrame([base_values], index=[dates[-1]], columns=codes)
    observed = pd.DataFrame(True, index=dates, columns=codes)
    by_rule = {}
    for name, method in [("duration", aer_historical.duration_cost_hurdle),
                         ("style", aer_historical.style_volatility_regime)]:
        outputs, receipts = method(base, risk, observed)
        assert receipts["information"].iloc[0]["risk_ready"]
        by_rule[name] = {"base_variance": bits(receipts["information"].iloc[0]["base_variance"]),
                         "outputs": {role: [bits(v) for v in frame.iloc[0].to_numpy()]
                                     for role, frame in outputs.items()}}
    cases.append({"source_case": source["name"], "base_bits": [bits(v) for v in base_values], "rules": by_rule})
result = {"schema": "qr-aer-wide-allocation-fixture-v1", "source_sha256": fixture["returns_sha256"],
          "codes": codes, "cases": cases}
path = Path(__file__).with_name("aer_allocation_wide_fixture.json")
path.write_text(json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n", encoding="utf8")
print("cases", len(cases), "rules", sum(len(case["rules"]) for case in cases))
