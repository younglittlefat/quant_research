"""Engineering-only AER source retention and exact live-call comparison.

The older project is imported only for the oracle comparison, never by runtime.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, nullcontext
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research_signal_runtime import aer_deployed


def _query(sql, params):
    import pymysql
    connection = pymysql.connect(
        host=os.environ["MYSQL_HOST"], port=int(os.environ.get("MYSQL_PORT", "3306")),
        user=os.environ["MYSQL_USER"], password=os.environ["MYSQL_PASSWORD"],
        database=os.environ["MYSQL_DATABASE"], charset=os.environ.get("MYSQL_CHARSET", "utf8mb4"),
        cursorclass=pymysql.cursors.DictCursor, autocommit=True,
    )
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return pd.DataFrame(cursor.fetchall())
    finally:
        connection.close()


def _difference(expected, actual, path=""):
    if type(expected) is not type(actual):
        return {"path": path, "expected_type": type(expected).__name__,
                "actual_type": type(actual).__name__, "expected": str(expected)[:200],
                "actual": str(actual)[:200]}
    if isinstance(expected, dict):
        if expected.keys() != actual.keys():
            return {"path": path, "expected_keys": list(expected), "actual_keys": list(actual)}
        for key in expected:
            diff = _difference(expected[key], actual[key], path + "." + str(key))
            if diff:
                return diff
        return None
    if isinstance(expected, list):
        if len(expected) != len(actual):
            return {"path": path, "expected_len": len(expected), "actual_len": len(actual)}
        for index, (left, right) in enumerate(zip(expected, actual)):
            diff = _difference(left, right, path + f"[{index}]")
            if diff:
                return diff
        return None
    if expected != actual:
        return {"path": path, "expected": expected, "actual": actual}
    return None


def _legacy_calls(calls):
    names = {"shibor": "fetch_shibor", "hsgt": "fetch_hsgt",
             "yields": "fetch_yield_curve", "lpr": "fetch_lpr"}
    result = []
    for call in calls:
        source = call["source"]
        result.append({"name": "fetch_daily" if source.startswith("daily_") else names[source],
                       "code": source[6:] if source.startswith("daily_") else None,
                       "rows": call["rows"], "max_date": call["max_date"]})
    return result


def _run_c889(args, source_ref, summary, destination):
    """Engineering-only comparison against all archived early successes/failures."""
    proof_ref = json.loads(Path(args.c889_proof_ref).read_bytes())
    workspace = Path("D:/git/quant-research")
    proof = json.loads(verify_ref(proof_ref, workspace).read_bytes())
    require(proof.get("cohort") == "continuous" and
            proof.get("policy_ref", {}).get("sha256") == aer_deployed.C889_POLICY_SHA and
            proof.get("source_parts", {}).get("early_ref", {}).get("sha256") ==
            "9b7de8296fe830d011cb32959248cf5dea7cf8ef640c284906f5b7f83c6e529c",
            "AER C889 archived proof identity differs")
    aer_deployed._c889_policy(proof["policy_ref"], "continuous", workspace)
    early = [json.loads(line) for line in verify_ref(
        proof["source_parts"]["early_ref"], workspace).read_text(encoding="utf-8").splitlines()]
    observations = json.loads(verify_ref(
        proof["no_new_instruction_observations_ref"], workspace).read_bytes())["rows"]
    require(len(early) == 200 and len(observations) == 9 and
            [row["date"] for row in observations] == list(aer_deployed.C889_NO_INSTRUCTION),
            "AER C889 200/9 archived coverage differs")
    calendar_ref = json.loads(Path(args.c889_calendar_ref).read_bytes())
    sessions = aer_deployed._c889_sessions(calendar_ref, args.end, workspace)
    require(sessions[0] == "2020-01-02" and sessions[-1] == args.end,
            "AER C889 latest official stream scope differs")
    summary.update({"c889_proof_ref": proof_ref, "policy_ref": proof["policy_ref"],
                    "calendar_ref": calendar_ref, "full_stream_dates": len(sessions),
                    "early_ref": proof["source_parts"]["early_ref"],
                    "observations_ref": proof["no_new_instruction_observations_ref"],
                    "expected_failures": 9, "expected_successes": 200,
                    "status": "running"})
    code_before = aer_deployed._native_code_hashes()
    stream_root = Path(args.c889_stream_root)
    receipt_path = stream_root / "stream.partial.json"
    completed = json.loads(receipt_path.read_bytes())["completed_dates"] if receipt_path.exists() else 0
    if completed < args.c889_limit:
        aer_deployed.generate_c889_base_stream(
            source_ref, sessions, stream_root, policy_ref=proof["policy_ref"],
            calendar_ref=calendar_ref, cohort="continuous", workspace=workspace,
            max_new_dates=args.c889_limit - completed)
    partial = stream_root / "decisions.partial.jsonl"
    prior = json.loads(receipt_path.read_bytes())
    require(prior["identity"]["source_ref"] == source_ref and
            prior["identity"]["native_code_sha256"] == code_before and
            prior["identity"]["calendar_ref"] == calendar_ref and
            prior["identity"]["c889_policy_ref"] == proof["policy_ref"] and
            prior["partial_sha256"] == file_hash(partial) and
            aer_deployed._verify_rows(partial, sessions, c889=True) == prior["completed_dates"] and
            prior["completed_dates"] >= args.c889_limit,
            "AER C889 partial source, code, calendar or rows differ")
    generated = [json.loads(line) for line in partial.read_text(encoding="utf-8").splitlines()]
    for expected, actual in zip([*observations, *early][:args.c889_limit], generated):
        day = expected.get("date") or expected["as_of_date"]
        expected_calls = expected.get("original_input_calls") or expected["input_max_dates"]
        expected_calls = [{"name": call["name"], "code": call["code"],
                           "rows": call["rows"],
                           "max_date": call.get("max_date", call.get("max"))}
                          for call in expected_calls]
        call_diff = _difference(expected_calls, _legacy_calls(actual["input_max_dates"]))
        if "date" in expected:
            training = expected["original_training_record"]
            require(training["required_rows"] == 504 and
                    training["complete_rows"] < 504 and
                    training["minimum_gate_passed"] is False and
                    expected["actual_target_event"] is False and
                    expected["new_prediction_or_target"] is None,
                    "AER C889 archived original failure semantics differ")
            decision_diff = _difference(expected["original_error"], actual.get("original_error"))
            if actual["decision"] is not None or actual["instruction_status"] != "NO_NEW_INSTRUCTION" or actual["actual_target_event"] is not False:
                decision_diff = {"path": "no_instruction_row", "expected": None, "actual": actual}
        else:
            decision_diff = _difference(expected["decision"], actual["decision"])
            if actual["instruction_status"] != "RETURNED_TARGET" or actual["actual_target_event"] is not True:
                decision_diff = {"path": "target_status", "expected": True, "actual": actual}
        case = {"date": day, "kind": "original_no_instruction" if "date" in expected else "original_target",
                "exact": call_diff is None and decision_diff is None,
                "call_difference": call_diff, "decision_difference": decision_diff}
        summary["cases"].append(case)
        write_json(destination / "receipt.json", summary)
        if not case["exact"]:
            summary["status"] = "failed"
            break
    if summary["status"] == "running":
        require(aer_deployed._native_code_hashes() == code_before,
                "AER C889 native code changed during validation")
        summary["status"] = "passed" if len(summary["cases"]) == 209 else "partial_exact"
    summary["stream_partial_ref"] = aer_deployed._ref(partial)
    summary["stream_partial_receipt_ref"] = aer_deployed._ref(receipt_path)
    write_json(destination / "receipt.json", summary)
    return summary


def _frozen_oracle(compute, service, day, daily, macros):
    """Engineering oracle: old calculation, identical retained source frames."""
    from scripts.research.adaptive_etf_rotation.smoke import (
        adaptive_etf_rotation_multi_window_backtest as smoke)
    from scripts.research.adaptive_etf_rotation.attribution import (
        adaptive_etf_rotation_macro_liquidity_gate_audit as macro,
        adaptive_etf_rotation_single_external_signal_audit as external)
    with ExitStack() as stack:
        stack.enter_context(patch.object(service, "_ensure_adaptive_etf_mysql_env_defaults",
                                         lambda: None))
        stack.enter_context(patch.object(smoke, "connect_mysql", lambda: nullcontext(None)))
        stack.enter_context(patch.object(smoke, "fetch_daily",
                                         lambda _connection, code, _kind: daily[code].copy()))
        for module, name, frame in (
            (macro, "fetch_shibor", macros["shibor"]),
            (macro, "fetch_hsgt", macros["hsgt"]),
            (macro, "fetch_yield_curve", macros["yields"]),
            (external, "fetch_lpr", macros["lpr"])):
            stack.enter_context(patch.object(module, name,
                                             lambda _connection, data=frame: data.copy()))
        return compute(day, params={})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--destination", required=True)
    parser.add_argument("--source-ref")
    parser.add_argument("--end", default="2026-11-13")
    parser.add_argument("--dates", nargs="*", default=[])
    parser.add_argument("--oracle-root", default="D:/git/backtesting")
    parser.add_argument("--c889-proof-ref")
    parser.add_argument("--c889-calendar-ref")
    parser.add_argument("--c889-stream-root")
    parser.add_argument("--c889-limit", type=int, default=209)
    parser.add_argument("--frozen-oracle", action="store_true")
    args = parser.parse_args()
    destination = Path(args.destination)
    destination.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    if args.source_ref:
        source_ref = json.loads(Path(args.source_ref).read_bytes())
    else:
        source_ref = aer_deployed.retain_sources(_query, destination / "sources", end=args.end)
    write_json(destination / "source-ref.json", source_ref)
    manifest = json.loads(Path(source_ref["path"]).read_bytes())
    summary = {"source_ref": source_ref, "source_last_dates": {
        name: item["last_date"] for name, item in manifest["tables"].items()},
        "cases": [], "full_daily_prefix_status": "not_run",
        "native_source_sha256": {
            package + "/" + name: file_hash(Path(__file__).parents[2] / "src" / package / name)
            for package, name in (
                ("quant_research_signals", "aer_deployed.py"),
                ("quant_research_signals", "aer_deployed_components.py"),
                ("quant_research_signal_runtime", "aer_deployed.py"),
            )},
        "oracle_source_sha256": file_hash(
            Path(args.oracle_root) / "web_api/services/research_top1_signal_adaptive_etf.py"),
    }
    if args.c889_proof_ref:
        _run_c889(args, source_ref, summary, destination)
        summary["seconds"] = time.perf_counter() - started
        write_json(destination / "receipt.json", summary)
        print(json.dumps({"status": summary["status"], "cases": len(summary["cases"]),
                          "first_difference": next((row for row in summary["cases"] if not row["exact"]), None),
                          "seconds": summary["seconds"]}, ensure_ascii=False))
        return
    if args.dates:
        sys.path.insert(0, args.oracle_root)
        from web_api.services import research_top1_signal_adaptive_etf as service
        from web_api.services.research_top1_signal_adaptive_etf import _compute_adaptive_etf_true_top1_decision
        frozen_daily, frozen_macros = (aer_deployed.load_sources(source_ref)[:2]
                                        if args.frozen_oracle else (None, None))
        for date in args.dates:
            began = time.perf_counter()
            cpu = time.process_time()
            actual, provenance = aer_deployed.generate(source_ref, as_of_date=date)
            native_wall = time.perf_counter() - began
            native_cpu = time.process_time() - cpu
            oracle_began = time.perf_counter()
            oracle_cpu = time.process_time()
            if args.frozen_oracle:
                expected = _frozen_oracle(_compute_adaptive_etf_true_top1_decision,
                                          service, date, frozen_daily, frozen_macros)
            else:
                expected = _compute_adaptive_etf_true_top1_decision(date, params={})
            oracle_wall = time.perf_counter() - oracle_began
            oracle_cpu_seconds = time.process_time() - oracle_cpu
            diff = _difference(expected, actual)
            case = {"date": date, "exact": diff is None, "first_difference": diff,
                    "oracle_input_basis": "same_retained_source" if args.frozen_oracle else "live_database",
                    "seconds": time.perf_counter() - began, "native_wall_seconds": native_wall,
                    "native_cpu_seconds": native_cpu, "oracle_wall_seconds": oracle_wall,
                    "oracle_cpu_seconds": oracle_cpu_seconds, "provenance": provenance}
            write_json(destination / f"decision-{date}.json", actual)
            write_json(destination / f"oracle-{date}.json", expected)
            summary["cases"].append(case)
            write_json(destination / "receipt.json", summary)
            if diff:
                break
    summary["seconds"] = time.perf_counter() - started
    write_json(destination / "receipt.json", summary)
    print(json.dumps({"source_ref": source_ref,
                      "cases": [{key: row[key] for key in ("date", "exact", "first_difference", "seconds",
                                                    "native_wall_seconds", "native_cpu_seconds",
                                                    "oracle_wall_seconds", "oracle_cpu_seconds")}
                                for row in summary["cases"]],
                      "seconds": summary["seconds"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
