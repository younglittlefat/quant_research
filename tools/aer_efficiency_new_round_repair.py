"""Resume only the failed AER216 source-check receipt/archival stage."""
from __future__ import annotations

import json
from pathlib import Path
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from aer_funding_margin_interaction_provider import generate
from aer_efficiency_new_round_closeout import ROOT, OUT, PREP, SNAPSHOT, LANE, DIRECTION, TRIAL, activity, ref


REPAIR_TRIAL = "AER-FUNDING-MARGIN-FEASIBILITY-216-REPAIR1"
FAILED = OUT / "failed-attempt-001"
ATTEMPT = OUT / "attempt-002"
RESTORE = OUT / "restored-attempt-002"


def main():
    assert FAILED.exists() and not ATTEMPT.exists() and not RESTORE.exists()
    store = CentralStore()
    ledger = MySQLResearchLedger(LANE, workspace=ROOT, store=store)
    state = ledger.status()
    original = state["state"]["trials"][TRIAL]
    assert state["state"]["mode"] == "paused" and state["state"]["lease"] is None
    assert original["status"] == "blocked" and original["outcome"]["status"] == "infrastructure_failure"
    failure_bundle = ref(FAILED / "artifact_bundle.json")
    memory = read_json(OUT / "history-application.json")
    ledger.reflect({
        "trial_id": TRIAL,
        "observed": "The first central source-check computed no accounts or returns and failed while comparing receipt dictionaries.",
        "explanation": "The comparison helper omitted gross_exceeds_base_days; this is an implementation receipt failure after the target-risk correction, not economic evidence.",
        "next_action": "Run one repair trial that recomputes only the target screen and archive/readback stages.",
        "memory_application": memory["application"],
        "failure_boundary": "Receipt key mismatch; no candidate account, return or economic conclusion.",
        "learning_refs": [failure_bundle],
    })
    ledger.decide({"mode": "focused", "direction_id": DIRECTION,
                   "reason": "Resume the bounded source-check after preserving its zero-account receipt failure.",
                   "next_action": "Recompute and archive the exact frozen target screen once."})
    card = read_json(OUT / "feasibility-cards-v2.json")["AER216-I12"]
    plan = {
        "trial_id": REPAIR_TRIAL,
        "direction_id": DIRECTION,
        "kind": "diagnostic",
        "stage": "source_check",
        "window": {"start": "2021-07-01", "end": "2023-12-29"},
        "expected": "The corrected target screen remains below 12 interventions and prevents account replay.",
        "falsifier": "At least 12 exact interventions would require the unchanged development account gate.",
        "resources": {"seconds": 60.0, "data_calls": 0, "storage_bytes": 16777216},
        "memory_application": memory["application"],
        "feasibility": card,
        "repair_of": TRIAL,
        "repair_reason": "The failed attempt compared a reduced receipt dictionary to the full frozen receipt; economic code and data remain unchanged.",
        "repair_refs": [failure_bundle, ref(OUT / "target-preflight-v2.json")],
        "data_refs": [ref(PREP / "artifact_bundle.json"), ref(OUT / "frozen-research-plan-v2.json")],
        "diagnostic_question": "Does the exact corrected target screen reproduce the five-intervention stop?",
    }
    ledger.plan(plan)
    token = ledger.claim(REPAIR_TRIAL, owner="efficiency-after-agent-repair", lease_seconds=300)["token"]
    timer = ResearchTiming(OUT / "source-check-repair-timing.jsonl",
                           run_id="aer-efficiency-new-round-20260916-source-check-repair",
                           lane=LANE, trial_id=REPAIR_TRIAL)
    timer.start_task()
    started = time.perf_counter()
    finished = False
    try:
        ATTEMPT.mkdir(parents=True)
        with timer.stage("signal", parent_mechanism="funding-sensitive-margin-deleveraging",
                         repair_of=TRIAL) as counters:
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
            assert checks == prior["roles"]
            assert pair == prior["information_vs_funding_only"]
            assert checks["information"]["interventions"] == 5 < 12
            for role, target in targets.items():
                target.rename_axis("trade_date").reset_index().to_parquet(
                    ATTEMPT / ("targets-" + role + ".parquet"), index=False)
            receipt.to_parquet(ATTEMPT / "formation-receipt.parquet", index=False)
            result = {
                "schema": 1,
                "run_id": "aer-efficiency-new-round-20260916",
                "trial_id": REPAIR_TRIAL,
                "repair_of": TRIAL,
                "status": "insufficient_effective_sample",
                "stop_stage": "target_activity",
                "target_activity": checks,
                "information_vs_funding_only": pair,
                "minimum_interventions": 12,
                "development_accounts": 0,
                "computed_accounts": 0,
                "reused_accounts": 0,
                "candidate_return_metrics_computed": False,
                "base_return_metrics_computed": False,
                "full_candidate_replay_allowed": False,
                "candidate_full_return": None,
                "deployment_qualified": False,
                "power_for_1pp": None,
                "power_reason": "Activity fails before accounts; 63 aligned trading days are not 63 independent information updates.",
                "hypothesis_boundary": "A relative rank interaction was registered; it does not identify a funding shock, prove forced deleveraging, or certify an independent economic mechanism.",
                "failure_boundary": "Exact relative funding-pressure interaction and corrected exposed-asset covariance readiness; no rejection of all funding or margin mechanisms.",
            }
            write_json(ATTEMPT / "result.json", result)
            write_json(ATTEMPT / "delivery-rows.json",
                       read_json(OUT / "frozen-research-plan-v2.json")["delivery_rows"])
            write_json(ATTEMPT / "provenance.json", {
                "failed_attempt_bundle": failure_bundle,
                "preparation_ref": ref(PREP / "artifact_bundle.json"),
                "frozen_plan_ref": ref(OUT / "frozen-research-plan-v2.json"),
                "repair_ref": ref(OUT / "preflight-repair-receipt.json"),
                "provider_ref": ref(ROOT / "tools" / "aer_funding_margin_interaction_provider.py"),
                "snapshot_reuse_scope_used": True,
                "account_cache": read_json(PREP / "mandate.json")["account_cache"],
            })
            counters.update(snapshot_hash_verifications=1, target_roles=2,
                            target_rows=1218, accounts_computed=0, accounts_reused=0)
        with timer.stage("archive", parent_mechanism="funding-sensitive-margin-deleveraging") as counters:
            bundle = store.freeze_tree(ATTEMPT)
            restore = store.restore_tree(bundle["sha256"], RESTORE)
            manifest = read_json(ATTEMPT / "artifact_bundle.json")["files"]
            assert len(manifest) == restore["files"]
            assert all(file_hash(RESTORE / name) == item["sha256"] for name, item in manifest.items())
            assert read_json(RESTORE / "result.json") == result
            write_json(OUT / "attempt-restore-receipt.json", {
                **restore, "bundle": bundle, "all_member_hashes_equal": True,
                "result_readback_equal": True,
            })
            counters.update(nas_objects=len(manifest) + 1, restored_members=len(manifest),
                            restored_bytes=sum(item["byte_size"] for item in manifest.values()))
        usage = {"seconds": time.perf_counter() - started, "data_calls": 0,
                 "storage_bytes": sum(p.stat().st_size for p in ATTEMPT.rglob("*") if p.is_file())}
        ledger.finish(token, outcome={"finding": result, "evidence_refs": [bundle]}, usage=usage,
                      reflection={
                          "observed": "Five corrected target interventions versus Base and five versus funding-only; zero accounts and zero return metrics.",
                          "explanation": "The frozen relative-rank interaction fails the unchanged 12-intervention activity gate before power or returns.",
                          "memory_application": memory["application"],
                          "next_action": "Preserve the inconclusive stop; do not retune or reuse the short window.",
                      })
        finished = True
        ledger.reflect({
            "trial_id": TRIAL,
            "related_trial": REPAIR_TRIAL,
            "observed": "The repair reproduced the five-intervention stop and archived full target evidence.",
            "explanation": "The first attempt was only a receipt-key failure; the repaired result supplies the economic boundary with no accounts.",
            "next_action": "Use the repaired evidence and keep the original failure charged and visible.",
            "memory_application": memory["application"],
            "failure_boundary": "Original implementation receipt failure only.",
            "learning_refs": [bundle],
        })
        ledger.converge({
            "direction_id": DIRECTION,
            "verdict": "inconclusive",
            "reason": "Corrected target activity is 5, below 12; no account or return evidence exists.",
            "failure_boundary": result["failure_boundary"],
            "reopen_condition": "New independent predecision funding-constraint observations sufficient for unchanged activity and 1pp/80% power requirements.",
            "next_action": "Pause the lane; retain all fifteen delivery rows and do not expand this round.",
        })
        ledger.decide({"mode": "paused", "reason": "AER216 bounded efficiency round is archived inconclusive.",
                       "next_action": "Await separately authorized future research.",
                       "resume_condition": "New user authorization plus independent source-qualified evidence; preserve all prior history."})
        final = ledger.status()
        handoff = ledger.handoff(compact=True)
        assert final["state"]["mode"] == "paused" and final["state"]["lease"] is None
        assert not handoff["pending_trials"] and not handoff["work_counts"]["reflection_missing"]
        write_json(OUT / "center-closeout-readback.json", {
            "sequence": final["sequence"],
            "ledger_sha256": final["sha256"],
            "active_version": final["state"]["active_version"],
            "mandate_sha256": final["state"]["versions"][final["state"]["active_version"]]["sha256"],
            "mode": final["state"]["mode"], "lease": final["state"]["lease"],
            "pending_trials": handoff["pending_trials"],
            "reflection_missing": handoff["work_counts"]["reflection_missing"],
            "failed_trial": final["state"]["trials"][TRIAL],
            "repair_trial": final["state"]["trials"][REPAIR_TRIAL],
            "confirmations": final["state"]["confirmations"],
            "used": final["state"]["used"],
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
    main()
