"""Register and archive the AER216 return-blind feasibility stop."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path
import shutil
import sys
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import validate_mandate
from aer_funding_margin_interaction_provider import generate


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "aer-efficiency-new-round-20260916"
PREP = OUT / "central-preparation"
ATTEMPT = OUT / "attempt-001"
RESTORE = OUT / "restored-attempt-001"
INPUTS = Path("D:/git/quant-research/artifacts/aer-historical-cohorts-preparation-v1")
SNAPSHOT = INPUTS / "snapshots" / "07a42536d62a31c680994b91c6858b21e3eb229844f607ee8142a729e2f7cedb"
RUN_ID = "aer-efficiency-new-round-20260916"
LANE = "adaptive_etf_rotation"
DIRECTION = "funding-sensitive-margin-deleveraging-216"
TRIAL = "AER-FUNDING-MARGIN-FEASIBILITY-216"


def ref(path):
    path = Path(path).resolve()
    return {"path": str(path), "sha256": file_hash(path)}


def project_ref(value, store, receipt):
    if isinstance(value, dict):
        if isinstance(value.get("path"), str) and isinstance(value.get("sha256"), str):
            digest = value["sha256"]
            path = Path(value["path"])
            if not path.is_absolute():
                path = ROOT / path
            if path.is_file() and file_hash(path) == digest and "aer-iter197" not in str(path):
                selected = path.resolve()
            else:
                candidates = []
                shared = INPUTS / "inputs" / digest
                if shared.is_dir():
                    candidates = [p for p in shared.rglob("*") if p.is_file() and file_hash(p) == digest]
                if candidates:
                    selected = candidates[0].resolve()
                else:
                    source = store.resolve(digest)
                    name = path.name or "object"
                    selected = (PREP / "projected-refs" / digest / name).resolve()
                    selected.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, selected)
                    assert file_hash(selected) == digest
            receipt.append({"original": value, "projected": {"path": str(selected), "sha256": digest}})
            return {"path": str(selected), "sha256": digest}
        return {key: project_ref(child, store, receipt) for key, child in value.items()}
    if isinstance(value, list):
        return [project_ref(child, store, receipt) for child in value]
    return value


def prepare_mandate():
    assert not PREP.exists()
    PREP.mkdir(parents=True)
    timer = ResearchTiming(OUT / "mandate-preparation-timing.jsonl",
                           run_id=RUN_ID + "-mandate-preparation", lane=LANE)
    timer.start_task()
    try:
        with timer.stage("input_preparation", parent_mechanism="funding-sensitive-margin-deleveraging") as counters:
            store = CentralStore()
            ledger = MySQLResearchLedger(LANE, workspace=ROOT, store=store)
            before = ledger.status()
            handoff = ledger.handoff(compact=True)
            assert before["state"]["mode"] == "paused"
            assert before["state"]["lease"] is None and not handoff["pending_trials"]
            assert not handoff["work_counts"]["reflection_missing"]
            old = deepcopy(ledger.mandate(before["state"]))
            mandate = deepcopy(old)
            mandate["requirements_ref"] = ref(ROOT / "docs" / "adaptive-etf-efficiency-new-round.md")
            mandate["efficiency_discipline_ref"] = ref(OUT / "contracts" / "research-efficiency-discipline.md")
            mandate["efficiency_policy"] = {"require_feasibility": True}
            mandate["account_cache"] = str((OUT / "account-cache").resolve())
            (OUT / "account-cache").mkdir(exist_ok=True)
            for key in ["benchmarks", "qualification"]:
                providers = mandate[key] if key == "benchmarks" else {"qualification": mandate[key]}
                for provider in providers.values():
                    provider["entrypoint"] = ref(ROOT / "src" / "quant_research" / "lanes" / "aer_actual.py")
                    provider["config"]["snapshot_root"] = str(SNAPSHOT.resolve())
                    provider["config"]["snapshot_identity"] = SNAPSHOT.name
            mandate["history_note"] += (
                " Efficiency round 216 keeps all prior exposure and confirmation history; "
                "fifteen positions were screened before return metrics and only one bounded "
                "relative funding-pressure interaction reached target feasibility."
            )
            projections = []
            mandate = project_ref(mandate, store, projections)
            validate_mandate(mandate, ROOT)
            write_json(PREP / "lane-before.json", before)
            write_json(PREP / "handoff-before.json", handoff)
            write_json(PREP / "mandate.json", mandate)
            write_json(PREP / "projection-receipt.json", {
                "schema": 1,
                "run_id": RUN_ID,
                "old_mandate_sha256": before["state"]["versions"][before["state"]["active_version"]]["sha256"],
                "projection_count": len(projections),
                "projections": projections,
                "snapshot_root": str(SNAPSHOT.resolve()),
                "snapshot_identity": SNAPSHOT.name,
                "account_cache": mandate["account_cache"],
                "public_src_commit": "e76bf27ebd8e8a9fb3e6dfbaf931ab5637f8fe62",
                "economic_provider_changed": False,
            })
            write_json(PREP / "frozen-input-refs.json", {
                "plan": ref(OUT / "frozen-research-plan-v2.json"),
                "cards": ref(OUT / "feasibility-cards-v2.json"),
                "history": ref(OUT / "history-application.json"),
                "target_preflight": ref(OUT / "target-preflight-v2.json"),
                "repair": ref(OUT / "preflight-repair-receipt.json"),
                "test": ref(OUT / "test-receipt.json"),
            })
            bundle = store.freeze_tree(PREP)
            counters.update(mysql_status_reads=2, projected_refs=len(projections),
                            snapshot_hash_verifications=0, account_cache_hits=0)
        timer.finish_task("completed")
    except BaseException:
        timer.finish_task("failed")
        raise
    print(json.dumps({"preparation_ref": bundle, "mandate_ref": ref(PREP / "mandate.json"),
                      "projection_ref": ref(PREP / "projection-receipt.json")}, ensure_ascii=False))


def activity(base, target):
    active = target - base
    sampled = active.iloc[::20]
    changed = sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1).gt(.01)
    changed &= sampled.abs().sum(axis=1).gt(.01)
    return {
        "interventions": int(changed.sum()),
        "active_days": int(active.abs().sum(axis=1).gt(.01).sum()),
        "maximum_l1_weight_gap": float(active.abs().sum(axis=1).max()),
        "gross_max": float(target.sum(axis=1).max()),
        "gross_exceeds_base_days": int(target.sum(axis=1).gt(base.sum(axis=1) + 1e-10).sum()),
        "negative_cells": int(target.lt(-1e-12).sum().sum()),
    }


def run():
    assert PREP.exists() and not ATTEMPT.exists() and not RESTORE.exists()
    timer = ResearchTiming(OUT / "source-check-execution-timing.jsonl",
                           run_id=RUN_ID + "-source-check", lane=LANE, trial_id=TRIAL)
    timer.start_task()
    store = CentralStore()
    ledger = MySQLResearchLedger(LANE, workspace=ROOT, store=store)
    before = read_json(PREP / "lane-before.json")
    assert ledger.status() == before
    mandate = read_json(PREP / "mandate.json")
    freeze = read_json(OUT / "frozen-research-plan-v2.json")
    card = read_json(OUT / "feasibility-cards-v2.json")["AER216-I12"]
    authorization = ref(OUT / "contracts" / "research-efficiency-round-authorization.md")
    prep_bundle = ref(PREP / "artifact_bundle.json")
    revision = ledger.revise({
        "mandate": mandate,
        "authorization_ref": authorization,
        "reason": "Project immutable Base inputs by SHA, require feasibility, and register one bounded target-activity closeout; budgets, exposure, failures, statistics and confirmations remain unchanged.",
    })
    revised = ledger.status()
    assert revised["state"]["active_version"] == before["state"]["active_version"] + 1
    for key in ["used", "trials", "exposures", "confirmations"]:
        assert revised["state"][key] == before["state"][key]
    assert all(value is None for value in ledger.mandate(revised["state"])["budget"].values())
    memory = read_json(OUT / "history-application.json")
    direction = {
        "direction_id": DIRECTION,
        "mechanism": "relative SHIBOR funding pressure interacting with aggregate margin-balance contraction rank",
        "difference": (
            "A196-01 tests duration, A196-02 funding-liquidity ranking and A196-06 financing activity. "
            "This new parent follows A196-06's exact reopen condition for an ex-ante identifiable funding-constraint "
            "question. It does not reopen the exact old design and does not infer forced deleveraging from ranks."
        ),
        "scope": {"assets": mandate["constraints"]["assets"], "holding_sessions": 1,
                  "max_gross": 1.0, "tushare_points": 8000},
        "data_status": "available",
        "first_falsifier": "Fewer than 12 substantive 20-session target interventions after valid exposed-asset risk projection.",
        "priority_reason": "Daily frozen SHIBOR and margin inputs permit the reserved predecision interaction to be screened without new downloads or account returns.",
        "memory_query": "margin funding",
        "memory_application": memory["application"],
        "history_refs": [ref(OUT / "history-application.json"), ref(OUT / "funding-margin-history-searches.json")],
        "feasibility": card,
        "reopening": {"reason": memory["a196_06_reopen_condition_exact"],
                      "evidence_refs": [ref(OUT / "history-application.json")]},
    }
    ledger.direction(direction)
    ledger.decide({"mode": "focused", "direction_id": DIRECTION,
                   "reason": "Archive the corrected frozen target-activity screen before any account replay.",
                   "next_action": "Reproduce the exact target screen once; stop with zero accounts when interventions remain below 12."})
    plan = {
        "trial_id": TRIAL,
        "direction_id": DIRECTION,
        "kind": "diagnostic",
        "stage": "source_check",
        "window": {"start": "2021-07-01", "end": "2023-12-29"},
        "expected": "The existing source events may still fail to create 12 material risk-valid target interventions.",
        "falsifier": "At least 12 corrected target interventions would invalidate the preflight stop and require the unchanged development account gate.",
        "resources": {"seconds": 60.0, "data_calls": 0, "storage_bytes": 16777216},
        "memory_application": memory["application"],
        "feasibility": card,
        "data_refs": [prep_bundle, ref(OUT / "frozen-research-plan-v2.json"),
                      ref(OUT / "target-preflight-v2.json")],
        "diagnostic_question": "Can the frozen relative funding-pressure interaction meet the unchanged target-activity gate before returns?",
    }
    ledger.plan(plan)
    token = ledger.claim(TRIAL, owner="efficiency-after-agent", lease_seconds=300)["token"]
    started = time.perf_counter()
    finished = False
    try:
        ATTEMPT.mkdir(parents=True)
        with timer.stage("signal", parent_mechanism="funding-sensitive-margin-deleveraging") as counters:
            with Snapshot.reuse_scope():
                snapshot = Snapshot(SNAPSHOT)
                base = snapshot.table("base_targets").set_index("trade_date")
                base.index = pd.to_datetime(base.index)
                base = base.loc["2021-07-01":"2023-12-29"]
                targets, receipt = generate(base, snapshot)
            checks = {role: activity(base, target) for role, target in targets.items()}
            pair_full = activity(targets["funding_only"], targets["information"])
            pair = {key: pair_full[key] for key in
                    ["interventions", "active_days", "maximum_l1_weight_gap"]}
            prior = read_json(OUT / "target-preflight-v2.json")
            assert checks == prior["roles"] and pair == prior["information_vs_funding_only"]
            for role, target in targets.items():
                target.rename_axis("trade_date").reset_index().to_parquet(ATTEMPT / ("targets-" + role + ".parquet"), index=False)
            receipt.to_parquet(ATTEMPT / "formation-receipt.parquet", index=False)
            result = {
                "schema": 1,
                "run_id": RUN_ID,
                "trial_id": TRIAL,
                "status": "insufficient_effective_sample",
                "stop_stage": "target_activity",
                "target_activity": checks,
                "information_vs_funding_only": pair,
                "minimum_interventions": mandate["criteria"]["minimum_interventions"],
                "development_accounts": 0,
                "computed_accounts": 0,
                "reused_accounts": 0,
                "candidate_return_metrics_computed": False,
                "base_return_metrics_computed": False,
                "full_candidate_replay_allowed": False,
                "candidate_full_return": None,
                "deployment_qualified": False,
                "power_for_1pp": None,
                "power_reason": "Target activity fails before accounts; 609 trading days and 30 nonoverlapping blocks are not independent source updates.",
                "failure_boundary": "Exact relative funding-pressure interaction and corrected exposed-asset covariance readiness; no rejection of all funding or margin mechanisms.",
            }
            write_json(ATTEMPT / "result.json", result)
            write_json(ATTEMPT / "delivery-rows.json", freeze["delivery_rows"])
            write_json(ATTEMPT / "provenance.json", {
                "preparation_ref": prep_bundle,
                "frozen_plan_ref": ref(OUT / "frozen-research-plan-v2.json"),
                "repair_ref": ref(OUT / "preflight-repair-receipt.json"),
                "provider_ref": ref(ROOT / "tools" / "aer_funding_margin_interaction_provider.py"),
                "source_feasibility_ref": ref(OUT / "source-feasibility.json"),
                "account_cache": mandate["account_cache"],
                "snapshot_reuse_scope_used": True,
            })
            counters.update(snapshot_hash_verifications=1, target_roles=2, target_rows=1218,
                            accounts_computed=0, accounts_reused=0)
        with timer.stage("archive", parent_mechanism="funding-sensitive-margin-deleveraging") as counters:
            bundle = store.freeze_tree(ATTEMPT)
            restore = store.restore_tree(bundle["sha256"], RESTORE)
            manifest = read_json(ATTEMPT / "artifact_bundle.json")["files"]
            assert len(manifest) == restore["files"]
            assert all(file_hash(RESTORE / name) == item["sha256"] for name, item in manifest.items())
            assert read_json(RESTORE / "result.json") == result
            write_json(OUT / "attempt-restore-receipt.json", {
                **restore,
                "bundle": bundle,
                "all_member_hashes_equal": True,
                "result_readback_equal": True,
            })
            counters.update(nas_objects=len(manifest) + 1, restored_members=len(manifest),
                            restored_bytes=sum(item["byte_size"] for item in manifest.values()))
        usage = {"seconds": time.perf_counter() - started, "data_calls": 0,
                 "storage_bytes": sum(p.stat().st_size for p in ATTEMPT.rglob("*") if p.is_file())}
        ledger.finish(token, outcome={"finding": result, "evidence_refs": [bundle]}, usage=usage,
                      reflection={
                          "observed": "Corrected source-qualified targets produce five substantive interventions versus Base and five versus the funding-only control; accounts and returns were not computed.",
                          "explanation": "The rank interaction varies often, but after the frozen Base overlay and valid exposed-asset covariance cap it does not change by more than one percentage point at 12 required 20-session checkpoints.",
                          "memory_application": memory["application"],
                          "next_action": "Preserve the inconclusive result. Reopen only with new independent source-qualified funding-constraint events sufficient for the unchanged activity and power rules; do not retune ranks or reuse the short window.",
                      })
        finished = True
        ledger.converge({
            "direction_id": DIRECTION,
            "verdict": "inconclusive",
            "reason": "Corrected target activity is 5, below the unchanged minimum 12; no account or return evidence exists.",
            "failure_boundary": result["failure_boundary"],
            "reopen_condition": "New independent, predecision funding-constraint observations sufficient for the unchanged target activity and 1pp/80% power requirements.",
            "next_action": "Pause this lane; retain all fifteen delivery rows and do not expand or retune this round.",
        })
        ledger.decide({"mode": "paused", "reason": "AER216 bounded efficiency round is archived inconclusive.",
                       "next_action": "Await a separately authorized future research round.",
                       "resume_condition": "New user authorization plus new independent source-qualified evidence; preserve all prior history."})
        final = ledger.status()
        handoff = ledger.handoff(compact=True)
        assert final["state"]["mode"] == "paused" and final["state"]["lease"] is None
        assert not handoff["pending_trials"] and not handoff["work_counts"]["reflection_missing"]
        write_json(OUT / "center-closeout-readback.json", {
            "sequence": final["sequence"], "ledger_sha256": final["sha256"],
            "active_version": final["state"]["active_version"],
            "mandate_sha256": final["state"]["versions"][final["state"]["active_version"]]["sha256"],
            "mode": final["state"]["mode"], "lease": final["state"]["lease"],
            "pending_trials": handoff["pending_trials"],
            "reflection_missing": handoff["work_counts"]["reflection_missing"],
            "trial": final["state"]["trials"][TRIAL],
            "used_before": before["state"]["used"], "used_after": final["state"]["used"],
            "confirmations_before": before["state"]["confirmations"],
            "confirmations_after": final["state"]["confirmations"],
            "revision_receipt": {"sequence": revision["sequence"], "sha256": revision["sha256"]},
        })
        timer.finish_task("completed")
    except BaseException as exc:
        if not finished:
            try:
                ledger.fail(token, kind="implementation", reason=type(exc).__name__ + ": " + str(exc))
            except Exception:
                pass
        timer.finish_task("failed")
        raise
    print(json.dumps({"result": result, "bundle": bundle,
                      "restore_receipt": ref(OUT / "attempt-restore-receipt.json"),
                      "center_readback": ref(OUT / "center-closeout-readback.json")}, ensure_ascii=False))


if __name__ == "__main__":
    {"prepare": prepare_mandate, "run": run}[sys.argv[1]]()
