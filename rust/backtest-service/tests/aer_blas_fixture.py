"""Freeze numerical AER covariance examples from the installed Python environment.

This is a read-only calculation, not an account backtest. The two real windows
come from the SHA-pinned formation contract; the other inputs use an explicit
integer generator so that Rust and Python receive identical values.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

PLAN = (Path(os.environ["LOCALAPPDATA"]) / "QuantResearch/BacktestEngineering/releases"
        / "aer-reconstruction-02/plans/e451cb8c82e6c1d9527a8a85b822dc8bde2a8fd44c7aba11475b96bdc166fdb2.json")
DLL = (Path(sys.executable).parent / "Lib/site-packages/numpy.libs"
       / "libscipy_openblas64_-13e2df515630b4a41f92893938845698.dll")
EXPECTED_DLL = "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5"
MASK = (1 << 64) - 1


def pinned(ref):
    data = Path(ref["path"]).read_bytes()
    if len(data) != ref["bytes"] or hashlib.sha256(data).hexdigest() != ref["sha256"]:
        raise ValueError("formation source differs")
    return data


def bits(value):
    return f"{np.float64(value).view(np.uint64):016x}"


def synthetic(seed, width):
    state = seed
    rows = []
    for _ in range(63):
        row = []
        for _ in range(width):
            state = (state * 6364136223846793005 + 1442695040888963407) & MASK
            row.append(float(state >> 11) * (2.0 ** -53) - 0.5)
        rows.append(row)
    return rows


def case(name, rows, layout, seed=None):
    risk = pd.DataFrame(np.array(rows, dtype=np.float64, order="F" if layout == "column" else "C"))
    array = risk.to_numpy()
    assert (array.flags.f_contiguous if layout == "column" else array.flags.c_contiguous)
    covariance = risk.cov().to_numpy()
    width = covariance.shape[0]
    weights = np.array([(i + 1.0) / (width * (width + 1.0) / 2.0) for i in range(width)])
    result = {"name": name, "layout": layout, "width": width,
              "weights": [bits(x) for x in weights],
              "covariance_sha256": hashlib.sha256(covariance.astype("<f8").tobytes(order="C")).hexdigest(),
              "quadratic_bits": bits(weights @ covariance @ weights)}
    if seed is None:
        result["rows_bits"] = [[bits(x) for x in row] for row in rows]
    else:
        result["seed"] = seed
    return result


def main():
    if hashlib.sha256(DLL.read_bytes()).hexdigest() != EXPECTED_DLL:
        raise ValueError("OpenBLAS differs")
    plan = json.loads(PLAN.read_bytes())
    formation = json.loads(pinned(plan["execution"]["formation_ref"]))
    source = formation["source_evidence"]["risk_sources"]["returns"]
    pinned(source)
    returns = pd.read_parquet(source["path"]).set_index("trade_date")
    cases = []
    for date in ("2023-09-15", "2025-05-20"):
        window = returns.loc[:date].tail(63).reindex(columns=formation["math_codes"])
        assert window.shape == (63, 44) and np.isfinite(window.to_numpy()).all()
        cases.append(case("market-" + date, window.to_numpy().tolist(), "column"))
    for index in range(10):
        seed = 20261205 + index
        cases.append(case("synthetic-" + str(index), synthetic(seed, 44),
                          "column" if index < 8 else "row", seed))
    output = {"schema": "qr-aer-covariance-fixture-v1", "scope": "read-only risk calculation",
              "dll_sha256": EXPECTED_DLL, "returns_sha256": source["sha256"],
              "formation_sha256": plan["execution"]["formation_ref"]["sha256"],
              "numpy": np.__version__, "pandas": pd.__version__, "cases": cases}
    path = Path(__file__).with_name("aer_blas_fixture.json")
    data = (json.dumps(output, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path.write_bytes(data)
    print("cases", len(cases), "bytes", len(data), "sha256", hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
