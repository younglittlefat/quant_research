"""Freeze and compare all TREND62 historical formation targets, without funds.

Expected targets come from the original independently signed role accounts.
Their orders, holdings and profits are never supplied to the Rust calculation.
This is a cross-language historical oracle comparison; the formation calculation
shares the Rust replay formula and is not an independent Rust implementation.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback
import uuid

import numpy as np
import pandas as pd

from trend_signal_csv_fixture import PACKET, EXPECTED_PACKET, ENGINEERING, WORKSPACE, identity, write_json
from trend_replay_fixture import archive, engineering_store, verify_originals, wait_measured

ROLES = ("candidate", "control:cash", "control:direct_parent", "control:simple_transfer", "control:state_parent")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--build-manifest", required=True)
    parser.add_argument("--cohort", choices=("continuous", "cash_start_2020"), required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    store = engineering_store()
    root = ENGINEERING.resolve(strict=True)
    build_path = Path(args.build_manifest).resolve(strict=True)
    if not build_path.is_relative_to(root):
        raise RuntimeError("signed-target test build outside engineering root")
    build_ref = identity(build_path)
    if identity(store.resolve(build_ref["sha256"]))["bytes"] != build_ref["bytes"]:
        raise RuntimeError("build manifest archive differs")
    build = json.loads(build_path.read_bytes())
    if build.get("schema") != "qr-trend62-signed-target-check-build-v1" or build.get("environment") != "engineering":
        raise RuntimeError("unsupported signed-target test build")
    exe = Path(build["executable"]["path"]).resolve(strict=True)
    if not exe.is_relative_to(root):
        raise RuntimeError("signed-target test executable outside engineering root")
    exe_ref = identity(exe)
    if (exe_ref["sha256"] != build["executable"]["sha256"] or exe_ref["bytes"] != build["executable"]["bytes"]
            or identity(store.resolve(exe_ref["sha256"]))["bytes"] != exe_ref["bytes"]):
        raise RuntimeError("signed-target executable differs from frozen build")
    files = {str(path.relative_to(WORKSPACE)).replace("\\", "/")
             for path in (WORKSPACE / "rust/backtest-service/src").glob("*.rs")}
    files.update(("rust/backtest-service/Cargo.toml", "rust/backtest-service/Cargo.lock",
                  "rust/backtest-service/tests/trend_signal_signed_check.rs"))
    if set(build["files"]) != files:
        raise RuntimeError("signed-target build source inventory differs")
    for name, digest in build["files"].items():
        ref = identity(WORKSPACE / name)
        if ref["sha256"] != digest or identity(store.resolve(digest))["bytes"] != ref["bytes"]:
            raise RuntimeError(f"signed-target build source changed: {name}")
    build_checked = time.perf_counter()
    old_store, originals = verify_originals()
    signed_checked = time.perf_counter()
    packet_ref = identity(PACKET)
    if packet_ref["sha256"] != EXPECTED_PACKET or packet_ref["bytes"] != 1354365:
        raise RuntimeError("frozen source packet differs")
    packet = json.loads(PACKET.read_bytes())
    cohort = packet["cohorts"][args.cohort]
    source_refs = {}
    for name in ("quotes", "events", "runtime"):
        expected = cohort["references"][name]
        actual = identity(Path(expected["path"]))
        if actual["sha256"] != expected["sha256"] or actual["bytes"] != expected["bytes"]:
            raise RuntimeError(f"frozen source changed: {name}")
        source_refs[name] = actual
    symbols = cohort["base_policy"]["assets"]
    if len(symbols) != 20 or len(set(symbols)) != 20:
        raise RuntimeError("frozen pool differs")
    references = {}
    for role in ROLES:
        matches = [row for row in originals[args.cohort]["accounts"]
                   if row["role"] == role and row["scenario"] == "normal"]
        if len(matches) != 1:
            raise RuntimeError("signed role matrix differs")
        refs = [ref for ref in matches[0]["evidence"] if Path(ref["path"]).name == "targets.parquet"]
        if len(refs) != 1 or identity(old_store.resolve(refs[0]["sha256"]))["bytes"] != refs[0]["bytes"]:
            raise RuntimeError("signed target reference differs")
        references[role] = {"computation_id":matches[0]["computation_id"],"target":refs[0]}
    checked = time.perf_counter()
    run_id = uuid.uuid4().hex
    folder = root / "proofs" / f"trend62-signed-formations-{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    spec, fixture, output, stdout, stderr, proof, timing = (folder / name for name in
        ("spec.json", "input.json", "comparison.json", "stdout.log", "stderr.log", "proof.json", "timing.json"))
    write_json(spec, {"schema":"qr-trend62-signed-target-check-freeze-v1","run_id":run_id,"environment":"engineering",
        "cohort":args.cohort,"source_packet":packet_ref,"sources":source_refs,"symbols":symbols,
        "signed_original":originals[args.cohort],"expected_target_tables":references,
        "rust_build":build_ref,"rust_executable":exe_ref,
        "comparison":"every role, formation date and pool symbol by exact f64 bits",
        "scope":"signal formation only; signed targets are expected output, never decision inputs",
        "limitations":["shared Rust formation formula with native replay","not an independent Rust implementation",
                       "not a funded account, PIT certification, signed result or service admission"],
        "stop_rule":"preserve all errors, counts and differing bits; never reclassify a failure",
        "python":sys.version,"python_executable":sys.executable,"platform":platform.platform()})
    archive(store, [identity(spec), identity(Path(__file__).resolve()), identity(Path(__file__).with_name("trend_replay_fixture.py"))])
    spec_archived = time.perf_counter()
    try:
        runtime = json.loads(Path(source_refs["runtime"]["path"]).read_bytes())
        dates = runtime["dates"][:-1]
        expected = {}
        for role, ref in references.items():
            frame = pd.read_parquet(old_store.resolve(ref["target"]["sha256"]))
            if set(frame.columns) != {"formation_date","ts_code","target_weight"}:
                raise RuntimeError(f"signed {role} target schema differs")
            if len(frame) != len(dates)*20 or frame.duplicated(["formation_date","ts_code"]).any():
                raise RuntimeError(f"signed {role} target grid differs")
            values = frame.pivot(index="formation_date", columns="ts_code", values="target_weight")
            if set(values.index) != set(dates) or set(values.columns) != set(symbols):
                raise RuntimeError(f"signed {role} target dates or pool differ")
            matrix = values.loc[dates,symbols].to_numpy(dtype=float)
            if not np.isfinite(matrix).all() or (matrix < 0).any():
                raise RuntimeError(f"signed {role} target contains invalid weights")
            expected[role] = [{"date":day,"weights":list(map(float,row))} for day,row in zip(dates,matrix,strict=True)]
        write_json(fixture, {"schema":"qr-trend62-signed-target-input-v1","cohort":args.cohort,
            "quotes_path":source_refs["quotes"]["path"],"events_path":source_refs["events"]["path"],
            "runtime_path":source_refs["runtime"]["path"],"symbols":symbols,"expected":expected})
        fixture_ref = identity(fixture)
        archive(store, [fixture_ref])
        input_archived = time.perf_counter()
        env = dict(os.environ)
        env.update({"QR_TREND_SIGNAL_CHECK_INPUT":str(fixture),"QR_TREND_SIGNAL_CHECK_INPUT_SHA":fixture_ref["sha256"],
                    "QR_TREND_SIGNAL_CHECK_OUTPUT":str(output)})
        process_start = time.perf_counter()
        with stdout.open("xb") as out, stderr.open("xb") as err:
            proc = subprocess.Popen([str(exe),"compare_all_signed_formations","--exact","--ignored","--nocapture"],
                cwd=WORKSPACE, env=env, stdout=out, stderr=err, creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            returncode, usage = wait_measured(proc)
        process_done = time.perf_counter()
        comparison = json.loads(output.read_bytes()) if output.exists() else None
        passed = (returncode == 0 and comparison is not None and comparison.get("status") == "passed"
                  and comparison.get("input_sha256") == fixture_ref["sha256"])
        write_json(proof, {"schema":"qr-trend62-signed-target-check-proof-v1","run_id":run_id,
            "status":"passed" if passed else "failed","returncode":returncode,"spec":identity(spec),
            "input":fixture_ref,"comparison":identity(output) if output.exists() else None,
            "stdout":identity(stdout),"stderr":identity(stderr),"binary":exe_ref,"build":build_ref,
            "resource_observation":usage,"driver_wall_seconds":process_done-process_start,
            "limitations":json.loads(spec.read_bytes())["limitations"]})
        refs = [identity(proof),identity(stdout),identity(stderr)]
        if output.exists(): refs.append(identity(output))
        archive(store, refs)
        archive_done = time.perf_counter()
        write_json(timing, {"schema":"qr-trend62-signed-target-check-timing-v1","run_id":run_id,
            "seconds":{"store_and_build_validation":build_checked-started,
                       "signed_reference_verification":signed_checked-build_checked,
                       "source_and_expected_reference_validation":checked-signed_checked,
                       "spec_write_archive_readback":spec_archived-checked,
                       "expected_projection_write_archive_readback":input_archived-spec_archived,
                       "rust_driver":process_done-process_start,"evidence_archive_readback":archive_done-process_done,
                       "through_evidence_archive":archive_done-started}})
        archive(store,[identity(timing)])
        print(json.dumps({"run_id":run_id,"status":"passed" if passed else "failed","returncode":returncode,
            "proof":identity(proof),"timing":identity(timing),"wall_seconds":time.perf_counter()-started},ensure_ascii=False))
        return 0 if passed else 1
    except Exception:
        failure = folder / "exception.log"
        failure.write_text(traceback.format_exc(),encoding="utf-8")
        archive(store,[identity(failure)])
        raise


if __name__ == "__main__":
    raise SystemExit(main())
