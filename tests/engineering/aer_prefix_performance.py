"""Replay the retained AER255 Base in an isolated engineering destination."""
from __future__ import annotations

import argparse
import cProfile
import ctypes
import json
import os
from pathlib import Path
import pstats
import sys
import time

from quant_research.adapters import placement

from limited_replay import InsufficientMemory, run_limited


def ref_json(ref, workspace):
    from quant_research.continuity.contracts import verify_ref

    path = verify_ref(ref, workspace)
    if "bytes" in ref and path.stat().st_size != ref["bytes"]:
        raise RuntimeError(f"AER reference length differs: {path}")
    return json.loads(path.read_bytes())


def timed(call):
    wall, cpu = time.perf_counter(), time.process_time()
    result = call()
    return result, {"wall_seconds": time.perf_counter() - wall,
                    "cpu_seconds": time.process_time() - cpu}


def validate_original_prefix(rows, archived_validation, workspace):
    from aer_deployed_validation import _difference, _legacy_calls
    from quant_research.continuity.contracts import verify_ref

    observations = ref_json(archived_validation["observations_ref"], workspace)["rows"]
    early_path = verify_ref(archived_validation["early_ref"], workspace)
    early = [json.loads(line) for line in early_path.read_text(encoding="utf-8").splitlines()]
    if len(observations) != 9 or len(early) != 200:
        raise RuntimeError("AER C889 original observations or target coverage differs")
    cases = []
    for expected, actual in zip([*observations, *early], rows):
        day = expected.get("date") or expected["as_of_date"]
        failed = "date" in expected
        raw_calls = expected.get("original_input_calls") or expected["input_max_dates"]
        calls = [{"name": call["name"], "code": call["code"], "rows": call["rows"],
                  "max_date": call.get("max_date", call.get("max"))} for call in raw_calls]
        call_diff = _difference(calls, _legacy_calls(actual["input_max_dates"]))
        if failed:
            training = expected["original_training_record"]
            decision_diff = _difference(expected["original_error"], actual.get("original_error"))
            status_ok = (training["required_rows"] == 504 and training["complete_rows"] < 504 and
                         training["minimum_gate_passed"] is False and expected["actual_target_event"] is False and
                         expected["new_prediction_or_target"] is None and actual["decision"] is None and
                         actual["instruction_status"] == "NO_NEW_INSTRUCTION" and actual["actual_target_event"] is False)
        else:
            decision_diff = _difference(expected["decision"], actual["decision"])
            status_ok = actual["instruction_status"] == "RETURNED_TARGET" and actual["actual_target_event"] is True
        if day != actual["as_of_date"] or call_diff or decision_diff or not status_ok:
            raise RuntimeError(f"AER C889 original prefix differs on {day}: {call_diff or decision_diff}")
        cases.append({"date": day, "kind": "original_no_instruction" if failed else "original_target", "exact": True})
    return cases


def verify_cohort_readback(runtime, manifest_ref, rows, workspace):
    import pandas as pd

    manifest = runtime.load_base(manifest_ref, workspace=workspace)
    result = {}
    for cohort in ("cash_start_2020", "continuous"):
        targets, receipts = runtime.load_c889_base_prefixes(
            manifest["decisions_ref"], manifest["batch_result_ref"],
            policy_ref=manifest["c889_policy_ref"], calendar_ref=manifest["calendar_ref"],
            cohort=cohort, workspace=workspace)
        saved = rows if cohort == "continuous" else [row for row in rows if row["as_of_date"] <= "2020-12-31"]
        dates = pd.DatetimeIndex([row["as_of_date"] for row in saved])
        weights = [(row["decision"] or {}).get("target_weights", {}) for row in saved]
        pd.testing.assert_frame_equal(targets, pd.DataFrame(weights, index=dates).fillna(0.0), check_exact=True)
        scores = [(row["decision"] or {}).get("metadata", {}).get("model_score") for row in saved]
        pd.testing.assert_series_equal(receipts["model_score"], pd.Series(scores, name="model_score"), check_exact=True)
        no_instruction = receipts["instruction_status"].eq("NO_NEW_INSTRUCTION")
        failed_dates = receipts.loc[no_instruction, "formation_date"].dt.strftime("%Y-%m-%d").tolist()
        if (not receipts["formation_date"].index.equals(pd.RangeIndex(len(dates))) or
                not pd.DatetimeIndex(receipts["formation_date"]).equals(dates) or
                failed_dates != list(runtime.C889_NO_INSTRUCTION) or
                not receipts["actual_target_event"].equals(~no_instruction.rename("actual_target_event"))):
            raise RuntimeError(f"AER C889 readback status or coverage differs for {cohort}")
        result[cohort] = {"rows": len(dates), "targets_exact": True, "model_scores_exact": True,
                          "no_instruction_dates": failed_dates,
                          "actual_target_events": int(receipts["actual_target_event"].sum())}
    return result


