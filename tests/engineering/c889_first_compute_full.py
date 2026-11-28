"""Run the current C889 experimental arm once and audit the whole frozen scope."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import c889_first_compute_probe as probe

pd = probe.pd
RECONSTRUCTION = Path("tests/historical-aer-reconstruction-20261128/raw-base-original-vintage-optimized")
RECONSTRUCTION_RECEIPT = "f65631a2611588126585ae65673df19424304bde5686856ede718a60ea2bd6f4"
TARGETS = "f058e54cbc5dd0f9854763d72ac7de06d1ddb2004307aa2795220eaefd442416"


def load_original_stream(nas):
    directory = nas / RECONSTRUCTION
    receipt = directory / "receipt.json"
    receipt_raw = receipt.read_bytes()
    if sha256(receipt_raw).hexdigest() != RECONSTRUCTION_RECEIPT:
        raise RuntimeError("Original-vintage reconstruction receipt changed")
    metadata = json.loads(receipt_raw)
    path = directory / "decisions.jsonl"
    raw = path.read_bytes()
    expected = metadata["new_stream_ref"]
    if sha256(raw).hexdigest() != expected["sha256"] or len(raw) != expected["bytes"]:
        raise RuntimeError("Original-vintage complete decision stream changed")
    return metadata, [json.loads(line) for line in raw.splitlines()]


def source_cutoffs(days, daily, macro):
    sessions = pd.DatetimeIndex(days)
    sources = {**{f"daily_{code}": frame for code, frame in daily.items()}, **macro}
    result = {day: [] for day in days}
    for name, frame in sources.items():
        dates = pd.DatetimeIndex(frame.trade_date).sort_values()
        formatted_dates = dates.strftime("%Y-%m-%d")
        for day, count in zip(days, dates.searchsorted(sessions, side="right")):
            count = int(count)
            maximum = formatted_dates[count - 1] if count else None
            optional_empty = name == "daily_588000.SH" and day < "2020-11-16"
            if (count == 0) != optional_empty or (maximum and maximum > day):
                raise RuntimeError(f"Invalid C889 raw source cutoff on {day}: {name}, {count}, {maximum}")
            result[day].append({"source": name, "rows": count, "max_date": maximum})
    return result


def verify_full(nas, destination, days, daily, macro, oracle, decisions, original, reconstruction):
    decision_hashes = probe.verify_decisions(decisions, oracle)
    if [row["as_of_date"] for row in original] != days or list(decisions) != days:
        raise RuntimeError("Full C889 decision coverage or order differs")
    cutoffs = source_cutoffs(days, daily, macro)
    digest, size = sha256(), 0
    receipt_rows = []
    stream_path = destination / "decisions.jsonl"
    with stream_path.open("xb") as output:
        for count, (day, original_row) in enumerate(zip(days, original), start=1):
            decision = decisions[day]
            candidate = {
                "as_of_date": day, "decision": decision, "source_cutoffs": cutoffs[day],
                "instruction_status": "RETURNED_TARGET" if decision is not None else "NO_NEW_INSTRUCTION",
            }
            if original_row["source_cutoffs"] != candidate["source_cutoffs"]:
                raise RuntimeError(f"Original-vintage source cutoffs differ on {day}")
            if original_row != candidate:
                raise RuntimeError(f"Original-vintage complete decision row differs on {day}")
            line = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
            output.write(line)
            if count % 10 == 0:
                output.flush()
            digest.update(line)
            size += len(line)
            metadata = (decision or {}).get("metadata", {})
            receipt_rows.append({
                "formation_date": pd.Timestamp(day),
                "basis_date": pd.Timestamp(metadata["latest_decision_basis_date"]) if decision else pd.NaT,
                "model_score": metadata.get("model_score"),
                "synthetic_decision_date": metadata.get("decision_trade_date"),
                "original_decision_sha256": decision_hashes[day],
                "input_rows": sum(row["rows"] for row in cutoffs[day]),
                "gross": sum(decision["target_weights"].values()) if decision else 0,
                "instruction_status": "RETURNED_ORIGINAL_TARGET" if decision else "NO_NEW_INSTRUCTION",
                "actual_target_event": decision is not None,
            })
    original_stream = reconstruction["new_stream_ref"]
    if digest.hexdigest() != original_stream["sha256"] or size != original_stream["bytes"]:
        raise RuntimeError("Recomputed complete decision-stream bytes differ")
    stream_ref = probe.file_ref(stream_path)
    if stream_ref["sha256"] != original_stream["sha256"] or stream_ref["bytes"] != original_stream["bytes"]:
        raise RuntimeError("Read-back complete decision-stream bytes differ")

    target_path, raw = probe.verified_object(nas, TARGETS)
    expected = pd.read_parquet(BytesIO(raw), engine="pyarrow", use_threads=False).set_index("formation_date")
    target = pd.DataFrame(
        [(decision or {}).get("target_weights", {}) for decision in decisions.values()],
        index=pd.DatetimeIndex(days, name="formation_date"),
    ).fillna(0.0)
    if not set(target.columns) <= set(expected.columns):
        raise RuntimeError("C889 candidate target has an unexpected instrument")
    target = target.reindex(columns=expected.columns, fill_value=0.0)
    pd.testing.assert_frame_equal(target, expected, check_exact=True)
    target_ref = write_and_read_parquet(target.reset_index(), destination / "targets.parquet")

    generated_receipt = pd.DataFrame(receipt_rows)
    original_generated = reconstruction["new_receipt_ref"]
    raw_generated = (nas / RECONSTRUCTION / "generated-receipt.parquet").read_bytes()
    if (sha256(raw_generated).hexdigest() != original_generated["sha256"] or
            len(raw_generated) != original_generated["bytes"]):
        raise RuntimeError("Original-vintage generated receipt bytes changed")
    expected_generated = pd.read_parquet(BytesIO(raw_generated), engine="pyarrow", use_threads=False)
    pd.testing.assert_frame_equal(generated_receipt, expected_generated, check_exact=True)
    generated_ref = write_and_read_parquet(generated_receipt, destination / "generated-receipt.parquet")

    receipt_path, receipt_raw = probe.verified_object(nas, probe.ORACLE)
    original_input_rows = pd.read_parquet(
        BytesIO(receipt_raw), columns=["formation_date", "input_rows"], engine="pyarrow", use_threads=False,
    ).set_index("formation_date")["input_rows"]
    differences = []
    for day in days:
        observed = sum(row["rows"] for row in cutoffs[day])
        historical = int(original_input_rows.at[day])
        if observed != historical:
            differences.append({"date": day, "historical": historical, "reformed": observed})
    expected_differences = reconstruction["historical_receipt_field_differences"]["input_rows"]
    if differences != expected_differences:
        raise RuntimeError("C889 original account input row-count differences changed")
    return {
        "canonical_decisions_exact": len(decisions),
        "original_decision_hashes_exact": sum(decision is not None for decision in decisions.values()),
        "no_new_instruction_dates": [day for day, decision in decisions.items() if decision is None],
        "targets_exact": {"rows": len(target), "columns": len(target.columns), "cells": int(target.size)},
        "original_vintage_source_cutoffs_exact": sum(map(len, cutoffs.values())),
        "original_account_receipt_input_row_differences": differences,
        "original_complete_stream_ref": original_stream,
        "recomputed_stream_sha256": digest.hexdigest(),
        "recomputed_stream_bytes": size,
        "readback": {"decisions_ref": stream_ref, "targets_ref": target_ref, "receipt_ref": generated_ref,
                     "generated_receipt_rows": len(generated_receipt), "exact": True},
        "original_targets_ref": {"path": str(target_path), "sha256": TARGETS, "bytes": len(raw)},
        "original_receipt_ref": {"path": str(receipt_path), "sha256": probe.ORACLE, "bytes": len(receipt_raw)},
    }


def write_and_read_parquet(frame, path):
    with path.open("xb") as output:
        frame.to_parquet(output, index=False, engine="pyarrow")
    raw = path.read_bytes()
    reloaded = pd.read_parquet(BytesIO(raw), engine="pyarrow", use_threads=False)
    pd.testing.assert_frame_equal(reloaded, frame, check_exact=True)
    return {"path": str(path.resolve()), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nas", type=Path, default=probe.NAS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    args = parser.parse_args()
    destination = args.output.parent
    destination.mkdir(parents=True, exist_ok=True)
    for path in [args.output, *(destination / name for name in (
            "decisions.jsonl", "targets.parquet", "generated-receipt.parquet",
    ))]:
        if path.exists():
            raise FileExistsError(path)
    source = (args.repo / "src").resolve()
    modules = (probe.aer_deployed, probe.SIGNAL, probe.C)
    imports = [Path(module.__file__).resolve() for module in modules]
    if any(not path.is_relative_to(source) for path in imports):
        raise RuntimeError("AER imported outside the requested worktree")
    code = probe.aer_deployed._native_code_hashes()
    started = datetime.now(timezone.utc)
    experiment_start = perf_counter()
    days, daily, macro, oracle = probe.load_frozen(args.nas)
    reconstruction, original = load_original_stream(args.nas)
    if code != reconstruction["native_code_sha256"]:
        raise RuntimeError("Current optimized control differs from the reconstructed original-vintage stream build")
    read_seconds = perf_counter() - experiment_start
    place = probe.use_one_performance_cpu()
    print(f"B first compute starting on {len(days)} official C889 days", flush=True)
    decisions, metrics = probe.measure_pass("B", days, daily, macro)
    print(f"B first compute finished in {metrics['wall_seconds']:.3f}s wall", flush=True)
    start = perf_counter()
    audit = verify_full(args.nas, destination, days, daily, macro, oracle, decisions, original, reconstruction)
    audit_wall = perf_counter() - start
    if probe.aer_deployed._native_code_hashes() != code:
        raise RuntimeError("Native source changed during the experiment")
    report = {
        "schema": "c889_first_compute_full_exploration_v1",
        "started_at": started.isoformat(), "completed_at": datetime.now(timezone.utc).isoformat(),
        "date_scope": {"first": days[0], "last": days[-1], "sessions": len(days)},
        "calls_sha256": probe.CALLS, "calendar_sha256": probe.CALENDAR, "policy_sha256": probe.POLICY,
        "reconstruction_receipt_sha256": RECONSTRUCTION_RECEIPT,
        "code_sha256": code, "module_paths": [str(path) for path in imports],
        "runner_ref": probe.file_ref(Path(__file__)), "probe_ref": probe.file_ref(Path(probe.__file__)),
        "env": {"python": probe.sys.executable, "python_version": probe.sys.version,
                "numpy": probe.np.__version__, "pandas": pd.__version__, "pyarrow": probe.pyarrow.__version__,
                "machine": probe.platform.node(), "platform": probe.platform.platform(),
                "numeric_thread_limits": probe.THREAD_SETTINGS, "placement": place},
        "frozen_inputs_and_original_stream_read_wall_seconds": read_seconds,
        "full_arm": metrics, "full_audit_write_and_readback_wall_seconds": audit_wall,
        "from_source_read_through_payload_readback_wall_seconds": perf_counter() - experiment_start,
        "clock_scope": (
            "Fresh B state on resident 25 frozen inputs. Includes causal preparation and daily kernel only. "
            "The separate end-to-end clock includes 25 source reads, archived oracle reads, compute, "
            "artifact writes and readback checks. Use bounded ABBA arms for speed ratios. "
            "The archived full reconstruction clock also included recovery."
        ),
        "full_audit": audit,
    }
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"{audit['canonical_decisions_exact']} full decisions and {audit['targets_exact']['cells']} target cells exact", flush=True)


if __name__ == "__main__":
    main()
