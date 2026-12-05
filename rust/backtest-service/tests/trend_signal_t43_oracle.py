"""Form a read-only scalar oracle from the already-frozen T43 input graph.

The formula below is the archived provider's vectorized expression. The signed
target Parquet tables are opened only for the subsequent equality comparison.
No orders, account state or financial replay are used as formation inputs.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from trend_replay_fixture import archive, engineering_store
from trend_signal_csv_fixture import ENGINEERING, identity, write_json
from trend_signal_t43_freeze import BASELINE, SOURCES, verify


def bits(value):
    return struct.unpack("<Q",struct.pack("<d",float(value)))[0]


def main(args):
    start = time.perf_counter()
    engineering = engineering_store()
    freeze_path = Path(args.freeze).resolve(strict=True)
    engineering_root = ENGINEERING.resolve(strict=True)
    if not freeze_path.is_relative_to(engineering_root):
        raise RuntimeError("freeze is outside the engineering archive")
    folder = freeze_path.parent.resolve(strict=True)
    if (folder.parent != engineering_root / "proofs" or not folder.name.startswith("t43-signal-freeze-")
            or freeze_path.name != "freeze.json"):
        raise RuntimeError("output folder is not the frozen engineering proof directory")
    frozen = identity(freeze_path)
    if frozen["sha256"] != args.sha256 or identity(engineering.resolve(args.sha256))["bytes"] != frozen["bytes"]:
        raise RuntimeError("freeze changed")
    spec = json.loads(freeze_path.read_bytes())
    if spec["schema"] != "qr-t43-native-signal-freeze-v1" or spec["cohort"] != "cash_start_2020":
        raise RuntimeError("wrong frozen cohort")
    signed = verify(BASELINE)
    expected = spec["references"]["central_baseline"]
    if (signed["run_id"] != expected["run_id"] or signed["plan_sha256"] != expected["plan_sha256"]
            or signed["artifact"] != expected["artifact"] or signed["formation_members"] != expected["formation_members"]):
        raise RuntimeError("signed reference changed")
    release = Path.home() / "AppData/Local/QuantResearch/BacktestEngineering/releases" / signed["release"]
    settings = json.loads((release / "installation.json").read_bytes())
    original = CentralStore(prefix=settings["store_prefix"],archive_root=settings["archive_root"])
    research = CentralStore(prefix="qr_",archive_root=Path(r"\\FNOS\backtesting_archive"))
    source = {key:research.resolve(SOURCES[key]) for key in ("quotes","runtime","admission","candidate_provider")}
    for key,source_path in source.items():
        actual = identity(source_path)
        if actual["sha256"] != spec["source_refs"][key]["sha256"] or actual["bytes"] != spec["source_refs"][key]["bytes"]:
            raise RuntimeError("frozen source changed")
    runtime = json.loads(source["runtime"].read_bytes())
    admission = json.loads(source["admission"].read_bytes())
    sessions = pd.DatetimeIndex(pd.to_datetime(runtime["dates"]))
    decisions = sessions[:-1:20]
    symbols = spec["symbols"]
    quotes = pd.read_parquet(source["quotes"])
    quotes = quotes.loc[quotes.source_admitted & quotes.ts_code.isin(admission["ready_symbols"])].copy()
    quotes["trade_date"] = pd.to_datetime(quotes.trade_date)
    prices = quotes.pivot(index="trade_date",columns="ts_code",values="adjusted_close")[symbols].sort_index()
    returns = prices.pct_change(fill_method=None)
    momentum = prices / prices.shift(252) - 1
    sigma = returns.rolling(63,min_periods=63).std() * np.sqrt(252)
    outputs = {}
    trace = []
    for arm in spec["arms"]:
        weights = pd.DataFrame(np.nan,index=sessions,columns=symbols)
        arm_rows = []
        for day in decisions:
            target = pd.Series(0.0,index=symbols)
            valid = momentum.loc[day].notna() & sigma.loc[day].gt(0)
            if arm == "trend":
                valid &= momentum.loc[day].gt(0)
            elif arm == "cash":
                valid[:] = False
            elif arm != "no_trend":
                raise RuntimeError("unsupported arm")
            eligible = valid.index[valid]
            risk, cov, raw = None, None, None
            if len(eligible):
                inverse = 1 / sigma.loc[day,eligible]
                raw = (inverse / inverse.sum()).clip(upper=.25) * .75
                history = returns.loc[:day,eligible].tail(63)
                if len(history) != 63 or not history.notna().all().all():
                    raise RuntimeError("incomplete risk history")
                cov = history.cov().to_numpy() * 252
                risk = float(np.sqrt(max(0.,raw.to_numpy() @ cov @ raw.to_numpy())))
                target.loc[eligible] = raw * min(1.,.045 / risk) if risk else 0.
            weights.loc[day] = target
            arm_rows.append({"date":day.strftime("%Y-%m-%d"),"selected":[bool(valid[s]) for s in symbols],
                "sigma_bits":[None if pd.isna(sigma.loc[day,s]) else bits(sigma.loc[day,s]) for s in symbols],
                "momentum_bits":[None if pd.isna(momentum.loc[day,s]) else bits(momentum.loc[day,s]) for s in symbols],
                "raw_bits":None if raw is None else [bits(x) for x in raw],
                "covariance_bits":None if cov is None else [[bits(x) for x in row] for row in cov],
                "risk_bits":None if risk is None else bits(risk),"target_bits":[bits(x) for x in target]})
        outputs[arm] = weights.ffill().fillna(0.0)
        trace.append({"arm":arm,"days":arm_rows})
    formed = time.perf_counter()
    differences = []
    refs = []
    for arm,role in (("trend","candidate"),("cash","control"),("no_trend","reverse")):
        ref = signed["formation_members"][f"formations/{role}-targets.parquet"]
        original_path = original.resolve(ref["sha256"])
        actual = identity(original_path)
        if actual["sha256"] != ref["sha256"] or actual["bytes"] != ref["byte_size"]:
            raise RuntimeError("signed target member changed")
        refs.append(actual)
        recorded = pd.read_parquet(original_path)
        if list(recorded.columns) != ["formation_date",*symbols] or not pd.DatetimeIndex(recorded.formation_date).equals(sessions):
            raise RuntimeError("signed target calendar or columns differ")
        left = recorded[symbols].to_numpy(dtype="float64").view("uint64")
        right = outputs[arm].to_numpy(dtype="float64").view("uint64")
        for i,j in np.argwhere(left != right):
            differences.append({"arm":arm,"day":str(sessions[i].date()),"symbol":symbols[j],
                                "expected_bits":int(left[i,j]),"actual_bits":int(right[i,j])})
    compared = time.perf_counter()
    oracle = folder / "python-formation-oracle.json"
    report = folder / "python-formation-comparison.json"
    write_json(oracle,{"schema":"qr-t43-python-formation-oracle-v1","freeze":frozen,
        "symbols":symbols,"days":spec["formation_days"],"trace":trace,
        "formula_source":spec["source_refs"]["candidate_provider"],
        "scope":"Python expression reconstructed from archived original source; no account execution"})
    write_json(report,{"schema":"qr-t43-python-signed-target-comparison-v1","freeze":frozen,
        "signed_run":signed["run_id"],"signed_target_refs":refs,"signed_columns":symbols,
        "compared_values":len(sessions)*len(symbols)*3,"formation_days":len(decisions),
        "differences":differences,"source_and_signature_seconds":formed-start,
        "comparison_seconds":compared-formed})
    archive(engineering,[frozen,identity(Path(__file__).resolve()),identity(oracle),identity(report)])
    print(json.dumps({"status":"matched" if not differences else "different","oracle":identity(oracle),
        "report":identity(report),"differences":len(differences),"wall_seconds":time.perf_counter()-start},ensure_ascii=False))
    if differences:
        raise RuntimeError("archived Python target values differ; complete differences retained")


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--freeze",required=True)
    parser.add_argument("--sha256",required=True)
    main(parser.parse_args())
