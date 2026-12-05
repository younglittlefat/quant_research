"""Freeze and compare one authorized native T43 2020 engineering account.

The `run` operation performs a funded account and requires Root's exclusive
reservation. It never issues a service signature or reads old targets/orders as
inputs. A failed attempt remains evidence and is not repeated by this script.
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
import uuid

from quant_research.adapters.central import CentralStore
from trend_base_tables_fixture import TABLES, compare
from trend_replay_fixture import archive, engineering_store, wait_measured
from trend_signal_csv_fixture import ENGINEERING, WORKSPACE, identity, write_json
from trend_signal_t43_freeze import BASELINE, RELEASE, SOURCES, verify


def checked(path, digest, store):
    ref = identity(Path(path).resolve(strict=True))
    if ref["sha256"] != digest or identity(store.resolve(digest))["bytes"] != ref["bytes"]:
        raise RuntimeError("archived reference differs")
    return ref


def snapshot(path):
    path=Path(path).resolve(strict=True)
    root=WORKSPACE.resolve(strict=True)
    if path.parent != root:
        raise RuntimeError("source snapshot manifest outside its root")
    doc=json.loads(path.read_bytes())
    if doc["schema"] != "qr-t43-account-source-snapshot-v1":
        raise RuntimeError("unsupported account source snapshot")
    refs=[]
    for name,ref in doc["files"].items():
        actual=identity((root/name).resolve(strict=True))
        if (actual["sha256"],actual["bytes"]) != (ref["sha256"],ref["bytes"]):
            raise RuntimeError("account build source changed: "+name)
        refs.append(actual)
    return identity(path),refs


def original():
    signed=verify(BASELINE)
    settings=json.loads((RELEASE/signed["release"]/"installation.json").read_bytes())
    store=CentralStore(prefix=settings["store_prefix"],archive_root=settings["archive_root"])
    matches=[a for a in signed["accounts"] if a["role"]=="candidate" and a["scenario"]=="normal"
             and a["cohort"]=="cash_start_2020"]
    if len(matches)!=1:
        raise RuntimeError("original candidate account is not unique")
    account=matches[0]
    members={Path(r["path"]).name:r for r in account["evidence"]}
    if any(name+".parquet" not in members for name in TABLES):
        raise RuntimeError("signed original account tables missing")
    for ref in members.values():
        actual=identity(store.resolve(ref["sha256"]))
        if actual["sha256"]!=ref["sha256"] or actual["bytes"]!=ref["bytes"]:
            raise RuntimeError("signed original account bytes changed")
    return store,signed,account,{name:members[name+".parquet"] for name in TABLES}


def freeze(args):
    start=time.perf_counter()
    store=engineering_store()
    signal_ref=checked(args.signal_freeze,args.signal_freeze_sha256,store)
    signal=json.loads(Path(signal_ref["path"]).read_bytes())
    formed=checked(args.signal_proof,args.signal_proof_sha256,store)
    formation=json.loads(Path(formed["path"]).read_bytes())
    if formation["status"]!="passed" or formation["comparison"]["target_values"]!=5103:
        raise RuntimeError("native signal proof not passed")
    manifest,files=snapshot(args.snapshot_manifest)
    binary=identity(Path(args.binary).resolve(strict=True))
    compile_log=identity(Path(args.compile_log).resolve(strict=True))
    tests=identity(Path(args.synthetic_log).resolve(strict=True))
    if "test result: ok. 18 passed" not in Path(tests["path"]).read_text(encoding="utf8"):
        raise RuntimeError("account synthetic regression not passed")
    old_store,signed,account,tables=original()
    expected=signal["references"]["central_baseline"]
    if signed["run_id"]!=expected["run_id"] or signed["artifact"]!=expected["artifact"]:
        raise RuntimeError("signed baseline changed")
    research=CentralStore(prefix="qr_",archive_root=Path(r"\\FNOS\backtesting_archive"))
    session,revision=research.get("research_session","trend_following/research-period-trend-20261006")
    comparison=signed["plan"]["execution"]["comparison_id"]
    pointer=session["service_supersessions"][comparison]
    if pointer["service_run_id"]!=signed["run_id"] or pointer["result_ref"]!=signal["central_supersession"]["result_ref"]:
        raise RuntimeError("central current delivery changed")
    sources=[]
    for name in ("quotes","runtime","admission","events"):
        actual=identity(research.resolve(SOURCES[name]))
        if actual["sha256"]!=signal["source_refs"][name]["sha256"] or actual["bytes"]!=signal["source_refs"][name]["bytes"]:
            raise RuntimeError("T43 source changed")
        sources.append(actual)
    prepared=time.perf_counter()
    root=ENGINEERING.resolve(strict=True)
    run_id=uuid.uuid4().hex
    folder=root/"proofs"/f"t43-account-{run_id}"
    folder.mkdir(parents=True,exist_ok=False)
    spec=folder/"spec.json"
    write_json(spec,{"schema":"qr-t43-account-freeze-v1","run_id":run_id,"environment":"engineering",
        "cohort":"cash_start_2020","role":"candidate","scenario":"normal","initial_cash":100000.0,
        "cost_bps":5,"delay_sessions":1,"central_revision":revision,"central_supersession":pointer,
        "original_run_id":signed["run_id"],"original_artifact":signed["artifact"],"original_account":account,
        "original_tables":tables,"signal_freeze":signal_ref,"signal_proof":formed,"sources":sources,
        "source_manifest":manifest,"binary":binary,"compile_log":compile_log,"synthetic_tests":tests,
        "expected":"eight tables, exact Arrow/Pandas schema, index, every cell and f64 bits",
        "scope":"one freshly computed engineering account; no prior orders, holdings, targets or NAV as inputs",
        "limitations":["one already-studied strategy/cohort, not a new research sample",
                       "source vintage and original opening lookahead remain unqualified",
                       "independent audit and service signing remain separate"],
        "python":sys.version,"python_executable":sys.executable,"platform":platform.platform(),
        "prepare_seconds":prepared-start})
    archive(store,[signal_ref,formed,manifest,*files,binary,compile_log,tests,identity(Path(__file__).resolve()),
                   *sources,identity(spec)])
    attempt=folder/"attempt.json"
    write_json(attempt,{"schema":"qr-t43-account-attempt-v1","run_id":run_id,"spec":identity(spec),"binary":binary})
    archive(store,[identity(attempt)])
    print(json.dumps({"status":"frozen_not_run","attempt":identity(attempt),"spec":identity(spec),
                      "wall_seconds":time.perf_counter()-start},ensure_ascii=False))


def run(args):
    start=time.perf_counter()
    store=engineering_store()
    attempt_ref=checked(args.attempt,args.attempt_sha256,store)
    attempt=json.loads(Path(attempt_ref["path"]).read_bytes())
    spec_ref=checked(attempt["spec"]["path"],attempt["spec"]["sha256"],store)
    spec=json.loads(Path(spec_ref["path"]).read_bytes())
    if spec["run_id"]!=attempt["run_id"] or spec["cohort"]!="cash_start_2020" or spec["role"]!="candidate":
        raise RuntimeError("account attempt scope differs")
    binary=checked(attempt["binary"]["path"],attempt["binary"]["sha256"],store)
    checked(spec["signal_freeze"]["path"],spec["signal_freeze"]["sha256"],store)
    checked(spec["signal_proof"]["path"],spec["signal_proof"]["sha256"],store)
    old_store,signed,account,tables=original()
    if account!=spec["original_account"] or tables!=spec["original_tables"] or signed["run_id"]!=spec["original_run_id"]:
        raise RuntimeError("original signed reference changed")
    research=CentralStore(prefix="qr_",archive_root=Path(r"\\FNOS\backtesting_archive"))
    session,_=research.get("research_session","trend_following/research-period-trend-20261006")
    if session["service_supersessions"][signed["plan"]["execution"]["comparison_id"]]!=spec["central_supersession"]:
        raise RuntimeError("central current delivery changed")
    checked_at=time.perf_counter()
    folder=Path(attempt_ref["path"]).parent
    output=folder/"account"
    output.mkdir(exist_ok=False)
    stdout,stderr=folder/"account.stdout.log",folder/"account.stderr.log"
    env=dict(os.environ)
    env.update({"QR_T43_ACCOUNT_SCOPE":"single_cash_start_2020_candidate_normal",
        "QR_T43_ACCOUNT_FREEZE":spec["signal_freeze"]["path"],"QR_T43_ACCOUNT_FREEZE_SHA":spec["signal_freeze"]["sha256"],
        "QR_T43_ACCOUNT_OUTPUT":str(output),"QR_T43_ACCOUNT_BLAS":json.loads(Path(spec["signal_freeze"]["path"]).read_bytes())["blas"]["path"],
        "OPENBLAS_NUM_THREADS":"1","OMP_NUM_THREADS":"1"})
    with stdout.open("xb") as so,stderr.open("xb") as se:
        proc=subprocess.Popen([binary["path"],"replay_one_t43_candidate_normal","--exact","--ignored","--nocapture"],
            cwd=WORKSPACE/"rust/backtest-service",env=env,stdout=so,stderr=se,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        status,usage=wait_measured(proc)
    ran=time.perf_counter()
    errors=[]; results={}; refs=[identity(stdout),identity(stderr)]
    receipt=output/"receipt.json"
    if status!=0 or not receipt.is_file():
        errors.append({"stage":"native_account","returncode":status})
    else:
        work=json.loads(receipt.read_bytes()); refs.append(identity(receipt))
        if work["status"]!="formed_not_audited" or work["role"]!="candidate" or work["scenario"]!="normal":
            errors.append({"stage":"native_receipt","reason":"unexpected scope"})
        book=output/"book.json"
        if identity(book)["sha256"]!=work["book"]["sha256"]:
            errors.append({"stage":"native_book","reason":"digest differs"})
        else:
            refs.append(identity(book))
            for name in TABLES:
                p=output/(name+".parquet"); ref=identity(p)
                if (ref["sha256"],ref["bytes"])!=(work["tables"][p.name]["sha256"],work["tables"][p.name]["bytes"]):
                    errors.append({"stage":"native_table","table":name,"reason":"digest differs"})
                    continue
                refs.append(ref)
                expected=old_store.resolve(tables[name]["sha256"])
                results[name]=compare(p,expected)
                if results[name]["mismatches"]:
                    errors.append({"stage":"comparison","table":name,"mismatches":len(results[name]["mismatches"])})
    compared=time.perf_counter()
    comparison=folder/"comparison.json"; proof=folder/"proof.json"
    write_json(comparison,{"schema":"qr-t43-native-account-comparison-v1","run_id":spec["run_id"],
        "original_run_id":signed["run_id"],"tables":results,"errors":errors,"returncode":status})
    write_json(proof,{"schema":"qr-t43-native-account-proof-v1","status":"matched" if not errors else "failed",
        "run_id":spec["run_id"],"attempt":attempt_ref,"comparison":identity(comparison),"files":refs,
        "returncode":status,"usage":usage,"limitations":spec["limitations"],
        "wall_seconds":{"source_and_signature":checked_at-start,"native_process":ran-checked_at,
                        "comparison":compared-ran}})
    archive(store,[*refs,identity(comparison),identity(proof)])
    print(json.dumps({"status":"matched" if not errors else "failed","proof":identity(proof),
        "comparison":identity(comparison),"errors":errors,"wall_seconds_total":time.perf_counter()-start},ensure_ascii=False))
    if errors: raise RuntimeError("T43 account attempt failed; evidence retained")


if __name__=="__main__":
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest="action",required=True)
    f=sub.add_parser("freeze")
    for name in ("signal-freeze","signal-freeze-sha256","signal-proof","signal-proof-sha256",
                 "snapshot-manifest","binary","compile-log","synthetic-log"):
        f.add_argument("--"+name,required=True)
    r=sub.add_parser("run"); r.add_argument("--attempt",required=True); r.add_argument("--attempt-sha256",required=True)
    args=parser.parse_args(); freeze(args) if args.action=="freeze" else run(args)
