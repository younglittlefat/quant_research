"""One bounded AER217 study using existing lane and development interfaces."""
from copy import deepcopy
from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd

from quant_research.adapters.admission import assess_feasibility
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import validate_mandate
from quant_research.continuity.session import reference as ref, session_scope, prepare_session
from quant_research.core.experiment import Experiment

from aer_development_evaluation import evaluate
from aer_downside_hedge_provider import HEDGES, ROLES


ROOT = Path(__file__).resolve().parents[1]
RUN = "research-5c3a1e2f406d49839becacaadd14c7f8"
ART = ROOT / "artifacts" / "research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
SOURCE = Path("D:/git/quant-research/artifacts/aer-capacity-input-source-v1")
MARKET = SOURCE / "inputs/market150"
LANE = "adaptive_etf_rotation"
DIRECTION = "base-portfolio-downside-hedge-selection-217"
TRIAL = "AER-DOWNSIDE-HEDGE-DEVELOPMENT-217"
WINDOW = {"start": "2021-07-01", "end": "2023-12-29"}


def sources():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    with session_scope(ledger) as timer, timer.stage("source_validation"):
        store = CentralStore()
        bundle = read_json(SOURCE / "artifact_bundle.json")
        verified = 0
        for name, item in bundle["files"].items():
            if name.startswith("inputs/market150/"):
                assert file_hash(SOURCE / name) == item["sha256"]
                verified += 1
        state = ledger.status()
        mandate = ledger.mandate(state["state"])
        validate_mandate(mandate, ROOT)
        returns = pd.read_parquet(MARKET / "return-library44.parquet")
        observed = pd.read_parquet(MARKET / "observed-components44.parquet")
        basic = pd.read_parquet(MARKET / "market/ready/provider/05-etf_basic.parquet")
        rows = basic.loc[basic.ts_code.isin(HEDGES), ["ts_code", "index_code", "list_date"]]
        assert len(rows) == 2 and rows.list_date.astype(str).le("20210701").all()
        assert set(HEDGES) <= set(mandate["benchmarks"]["deployed"]["config"]["execution_codes"])
        development = returns.loc[returns.trade_date.between(WINDOW["start"], WINDOW["end"])]
        assert len(development) == 609 and np.isfinite(development[list(HEDGES)].to_numpy()).all()
        with Snapshot.reuse_scope():
            snapshot = Snapshot(mandate["benchmarks"]["deployed"]["config"]["snapshot_root"])
            base = snapshot.table("base_targets")
        write_json(ART / "source-check.json", {
            "market_members_verified": verified, "source_bundle": ref(SOURCE / "artifact_bundle.json"),
            "market_validation": ref(SOURCE / "market-validation.json"),
            "returns": ref(MARKET / "return-library44.parquet"),
            "observed": ref(MARKET / "observed-components44.parquet"),
            "carrier_rows": rows.to_dict("records"), "development_dates": len(development),
            "base_dates": len(base), "observed_dates": len(observed),
            "initial_cash": mandate["execution"]["initial_cash"], "new_source_calls": 0,
            "data_ready_for_historical_design": True, "first_vintage_certified": False,
            "opening_capacity_certified": False, "candidate_targets_computed": False,
            "candidate_returns_computed": False,
        })
        write_json(ART / "lane-before.json", state)
        write_json(ART / "mandate.json", mandate)
    print(json.dumps(read_json(ART / "source-check.json"), ensure_ascii=False))


