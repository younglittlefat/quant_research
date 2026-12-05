"""Freeze and compare five TREND62 signal formations without a funds replay.

The sample dates and all references are archived before the frozen Python
oracle forms any targets. Input and result artifacts are confined to the
isolated engineering CentralStore; no production queue or account is touched.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time
import traceback
import uuid

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from trend_signal_csv_fixture import (
    ENGINEERING, PRODUCTION, PREFIX, WORKSPACE, PACKET, FROZEN_SRC, EXPECTED_PACKET,
    FROZEN_HASHES, identity, write_json,
)

RUST_FILES = [
    "rust/backtest-service/tests/trend_signal_formation_check.rs",
    "rust/backtest-service/src/trend_base.rs",
    "rust/backtest-service/src/trend_signal.rs",
    "rust/backtest-service/src/trend_signal_cluster.rs",
    "rust/backtest-service/src/trend_signal_components.rs",
    "rust/backtest-service/src/trend_signal_csv.rs",
    "rust/backtest-service/src/trend_signal_formation.rs",
    "rust/backtest-service/src/trend_signal_momentum.rs",
    "rust/backtest-service/src/trend_signal_rolling.rs",
    "rust/backtest-service/src/trend_signal_volatility.rs",
    "rust/backtest-service/Cargo.lock",
]
TREND_PYTHON = "73d3225e1b7137591b3adf99ff006f155778e8ced2068b31ee18e4c73572142b"


def archive(store: CentralStore, refs: list[dict]) -> None:
    store.archive_evidence([{"path": item["path"], "sha256": item["sha256"]} for item in refs], WORKSPACE)
    for ref in refs:
        recovered = identity(store.resolve(ref["sha256"]))
        if recovered["bytes"] != ref["bytes"]:
            raise RuntimeError("engineering CAS readback size differs")


def bits(value) -> int:
    if pd.isna(value):
        return (1 << 64) - 1
    return struct.unpack("<Q", struct.pack("<d", float(value)))[0]


def days(value) -> int:
    return (pd.Timestamp(value) - pd.Timestamp("1970-01-01")).days


def canonical_groups(values) -> list[int]:
    labels = {}
    result = []
    for value in values:
        value = int(value)
        if value < 0:
            result.append(-1)
        else:
            if value not in labels:
                labels[value] = len(labels)
            result.append(labels[value])
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-manifest", type=Path, required=True)
    args = parser.parse_args()
    root = ENGINEERING.resolve(strict=True)
    prod = PRODUCTION.resolve(strict=True)
    if root == prod or not root.is_relative_to(prod / "quant_research" / "tests"):
        raise RuntimeError("engineering root is not isolated")
    if (root / "quant_research" / "objects" / "sha256").resolve() == (prod / "quant_research" / "objects" / "sha256").resolve():
        raise RuntimeError("engineering and production objects overlap")
    store = CentralStore(prefix=PREFIX, archive_root=root)
    with store.connection() as con, con.cursor() as cur:
        cur.execute("SHOW COLUMNS FROM qr_bt_eng_rust_mig_object")
        if [row[0] for row in cur.fetchall()] != ["sha256", "byte_size", "uri"]:
            raise RuntimeError("engineering object schema differs")
    build_path = args.build_manifest.resolve(strict=True)
    if not build_path.is_relative_to(root):
        raise RuntimeError("build manifest is outside engineering root")
    build_ref = identity(build_path)
    build_readback = identity(store.resolve(build_ref["sha256"]))
    if build_readback["bytes"] != build_ref["bytes"]:
        raise RuntimeError("build manifest CAS differs")
    build = json.loads(build_path.read_bytes())
    if build.get("schema") != "qr-trend62-formation-build-v1" or build.get("environment") != "engineering":
        raise RuntimeError("unsupported formation build manifest")
    exe = Path(build["executable"]["path"]).resolve(strict=True)
    if not exe.is_relative_to(root):
        raise RuntimeError("test executable outside engineering root")
    exe_ref = identity(exe)
    if (exe_ref["sha256"] != build["executable"]["sha256"]
            or exe_ref["bytes"] != build["executable"]["bytes"]):
        raise RuntimeError("test executable differs from build manifest")
    if identity(store.resolve(exe_ref["sha256"]))["bytes"] != exe_ref["bytes"]:
        raise RuntimeError("test executable CAS differs")
    code_refs = [identity(WORKSPACE / name) for name in RUST_FILES]
    if set(build["files"]) != set(RUST_FILES):
        raise RuntimeError("formation build source inventory differs")
    for name, ref in zip(RUST_FILES, code_refs, strict=True):
        if build["files"][name] != ref["sha256"]:
            raise RuntimeError(f"formation build source changed: {name}")
        if identity(store.resolve(ref["sha256"]))["bytes"] != ref["bytes"]:
            raise RuntimeError(f"formation build source CAS differs: {name}")
    packet_ref = identity(PACKET)
    if packet_ref["sha256"] != EXPECTED_PACKET or packet_ref["bytes"] != 1354365:
        raise RuntimeError("frozen packet differs")
    packet = json.loads(PACKET.read_bytes())
    cohort = packet["cohorts"]["continuous"]
    source_refs = []
    for name in ("quotes", "runtime"):
        declared = cohort["references"][name]
        ref = identity(Path(declared["path"]))
        if ref["sha256"] != declared["sha256"] or ref["bytes"] != declared["bytes"]:
            raise RuntimeError(f"frozen {name} differs")
        source_refs.append(ref)
    runtime = json.loads(Path(source_refs[1]["path"]).read_bytes())
    calendar = pd.DatetimeIndex(pd.to_datetime(runtime["dates"]))
    if len(calendar) < 8 or not calendar.is_monotonic_increasing or not calendar.is_unique:
        raise RuntimeError("frozen calendar invalid")
    # Fixed before target formation: the complete continuous cohort's first,
    # quartiles, midpoint and next-to-last session.
    last = len(calendar) - 1
    indexes = [0, last // 4, last // 2, 3 * last // 4, last - 1]
    sample = pd.DatetimeIndex(calendar[indexes])
    symbols = cohort["base_policy"]["assets"]
    if len(symbols) != 20 or len(set(symbols)) != 20:
        raise RuntimeError("frozen asset pool differs")

    sys.path.insert(0, str(FROZEN_SRC))
    from quant_research_signal_runtime import trend_deployed as bridge
    from quant_research_signals import trend, trend_components, trend_deployed
    modules = (bridge, trend_deployed, trend_components, trend)
    python_refs = []
    for module in modules:
        path = Path(module.__file__).resolve()
        if not path.is_relative_to(FROZEN_SRC.resolve()):
            raise RuntimeError("loaded signal module is not the frozen source")
        ref = identity(path)
        wanted = TREND_PYTHON if module is trend else FROZEN_HASHES[module.__name__]
        if ref["sha256"] != wanted:
            raise RuntimeError("frozen signal module hash differs")
        python_refs.append(ref)
    generator_refs = [identity(Path(__file__).resolve()), identity(Path(__file__).with_name("trend_signal_csv_fixture.py"))]
    run_id = uuid.uuid4().hex
    folder = root / "proofs" / f"trend62-formation-{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    spec_path, input_path = folder / "spec.json", folder / "input.bin"
    result_path, log_path, proof_path = folder / "result.json", folder / "run.log", folder / "proof.json"
    started = time.perf_counter()
    try:
        # Persist and read back P0 BEFORE computing this comparison's signals.
        spec = {"schema": "qr-trend62-formation-freeze-v1", "run_id": run_id,
                "environment": "engineering", "packet": packet_ref, "sources": source_refs,
                "frozen_signal_modules": python_refs, "rust_sources": code_refs,
                "generator_sources": generator_refs, "build_manifest": build_ref, "executable": exe_ref,
                "symbols": symbols, "selection": "continuous sessions [0, last//4, last//2, 3*last//4, last-1]",
                "sample_indexes": indexes, "formation_dates": [str(d.date()) for d in sample],
                "information_cutoff": "observed adjusted signal bars through each formation close, 500 calendar days",
                "comparison": ["three component intents", "three Base event scans", "candidate EWMA volatility",
                               "momentum scores", "correlation partition", "state parent", "direct parent",
                               "consensus transfer", "simple transfer", "cash"],
                "comparison_rule": "exact f64 bits, integer states and canonical cluster membership",
                "stop_rule": "retain any error or bit mismatch; do not use result for service admission",
                "limitations": cohort["limitations"], "account_replays": 0,
                "python": sys.version, "python_executable": sys.executable,
                "numpy": np.__version__, "pandas": pd.__version__, "platform": platform.platform()}
        write_json(spec_path, spec)
        archive(store, [identity(spec_path), packet_ref, *source_refs, *python_refs, *generator_refs])

        quotes = pd.read_parquet(source_refs[0]["path"])
        quotes = quotes.loc[quotes.source_admitted]
        market = bridge.prepare_market(quotes, symbols)
        raw = bytearray(b"QR62SIG2" + struct.pack("<I", len(symbols)))
        observed_count = 0
        for symbol in symbols:
            name = symbol.encode("utf-8")
            frame = market.frames.get(symbol)
            if frame is None:
                rows = quotes.iloc[0:0]
            else:
                rows = quotes.loc[(quotes.ts_code == symbol) & quotes.observed_close.notna()].sort_values(
                    "trade_date").set_index("trade_date").reindex(frame.index)
                if len(rows) != len(frame) or rows.observed_close.isna().any():
                    raise RuntimeError("observed rows differ from frozen signal frame")
            raw.extend(struct.pack("<I", len(name)) + name + struct.pack("<I", len(rows)))
            for day, row in rows.iterrows():
                vals = [float(row["observed_" + field]) for field in ("open", "high", "low", "close", "vol", "adj_factor")]
                if not np.isfinite(vals).all():
                    raise RuntimeError("non-finite observed source signal bar")
                raw.extend(struct.pack("<i6d", days(day), *vals))
            observed_count += len(rows)
        if observed_count != 29371:
            raise RuntimeError(f"unexpected observed row count: {observed_count}")

        config = bridge.effective_config(cohort["base_policy"]["native_decision"]["config"])
        components = config["production"]["manifest"]["family_mix_config"]["components"]
        data = trend.component_inputs(market.frames, sessions=sample, component_config=config,
                                      symbols=symbols)["component_data"]
        parent = data["parent"]
        direct = trend._component_cash_weights(data)
        consensus = trend._component_transfer_targets(data, data["all_long"])
        simple = trend._component_transfer_targets(data, np.ones_like(data["mixed"]))
        cash = np.zeros_like(parent)
        targets = [parent, direct, consensus, simple, cash]
        raw.extend(struct.pack("<I", len(sample)))
        for row, day in enumerate(sample):
            window = {s: f.loc[day - pd.Timedelta(days=500):day] for s, f in market.frames.items()}
            window = {s: frame for s, frame in window.items() if not frame.empty}
            scores = trend_deployed.momentum_scores(window, str(day.date()), config["scoring"]["momentum_weights"])
            score_by_symbol = dict(zip(scores.symbol, scores.raw_score))
            groups = canonical_groups(data["clusters"][row])
            raw.extend(struct.pack("<i", days(day)))
            for column, symbol in enumerate(symbols):
                intents = []
                for c in range(3):
                    val = data["intent"][row, c, column]
                    intents.append(2 if pd.isna(val) else int(val))
                events = [int(trend_components.scan_component(c["strategy"], window[symbol], str(day.date()), c))
                          if symbol in window else 0 for c in components]
                raw.extend(struct.pack("<3B3bQQi5Q", *intents, *events,
                    bits(data["sigma"][row, column]), bits(score_by_symbol.get(symbol, np.nan)), groups[column],
                    *[bits(target[row, column]) for target in targets]))
        with input_path.open("xb") as stream:
            stream.write(raw)
        input_ref = identity(input_path)
        if any(identity(Path(item["path"])) != item for item in source_refs):
            raise RuntimeError("frozen sources changed during formation fixture")
        archive(store, [input_ref])
        archived_input = store.resolve(input_ref["sha256"])
        env = dict(os.environ, QR_TREND62_FORM_INPUT=str(archived_input), QR_TREND62_FORM_OUTPUT=str(result_path))
        launch = time.perf_counter()
        completed = subprocess.run([str(exe), "--ignored", "--exact", "verify_real_formations", "--nocapture"],
                                   cwd=WORKSPACE, env=env, capture_output=True, text=True, check=False)
        elapsed = time.perf_counter() - launch
        write_json(log_path, {"returncode": completed.returncode, "stdout": completed.stdout,
                              "stderr": completed.stderr})
        result = json.loads(result_path.read_bytes()) if result_path.is_file() else None
        accepted = (completed.returncode == 0 and result is not None
                    and result.get("schema") == "qr-trend62-formation-check-v1"
                    and result.get("checks") == len(sample) * 20 * 14
                    and result.get("mismatches") == 0 and result.get("status") == "passed")
        proof = {"schema": "qr-trend62-formation-engineering-proof-v1", "run_id": run_id,
                 "status": "passed" if accepted else "failed", "environment": "engineering",
                 "spec": identity(spec_path), "build_manifest": build_ref, "executable": exe_ref,
                 "input": input_ref, "result": result,
                 "result_ref": identity(result_path) if result_path.is_file() else None,
                 "run_log": identity(log_path), "subprocess_returncode": completed.returncode,
                 "comparison_wall_seconds": elapsed, "total_wall_seconds": time.perf_counter() - started,
                 "account_replays": 0, "limitations": cohort["limitations"]}
        write_json(proof_path, proof)
        artifacts = [identity(log_path), identity(proof_path)]
        if result_path.is_file():
            artifacts.append(identity(result_path))
        archive(store, artifacts)
        print(json.dumps({"run_id": run_id, "status": proof["status"], "spec": identity(spec_path),
                          "input": input_ref, "result": result, "proof": identity(proof_path),
                          "archive_readback": True}, ensure_ascii=False))
        return 0 if accepted else 1
    except Exception:
        if not log_path.exists():
            log_path.write_text(traceback.format_exc(), encoding="utf-8")
            archive(store, [identity(log_path)])
        raise


if __name__ == "__main__":
    raise SystemExit(main())
