"""Freeze AER243-06 source, history, provider and comparison before target/return inspection."""
from copy import deepcopy
from pathlib import Path
import json

from quant_research.adapters.admission import assess_feasibility
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.core.experiment import Experiment

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
CODE = ROOT / "tools/research" / RUN
FOLDER = ART / "candidates/AER243-06"
DOC = REPORT / "candidates/AER243-06"
ref = session.reference
definition = read_json(CODE / "design-06.json")
source = read_json(ART / "source-audit.json")
assert definition["item_id"] == "AER243-06"
assert not (ART / "frozen-design-06.json").exists()
assert not FOLDER.exists() and not DOC.exists()
assert all(source["chosen"][code]["quotes"] == 609
           and source["chosen"][code]["observed"] == 609
           and source["chosen"][code]["returns_missing"] == 0
           and source["chosen"][code]["return_unit"] == "decimal total return"
           and source["chosen"][code]["one_lot_open_max_cny"] < 50000
           for code in ("159919.SZ", "511010.SH", "511260.SH"))
assert source["return_library_columns"] == 44 and source["sessions"] == 609
FOLDER.mkdir(parents=True)
DOC.mkdir(parents=True)
source_06 = {
    "source_ref": ref(ART / "source-audit.json"),
    "returns_ref": source["returns_ref"], "observed_ref": source["observed_ref"],
    "quote_ref": source["quote_ref"], "identity_ref": source["identity_ref"],
    "codes": {code: source["chosen"][code] for code in ("159919.SZ", "511010.SH", "511260.SH")},
    "all_44_covariance_columns_required": True,
    "candidate_06_target_or_account_inspected_before_freeze": False,
    "first_publication_pit_certified": False,
    "exact_opening_capacity_certified": False,
}
write_json(FOLDER / "source-06.json", source_06)
history_paths = {
    "AER223-03": ROOT / "reports/research-1a74de7e680c4d6797bff8270c237f8c/candidates/AER223-03/plan.md",
    "AER223-07": ROOT / "reports/research-1a74de7e680c4d6797bff8270c237f8c/candidates/AER223-07/plan.md",
    "AER228-05": ROOT / "reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-05/plan.md",
    "AER239-04": ROOT / "reports/research-d7b0812e5f544f8b8b2f8082bfcf3264/candidates/AER239-04/plan.md",
    "AER240-01": ROOT / "reports/research-e49bca5b589040df93b7605390b0ad6f/candidates/AER240-01/plan.md",
    "AER228-04": ART / "restored-originals/AER228-04/plan.md",
}
store = CentralStore()
historical = []
for item, path in history_paths.items():
    digest = file_hash(path)
    assert file_hash(store.resolve(digest)) == digest
    historical.append({"item": item, "ref": ref(path), "nas_verified": True})
