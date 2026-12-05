"""Freeze T43 source and signed-reference identities before forming signals.

This is read-only with respect to both old service instances and does not run a
financial account. Evidence is registered under the isolated engineering CAS.
"""
from __future__ import annotations

import json
from pathlib import Path
import platform
import sys
import time
import uuid

import numpy as np
import pandas as pd
import pyarrow

from quant_research.adapters.central import CentralStore
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation
from trend_replay_fixture import archive, engineering_store
from trend_signal_csv_fixture import ENGINEERING, WORKSPACE, identity, write_json

COHORT = "cash_start_2020"
ITEM = "T43-CROSSASSET"
DEFINITION = "4790ed9cd73f2aa59c750129e279cc79d2cd1c921787ef909ce8ad870199f6cd"
BASELINE = ("t43-salvage-02", "413bb6e884be40229013a532a259f91b",
            "84f4dc627399b28545d515b3f21ee80de2137e41ecaa2c973b78093bcc0331f0")
REPRICED = ("live-cost-trend-history-20261204-0e592d4", "40942f8f8c8649f18ac70036c274877a",
            "ab3a7f48fb9b112c0d87411b7b2a81192a3e83f485ccb251002c64f48ea6671b")
RELEASE = Path.home() / "AppData/Local/QuantResearch/BacktestEngineering/releases"
SOURCES = {
    "quotes":"ae9212a1ba12a01f1c858452fe145e38c5d0ed4a398ef88cf00c0b2a39ff5be0",
    "runtime":"9b476f1c8bfe8a5f7e9fb3d6c3f4471a177598a39f0a3c01b2744d1e707de03e",
    "candidate_provider":"b9d62f99d8050cf90b0768e80c0f38b8e937070a5a7cd43cf14edb49de384b3a",
    "bridge":"e25e276f99d39e3483b38af9a9834b93339430896088722e96ad7bfa820cb4ce",
    "account_engine":"89659f2e93f29ff95d0178038ba9615981602357d112fec789c2860245862d86",
    "calendar":"fb95a7f421d0c523d36da944c19efbec10e4e6c70fbcc3974286c5862a05ee00",
    "event_proofs":"9654f6f3bdb59bfc6d3bd6050184cdab9673c262eacf45ff949bb07a9cbe41a8",
    "events":"09d3d85a5d0ad7afce61d64805058fd19aa36e539f00998635d182b421a31de9",
    "research_plan":"c6831258d6f47e5041f33aa6348a3a518e93f87e416210fd2db212bfbd671da7",
    "period_catalog":"2e3d9de006334f1d444e212cba61424270d1a6448ad0ad050e5603bdbae6b3ea",
    "native_definition":"9b18abbbb8295438ee2f76f80b4af25b3b749cd409050ba0d26879e8014697c1",
    "admission":"01dd0a1b97675b245b15d555010fc1e3d2a6f70afe49c405f35ca24333450ef9",
    "target_manifest":"b9a9e061e3335c85382518ccc664d24da2e7b9e6707bb939b4e9880458c0cdd9",
    "formation_protocol":"7df489d8a8ab676db40874f66b616d0918ad07dda1d8b3870f4f3ea719003290",
}


def verify(reference):
    release_name, run_id, artifact_sha = reference
    release = RELEASE / release_name
    settings = json.loads((release / "installation.json").read_bytes())
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    job = MySQLJobs(store,"engineering").get(run_id)
    if job["state"] != "succeeded":
        raise RuntimeError("reference has not succeeded")
    plan = PlanRegistry([],plan_dir=release / "plans").get(job["trial_id"],job["definition_sha256"],"research")
    if canonical_hash(plan) != job["plan_sha256"] or plan["execution"]["cohort"] != COHORT:
        raise RuntimeError("reference plan differs")
    receipt = verify_attestation(job["attestation"],{settings["key_id"]:settings["public_key_hex"]},
        environment="engineering",run_id=run_id,trial_id=plan["trial_id"],task_id=plan["task_id"],
        lane=plan["lane"],definition_sha256=plan["definition_sha256"],plan_revision=plan["plan_revision"],
        build_sha256=settings["build_sha256"],plan_sha256=job["plan_sha256"],expected_accounts=plan["accounts"],
        resolve_many=store.resolve_many,
        resolve_expected=lambda sizes:store.resolve_many(sizes,expected_sizes=sizes,io_workers=4))
    if receipt["artifact_ref"]["sha256"] != artifact_sha or len(receipt["accounts"]) != 12:
        raise RuntimeError("reference signature scope differs")
    artifact = json.loads(store.resolve(artifact_sha).read_bytes())
    refs = {name:ref for name,ref in artifact["files"].items()
            if name.startswith("formations/") and name.endswith(".parquet")}
    return {"release":release_name,"run_id":run_id,"plan":plan,"plan_sha256":job["plan_sha256"],
            "envelope":job["attestation"],"artifact":receipt["artifact_ref"],
            "accounts":receipt["accounts"],"formation_members":refs}


