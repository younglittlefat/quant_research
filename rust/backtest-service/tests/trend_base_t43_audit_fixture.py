"""Freeze and independently audit one already-computed T43 ledger, read-only."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from trend_replay_fixture import archive,engineering_store
from trend_signal_csv_fixture import ENGINEERING,WORKSPACE,identity,write_json
from trend_signal_t43_freeze import BASELINE,verify


def checked(path,sha,store):
    ref=identity(Path(path).resolve(strict=True))
    if ref["sha256"]!=sha or identity(store.resolve(sha))["bytes"]!=ref["bytes"]:
        raise RuntimeError("archived input changed")
    return ref


def main(args):
    start=time.perf_counter(); store=engineering_store(); root=ENGINEERING.resolve(strict=True)
    account_proof=checked(args.account_proof,args.account_proof_sha256,store)
    proof=json.loads(Path(account_proof["path"]).read_bytes())
    if proof["schema"]!="qr-t43-native-account-proof-v1" or proof["status"]!="matched":
        raise RuntimeError("account comparison did not pass")
    attempt=json.loads(Path(proof["attempt"]["path"]).read_bytes())
    spec=json.loads(Path(attempt["spec"]["path"]).read_bytes())
    if spec["cohort"]!="cash_start_2020" or spec["role"]!="candidate" or spec["scenario"]!="normal":
        raise RuntimeError("unexpected account scope")
    signed=verify(BASELINE)
    if signed["run_id"]!=spec["original_run_id"] or signed["artifact"]!=spec["original_artifact"]:
        raise RuntimeError("signed reference changed")
    freeze=checked(spec["signal_freeze"]["path"],spec["signal_freeze"]["sha256"],store)
    account=Path(account_proof["path"]).parent/"account"
    receipt=identity(account/"receipt.json")
    work=json.loads((account/"receipt.json").read_bytes())
    inputs=[receipt]
    for name,ref in work["tables"].items():
        actual=checked(account/name,ref["sha256"],store)
        if actual["bytes"]!=ref["bytes"]: raise RuntimeError("account table size changed")
        inputs.append(actual)
    manifest=Path(args.snapshot_manifest).resolve(strict=True)
    if manifest.parent!=WORKSPACE.resolve(strict=True): raise RuntimeError("snapshot root differs")
    data=json.loads(manifest.read_bytes())
    if data["schema"]!="qr-t43-audit-source-snapshot-v1": raise RuntimeError("snapshot schema differs")
    files=[]
    for name,ref in data["files"].items():
        p=(WORKSPACE/name).resolve(strict=True)
        if not p.is_relative_to(WORKSPACE.resolve(strict=True)): raise RuntimeError("snapshot path escapes root")
        actual=identity(p)
        if (actual["sha256"],actual["bytes"])!=(ref["sha256"],ref["bytes"]): raise RuntimeError("snapshot changed")
        files.append(actual)
    binary=identity(Path(args.binary).resolve(strict=True))
    compile_log=identity(Path(args.compile_log).resolve(strict=True))
    checked_at=time.perf_counter()
    run_id=uuid.uuid4().hex; folder=root/"proofs"/f"t43-audit-{run_id}"; folder.mkdir(parents=True,exist_ok=False)
    spec_path=folder/"spec.json"
    write_json(spec_path,{"schema":"qr-t43-independent-audit-freeze-v1","run_id":run_id,"account_proof":account_proof,
        "signed_original_run":signed["run_id"],"signed_original_artifact":signed["artifact"],"signal_freeze":freeze,
        "account_tables":inputs,"source_manifest":identity(manifest),"binary":binary,"compile_log":compile_log,
        "scope":"read persisted tables; independently reload frozen market, events and calendar; reconstruct ledger",
        "limitations":["strategy signal not independently reimplemented in audit", "real corporate actions have zero entitlement",
                       "not signed or admitted to service"],"python":sys.version})
    archive(store,[account_proof,freeze,*inputs,identity(manifest),*files,binary,compile_log,identity(Path(__file__).resolve()),identity(spec_path)])
    frozen=time.perf_counter()
    env=dict(os.environ); env.update({"QR_T43_AUDIT_FREEZE":freeze["path"],"QR_T43_AUDIT_FREEZE_SHA":freeze["sha256"],
        "QR_T43_AUDIT_ACCOUNT":str(account),"QR_T43_AUDIT_RECEIPT_SHA":receipt["sha256"]})
    stdout,stderr=folder/"audit.stdout.log",folder/"audit.stderr.log"
    with stdout.open("xb") as out,stderr.open("xb") as err:
        proc=subprocess.run([binary["path"],"audit_one_t43_account","--exact","--ignored","--nocapture"],
            cwd=WORKSPACE/"rust/backtest-service",env=env,stdout=out,stderr=err,
            creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),check=False)
    audited=time.perf_counter()
    reports=[json.loads(line) for line in stdout.read_text(encoding="utf8").splitlines() if line.startswith("{")]
    if proc.returncode or len(reports)!=1:
        archive(store,[identity(stdout),identity(stderr)])
        raise RuntimeError(f"independent audit failed; logs retained in {folder}")
    report=reports[0]
    if report["status"]!="passed" or report["tampered_cash"]!="rejected":
        archive(store,[identity(stdout),identity(stderr)])
        raise RuntimeError(f"independent audit mismatch; logs retained in {folder}")
    report_path,proof_path=folder/"audit.json",folder/"proof.json"
    write_json(report_path,report)
    write_json(proof_path,{"schema":"qr-t43-independent-audit-proof-v1","status":"passed","run_id":run_id,
        "spec":identity(spec_path),"audit":identity(report_path),"stdout":identity(stdout),"stderr":identity(stderr),
        "wall_seconds":{"source_and_signature":checked_at-start,"freeze_and_archive":frozen-checked_at,
                        "audit_and_tamper":audited-frozen},"limitations":spec["limitations"]})
    archive(store,[identity(stdout),identity(stderr),identity(report_path),identity(proof_path)])
    print(json.dumps({"proof":identity(proof_path),"audit":identity(report_path),"total_seconds":time.perf_counter()-start},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("account-proof","account-proof-sha256","snapshot-manifest","binary","compile-log"):
        parser.add_argument("--"+name,required=True)
    main(parser.parse_args())