searches = [ref(ART / f"history-search-6-{i}.json") for i in range(3)]
write_json(FOLDER / "history-06.json", {
    "historical": historical, "searches": searches,
    "limitation": "Bounded lexical search and six exact plans, not a full-history novelty proof.",
    "near_neighbors": ["AER223-03", "AER223-07", "AER228-05", "AER239-04", "AER240-01", "AER228-04"],
})
history_refs = [ref(FOLDER / "history-06.json"), *searches, *(x["ref"] for x in historical)]
common = (
    "609 exposed official sessions 2021-07-01..2023-12-29; CNY50000 empty start. "
    "Actual daily deployed 44-carrier Base, candidate and fixed five-year necessary control use independent "
    "native accounts under normal T+1/5bps, cost T+1/20bps and delay T+2/5bps, "
    "100-share lots, 3bps proportional commission minimum CNY5 and 2/17bps adverse slippage. "
    "Both target roles use retained T-close 63-session 44-column covariance to cap predicted variance "
    "at actual Base only downward, with no ex-post equalization of realized cash, risk or fees. "
    "Original 12 target/effective events, 42 active return days, 1pp/80% planning power, "
    "net return/risk/stress/PIT/capacity/future confirmation gates unchanged. "
    "Source dates, target changes, filled events, active days and design power are distinct units. "
    "The fully exposed cohort is development evidence, never independent validation; "
    "first-publication PIT and exact opening depth remain unproven. "
    "AER243-04 original failed seven-path comparison and linked repair are not a new independent candidate; "
    "this additional distinct definition is frozen before its own target and account returns."
)
plan_text = (
    "# " + definition["name"] + "：收益前冻结计划\n\n" + definition["hypothesis"]
    + "\n\n公式及必要控制：" + definition["formula"]
    + "\n\n历史原文应用：" + definition["history"]
    + "\n\n可证伪与边界：" + definition["falsifier"]
    + "\n\n" + common + "\n"
)
(DOC / "plan.md").write_text(plan_text, encoding="utf-8")
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
mandate = ledger.mandate(ledger.status()["state"])
assert mandate["criteria"]["activity_definition"] == "event_blocks_v2"
assert mandate["execution"]["initial_cash"] == 50000
assert len(mandate["constraints"]["assets"]) == 44
feasibility = assess_feasibility({
    "parent_mechanism": definition["kind"],
    "history_refs": history_refs,
    "source_status": "available",
    "coverage": "Same 609 retained sessions and 44 return columns; CN/five/ten have complete 609 decimal total returns, observed flags, raw OHLC/amount, ETF identities, and single-lot extrema below CNY50000. Exact mixed-target first-positive lot to be checked before accounts.",
    "publication_frequency": "T-close retained daily total return with 63-session simultaneous covariance; first-publication source clock uncertified.",
    "effective_events": None,
    "effective_events_unit": "unknown before event_blocks_v2 target and native fill checks",
    "vintage_status": "conditional",
    "question": definition["hypothesis"],
    "decision": "bounded_probe",
    "reason": "Source and historic economic distinction checked before 06 target/account inspection.",
    "next_step": "Run return-blind target prefix, lot, and participation probe; do not revise formula based on returns.",
}, workspace=ROOT)
card = {
    "classification": "new", "research_allocation": definition["allocation"],
    "parent_mechanism": definition["kind"], "mechanism_difference": definition["formula"],
    "history_application": definition["history"], "history_refs": history_refs,
    "data_availability": {
        "source_ref": ref(FOLDER / "source-06.json"),
        "returns_ref": source["returns_ref"], "observed_ref": source["observed_ref"],
        "quote_ref": source["quote_ref"], "identity_ref": source["identity_ref"],
    },
    "observations": "609 exposed sessions; target, filled events, active return days and power differ.",
    "matched_controls": definition["formula"] + " Actual deployed Base is also independently accounted.",
    "active_risk_assumptions": "Both roles have raw fixed half equity; predicted risk capped independently. Realized equity exposure and cash need account review.",
    "effect_threshold": .01,
    "power_method": "Original 1pp/80% design power with event_blocks_v2 distinct target and filled events.",
    "falsifier": definition["falsifier"],
    "stop_condition": "At least five complete distinct comparisons and every backtested attempt economically reviewed.",
}
providers = {"deployed": deepcopy(mandate["benchmarks"]["deployed"])}
required = {
    "information": {"159919.SZ": "holding", "511010.SH": "new_trade", "511260.SH": "new_trade"},
    "matched": {"159919.SZ": "holding", "511010.SH": "holding"},
}
for role in ("information", "matched"):
    p = deepcopy(providers["deployed"])
    p.update(
        entrypoint=ref(CODE / "provider_06.py"),
        dependencies=[ref(ROOT / "src/quant_research/lanes/aer_actual.py")],
        strategy_id="AER243/equity_bond_hedge_tenor/" + role,
    )
    p["config"].update(
        kind=definition["kind"], role=role,
        risk_returns_ref=source["returns_ref"], observed_ref=source["observed_ref"],
        quote_ref=source["quote_ref"],
    )
    providers[role] = p
