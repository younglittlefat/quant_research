"""Create an artificial one-day Base decision golden from the frozen Python.

This is a pure synthetic component test, not a funds replay or service result.
The fixed facts match synthetic_snapshot_matches_frozen_deployed_python.
"""
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

PACKET = Path(r"\\FNOS\backtesting_archive\quant_research\research\research-trend-disagreement-20261118\frozen-v1\TREND62-CONSENSUS-TRANSFER\packet.json")
FROZEN = PACKET.parent / "src"
EXPECTED = {
    "quant_research_signal_runtime.trend_deployed": "2a1555e50da38e4a9c6b2b2e1600470984d62f9facf14e0a73434986e24c7ffa",
    "quant_research_signals.trend_deployed": "9bee93edfa515b42e3a56a03889a1a8ca1b17eac266e2d0641f8e11186c9e817",
    "quant_research_signals.trend_orders": "9e9e38b9b9d1ed0f1fca4570257265a75991adaabe81e290631fc1469e2089b5",
}


def main():
    payload = PACKET.read_bytes()
    if hashlib.sha256(payload).hexdigest() != "4b5b4c7663631ba122a65e9b61004b909d9b3a501b7b23191ab9428c7aa17eb6":
        raise RuntimeError("frozen packet SHA differs")
    sys.path.insert(0, str(FROZEN))
    from quant_research_signal_runtime import trend_deployed as bridge
    from quant_research_signals import trend_deployed as formula, trend_orders
    for module in (bridge, formula, trend_orders):
        path = Path(module.__file__).resolve(strict=True)
        if not path.is_relative_to(FROZEN.resolve(strict=True)) or hashlib.sha256(path.read_bytes()).hexdigest() != EXPECTED[module.__name__]:
            raise RuntimeError("loaded original code identity differs")
    config = json.loads(payload)["cohorts"]["cash_start_2020"]["base_policy"]["native_decision"]["config"]
    dates = pd.date_range("2020-01-01", periods=40)
    frames = {}
    for i in range(20):
        close = [10.0 + .07 * ((i * 7 + j * 11) % 13) for j in range(40)]
        frames[f"S{i:02}"] = pd.DataFrame({
            "close": close, "high": [p * 1.01 for p in close], "low": [p * .99 for p in close],
            "raw_close": close, "raw_high": [p * 1.01 for p in close], "raw_low": [p * .99 for p in close],
            "adj_close": close,
        }, index=dates)
    active = ([0, 2, 3, 5, 8], [1, 2, 6, 7], [0, 4, 5, 9])
    ids = ("macd_core", "supertrend_capture", "aroon_hybrid_sleeve")
    signals = {component: {f"S{i:02}": int(i in active[c]) for i in range(20)}
               for c, component in enumerate(ids)}
    scores = pd.DataFrame([{"symbol": f"S{i:02}", "raw_score": float(20-i), "rank": i+1} for i in range(20)])
    formula.momentum_scores = lambda *_: scores.copy()
    formula.cluster_assignments = lambda *_args, **_kwargs: {f"S{i:02}": i//2 for i in range(20)}
    portfolio = {"as_of_date":"2020-02-09", "cash":50000.0, "total_value":100000.0,
                 "holdings":{"S02":{"shares":700,"cost_basis":10.0,"entry_date":"2020-01-10"},
                             "S10":{"shares":500,"cost_basis":10.8,"entry_date":"2020-01-12"},
                             "S14":{"shares":100,"cost_basis":10.3,"entry_date":"2020-02-09"}},
                 "cluster_assignments":{}, "metadata":{}}
    value = bridge.complete_decision("2020-02-09", portfolio, frames=frames,
                                     component_signals=signals, config=bridge.effective_config(config))
    output = Path(__file__).with_name("trend_base_detail_golden.json")
    output.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(hashlib.sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
