"""Freeze and compare the explicitly authorized 2020 TREND62 matrix.

The run command executes 18 distinct funded engineering accounts. It requires
Root's reservation and must not be run for the continuous cohort. The 2020
deployed/normal account is a repeat of the previously checked strategy/account
under a changed matrix build; it is not a new strategy or validation sample.
There is no retry, resume or production publication in this fixture.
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
import pyarrow

from quant_research.core.experiment import canonical_hash
from trend_signal_csv_fixture import PACKET, EXPECTED_PACKET, ENGINEERING, WORKSPACE, identity, write_json
from trend_replay_fixture import archive, engineering_store, verify_originals, wait_measured
from trend_base_tables_fixture import TABLES, compare

ROLES = ("candidate","control:cash","control:direct_parent","control:simple_transfer","control:state_parent","deployed")
SCENARIOS = ("cost","delay","normal")


def checked_build(store, path, schema, test):
    root=ENGINEERING.resolve(strict=True)
    path=Path(path).resolve(strict=True)
    if not path.is_relative_to(root): raise RuntimeError("build manifest outside engineering root")
    ref=identity(path)
    if identity(store.resolve(ref["sha256"]))["bytes"]!=ref["bytes"]: raise RuntimeError("build CAS differs")
    data=json.loads(path.read_bytes())
    if data.get("schema")!=schema or data.get("environment")!="engineering": raise RuntimeError("build schema differs")
    exe=Path(data["executable"]["path"]).resolve(strict=True)
    if not exe.is_relative_to(root): raise RuntimeError("executable outside engineering root")
    exe_ref=identity(exe)
    if (exe_ref["sha256"]!=data["executable"]["sha256"] or exe_ref["bytes"]!=data["executable"]["bytes"]
            or identity(store.resolve(exe_ref["sha256"]))["bytes"]!=exe_ref["bytes"]):
        raise RuntimeError("executable identity differs")
    expected={str(p.relative_to(WORKSPACE)).replace("\\","/") for p in (WORKSPACE/"rust/backtest-service/src").glob("*.rs")}
    expected.update(("rust/backtest-service/Cargo.toml","rust/backtest-service/Cargo.lock",test))
    if set(data["files"])!=expected: raise RuntimeError("build source inventory differs")
    for name,digest in data["files"].items():
        source=identity(WORKSPACE/name)
        if source["sha256"]!=digest or identity(store.resolve(digest))["bytes"]!=source["bytes"]:
            raise RuntimeError(f"frozen build source differs: {name}")
    return ref,exe_ref


def freeze(args):
    start=time.perf_counter(); store=engineering_store(); root=ENGINEERING.resolve(strict=True)
    build,exe=checked_build(store,args.build_manifest,"qr-trend62-matrix-build-v1",
                            "rust/backtest-service/tests/trend_base_matrix_run.rs")
    audit_build,audit_exe=checked_build(store,args.audit_build_manifest,"qr-trend62-native-audit-build-v1",
                                        "rust/backtest-service/tests/trend_base_audit_check.rs")
    build_at=time.perf_counter()
    old_store,originals=verify_originals(); cohort="cash_start_2020"
    plan_path=Path(args.original_plan).resolve(strict=True); plan_ref=identity(plan_path)
    plan=json.loads(plan_path.read_bytes())
    if canonical_hash(plan)!=originals[cohort]["plan_sha256"] or plan["execution"]["cohort"]!=cohort:
        raise RuntimeError("signed original plan differs")
    packet=identity(PACKET)
    if packet["sha256"]!=EXPECTED_PACKET or packet["bytes"]!=1354365: raise RuntimeError("packet differs")
    document=json.loads(PACKET.read_bytes()); refs=document["cohorts"][cohort]["references"]
    sources={}
    for name in ("quotes","events","runtime"):
        actual=identity(Path(refs[name]["path"]))
        if actual["sha256"]!=refs[name]["sha256"] or actual["bytes"]!=refs[name]["bytes"]:
            raise RuntimeError(f"source differs: {name}")
        sources[name]=actual
    workload_ref=plan["execution"]["workload_ref"]; workload=identity(Path(workload_ref["path"]))
    if workload["sha256"]!=workload_ref["sha256"] or workload["bytes"]!=workload_ref["bytes"]:
        raise RuntimeError("workload differs")
    accounts={}
    for role in ROLES:
        for scenario in SCENARIOS:
            found=[a for a in originals[cohort]["accounts"] if a["role"]==role and a["scenario"]==scenario]
            if len(found)!=1: raise RuntimeError("signed role matrix incomplete")
            refs={Path(r["path"]).name:r for r in found[0]["evidence"]}
            if any(name+".parquet" not in refs for name in TABLES): raise RuntimeError("signed account table missing")
            for name in TABLES:
                ref=refs[name+".parquet"]
                if identity(old_store.resolve(ref["sha256"]))["bytes"]!=ref["bytes"]:
                    raise RuntimeError("signed table archive differs")
            accounts[role+"/"+scenario]={"computation_id":found[0]["computation_id"],
                "tables":{name:refs[name+".parquet"] for name in TABLES}}
    for scenario in SCENARIOS:
        alias=[a for a in originals[cohort]["accounts"] if a["role"]=="base:candidate" and a["scenario"]==scenario]
        if len(alias)!=1 or alias[0]["computation_id"]!=accounts["deployed/"+scenario]["computation_id"]:
            raise RuntimeError("signed Base alias differs")
    verified_at=time.perf_counter()
    run_id=uuid.uuid4().hex; folder=root/"proofs"/f"trend62-matrix-{run_id}"; folder.mkdir(parents=True,exist_ok=False)
    spec=folder/"spec.json"; attempt=folder/"attempt.json"
    write_json(spec,{"schema":"qr-trend62-matrix-freeze-v1","run_id":run_id,"environment":"engineering",
        "cohort":cohort,"plan":plan_ref,"canonical_plan_sha256":originals[cohort]["plan_sha256"],
        "packet":packet,"workload":workload,"sources":sources,"originals":originals,"expected_accounts":accounts,
        "matrix_build":build,"matrix_exe":exe,"audit_build":audit_build,"audit_exe":audit_exe,
        "expected_physical_accounts":18,"expected_logical_accounts":21,"expected_account_sessions":4374,
        "initial_cash_per_account":100000.0,"shared_source_loads_expected":1,"shared_formation_days_expected":242,
        "repeat_disclosure":"deployed/normal repeats existing 2020 Base under changed matrix implementation; not a new sample",
        "comparison":"all 18 physical accounts, every one of 8 Parquet tables, exact dtype/index/cells/f64 bits; 21 logical roles",
        "scope":"independent engineering, no old decisions or orders supplied to native formation",
        "limitations":["not a new strategy sample","not signed or admitted to service",
                       "signal checker shares native formula","source is retrospective"],
        "stop_rule":"preserve all differences and failures; no retry, resume or production publication",
        "python":sys.version,"python_executable":sys.executable,"platform":platform.platform(),
        "numpy":np.__version__,"pandas":pd.__version__,"pyarrow":pyarrow.__version__})
    archive(store,[identity(spec),plan_ref,packet,workload,*sources.values(),
                   identity(Path(__file__).resolve()),identity(Path(__file__).with_name("trend_base_tables_fixture.py"))])
    spec_at=time.perf_counter()
    write_json(attempt,{"schema":"qr-trend62-matrix-attempt-v1","run_id":run_id,"spec":identity(spec),
                       "matrix_exe":exe,"audit_exe":audit_exe})
    archive(store,[identity(attempt)])
    print(json.dumps({"status":"frozen_not_run","run_id":run_id,"attempt":identity(attempt),
        "spec":identity(spec),"seconds":{"build":build_at-start,"reference_and_source":verified_at-build_at,
        "spec_archive_readback":spec_at-verified_at,"freeze_total":time.perf_counter()-start}},ensure_ascii=False))
    return 0


def run(args):
    start=time.perf_counter(); store=engineering_store(); root=ENGINEERING.resolve(strict=True)
    attempt_path=Path(args.attempt).resolve(strict=True)
    if not attempt_path.is_relative_to(root): raise RuntimeError("attempt outside engineering root")
    attempt_ref=identity(attempt_path)
    if attempt_ref["sha256"]!=args.attempt_sha256 or identity(store.resolve(attempt_ref["sha256"]))["bytes"]!=attempt_ref["bytes"]:
        raise RuntimeError("attempt differs")
    attempt=json.loads(attempt_path.read_bytes()); spec=json.loads(store.resolve(attempt["spec"]["sha256"]).read_bytes())
    if (spec["run_id"]!=attempt["run_id"] or spec["cohort"]!="cash_start_2020"
            or spec["matrix_exe"]!=attempt["matrix_exe"] or spec["audit_exe"]!=attempt["audit_exe"]):
        raise RuntimeError("attempt scope differs")
    old_store,originals=verify_originals()
    if originals!=spec["originals"]: raise RuntimeError("original signatures changed after freeze")
    for key in ("plan","packet","workload"):
        wanted=spec[key]; current=identity(Path(wanted["path"]))
        if current["sha256"]!=wanted["sha256"] or current["bytes"]!=wanted["bytes"]: raise RuntimeError(f"{key} changed")
    for key in ("matrix_exe","audit_exe"):
        wanted=attempt[key]; current=identity(Path(wanted["path"]))
        if (current["sha256"]!=wanted["sha256"] or current["bytes"]!=wanted["bytes"]
                or identity(store.resolve(wanted["sha256"]))["bytes"]!=wanted["bytes"]):
            raise RuntimeError(f"{key} changed")
    checked_at=time.perf_counter()
    folder=attempt_path.parent; out=folder/"books"; out.mkdir(exist_ok=False)
    stdout=folder/"matrix.stdout.log"; stderr=folder/"matrix.stderr.log"
    comparison_path=folder/"comparison.json"; proof_path=folder/"proof.json"; timing_path=folder/"timing.json"
    all_refs=[]; comparisons={}; audit_results={}; errors=[]
    try:
        env=dict(os.environ); env.update({"QR_TREND_MATRIX_OUTPUT_DIR":str(out),
            "QR_TREND_MATRIX_PLAN":spec["plan"]["path"],"QR_TREND_MATRIX_PLAN_FILE_SHA":spec["plan"]["sha256"],
            "QR_TREND_MATRIX_PACKET":spec["packet"]["path"]})
        matrix_start=time.perf_counter()
        with stdout.open("xb") as so,stderr.open("xb") as se:
            proc=subprocess.Popen([attempt["matrix_exe"]["path"],"execute_one_frozen_matrix","--exact","--ignored","--nocapture"],
                cwd=WORKSPACE,env=env,stdout=so,stderr=se,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            status,usage=wait_measured(proc)
        matrix_at=time.perf_counter(); all_refs.extend((identity(stdout),identity(stderr)))
        receipt_path=out/"receipt.json"
        if status!=0 or not receipt_path.exists():
            errors.append({"stage":"matrix","returncode":status})
        else:
            receipt=json.loads(receipt_path.read_bytes()); all_refs.append(identity(receipt_path))
            if (receipt["status"]!="formed_not_audited" or receipt["cohort"]!="cash_start_2020"
                    or len(receipt["accounts"])!=18 or len(receipt["logical_accounts"])!=21):
                raise RuntimeError("native matrix receipt differs")
            seen=set()
            for logical in receipt["logical_accounts"]:
                key=(logical["role"],logical["scenario"])
                if key in seen: raise RuntimeError("duplicate logical account")
                seen.add(key)
                physical=receipt["accounts"][logical["physical"]]
                expected_role="deployed" if logical["role"]=="base:candidate" else logical["role"]
                if physical["role"]!=expected_role or physical["scenario"]!=logical["scenario"]:
                    raise RuntimeError("logical alias references the wrong physical account")
            expected={(r,s) for r in (*ROLES,"base:candidate") for s in SCENARIOS}
            if seen!=expected: raise RuntimeError("logical matrix incomplete")
            compare_start=time.perf_counter()
            for account in receipt["accounts"]:
                index=account["index"]; key=account["role"]+"/"+account["scenario"]
                if key in comparisons or key not in spec["expected_accounts"]: raise RuntimeError("physical role differs")
                directory=out/f"account-{index:02}"; book=directory/"book.json"
                book_ref=identity(book)
                if book_ref["sha256"]!=account["book"]["sha256"] or book_ref["bytes"]!=account["book"]["bytes"]:
                    raise RuntimeError("native account output differs")
                all_refs.append(book_ref); tables={}
                for name in TABLES:
                    p=directory/(name+".parquet"); ref=identity(p); recorded=account["tables"][name+".parquet"]
                    if ref["sha256"]!=recorded["sha256"] or ref["bytes"]!=recorded["bytes"]:
                        raise RuntimeError("native table output differs")
                    all_refs.append(ref)
                    previous=spec["expected_accounts"][key]["tables"][name]
                    tables[name]=compare(p,old_store.resolve(previous["sha256"]))
                comparisons[key]=tables
                audit=directory/"audit.json"; audit_out=directory/"audit.stdout.log"; audit_err=directory/"audit.stderr.log"
                audit_env=dict(os.environ); audit_env.update({"QR_TREND_AUDIT_INPUT":str(book),
                    "QR_TREND_AUDIT_INPUT_SHA":book_ref["sha256"],"QR_TREND_AUDIT_OUTPUT":str(audit),
                    "QR_TREND_AUDIT_QUOTES":spec["sources"]["quotes"]["path"],
                    "QR_TREND_AUDIT_EVENTS":spec["sources"]["events"]["path"],
                    "QR_TREND_AUDIT_RUNTIME":spec["sources"]["runtime"]["path"],
                    "QR_TREND_AUDIT_COHORT":"cash_start_2020","QR_TREND_AUDIT_SCENARIO":account["scenario"]})
                astart=time.perf_counter()
                with audit_out.open("xb") as ao,audit_err.open("xb") as ae:
                    proc=subprocess.Popen([attempt["audit_exe"]["path"],"audit_one_frozen_account","--exact","--ignored","--nocapture"],
                        cwd=WORKSPACE,env=audit_env,stdout=ao,stderr=ae,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                    code,resources=wait_measured(proc)
                all_refs.extend((identity(audit_out),identity(audit_err)))
                data=json.loads(audit.read_bytes()) if audit.exists() else None
                if audit.exists(): all_refs.append(identity(audit))
                passed=code==0 and data is not None and data.get("account_sha256")==book_ref["sha256"] and data.get("audit",{}).get("status")=="passed"
                audit_results[key]={"status":"passed" if passed else "failed","returncode":code,
                                    "wall_seconds":time.perf_counter()-astart,"resources":resources}
            compare_seconds=time.perf_counter()-compare_start
        compared_at=time.perf_counter()
        mismatches=sum(len(row["mismatches"]) for tables in comparisons.values() for row in tables.values())
        success=(not errors and len(comparisons)==18 and len(audit_results)==18 and mismatches==0
                 and all(a["status"]=="passed" for a in audit_results.values()))
        write_json(comparison_path,{"schema":"qr-trend62-matrix-comparison-v1","accounts":comparisons,
            "independent_account_audits":audit_results,"mismatches":mismatches,"errors":errors,
            "limitations":["independent audit does not independently rederive signals",
                           "not a signed or admitted service result"]})
        write_json(proof_path,{"schema":"qr-trend62-matrix-proof-v1","run_id":attempt["run_id"],
            "status":"passed_engineering" if success else "failed","attempt":attempt_ref,
            "comparison":identity(comparison_path),"matrix_returncode":status,"matrix_resources":usage,
            "matrix_wall_seconds":matrix_at-matrix_start,"repeat_disclosure":spec["repeat_disclosure"],
            "limitations":spec["limitations"]})
        for path in out.rglob("*"):
            if path.is_file():
                ref=identity(path)
                if all(x["sha256"]!=ref["sha256"] or x["path"]!=ref["path"] for x in all_refs): all_refs.append(ref)
        archive(store,[*all_refs,identity(comparison_path),identity(proof_path)])
        archived_at=time.perf_counter()
        write_json(timing_path,{"schema":"qr-trend62-matrix-timing-v1","run_id":attempt["run_id"],
            "seconds":{"input_and_signature_reverification":checked_at-start,"matrix_process":matrix_at-matrix_start,
                       "table_comparison_and_independent_audits":compared_at-matrix_at,
                       "evidence_archive_readback":archived_at-compared_at,"through_evidence_archive":archived_at-start}})
        archive(store,[identity(timing_path)])
        print(json.dumps({"run_id":attempt["run_id"],"status":"passed_engineering" if success else "failed",
            "mismatches":mismatches,"errors":errors,"proof":identity(proof_path),"timing":identity(timing_path),
            "wall_seconds":time.perf_counter()-start},ensure_ascii=False))
        return 0 if success else 1
    except Exception:
        failure=folder/"exception.log"; failure.write_text(traceback.format_exc(),encoding="utf-8")
        for path in out.rglob("*"):
            if path.is_file(): all_refs.append(identity(path))
        archive(store,[*all_refs,identity(failure)])
        raise


if __name__=="__main__":
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest="command",required=True)
    frozen=sub.add_parser("freeze"); frozen.add_argument("--build-manifest",required=True)
    frozen.add_argument("--audit-build-manifest",required=True); frozen.add_argument("--original-plan",required=True)
    execute=sub.add_parser("run"); execute.add_argument("--attempt",required=True); execute.add_argument("--attempt-sha256",required=True)
    arguments=parser.parse_args()
    raise SystemExit(freeze(arguments) if arguments.command=="freeze" else run(arguments))
