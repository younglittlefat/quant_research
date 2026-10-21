"""NAS-only whole-cell clock and existing performance Gate; DEFAULT STOP.

This tool cannot execute accounts, bind a review, recover a Gate, or retry work.
Start before preparing a real cell; finish only with its original closed proof.
"""
from datetime import datetime, timezone
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

WORKSPACE = Path(__file__).resolve().parents[1]
NAS = Path(r"\\fnos\backtesting_archive\quant_research")
STAGE = "whole_workflow"


def uptime_seconds():
    tick = ctypes.windll.kernel32.GetTickCount64
    tick.restype = ctypes.c_ulonglong
    return tick() / 1000.0


def need(ok, message):
    if not ok:
        raise ValueError(message)


def ref(path):
    path = Path(path).resolve(strict=True)
    raw = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def read(path):
    return json.loads(Path(path).read_bytes())


def pinned(value):
    need(type(value) is dict and set(value) == {"path", "sha256", "bytes"}, "Strict evidence ref required")
    need(ref(value["path"]) == value, "Evidence changed: " + value["path"])
    return read(value["path"])


def save(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
    return ref(path)


def validate_closure(begin, proof):
    q = begin["request"]
    need(proof["schema"] == "Root_solo_native_cell_closure_v1" and proof["author"] == "/root", "Root closure required")
    need(proof["status"] == "passed" and proof["item"] == q["item"] and proof["lane"] == q["lane"], "Wrong or incomplete cell")
    need(proof["review_mode"] == "root_solo_user_authorized" and proof["independent_reviewer"] is False,
         "Review provenance must be truthful")
    need(proof["new_subagents"] == 0 and proof["all_original_accounts_and_financial_fields_verified"] is True,
         "Complete original financial review missing")
    need(proof["financial_differences"] == [] and proof["scientific_promotion"] is False, "Unresolved financial differences")
    need(proof["new_M_calls"] == 1 and proof["saved_tail_or_engineering"] is False, "Only real new normal cells calibrate")
    money, numeric, public = (pinned(proof[key]) for key in ("M_ref", "N_ref", "PUBLIC_ref"))
    need(money["item"] == numeric["item"] == public["item"] == q["item"], "Stage cell identities differ")
    need(money["comparison_id"] == numeric["comparison_id"] == public["comparison_id"] == proof["comparison_id"],
         "Comparison identities differ")
    need(money["financial_stage_calls"] == 1 and money["N_calls"] == money["PUBLIC_calls"] == 0, "Wrong M scope")
    need(numeric["financial_calls"] == numeric["PUBLIC_calls"] == 0 and numeric["unique_account_count"] > 0, "Wrong saved N scope")
    need(public["actual_reviewed_comparisons"] == 1 and public["new_funds"] == 0, "Original PUBLIC incomplete")
    archive = pinned(proof["PUBLIC_archive_ref"])
    need(proof["PUBLIC_archive_ref"] == public["PUBLIC_archive_ref"] and archive["status"] == "passed" and
         archive["proof_ref"]["sha256"] == public["PUBLIC_result_ref"]["sha256"], "PUBLIC archive mismatch")
    final_archive = pinned(proof["NAS_six_archive_ref"])
    need(final_archive["status"] == "passed" and final_archive["files"] == 6 and
         final_archive["proof_ref"]["sha256"] == proof["PUBLIC_ref"]["sha256"], "Final NAS closure missing")
    final = pinned(proof["Root_final_adoption_ref"])
    need(final["author"] == "/root" and final["status"] == "passed" and final["item"] == q["item"], "Final personal adoption missing")
    need(proof["stage_gate_decision_refs"], "Original stage Gates missing")
    for evidence in proof["stage_gate_decision_refs"]:
        decision = pinned(evidence)
        need(decision["allowed"] is True and decision["block"] is None, "An original stage Gate is blocked")
    return True


def run(args):
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity.cell_clock import whole_boundary, stage_table
    root = args.root.resolve()
    need(str(root).lower().startswith(str(NAS).lower() + "\\"), "NAS root required; no D fallback")
    version = ref(__file__)["sha256"]
    if args.phase == "begin":
        need(args.request is not None and not root.exists(), "Exclusive new cell clock required")
        q = read(args.request)
        need(q["schema"] == "Root_solo_whole_workflow_request_v1" and q["author"] == "/root", "Root request required")
        need(type(q["max_Python_workers"]) is int and 1 <= q["max_Python_workers"] <= 3 and
             q["no_subagents"] is True and q["saved_tail_or_engineering"] is False,
             "Real single Agent workflow required")
        need(str(Path(q["gate_root"])).lower().startswith(str(NAS).lower() + "\\"), "NAS Gate required")
        acceptance = pinned(q["acceptance_ref"])
        need(acceptance["entry_version"] == version and acceptance["stage"] == STAGE, "Unaccepted workflow clock")
        root.mkdir(parents=True)
        boundary = whole_boundary()
        begin = {"schema": "native_whole_workflow_begin_v1", "request": q, "request_ref": ref(args.request),
                 "started_UTC": boundary["utc"], "perf_counter": boundary["qpc_ns"] / 1e9,
                 "stage_clock_start_ns": boundary["qpc_ns"],
                 "uptime_seconds": uptime_seconds(),
                 "host": platform.node(), "entry_version": version, "human_seconds": None}
        save(root / "begin.json", begin)
        gate = PerformanceGate(q["gate_root"])
        registered = gate.register(q["lane"], q["comparable_key"], version, q["acceptance_ref"], stage=STAGE, max_inflight=1)
        save(root / "registration.json", registered)
        need(registered["allowed"], "Whole workflow registration STOP")
        reservation = gate.reserve(q["lane"], q["comparable_key"], q["item"], version,
                                   cell_id=q["item"], pilot=registered["pilot_only"], max_inflight=1)
        return save(root / "reservation.json", reservation)
    begin = read(root / "begin.json")
    need(begin["entry_version"] == version and begin["host"] == platform.node(), "Clock code or host changed")
    boundary = whole_boundary()
    elapsed = boundary["qpc_ns"] / 1e9 - begin["perf_counter"]
    uptime = uptime_seconds() - begin["uptime_seconds"]
    need(elapsed > 0 and abs(uptime - elapsed) < 2, "Host reboot or monotonic clock mismatch")
    need(not (root / "observation.json").exists(), "Already closed; preserve original clock")
    need(args.proof is not None, "Closure or failure evidence required")
    proof_ref = ref(args.proof)
    if args.phase == "finish":
        validate_closure(begin, read(args.proof))
    table_ref = None
    if args.phase == "finish" and "stage_clock_start_ns" in begin:
        table = stage_table(root, start_ns=begin["stage_clock_start_ns"],
                            end_ns=boundary["qpc_ns"], cell_id=begin["request"]["item"])
        need(table["absolute_error_seconds"] < 1, "Whole-cell stage table differs")
        table_ref = save(root / "stage-table.json", table)
    q = begin["request"]
    status = "completed" if args.phase == "finish" else "failed"
    reservation = read(root / "reservation.json")
    observation = {"schema": "performance_gate_observation_v1", **reservation, "stage": STAGE,
        "entry_version": version, "status": status, "wall_seconds": elapsed,
        "correctness_passed": status == "completed", "observation_complete": True,
        "failure_code": None if status == "completed" else "original_stage_or_workflow_failure",
        "result_ref": proof_ref, "started_UTC": begin["started_UTC"], "finished_UTC": datetime.now(timezone.utc).isoformat(),
        "all_preparation_wait_failures_and_repairs_included": True, "CPU_seconds": None, "human_seconds": None}
    if table_ref is not None:
        observation["stage_table_ref"] = table_ref
        observation["stage_clock_end_ns"] = boundary["qpc_ns"]
    observation_ref = save(root / "observation.json", observation)
    decision = PerformanceGate(q["gate_root"]).observe(reservation, status=status, wall_seconds=elapsed,
        correctness_passed=status == "completed", observation_complete=True, evidence_ref=observation_ref,
        failure_code=None if status == "completed" else "original_stage_or_workflow_failure")
    decision_ref = save(root / "decision.json", decision)
    need(decision["allowed"], "Whole workflow STOP: " + str(decision["reason"]))
    return decision_ref


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("begin", "finish", "fail"))
    parser.add_argument("--root", type=Path)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--proof", type=Path)
    args = parser.parse_args()
    if not args.phase:
        print("DEFAULT STOP: no Gate, clock, accounts, Central or PUBLIC opened")
        return
    need(args.root is not None and sys.flags.dont_write_bytecode and not sys.flags.optimize, "NAS root and normal Python -B required")
    print(json.dumps(run(args)), flush=True)


if __name__ == "__main__":
    main()
