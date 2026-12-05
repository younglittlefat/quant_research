"""Classify already-frozen 2020 Base decision equality without running funds.

This compares the completed native engineering output with its independently
signed original Python decision table. It does not use old orders to generate
new decisions, rederive signals, certify PIT, sign, or admit a service.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import struct
import sys
import time
import traceback
import uuid

import pandas as pd

from trend_replay_fixture import ENGINEERING, WORKSPACE, archive, engineering_store, identity, verify_originals, write_json


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: trend_signal_decision_audit_fixture.py <account-proof> <proof-sha256>")
    started = time.perf_counter()
    store = engineering_store()
    root = ENGINEERING.resolve(strict=True)
    proof_path = Path(sys.argv[1]).resolve(strict=True)
    if not proof_path.is_relative_to(root):
        raise RuntimeError("account proof outside engineering archive")
    proof_ref = identity(proof_path)
    if proof_ref["sha256"] != sys.argv[2] or identity(store.resolve(proof_ref["sha256"]))["bytes"] != proof_ref["bytes"]:
        raise RuntimeError("account proof digest or archive differs")
    proof = json.loads(proof_path.read_bytes())
    attempt = json.loads(store.resolve(proof["attempt"]["sha256"]).read_bytes())
    frozen = json.loads(store.resolve(attempt["spec"]["sha256"]).read_bytes())
    if (proof["run_id"] != attempt["run_id"] or frozen["run_id"] != proof["run_id"]
            or proof["role"] != "deployed" or proof["returncode"] != 0):
        raise RuntimeError("account proof is not the frozen native Base")
    old_store, originals = verify_originals()
    if originals != frozen["originals"]:
        raise RuntimeError("signed original account matrix differs")
    decision_refs = [row for row in frozen["original_account"]["evidence"]
                     if Path(row["path"]).name == "decisions.parquet"]
    if len(decision_refs) != 1:
        raise RuntimeError("no unique signed original decision table")
    frozen_at = time.perf_counter()
    audit_id = uuid.uuid4().hex
    folder = root / "proofs" / f"trend62-decision-signal-comparison-{audit_id}"
    folder.mkdir(parents=True, exist_ok=False)
    spec, detail, proof_file = (folder / name for name in ("spec.json", "comparison.json", "proof.json"))
    write_json(spec, {"schema":"qr-trend62-signed-decision-component-comparison-v1",
        "run_id":audit_id, "environment":"engineering", "account_proof":proof_ref,
        "account_output":proof["output"], "account_attempt":proof["attempt"],
        "original_artifact":originals[frozen["chosen_cohort"]]["artifact"],
        "original_decisions":decision_refs[0], "source_packet":frozen["source_packet"],
        "sources":frozen["sources"], "python":sys.version, "python_executable":sys.executable,
        "comparison":"every result_json key, list order, scalar type and f64 bits, also the exact full JSON string",
        "scope":"comparison to signed historical provider decisions; no new account and no signal rederivation",
        "stop_rule":"archive full mismatch evidence; never generate orders from the signed result"})
    archive(store, [identity(spec), identity(Path(__file__).resolve())])
    archive_at = time.perf_counter()
    try:
        actual_ref = proof["output"]
        output_path = store.resolve(actual_ref["sha256"])
        original_path = old_store.resolve(decision_refs[0]["sha256"])
        if identity(output_path)["bytes"] != actual_ref["bytes"] or identity(original_path)["bytes"] != decision_refs[0]["bytes"]:
            raise RuntimeError("account or original table bytes differ")
        actual = json.loads(output_path.read_bytes())["decisions"]
        expected = pd.read_parquet(original_path)
        counts = defaultdict(lambda: {"checked":0, "mismatches":0, "first":[]})
        components = defaultdict(Counter)

        def check(category, path, a, b):
            record = counts[category]
            record["checked"] += 1
            if isinstance(b, dict) and isinstance(a, dict):
                if set(a) != set(b):
                    record["mismatches"] += 1
                    if len(record["first"]) < 12:
                        record["first"].append({"path":path,"field":"keys"})
                for key in sorted(set(a) & set(b)):
                    check(category, path+"."+key, a[key], b[key])
            elif isinstance(b, list) and isinstance(a, list):
                if len(a) != len(b):
                    record["mismatches"] += 1
                    if len(record["first"]) < 12:
                        record["first"].append({"path":path,"field":"length"})
                for i, (left, right) in enumerate(zip(a,b)):
                    check(category, f"{path}[{i}]", left, right)
            else:
                equal = type(a) is type(b)
                if equal and isinstance(b, float):
                    equal = struct.pack("<d", a) == struct.pack("<d", b)
                elif equal:
                    equal = a == b
                if not equal:
                    record["mismatches"] += 1
                    if len(record["first"]) < 12:
                        record["first"].append({"path":path,"actual":a,"expected":b})

        if len(actual) != len(expected):
            raise RuntimeError("native and signed decision day counts differ")
        json_differences = 0
        for index, (new, row) in enumerate(zip(actual, expected.itertuples(index=False), strict=True)):
            if new["formation_date"] != row.formation_date or new["execution_in_window"] != row.execution_in_window:
                raise RuntimeError("formation date or execution window differs")
            json_differences += int(new["result_json"] != row.result_json)
            left, right = json.loads(new["result_json"]), json.loads(row.result_json)
            if set(left) != set(right):
                raise RuntimeError("result JSON top-level fields differ")
            for category in sorted(right):
                check(category, f"day[{index}].{category}", left[category], right[category])
            for run in right["component_runs"]:
                component = components[run["component_id"]]
                component["days"] += 1
                component["observed_symbol_days"] += len(run["signals"])
                for signal in run["signals"].values():
                    component[f"event_{int(signal)}"] += 1
        measured_at = time.perf_counter()
        comparisons = {name:dict(value) for name, value in sorted(counts.items())}
        mismatches = json_differences + sum(row["mismatches"] for row in comparisons.values())
        write_json(detail, {"schema":"qr-trend62-decision-component-comparison-result-v1",
            "days":len(actual), "exact_json_differences":json_differences,
            "components":{name:dict(value) for name,value in sorted(components.items())},
            "by_result_field":comparisons, "mismatches":mismatches})
        status = "passed" if mismatches == 0 else "failed"
        write_json(proof_file, {"schema":"qr-trend62-decision-component-comparison-proof-v1",
            "run_id":audit_id, "status":status, "spec":identity(spec), "comparison":identity(detail),
            "account_proof":proof_ref, "scope":"signed historical Base decision comparison only",
            "not_independent_signal_rederivation":True,
            "seconds":{"prerequisites":frozen_at-started,"freeze_archive_readback":archive_at-frozen_at,
                       "read_and_compare":measured_at-archive_at}})
        archive(store, [identity(detail), identity(proof_file)])
        print(json.dumps({"run_id":audit_id,"status":status,"mismatches":mismatches,
                          "proof":identity(proof_file),"comparison":identity(detail),
                          "wall_seconds":time.perf_counter()-started},ensure_ascii=False))
        return 0 if status == "passed" else 1
    except Exception:
        failure = folder / "exception.log"
        failure.write_text(traceback.format_exc(), encoding="utf-8")
        archive(store, [identity(failure)])
        raise


if __name__ == "__main__":
    raise SystemExit(main())