def prepare():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    with session_scope(ledger) as timer, timer.stage("candidate_design"):
        assert not (ART / "preparation").exists()
        mandate = ledger.mandate(ledger.status()["state"])
        assert read_json(ART / "source-check.json")["data_ready_for_historical_design"]
        feasibility = assess_feasibility(read_json(REPORT / "feasibility.json"), workspace=ROOT)
        write_json(REPORT / "feasibility-checked.json", feasibility)
        selection = read_json(REPORT / "selection.json")
        deployed = deepcopy(mandate["benchmarks"]["deployed"])
        providers = {"deployed": deployed}
        for role in ROLES:
            p = deepcopy(deployed)
            p.update(entrypoint=ref(ROOT / "tools/aer_downside_hedge_provider.py"),
                     dependencies=[ref(ROOT / "src/quant_research/lanes/aer_actual.py")],
                     strategy_id="AER217/downside-base-hedge/" + role)
            p["config"].update(role=role, risk_returns_ref=ref(MARKET / "return-library44.parquet"),
                                observed_ref=ref(MARKET / "observed-components44.parquet"))
            providers[role] = p
        experiment = Experiment(
            item_id="AER217-01", lane=LANE, round_number=217, mechanism=DIRECTION,
            hypothesis="A hedge with less joint downside against the current Base portfolio may preserve more wealth than choosing a hedge by unconditional correlation.",
            falsifier=selection["falsifier"],
            formula="At first ready date and each 20th cohort session, apply current Base weights to past 63 daily total returns. For gold 518880 and government bond 511260, information chooses minimum normalized lower-partial cross product E[min(rB,0)min(ri,0)]/sqrt(E[min(rB,0)^2]E[min(ri,0)^2]); unconditional chooses minimum Pearson correlation. Ties lexicographic. Each raw target=.5Base+.5BaseGross*selected hedge; common daily Cov63 variance ceiling=min(Base,information raw,unconditional raw); only scale down. Missing observations or zero Base loss/variance=>Base. Next session execution.",
            formula_key="aer217_base_portfolio_lower_partial_hedge_v1",
            sources=("retained fund_daily and corporate actions", "official_trade_cal", "dated ETF carrier metadata"),
            timing="Shanghai 23:59 formation close, trailing 63 observed returns, T+1 first print; no first-vintage/opening-depth certification.",
            universe="All 44 deployed Base carriers retained; hedge sleeve only 518880.SH gold and 511260.SH ten-year government bonds.",
            comparison=selection["matched_controls"], historical_delta=selection["history_application"],
            holding_sessions=1, minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.,
        ).to_dict()
        prep = ART / "preparation"
        prep.mkdir()
        write_json(prep / "providers.json", providers)
        write_json(prep / "experiment.json", experiment)
        write_json(prep / "source-check.json", read_json(ART / "source-check.json"))
        write_json(prep / "selection.json", selection)
        bundle = CentralStore().freeze_tree(prep)
        plan = {"trial_id": TRIAL, "direction_id": DIRECTION, "kind": "diagnostic", "stage": "development",
                "window": WINDOW, "expected": experiment["hypothesis"], "falsifier": experiment["falsifier"],
                "resources": {"seconds": 1200., "data_calls": 0, "storage_bytes": 402653184},
                "memory_application": selection["history_application"], "feasibility": feasibility,
                "selection_card": selection, "experiment": experiment, "candidate": providers["information"],
                "controls": {"unconditional": providers["unconditional"]},
                "required_instruments": {role: list(HEDGES) for role in ROLES},
                "data_refs": [bundle, ref(REPORT / "candidate-design.md"), ref(REPORT / "history-screen.json"),
                              ref(REPORT / "feasibility.json"), ref(ROOT / "tools/aer_downside_hedge_provider.py"),
                              ref(ROOT / "tools/aer_development_evaluation.py"), ref(ROOT / "tools/aer_a12_decomposition.py")],
                "diagnostic_code_ref": ref(Path(__file__)),
                "diagnostic_question": "Does the frozen downside selection pass actual target, capital, fill and unchanged development-power gates?"}
        direction = {"direction_id": DIRECTION, "mechanism": experiment["hypothesis"],
                     "difference": selection["mechanism_difference"], "classification": "variant",
                     "scope": {"assets": mandate["constraints"]["assets"], "holding_sessions": 1, "max_gross": 1., "tushare_points": 8000},
                     "data_status": "available", "first_falsifier": experiment["falsifier"],
                     "priority_reason": "Source-qualified returns and two documented hedges permit a direct matched information question; no macro release recovery or metadata mapping needed.",
                     "memory_query": "downside semivariance tail hedge conditional covariance",
                     "memory_application": selection["history_application"], "history_refs": selection["history_refs"],
                     "feasibility": feasibility}
        write_json(ART / "direction-input.json", direction)
        write_json(ART / "plan-input.json", plan)
    print(json.dumps({"trial_id": TRIAL, "plan": ref(ART / "plan-input.json")}))


