"""Bounded correction and Source169 capacity-breadth development supplement."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import json
import sys

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import validate_mandate
from quant_research.continuity.workflow import validate_selection
from quant_research.core.experiment import Experiment, canonical_hash

from aer_capacity_diffusion_provider import BOND, EQUITY, ROLES, YOY_FIELDS
from aer_development_evaluation import evaluate, ref


ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "research-bc4e42354d384cbbaf3b998f42919345"
ORIGINAL_RUN = "research-5490ea9bfeda4651a57743db08a7d8ea"
REPORT = ROOT / "reports" / RUN_ID
ARTIFACT = ROOT / "artifacts" / "aer-capacity-diffusion-supplement-v1"
PREP = ARTIFACT / "preparation"
EVALUATION = ARTIFACT / "evaluation"
SOURCE = Path("D:/git/quant-research/artifacts/aer-capacity-input-source-v1")
SOURCE_BUNDLE_SHA = "da402e7c75201527b1153605d34c8f7c4b0c0ca4de55d885f904086071b1d12e"
TRIAL = "AER-CAPACITY-DIFFUSION-DEVELOPMENT-216B"
DIRECTION = "industrial-capacity-yoy-breadth-correction"
WINDOW = {"start": "2021-07-01", "end": "2023-12-29"}


def _project_provider(provider):
    projected = deepcopy(provider)
    projected["entrypoint"] = ref(ROOT / "src/quant_research/lanes/aer_actual.py")
    projected["dependencies"] = []
    return projected


def prepare():
    if PREP.exists() or EVALUATION.exists():
        raise FileExistsError("capacity diffusion supplement output already exists")
    PREP.mkdir(parents=True)
    store = CentralStore()
    ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT, store=store)
    before = ledger.status()
    handoff = ledger.handoff(compact=True)
    assert before["state"]["mode"] == "paused"
    assert before["state"]["lease"] is None and not handoff["pending_trials"]
    assert not handoff["work_counts"]["reflection_missing"]

    source_bundle = ref(SOURCE / "artifact_bundle.json")
    assert source_bundle["sha256"] == SOURCE_BUNDLE_SHA
    qualification = read_json(SOURCE / "input-qualification.json")
    assert qualification["source_ready_for_development"]
    assert qualification["admitted_quarter_fields"] == [
        item for row in range(2, 20)
        for item in (f"row_{row:02d}_quarter_pct", f"row_{row:02d}_quarter_yoy_pp")
    ]
    assert qualification["captured_version_usable_days"] == 0
    assert not qualification["first_vintage_certified"]
    daily = pd.read_parquet(SOURCE / "daily-page-publication-input.parquet")
    development = daily.loc[daily.formation_date.between(WINDOW["start"], WINDOW["end"])]
    assert len(development) == 609 and development.usable.all()
    assert development.period.nunique() == 11
    assert development[list(YOY_FIELDS)].notna().all().all()

    market = read_json(SOURCE / "market-validation.json")
    assert market["carriers"] == 44 and market["base_target_cells_equal"] == 53768
    codes = market["actual_relocated_config"]["execution_codes"]
    assert len(codes) == 44 and {EQUITY, BOND} <= set(codes)
    basic = pd.read_parquet(SOURCE / "inputs/market150/market/ready/provider/05-etf_basic.parquet")
    carrier_rows = basic.loc[basic.ts_code.isin([EQUITY, BOND]),
                             ["ts_code", "index_code", "setup_date", "list_date"]].sort_values("ts_code")
    assert carrier_rows.ts_code.tolist() == [EQUITY, BOND]
    expected_index = {EQUITY: "000300.SH", BOND: "H11077.CSI"}
    assert carrier_rows.set_index("ts_code").index_code.to_dict() == expected_index
    assert carrier_rows.list_date.astype(str).le("20210701").all()

    original_mandate = ledger.mandate(before["state"])
    mandate = deepcopy(original_mandate)
    mandate["requirements_ref"] = ref(REPORT / "candidate-design.md")
    mandate["benchmarks"] = {
        name: _project_provider(provider) for name, provider in original_mandate["benchmarks"].items()
    }
    mandate["qualification"] = _project_provider(original_mandate["qualification"])
    mandate["history_note"] += (
        " Round3 correction retains the first task's erroneous 11<12 judgement, then evaluates the "
        "frozen Source169 broad capacity-yoy breadth target under the actual 20-session intervention contract."
    )
    validate_mandate(mandate, ROOT)

    deployed = deepcopy(mandate["benchmarks"]["deployed"])
    providers = {"deployed": deployed}
    for role in ROLES:
        provider = deepcopy(deployed)
        provider.update(
            entrypoint=ref(ROOT / "tools/aer_capacity_diffusion_provider.py"),
            dependencies=[ref(ROOT / "src/quant_research/lanes/aer_actual.py")],
            strategy_id="AER216B/capacity-yoy-breadth/" + role,
        )
        provider["config"].update(
            role=role,
            capacity_daily_ref=ref(SOURCE / "daily-page-publication-input.parquet"),
            risk_returns_ref=ref(SOURCE / "inputs/market150/return-library44.parquet"),
            observed_ref=ref(SOURCE / "inputs/market150/observed-components44.parquet"),
        )
        providers[role] = provider

    feasibility = read_json(REPORT / "feasibility.json")
    selection = {
        "classification": "variant",
        "parent_mechanism": "industrial-capacity-yoy-diffusion-screen",
        "history_refs": feasibility["history_refs"],
        "history_application": (
            "I158-B02/B05 accounting productivity and utilization-release definitions remain closed. "
            "This supplement evaluates only the previously named Source169 cross-industry published-yoy breadth path; "
            "it does not claim a new parent or repair any old result."
        ),
        "mechanism_difference": (
            "Uses the cross-sectional breadth of 18 original NBS published utilization yoy changes as an aggregate "
            "equity/bond allocation variable. It differs in data primitive from company revenue/PPE conversion, "
            "while remaining a variant of the same capacity/profit-cycle family."
        ),
        "data_availability": {
            "source169_ref": source_bundle,
            "source_scope": qualification,
            "development_dates": 609,
            "development_reports": 11,
            "full_market_members": 565,
            "carriers": 44,
            "captured_version_usable_days": 0,
        },
        "matched_controls": (
            "Actual deployed Base and fixed_breadth p=0.5 control; identical 50,000 CNY, source clock, "
            "20% overlay, required carriers, fees and independent Base ex-ante covariance caps."
        ),
        "observations": (
            "609 exposed development sessions contain 11 source reports. The report count is not treated as an "
            "intervention count; actual target and fill gates are computed by the unchanged evaluator."
        ),
        "active_risk_assumptions": (
            "Each role independently uses 63-session covariance and only scales down to Base forecast variance/gross. "
            "No realized-risk, opening-depth, source-vintage or future-power certification is assumed."
        ),
        "effect_threshold": 0.01,
        "power_method": (
            "Original 20-session blocks, alpha .05/4, 1pp annual MDE, 80% power, "
            "12 target and effective interventions, and 42 active-return days."
        ),
        "falsifier": (
            "Either required target comparison fails 12 interventions; a required sleeve fails capital or actual "
            "participation; or any of the four normal/cost development effectiveness and power gates fails."
        ),
        "stop_condition": (
            "Any original gate failure stops full evaluation without changing sign, field set, overlay, control, "
            "carrier, capital, age cap, covariance lookback or window."
        ),
    }
    validate_selection(selection, ROOT)
    experiment = Experiment(
        item_id="AER216B-01",
        lane=mandate["lane"],
        round_number=216,
        mechanism=DIRECTION,
        hypothesis=(
            "Broader positive original year-over-year industrial utilization changes may support broad domestic "
            "equity cash-flow expectations relative to government bonds."
        ),
        falsifier=selection["falsifier"],
        formula=(
            "At Shanghai 23:59 use latest Source169 page-visible report age<=120d. p=count(row02..19 yoy_pp>0)/18; "
            "information=.8Base+.2BaseGross*(p*510300+(1-p)*511260); fixed_breadth uses p=.5. "
            "Each role independently Cov63 downscales <=Base risk/gross; invalid source/risk/observations=>Base; T+1."
        ),
        formula_key="aer216b_source169_capacity_yoy_breadth_v1",
        sources=("Source169 retained NBS original quarter yoy fields", "fund_daily", "fund_div", "official_trade_cal"),
        timing=(
            "Retained own-page publication clock, latest report by Shanghai 23:59, age<=120 days, T+1 first print; "
            "actual captured-version history and first vintage unproven."
        ),
        universe=(
            "All 44 actual Base carriers retained; 20% Base-gross overlay uses 510300.SH CSI300 and "
            "511260.SH ten-year government bond, both required and selected without return ranking."
        ),
        comparison=selection["matched_controls"],
        historical_delta=selection["history_application"],
        holding_sessions=1,
        minimum_effect=0.01,
        max_volatility_increment=0.0,
        max_drawdown_increment=0.0,
    ).to_dict()

    write_json(PREP / "lane-before.json", before)
    write_json(PREP / "handoff-before.json", handoff)
    write_json(PREP / "mandate.json", mandate)
    write_json(PREP / "providers.json", providers)
    write_json(PREP / "selection.json", selection)
    write_json(PREP / "experiment.json", experiment)
    write_json(PREP / "input-checks.json", {
        "source_ref": source_bundle,
        "qualification_ref": ref(SOURCE / "input-qualification.json"),
        "daily_source_ref": ref(SOURCE / "daily-page-publication-input.parquet"),
        "market_validation_ref": ref(SOURCE / "market-validation.json"),
        "carrier_rows": carrier_rows.to_dict("records"),
        "development_dates": 609,
        "development_reports": 11,
        "all_18_yoy_fields_finite": True,
        "candidate_targets_computed": False,
        "candidate_returns_computed": False,
        "sector_subset_path": "blocked_before_design: no admitted dated NBS-industry-to-growth/cyclical-ETF mapping",
        "single_industry_path": "blocked_before_design: no admitted dated broad-survey-row-to-narrow-industry-ETF mapping",
    })
    prep_bundle = store.freeze_tree(PREP)
    plan = {
        "trial_id": TRIAL,
        "direction_id": DIRECTION,
        "kind": "diagnostic",
        "stage": "development",
        "window": WINDOW,
        "expected": experiment["hypothesis"],
        "falsifier": experiment["falsifier"],
        "resources": {"seconds": 1200.0, "data_calls": 0, "storage_bytes": 402653184},
        "memory_application": selection["history_application"],
        "feasibility": feasibility,
        "selection_card": selection,
        "experiment": experiment,
        "candidate": providers["information"],
        "controls": {"fixed_breadth": providers["fixed_breadth"]},
        "required_instruments": {role: [EQUITY, BOND] for role in ROLES},
        "data_refs": [
            prep_bundle,
            source_bundle,
            ref(REPORT / "candidate-design.md"),
            ref(REPORT / "feasibility.json"),
            ref(ROOT / "tools/aer_capacity_diffusion_provider.py"),
            ref(ROOT / "tools/aer_development_evaluation.py"),
            ref(ROOT / "tools/aer_a12_decomposition.py"),
            mandate["requirements_ref"],
        ],
        "diagnostic_question": (
            "Does frozen Source169 cross-industry positive-yoy breadth pass actual target, implementation and "
            "development power gates versus both deployed Base and fixed 50/50 overlay?"
        ),
        "diagnostic_code_ref": ref(Path(__file__)),
        "correction_of": ORIGINAL_RUN,
    }
    direction = {
        "direction_id": DIRECTION,
        "mechanism": "Source169 18行业原报产能利用率同比正向扩散与宽基股债配置",
        "difference": selection["mechanism_difference"],
        "scope": {"assets": mandate["constraints"]["assets"], "holding_sessions": 1,
                  "max_gross": 1.0, "tushare_points": 8000},
        "data_status": "available",
        "first_falsifier": experiment["falsifier"],
        "priority_reason": experiment["hypothesis"],
        "memory_query": "industrial capacity utilization",
        "memory_application": selection["history_application"],
        "history_refs": selection["history_refs"],
        "classification": "variant",
        "feasibility": feasibility,
        "correction_of": ORIGINAL_RUN,
    }
    write_json(ARTIFACT / "preparation-ref.json", prep_bundle)
    write_json(ARTIFACT / "revise-input.json", {
        "mandate": mandate,
        "authorization_ref": ref(ROOT / "AGENTS.md"),
        "reason": (
            "Correct the first acceptance task's false 11<12 inference, project immutable Base entrypoints into the "
            "fixed worktree, and bind the frozen Source169 breadth design; budgets, criteria, exposure, confirmations "
            "and production remain unchanged."
        ),
    })
    write_json(ARTIFACT / "direction-input.json", direction)
    write_json(ARTIFACT / "decide-input.json", {
        "mode": "focused",
        "direction_id": DIRECTION,
        "reason": "Run the frozen broad-path target activity and only the downstream gates it actually unlocks.",
        "next_action": "Execute AER216B once without retuning; preserve the first report error and both mapping-gated paths."
    })
    write_json(ARTIFACT / "plan-input.json", plan)
    print(json.dumps({
        "preparation_ref": prep_bundle,
        "trial_id": TRIAL,
        "candidate_targets_computed": False,
        "candidate_returns_computed": False,
    }, ensure_ascii=False, indent=2))


def run():
    ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
    state = ledger.status()["state"]
    trial = state["trials"][TRIAL]
    assert trial["status"] in ("planned", "retryable")
    plan = read_json(ARTIFACT / "plan-input.json")
    assert trial["plan_hash"] == canonical_hash(plan)
    mandate = ledger.mandate(state)
    providers = read_json(PREP / "providers.json")
    EVALUATION.mkdir(parents=True)
    result, bundle, development, review = evaluate(
        ledger, ROOT, EVALUATION, mandate, providers, plan, "fixed_breadth"
    )
    write_json(ARTIFACT / "evaluation-receipt.json", {
        "result": result,
        "evidence_ref": bundle,
        "development_metrics": development,
        "development_review": review,
        "trial_id": TRIAL,
        "correction_of": ORIGINAL_RUN,
    })
    print(json.dumps({"result": result, "evidence_ref": bundle}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    {"prepare": prepare, "run": run}[sys.argv[1]]()