experiment = Experiment(
    item_id="AER243-06", lane="adaptive_etf_rotation", round_number=243,
    mechanism=definition["name"], hypothesis=definition["hypothesis"],
    falsifier=definition["falsifier"], formula=definition["formula"] + " " + common,
    formula_key="aer243_equity_bond_hedge_tenor_frozen_v1",
    sources=("retained fund_daily and corporate actions", "official trade calendar",
             "retained etf_basic identity", "retained ETF raw quote/amount"),
    timing="Asia/Shanghai 23:59 formation; retained T-close prefix; T+1/T+2 raw open; current-vintage historical.",
    universe="Actual 44-return-column Base and three source-qualified ETF carriers.",
    comparison=common, historical_delta=definition["history"], holding_sessions=1,
    minimum_effect=.01, max_volatility_increment=0., max_drawdown_increment=0.,
).to_dict()
trial_id = "AER243-EQUITY_BOND_HEDGE_TENOR-DEVELOPMENT"
direction_id = "aer243-equity-bond-hedge-tenor-same-risk"
plan = {
    "trial_id": trial_id, "direction_id": direction_id,
    "round_key": "task:" + RUN, "kind": "diagnostic", "stage": "development",
    "comparison_protocol": "descriptive_comparison_v1",
    "window": {"start": "2021-07-01", "end": "2023-12-29"},
    "expected": definition["hypothesis"], "falsifier": definition["falsifier"],
    "resources": {"seconds": 1200., "data_calls": 0, "storage_bytes": 402653184},
    "memory_application": definition["history"], "feasibility": feasibility,
    "selection_card": card, "experiment": experiment,
    "candidate": providers["information"], "controls": {"matched": providers["matched"]},
    "required_instruments": {role: list(required[role]) for role in ("information", "matched")},
    "data_refs": [ref(DOC / "plan.md"), *history_refs, ref(FOLDER / "source-06.json"),
                  ref(ART / "contract.json"), ref(CODE / "provider_06.py"),
                  ref(ROOT / "tools/aer_development_evaluation.py"),
                  ref(ROOT / "tools/aer_a12_decomposition.py"), ref(ROOT / "tools/closeout.py")],
    "diagnostic_code_ref": ref(Path(__file__)), "diagnostic_question": definition["hypothesis"],
}
direction = {
    "direction_id": direction_id, "mechanism": definition["hypothesis"],
    "difference": definition["formula"], "classification": "new",
    "scope": {
        "assets": mandate["constraints"]["assets"], "holding_sessions": 1,
        "max_gross": 1., "tushare_points": 8000,
    },
    "data_status": "available", "first_falsifier": definition["falsifier"],
    "priority_reason": "Additional distinct fixed-equity hedge-tenor question after an original blocked comparison; source/history fixed before target or account returns.",
    "memory_query": definition["search_query"], "memory_application": definition["history"],
    "history_refs": history_refs, "feasibility": feasibility,
}
write_json(FOLDER / "probe-plan.json", plan)
write_json(FOLDER / "direction-input.json", direction)
write_json(FOLDER / "providers.json", providers)
write_json(ART / "frozen-design-06.json", {
    "definition": definition, "trial_id": trial_id, "direction_id": direction_id,
    "probe_plan_ref": ref(FOLDER / "probe-plan.json"),
    "provider_ref": ref(CODE / "provider_06.py"),
    "source_ref": ref(FOLDER / "source-06.json"),
    "history_ref": ref(FOLDER / "history-06.json"),
    "candidate_06_target_or_account_inspected_before_freeze": False,
    "pre_freeze_progress": {k: session.task_progress(ledger)[k] for k in ("N", "M", "R")},
})
print(json.dumps({"frozen": "AER243-06", "trial_id": trial_id, "history_refs": len(history_refs)}, ensure_ascii=False))