def run_worker(args):
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    if not kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), 1 << args.cpu):
        raise OSError(ctypes.get_last_error(), "AER benchmark could not pin the CPU")
    pinned = placement.apply()
    if pinned["cpus"] != [args.cpu] or not pinned["eco_qos_disabled"]:
        raise RuntimeError(f"AER benchmark placement differs: {pinned}")
    args.destination.mkdir(parents=True, exist_ok=False)

    import pandas as pd
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.contracts import verify_ref
    from quant_research_signal_runtime import aer_deployed as runtime

    workspace = Path(args.workspace).resolve()
    expected_src = Path(os.environ["PYTHONPATH"]).resolve()
    if not Path(runtime.__file__).is_relative_to(expected_src):
        raise RuntimeError(f"AER benchmark imported unexpected code: {runtime.__file__}")
    base_ref = json.loads(args.base_ref.read_bytes())
    base = ref_json(base_ref, workspace)
    if args.arm == "A" and runtime._native_code_hashes() != base["code_files"]:
        raise RuntimeError("AER benchmark baseline bytes differ from the archived Base")
    archived_batch = ref_json(base["batch_result_ref"], workspace)
    archived_validation = ref_json(base["validation_ref"], workspace)
    sessions = runtime._c889_sessions(base["calendar_ref"], "2026-11-17", workspace)
    if len(sessions) != 1665 or len(archived_validation["cases"]) != 209:
        raise RuntimeError("AER255 benchmark calendar or original coverage differs")

    if args.profile:
        daily, macros, _manifest = runtime.load_sources(base["source_ref"], workspace=workspace)
        profile = cProfile.Profile()
        extra = ({"calculations": runtime.signal._StreamCalculations()}
                 if hasattr(runtime.signal, "_StreamCalculations") else {})
        for date in (sessions[20], sessions[208], sessions[209], sessions[700], sessions[-1]):
            profile.runcall(runtime.signal._compute_c889_base_decision, date, daily=daily, **macros, **extra)
        profile.dump_stats(str(args.destination / "prefix.pstats"))
        pstats.Stats(profile).sort_stats("cumulative").print_stats(36)
        return

    stream = args.destination / "stream"
    selected = args.sample
    if selected:
        daily, macros, _manifest = runtime.load_sources(base["source_ref"], workspace=workspace)
        expected = {}
        saved = verify_ref(base["decisions_ref"], workspace)
        groups = [[*sessions[:10], "2020-11-13", "2020-11-16"],
                  [day for day in sessions if "2022-12-29" <= day <= "2023-01-05"], sessions[-6:]]
        days = [day for group in groups for day in group]
        for line in saved.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["as_of_date"] in days:
                expected[row["as_of_date"]] = row

        extra = ({"calculations": runtime.signal._StreamCalculations()}
                 if hasattr(runtime.signal, "_StreamCalculations") else {})

        def sample(group):
            for day in group:
                try:
                    actual = runtime.signal._compute_c889_base_decision(day, daily=daily, **macros, **extra)
                except RuntimeError as exc:
                    if expected[day].get("original_error") != f"RuntimeError: {exc}":
                        raise
                    actual = None
                if actual != expected[day]["decision"]:
                    raise RuntimeError(f"AER sample differs on {day}")

        measurements = []
        for group in groups:
            _, elapsed = timed(lambda: sample(group))
            measurements.append({"sessions": group, **elapsed})
        total = {metric: sum(row[metric] for row in measurements) for metric in ("wall_seconds", "cpu_seconds")}
        write_json(args.destination / "sample.json", {"timing": total, "groups": measurements,
            "code_files": runtime._native_code_hashes(), "placement": pinned,
            "environment": runtime.environment_identity(), "exact_decisions": len(days),
            "memory": placement.process_memory(os.getpid()), "executable": sys.executable})
        return

    def generate():
        return runtime.generate_c889_base_stream(
            base["source_ref"], sessions, stream, policy_ref=base["c889_policy_ref"],
            calendar_ref=base["calendar_ref"], cohort="continuous", workspace=workspace)

    generated, cold = timed(generate)
    reused, warm = timed(generate)
    if generated != reused:
        raise RuntimeError("AER fresh and reused stream references differ")
    archived = verify_ref(base["decisions_ref"], workspace)
    decisions = verify_ref(generated["decisions_ref"], workspace)
    archive_bytes, actual_bytes = archived.read_bytes(), decisions.read_bytes()
    if archive_bytes != actual_bytes:
        for old, new in zip(archive_bytes.splitlines(), actual_bytes.splitlines()):
            if old != new:
                raise RuntimeError(f"AER255 replay first differing row {json.loads(old)['as_of_date']}")
        raise RuntimeError("AER255 replay byte count or line terminators differ")
    batch = ref_json(generated["batch_result_ref"], workspace)
    archived_identity = dict(archived_batch["identity"])
    replay_identity = dict(batch["identity"])
    if (archived_identity.pop("native_code_sha256") != base["code_files"] or
            replay_identity.pop("native_code_sha256") != runtime._native_code_hashes() or
            archived_identity != replay_identity or
            {key: val for key, val in batch.items() if key not in {"identity", "decisions_ref"}} !=
            {key: val for key, val in archived_batch.items() if key not in {"identity", "decisions_ref"}}):
        raise RuntimeError("AER255 replay batch metadata differs from archived batch")
    rows = [json.loads(line) for line in actual_bytes.splitlines()]
    cases = validate_original_prefix(rows, archived_validation, workspace)
    if (len(rows) != len(sessions) or
            [row["as_of_date"] for row in rows if row["instruction_status"] == "NO_NEW_INSTRUCTION"] !=
            list(runtime.C889_NO_INSTRUCTION) or
            [case["date"] for case in cases] != [case["date"] for case in archived_validation["cases"]] or
            len(cases) != 209):
        raise RuntimeError("AER255 original 209-row equivalence differs")
    validation = {"status": "passed", "source_ref": base["source_ref"], "calendar_ref": base["calendar_ref"],
                  "policy_ref": base["c889_policy_ref"], "cases": cases,
                  "native_source_sha256": runtime._native_code_hashes(),
                  "compared_archived_base_ref": base_ref, "compared_replay_refs": generated,
                  "original_observations_ref": archived_validation["observations_ref"],
                  "original_early_ref": archived_validation["early_ref"]}
    validation_path = args.destination / "validation.json"
    write_json(validation_path, validation)
    validation_ref = runtime._ref(validation_path)
    manifest_ref = runtime.freeze_base(base["source_ref"], sessions, args.destination,
        calendar_ref=base["calendar_ref"], validation_ref=validation_ref,
        c889_policy_ref=base["c889_policy_ref"], workspace=workspace)
    cohort_readback = verify_cohort_readback(runtime, manifest_ref, rows, workspace)
    receipt = {"arm": args.arm, "base_ref": base_ref,
        "code_files": runtime._native_code_hashes(), "runtime_module": runtime.__file__,
        "placement": pinned, "memory": placement.process_memory(os.getpid()),
        "cold_cache": "empty stream destination; OS and NAS caches not flushed",
        "cold": cold, "reuse": warm, "references": generated, "exact_rows": len(rows),
        "exact_original_209_cases": len(cases), "original_no_instruction": list(runtime.C889_NO_INSTRUCTION),
        "batch_identity_mapping": ["decisions_ref.path", "identity.native_code_sha256"],
        "replay_base_ref": manifest_ref, "cohort_readback": cohort_readback,
        "environment": runtime.environment_identity(),
        "executable": sys.executable, "pandas": pd.__version__}
    if args.compare_a is not None:
        baseline = json.loads(args.compare_a.read_bytes())
        if (args.arm != "B" or baseline["arm"] != "A" or baseline["base_ref"] != base_ref or
                baseline["placement"]["cpus"] != pinned["cpus"] or baseline["exact_rows"] != len(rows) or
                baseline["references"]["decisions_ref"]["sha256"] != generated["decisions_ref"]["sha256"]):
            raise RuntimeError("AER255 baseline timing arm is not comparable")
        receipt["baseline_receipt_ref"] = runtime._ref(args.compare_a)
        receipt["B_over_A"] = {mode: {metric: receipt[mode][metric] / baseline[mode][metric]
                                   for metric in receipt[mode] if baseline[mode][metric] > 0}
                               for mode in ("cold", "reuse")}
    write_json(args.destination / "receipt.json", receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--base-ref", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--cpu", required=True, type=int)
    parser.add_argument("--arm", required=True, choices=("A", "B"))
    parser.add_argument("--compare-a", type=Path)
    parser.add_argument("--memory-limit-gib", type=int, default=8, choices=(1, 8))
    parser.add_argument("--minimum-available-gib", type=int, default=0, choices=(0, 4))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--profile", action="store_true")
    mode.add_argument("--sample", action="store_true")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        run_worker(args)
        return
    try:
        status = run_limited(__file__, [*sys.argv[1:], "--worker"], limit_bytes=args.memory_limit_gib * 1024**3,
                             minimum_available_bytes=args.minimum_available_gib * 1024**3,
                             receipt_path=args.destination / "memory-guard.json")
    except InsufficientMemory as exc:
        parser.exit(2, f"{exc}\n")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
