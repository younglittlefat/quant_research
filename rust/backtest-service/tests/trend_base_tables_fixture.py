"""Compare two already-audited native books after Rust Parquet serialization.

No financial account is executed. Signed historical Parquet is read only as
the reference; all generated files and evidence stay in the engineering CAS.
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
import pyarrow.parquet as pq

from trend_replay_fixture import ENGINEERING, WORKSPACE, archive, engineering_store, identity, verify_originals, wait_measured, write_json

TABLES = ("daily_account","daily_equity","decisions","execution_contract","fills","positions","targets","corporate_actions")


def compare(actual, expected):
    af, ef = pq.read_table(actual), pq.read_table(expected)
    a, e = af.to_pandas(), ef.to_pandas()
    result = {"actual_rows":len(a),"expected_rows":len(e),"mismatches":[],"cells_checked":0}
    def fail(path,left,right):
        result["mismatches"].append({"field":path,"actual":str(left),"expected":str(right)})
    if len(a) != len(e): fail("row_count",len(a),len(e))
    if list(a.columns) != list(e.columns): fail("column_order",list(a.columns),list(e.columns))
    if list(af.schema) != list(ef.schema): fail("arrow_fields",list(af.schema),list(ef.schema))
    if not a.index.equals(e.index) or type(a.index) is not type(e.index):
        fail("index",repr(a.index),repr(e.index))
    for name in e.columns.intersection(a.columns,sort=False):
        left, right = a[name], e[name]
        if left.dtype != right.dtype:
            fail(name+".dtype",left.dtype,right.dtype)
            continue
        if len(left) != len(right):
            continue
        if left.dtype == np.dtype("float64"):
            different = np.flatnonzero(left.to_numpy().view(np.uint64) != right.to_numpy().view(np.uint64))
        elif pd.api.types.is_datetime64_any_dtype(left.dtype):
            different = np.flatnonzero(left.to_numpy().view(np.int64) != right.to_numpy().view(np.int64))
        else:
            different = [i for i,(x,y) in enumerate(zip(left,right,strict=True))
                         if not ((pd.isna(x) and pd.isna(y)) or (type(x) is type(y) and x == y))]
        result["cells_checked"] += len(left)
        for index in different:
            i = int(index)
            if left.dtype == np.dtype("float64"):
                x, y = int(left.to_numpy().view(np.uint64)[i]), int(right.to_numpy().view(np.uint64)[i])
                fail(f"{name}[{i}].f64_bits",f"{x:016x}",f"{y:016x}")
            else:
                fail(f"{name}[{i}]",left.iloc[i],right.iloc[i])
    try:
        pd.testing.assert_frame_equal(a,e,check_exact=True,check_dtype=True,check_index_type=True)
    except AssertionError as exc:
        if not result["mismatches"]:
            fail("pandas_assert_frame_equal",str(exc),"exact")
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--build-manifest",required=True)
    parser.add_argument("--proof-2020",required=True)
    parser.add_argument("--proof-2020-sha256",required=True)
    parser.add_argument("--proof-continuous",required=True)
    parser.add_argument("--proof-continuous-sha256",required=True)
    args=parser.parse_args()
    started=time.perf_counter()
    store=engineering_store()
    root=ENGINEERING.resolve(strict=True)
    build_path=Path(args.build_manifest).resolve(strict=True)
    if not build_path.is_relative_to(root): raise RuntimeError("build outside engineering root")
    build_ref=identity(build_path)
    if identity(store.resolve(build_ref["sha256"]))["bytes"] != build_ref["bytes"]: raise RuntimeError("build CAS differs")
    build=json.loads(build_path.read_bytes())
    if build.get("schema")!="qr-trend62-parquet-check-build-v1" or build.get("environment")!="engineering":
        raise RuntimeError("unexpected Parquet check build")
    exe=Path(build["executable"]["path"]).resolve(strict=True)
    if not exe.is_relative_to(root): raise RuntimeError("test executable outside engineering root")
    exe_ref=identity(exe)
    if (exe_ref["sha256"]!=build["executable"]["sha256"] or exe_ref["bytes"]!=build["executable"]["bytes"]
            or identity(store.resolve(exe_ref["sha256"]))["bytes"]!=exe_ref["bytes"]):
        raise RuntimeError("test executable differs from archived build")
    files={str(path.relative_to(WORKSPACE)).replace("\\","/") for path in (WORKSPACE/"rust/backtest-service/src").glob("*.rs")}
    files.update(("rust/backtest-service/Cargo.toml","rust/backtest-service/Cargo.lock",
                  "rust/backtest-service/tests/trend_base_tables_check.rs"))
    if set(build["files"])!=files: raise RuntimeError("Parquet build source inventory differs")
    for name,digest in build["files"].items():
        ref=identity(WORKSPACE/name)
        if ref["sha256"]!=digest or identity(store.resolve(digest))["bytes"]!=ref["bytes"]:
            raise RuntimeError(f"Parquet build source changed: {name}")
    source_checked=time.perf_counter()
    old_store,originals=verify_originals()
    frozen={}
    for cohort,path,digest in (("cash_start_2020",args.proof_2020,args.proof_2020_sha256),
                               ("continuous",args.proof_continuous,args.proof_continuous_sha256)):
        p=Path(path).resolve(strict=True)
        if not p.is_relative_to(root): raise RuntimeError("account proof outside engineering root")
        ref=identity(p)
        if ref["sha256"]!=digest or identity(store.resolve(digest))["bytes"]!=ref["bytes"]:
            raise RuntimeError("account proof differs")
        proof=json.loads(p.read_bytes())
        attempt=json.loads(store.resolve(proof["attempt"]["sha256"]).read_bytes())
        spec=json.loads(store.resolve(attempt["spec"]["sha256"]).read_bytes())
        if (proof["run_id"]!=attempt["run_id"] or spec["run_id"]!=proof["run_id"]
                or proof["role"]!="deployed" or proof["scenario"]!="normal" or proof["cohort"]!=cohort
                or proof["returncode"]!=0 or proof["status"]!="partial_equal" or originals!=spec["originals"]):
            raise RuntimeError("account proof/reference differs")
        members={Path(x["path"]).name:x for x in spec["original_account"]["evidence"]}
        if any(name+".parquet" not in members for name in TABLES): raise RuntimeError("reference book incomplete")
        for name in TABLES:
            member=members[name+".parquet"]
            if identity(old_store.resolve(member["sha256"]))["bytes"]!=member["bytes"]: raise RuntimeError("original table CAS differs")
        account=proof["output"]
        if identity(store.resolve(account["sha256"]))["bytes"]!=account["bytes"]: raise RuntimeError("native book CAS differs")
        frozen[cohort]={"proof":ref,"account":account,"original_tables":{name:members[name+".parquet"] for name in TABLES}}
    verified=time.perf_counter()
    run_id=uuid.uuid4().hex
    folder=root/"proofs"/f"trend62-parquet-readback-{run_id}"
    folder.mkdir(parents=True,exist_ok=False)
    spec=folder/"spec.json"; report=folder/"comparison.json"; proof_path=folder/"proof.json"; timing=folder/"timing.json"
    write_json(spec,{"schema":"qr-trend62-parquet-check-freeze-v1","run_id":run_id,"environment":"engineering",
        "inputs":frozen,"build":build_ref,"binary":exe_ref,"tables":TABLES,
        "comparison":"Arrow fields including null types; pandas column order, dtype, index, every cell and f64 bits",
        "scope":"serialize existing native books; no account replay, signing or service admission",
        "python":sys.version,"python_executable":sys.executable,"pandas":pd.__version__,"platform":platform.platform()})
    archive(store,[identity(spec),identity(Path(__file__).resolve())])
    spec_archived=time.perf_counter()
    driver_seconds=0.; compare_seconds=0.; all_refs=[]; results={}; errors=[]
    try:
        for cohort,item in frozen.items():
            output=folder/cohort; output.mkdir(exist_ok=False)
            stdout=folder/(cohort+".stdout.log"); stderr=folder/(cohort+".stderr.log")
            env=dict(os.environ); env.update({"QR_TREND_TABLE_INPUT":str(store.resolve(item["account"]["sha256"])),
                "QR_TREND_TABLE_INPUT_SHA":item["account"]["sha256"],"QR_TREND_TABLE_OUTPUT_DIR":str(output)})
            start=time.perf_counter()
            with stdout.open("xb") as out,stderr.open("xb") as err:
                proc=subprocess.Popen([str(exe),"encode_one_frozen_book","--exact","--ignored","--nocapture"],
                    cwd=WORKSPACE,env=env,stdout=out,stderr=err,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
                status,usage=wait_measured(proc)
            driver_seconds+=time.perf_counter()-start
            all_refs.extend((identity(stdout),identity(stderr)))
            if status!=0:
                errors.append({"cohort":cohort,"returncode":status})
                for path in output.iterdir():
                    if path.is_file(): all_refs.append(identity(path))
                continue
            manifest_path=output/"manifest.json"; manifest=json.loads(manifest_path.read_bytes()); all_refs.append(identity(manifest_path))
            if (manifest["account_sha256"]!=item["account"]["sha256"] or manifest["account_bytes"]!=item["account"]["bytes"]
                    or set(manifest["tables"])!={name+".parquet" for name in TABLES}):
                raise RuntimeError("Rust table manifest differs")
            start=time.perf_counter(); row={}
            for name in TABLES:
                table_path=output/(name+".parquet"); ref=identity(table_path)
                recorded=manifest["tables"][name+".parquet"]
                if ref["sha256"]!=recorded["sha256"] or ref["bytes"]!=recorded["bytes"]:
                    raise RuntimeError("serialized table differs from Rust manifest")
                all_refs.append(ref)
                row[name]=compare(table_path,old_store.resolve(item["original_tables"][name]["sha256"]))
            compare_seconds+=time.perf_counter()-start
            results[cohort]={"tables":row,"driver_resources":usage,"driver_timing":manifest["seconds"]}
        compared=time.perf_counter()
        mismatches=sum(len(table["mismatches"]) for item in results.values() for table in item["tables"].values())
        write_json(report,{"schema":"qr-trend62-parquet-readback-comparison-v1","accounts":results,
                           "driver_errors":errors,"mismatches":mismatches})
        status="passed" if len(results)==2 and not errors and mismatches==0 else "failed"
        write_json(proof_path,{"schema":"qr-trend62-parquet-readback-proof-v1","run_id":run_id,"status":status,
            "spec":identity(spec),"comparison":identity(report),"build":build_ref,"binary":exe_ref,
            "limitations":["existing account output only","not a financial replay, evaluation, signature or service admission"]})
        archive(store,[*all_refs,identity(report),identity(proof_path)])
        archived=time.perf_counter()
        write_json(timing,{"schema":"qr-trend62-parquet-readback-timing-v1","run_id":run_id,
            "seconds":{"build_validation":source_checked-started,"signed_reference_validation":verified-source_checked,
                       "spec_archive_readback":spec_archived-verified,"rust_driver":driver_seconds,
                       "pyarrow_pandas_comparison":compare_seconds,"other_until_compared":compared-spec_archived-driver_seconds-compare_seconds,
                       "evidence_archive_readback":archived-compared,"through_evidence_archive":archived-started}})
        archive(store,[identity(timing)])
        print(json.dumps({"run_id":run_id,"status":status,"mismatches":mismatches,"errors":errors,
                          "proof":identity(proof_path),"comparison":identity(report),"timing":identity(timing),
                          "wall_seconds":time.perf_counter()-started},ensure_ascii=False))
        return 0 if status=="passed" else 1
    except Exception:
        failure=folder/"exception.log"; failure.write_text(traceback.format_exc(),encoding="utf-8")
        archive(store,[*all_refs,identity(failure)])
        raise


if __name__=="__main__":
    raise SystemExit(main())