def register():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    with session_scope(ledger):
        ledger.direction(read_json(ART / "direction-input.json"))
        ledger.decide({"mode": "focused", "direction_id": DIRECTION,
                       "reason": "New one-round authorization selects a distinct downside hedge variant after lane-wide triage.",
                       "next_action": "Execute frozen target gate, and only the native development path it unlocks; preserve exact older closures."})
        result = ledger.plan(read_json(ART / "plan-input.json"))
        write_json(ART / "registered-plan.json", result)
    print(json.dumps({"trial_id": TRIAL, "registered": True}))


def refresh_runtime():
    """Apply the authorized public-runtime update; keep every economic byte."""
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    before = ledger.status()
    assert TRIAL not in before["state"]["trials"]
    assert before["state"]["lease"] is None
    mandate = ledger.mandate(before["state"])
    revision = ledger.revise({"mandate": mandate, "authorization_ref": ref(ROOT / "AGENTS.md"),
        "reason": "Bind the authorized round4 public runtime after preflight rejected the previous version. Every mandate field, provider, criterion, exposure and confirmation remains unchanged; failed plan was never registered."})
    after = ledger.status()
    assert ledger.mandate(after["state"]) == mandate
    for key in ("used", "trials", "exposures", "confirmations"):
        assert after["state"][key] == before["state"][key]
    write_json(ART / "runtime-revision.json", {"revision": revision,
        "economic_mandate_equal": True, "usage_exposure_confirmation_equal": True,
        "before_version": before["state"]["active_version"], "after_version": after["state"]["active_version"],
        "failure_ref": read_json(ART / "registration-failure-ref.json")})
    prepare_session(ledger, resume=True)
    direction = read_json(ART / "direction-input.json")
    direction["direction_id"] = DIRECTION + "-runtime-r4"
    direction["reopening"] = {"reason": "Unexecuted direction re-proposed after runtime-only revision; no formula/sample changes.",
                               "evidence_refs": [ref(ART / "runtime-revision.json")]}
    plan = read_json(ART / "plan-input.json")
    plan["direction_id"] = direction["direction_id"]
    plan["diagnostic_code_ref"] = ref(Path(__file__))
    plan["data_refs"].append(ref(ART / "runtime-revision.json"))
    write_json(ART / "direction-input-runtime-r4.json", direction)
    write_json(ART / "plan-input-runtime-r4.json", plan)
    with session_scope(ledger):
        ledger.direction(direction)
        ledger.decide({"mode": "focused", "direction_id": direction["direction_id"],
            "reason": "Continue the identical unexecuted economic definition under the authorized public runtime.",
            "next_action": "Execute original target/implementation/development gates without retuning."})
        result = ledger.plan(plan)
        write_json(ART / "registered-plan-runtime-r4.json", result)
    print(json.dumps({"registered": True, "trial_id": TRIAL, "economic_mandate_equal": True}))


def run():
    ledger = MySQLResearchLedger(LANE, workspace=ROOT)
    with session_scope(ledger) as timer, timer.stage("development_evaluation"):
        state = ledger.status()["state"]
        trial = state["trials"][TRIAL]
        assert trial["status"] == "planned"
        plan = read_json(ART / "plan-input-runtime-r4.json")
        # The registered plan hash includes registration metadata; compare original fields.
        assert all(trial[key] == value for key, value in plan.items())
        out = ART / "evaluation"
        out.mkdir()
        with Snapshot.reuse_scope():
            result, bundle, development, review = evaluate(ledger, ROOT, out, ledger.mandate(state),
                read_json(ART / "preparation/providers.json"), trial, "unconditional")
        write_json(ART / "evaluation-receipt.json", {"trial_id": TRIAL, "registered_plan_hash": trial["plan_hash"],
            "result": result, "evidence_ref": bundle, "development_metrics": development, "review": review})
        timer.event("evidence_available", evidence_kind="targets", evidence_refs=[ref(out / "target-activity.json")])
        if result["development_accounts"]:
            timer.event("evidence_available", evidence_kind="returns", evidence_refs=[ref(out / "accounts.json")])
    print(json.dumps({"trial_id": TRIAL, "result": result, "evidence_ref": bundle}, ensure_ascii=False))


if __name__ == "__main__":
    {"sources": sources, "prepare": prepare, "register": register,
     "refresh-runtime": refresh_runtime, "run": run}[sys.argv[1]]()