def main():
    begin = time.perf_counter()
    store = engineering_store()
    research = CentralStore(prefix="qr_",archive_root=Path(r"\\FNOS\backtesting_archive"))
    baseline,repriced = verify(BASELINE),verify(REPRICED)
    if (baseline["plan"]["definition_sha256"] != DEFINITION or repriced["plan"]["execution"]["cost_policy"] != "trend_live_daily_20261204"
            or repriced["plan"]["execution"]["baseline_run_id"] != baseline["run_id"]):
        raise RuntimeError("historical cost and original reference differ")
    resolved = research.resolve_many(SOURCES.values())
    refs = {name:identity(resolved[digest]) for name,digest in SOURCES.items()}
    if any(refs[k]["sha256"] != v for k,v in SOURCES.items()):
        raise RuntimeError("source identity differs")
    runtime = json.loads(Path(refs["runtime"]["path"]).read_bytes())
    if runtime["sources"]["quotes"]["sha256"] != SOURCES["quotes"] or runtime["initial_cash"] != 100000.0:
        raise RuntimeError("runtime source binding differs")
    dates = runtime["dates"]
    if len(dates) != 243 or dates[0] != "2020-01-02" or dates[-1] != "2020-12-31":
        raise RuntimeError("cohort differs")
    inventory = json.loads(Path(r"\\FNOS\backtesting_archive\quant_research\tests\live-execution-cost-trend-history-20261204\trend-historical-current-inventory.json").read_bytes())
    unit, = [u for u in inventory["units"] if u["item"] == ITEM and u["cohort"] == COHORT]
    session, revision = research.get("research_session","trend_following/research-period-trend-20261006")
    comparison_id = baseline["plan"]["execution"]["comparison_id"]
    pointer = session["service_supersessions"][comparison_id]
    if pointer["service_run_id"] != baseline["run_id"] or pointer["result_ref"] != unit["central_result_ref"]:
        raise RuntimeError("central current delivery differs from the baseline signed receipt")
    central = identity(Path(unit["central_result_ref"]["path"]))
    if central["sha256"] != unit["central_result_ref"]["sha256"] or central["bytes"] != unit["central_result_ref"]["bytes"]:
        raise RuntimeError("central current result reference differs")
    blas_path = Path(sys.executable).parent / "Lib/site-packages/numpy.libs/libscipy_openblas64_-13e2df515630b4a41f92893938845698.dll"
    blas = identity(blas_path)
    if blas["sha256"] != "6547e9fb966e9773caee2755e91a8bf4d6f3a2f0eebf9646b0158f8675ea4ab5":
        raise RuntimeError("observed numerical environment differs")
    checked = time.perf_counter()
    root = ENGINEERING.resolve(strict=True)
    run = uuid.uuid4().hex
    folder = root / "proofs" / f"t43-signal-freeze-{run}"
    folder.mkdir(parents=True,exist_ok=False)
    originals = {}
    for name,source in (("central_baseline",baseline),("separate_repriced",repriced)):
        envelope = folder / f"{name}-envelope.json"
        plan = folder / f"{name}-plan.json"
        write_json(envelope,source["envelope"])
        write_json(plan,source["plan"])
        originals[name] = {k:source[k] for k in ("release","run_id","plan_sha256","artifact","accounts","formation_members")}
        originals[name].update(envelope=identity(envelope),plan=identity(plan))
    spec = {"schema":"qr-t43-native-signal-freeze-v1","run_id":run,"item":ITEM,"cohort":COHORT,
        "definition_sha256":DEFINITION,"central_current_result_ref":central,"central_session_revision":revision,
        "central_supersession":pointer,"references":originals,"source_refs":refs,
        "blas":blas,"symbols":["510300.SH","159920.SZ","513520.SH","518880.SH","159980.SZ","159981.SZ","159985.SZ"],
        "start":dates[0],"end":dates[-1],"sessions":len(dates),"formation_days":dates[:-1:20],
        "formation_clock":"T close; 252-session momentum and 63-session covariance use only data no later than T",
        "arms":["trend","cash","no_trend"],"first_account_cash":100000.0,
        "costs":{"central_current_bps":{"normal":5,"cost":10,"delay":5},
                 "separate_repriced_bps":{"normal":25,"cost":50,"delay":25}},
        "comparison":"all formation dates and seven target values against independently signed historical formations",
        "limitations":["retrospective source vintage; first release unverified", "opening capacity not established",
                       "no account replay or service signing in formation validation"],
        "environment":{"python":sys.version,"python_executable":sys.executable,"platform":platform.platform(),
                       "numpy":np.__version__,"pandas":pd.__version__,"pyarrow":pyarrow.__version__},
        "source_check_seconds":checked-begin}
    path=folder / "freeze.json"
    write_json(path,spec)
    archive(store,[identity(path),identity(Path(__file__).resolve()),blas,central,*refs.values(),
                   *(value for source in originals.values() for value in (source["envelope"],source["plan"]))])
    print(json.dumps({"status":"frozen_no_signal_or_account_run","freeze":identity(path),
        "baseline_formation_members":len(baseline["formation_members"]),"repriced_formation_members":len(repriced["formation_members"]),
        "wall_seconds":time.perf_counter()-begin},ensure_ascii=False))


if __name__ == "__main__":
    main()
