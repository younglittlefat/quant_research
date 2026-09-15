"""AER efficiency round: return-blind inventory and frozen feasibility workflow."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.central import published_memory
from quant_research.adapters.storage import ResearchTiming, file_hash, write_json
from quant_research.adapters.storage_cli import continuity_context, continuous_trial_search
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.knowledge import search_memory


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "artifacts" / "aer-efficiency-new-round-20260916"
RUN_ID = "aer-efficiency-new-round-20260916"
LANE = "adaptive_etf_rotation"
PRECISE_HISTORY_QUERIES = [
    "breadth",
    "dispersion",
    "correlation",
    "relative strength",
    "leadership",
    "margin",
    "redemption",
    "semiconductor",
    "claims",
]
REPRESENTATIVE_HISTORY_QUERIES = ["Amihud", "price impact", "illiquidity"]
STOCK_BOND_HISTORY_QUERIES = ["stock-bond", "stock bond"]

IDEAS = [
    ("AER216-I01", "equity-breadth-compression", "equity breadth participation compression defensive allocation"),
    ("AER216-I02", "cross-sectional-return-dispersion", "cross sectional return dispersion disagreement allocation"),
    ("AER216-I03", "equity-correlation-clustering", "pairwise correlation clustering sector concentration"),
    ("AER216-I04", "stock-bond-correlation-break", "stock bond correlation sign diversification hedge"),
    ("AER216-I05", "domestic-size-leadership", "small cap large cap size leadership rotation"),
    ("AER216-I06", "dividend-technology-leadership", "dividend technology relative strength leadership"),
    ("AER216-I07", "bank-duration-leadership", "bank equity government bond duration relative strength"),
    ("AER216-I08", "consumption-energy-leadership", "consumption energy relative strength demand cost pressure"),
    ("AER216-I09", "mainland-hong-kong-leadership", "mainland Hong Kong equity relative strength regional allocation"),
    ("AER216-I10", "china-us-leadership", "China US equity relative strength geographic allocation"),
    ("AER216-I11", "gold-government-bond-leadership", "gold government bond relative strength real yield hedge"),
    ("AER216-I12", "marketwide-margin-deleveraging", "aggregate margin financing deleveraging gross risk"),
    ("AER216-I13", "aggregate-etf-redemption-breadth", "aggregate ETF share redemption breadth flow stress"),
    ("AER216-I14", "semiconductor-regional-breadth", "semiconductor regional sales breadth diffusion"),
    ("AER216-I15", "claims-duration-divergence", "initial claims continuing claims insured unemployment divergence"),
]


def ref(path: Path) -> dict:
    path = path.resolve()
    return {"path": str(path), "sha256": file_hash(path)}


def history() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # The first process attempt failed before any storage read because its caller
    # supplied a file path rather than JSON in QR_RESEARCH_CONTEXT.  Preserve that
    # log and give this retry its own process clock; the master task clock is never
    # reset.
    timing = ResearchTiming(
        OUT / "history-query-retry-001-timing.jsonl",
        run_id=RUN_ID + "-history-retry-001",
        lane=LANE,
    )
    timing.start_task()
    try:
        with timing.stage("history_query", reason="15 frozen idea queries before feasibility/design") as counters:
            store = CentralStore()
            ledger = MySQLResearchLedger(LANE, workspace=ROOT, store=store)
            status = ledger.status()
            state = status["state"]
            active = state["active_version"]
            mandate = deepcopy(ledger.mandate(state))
            handoff = ledger.handoff(compact=True)
            initial = {
                "sequence": status["sequence"],
                "ledger_sha256": status["sha256"],
                "active_version": active,
                "mandate_sha256": state["versions"][active]["sha256"],
                "mode": state["mode"],
                "used": state["used"],
                "confirmations": state["confirmations"],
                "lease": state["lease"],
                "pending_trials": {
                    key: value["status"]
                    for key, value in state["trials"].items()
                    if value["status"] in {"planned", "retryable", "running"}
                },
                "reflection_missing": handoff["work_counts"]["reflection_missing"],
                "handoff": handoff,
                "mandate": mandate,
            }
            write_json(OUT / "initial-center-state.json", initial)
            searches = []
            for idea_id, mechanism, query in IDEAS:
                result = store.legacy_search(query=query, lane=LANE, limit=8)
                searches.append({
                    "idea_id": idea_id,
                    "mechanism": mechanism,
                    "query": query,
                    "result": result,
                })
            write_json(OUT / "history-searches.json", {
                "schema": 1,
                "run_id": RUN_ID,
                "lane": LANE,
                "ideas": searches,
                "return_values_computed": False,
            })
            counters.update(ideas=len(IDEAS), mysql_status_reads=2, searches=len(searches))
        timing.finish_task("completed")
    except BaseException:
        timing.finish_task("failed")
        raise
    print(json.dumps({
        "initial": ref(OUT / "initial-center-state.json"),
        "searches": ref(OUT / "history-searches.json"),
        "ideas": len(IDEAS),
    }, ensure_ascii=False))


def precise_history() -> None:
    """Redo the initial over-specific searches with bounded lexical terms."""
    timing = ResearchTiming(
        OUT / "history-precise-timing.jsonl",
        run_id=RUN_ID + "-history-precise",
        lane=LANE,
    )
    timing.start_task()
    try:
        with timing.stage("history_query", reason="nine bounded lexical checks for the 15 delivery positions") as counters:
            store = CentralStore()
            results = [
                {"query": query, "result": store.legacy_search(query=query, lane=LANE, limit=12)}
                for query in PRECISE_HISTORY_QUERIES
            ]
            write_json(OUT / "history-precise-searches.json", {
                "schema": 1,
                "run_id": RUN_ID,
                "lane": LANE,
                "queries": results,
                "coverage_note": "Bounded lexical recall supplements the center mechanism index; absence is not novelty proof.",
                "return_values_computed": False,
            })
            counters.update(searches=len(results), mysql_status_reads=0)
        timing.finish_task("completed")
    except BaseException:
        timing.finish_task("failed")
        raise
    print(json.dumps({"searches": ref(OUT / "history-precise-searches.json"), "queries": len(results)}, ensure_ascii=False))


def representative_history() -> None:
    timing = ResearchTiming(
        OUT / "representative-history-timing.jsonl",
        run_id=RUN_ID + "-representative-history",
        lane=LANE,
    )
    timing.start_task()
    try:
        with timing.stage("history_query", parent_mechanism="marketwide-liquidity-price-impact-stress") as counters:
            store = CentralStore()
            results = [
                {"query": query, "result": store.legacy_search(query=query, lane=LANE, limit=12)}
                for query in REPRESENTATIVE_HISTORY_QUERIES
            ]
            write_json(OUT / "representative-history-searches.json", {
                "schema": 1,
                "run_id": RUN_ID,
                "lane": LANE,
                "parent_mechanism": "marketwide-liquidity-price-impact-stress",
                "queries": results,
                "return_values_computed": False,
            })
            counters.update(searches=len(results), mysql_status_reads=0)
        timing.finish_task("completed")
    except BaseException:
        timing.finish_task("failed")
        raise
    print(json.dumps({"searches": ref(OUT / "representative-history-searches.json"), "queries": len(results)}, ensure_ascii=False))


def stock_bond_history() -> None:
    timing = ResearchTiming(
        OUT / "stock-bond-history-timing.jsonl",
        run_id=RUN_ID + "-stock-bond-history",
        lane=LANE,
    )
    timing.start_task()
    try:
        with timing.stage("history_query", parent_mechanism="stock-bond-correlation-break") as counters:
            store = CentralStore()
            memory = published_memory(offline=False)
            results = []
            for query in STOCK_BOND_HISTORY_QUERIES:
                results.append({
                    "query": query,
                    "current": search_memory(memory, query=query, lane=LANE, limit=12),
                    "continuous": continuous_trial_search(store, LANE, query=query, limit=12),
                    "legacy": store.legacy_search(query=query, lane=LANE, limit=12),
                })
            write_json(OUT / "stock-bond-history-searches.json", {
                "schema": 1,
                "run_id": RUN_ID,
                "lane": LANE,
                "parent_mechanism": "stock-bond-correlation-break",
                "queries": results,
                "continuity_context": continuity_context(store, LANE),
                "memory_revision": memory["source_sha256"],
                "return_values_computed": False,
            })
            counters.update(searches=len(results), mysql_status_reads=4)
        timing.finish_task("completed")
    except BaseException:
        timing.finish_task("failed")
        raise
    print(json.dumps({"searches": ref(OUT / "stock-bond-history-searches.json"), "queries": len(results)}, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["history", "precise-history", "representative-history", "stock-bond-history"])
    args = parser.parse_args()
    {"history": history, "precise-history": precise_history,
     "representative-history": representative_history,
     "stock-bond-history": stock_bond_history}[args.action]()


if __name__ == "__main__":
    main()
