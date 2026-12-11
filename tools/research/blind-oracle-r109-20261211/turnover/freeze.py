"""Freeze R109 C4 policy and control identities before forming any buffered target."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

from quant_research.adapters.central import CentralStore, installed_publications
from quant_research_backtest_service.admission import archive_approved_bytes
from quant_research_signal_runtime.dynamic_stock_execution import file_reference

from buffer import RULES

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OLD = ROOT / "reports/blind-oracle-r108-20261211/combination"
REPORT = ROOT / "reports/blind-oracle-r109-20261211/turnover"
WORK = Path("D:/quant-engineering/blind-oracle-r109-20261211/turnover")
sys.path.insert(0, str(ROOT / "tools/research/blind-oracle-r108-20261211"))
from combination_v1 import BASE, BUILD, SCENARIOS, identity, load, reader_for

C03 = "86088055359f3c18f276cdc26207ad7f77e53d72ca8625f07ba58c1488325c42"
PARENT = {"sha256": "b9c3f30a370331c5b2861ffddaad8fd0b44aeae163f45cf090a0246cdb437b6f", "bytes": 40176}


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode()
    if path.exists():
        if path.read_bytes() != raw:
            raise ValueError(f"Frozen file differs: {path}")
    else:
        with path.open("xb") as stream:
            stream.write(raw)
    return file_reference(path)


def store_for_archive():
    loc = load(OLD / "v1-delivery-ref.json")
    return CentralStore(prefix=loc["store_prefix"], archive_root=loc["archive_root"])


def freeze():
    store = store_for_archive()
    start, tick = now(), time.perf_counter()
    reader = reader_for(store)
    parent = reader.json(PARENT)
    assert file_reference(OLD / "freeze.json") == PARENT
    assert identity(parent["candidates"]["C03"]["definition"]) == C03
    assert parent["candidates"]["C03"]["definition_sha256"] == C03
    assert all(file_reference(ROOT / p) == ref for p, ref in parent["sources"].items())
    evidence = load(OLD / "evidence-ref.json")
    delivery = load(OLD / "v1-delivery-ref.json")
    accounts = reader.json(delivery["account_index"])["accounts"]
    controls = [r for r in accounts if r["stream"] in ("C03", BASE)]
    assert len(controls) == 6 and {(r["stream"], r["scenario"]) for r in controls} == {
        (label, s) for label in ("C03", BASE) for s in SCENARIOS}
    history_file = WORK / "history/I77.json"
    history = load(history_file)
    hist_ref = archive_approved_bytes(store, history_file.read_bytes())
    prior_doc = next(d for d in history["documents"]["matches"] if d["path"].endswith("aer-implementation.md"))
    assert file_reference(ROOT / prior_doc["path"])["sha256"] == prior_doc["sha256"]
    history_original = CentralStore().resolve(prior_doc["sha256"])
    assert history_original.read_bytes() == (ROOT / prior_doc["path"]).read_bytes()
    design = REPORT / "design.md"
    own = [design, HERE / "buffer.py", Path(__file__).resolve()]
    own += [ROOT / p for p in (
        "tools/research/blind-oracle-r108-20261211/prepare_combination.py",
        "tools/research/blind-oracle-r108-20261211/combination_v1.py",
        "ops/backtest_service/formed_research_orders.py", "ops/blind_oracle/etf_orders.py")]
    sources = {p.relative_to(ROOT).as_posix(): archive_approved_bytes(store, p.read_bytes()) for p in own}
    when = now()
    visible = installed_publications("adaptive_etf_rotation", when)
    a7 = WORK / "a7.json"
    write(a7, dict(freeze_ts=when, prior_results_visible=visible))
    rules = {}
    for key, rule in RULES.items():
        spec = dict(parent=C03, policy=rule, buffer=file_reference(HERE / "buffer.py"),
                    design=file_reference(design))
        rules[key] = dict(spec=spec, definition_sha256=identity(spec))
    result = dict(schema="r109-c4-before-targets-v1", freeze_ts=when, freeze_started=start,
                  freeze_machine_seconds=time.perf_counter() - tick, code=sources,
                  historical_sources=parent["sources"], c03_definition=C03, parent_ref=PARENT,
                  original_targets=evidence["members"]["targets.json"], original_bundle=evidence["bundle"],
                  prior_handoff_ref=delivery["handoff"], historical_accounts_ref=delivery["account_index"],
                  controls=controls, market_ref=parent["source_market_ref"], construction=parent["selection"]["N16"]["spec"]["construction"],
                  accounts=parent["accounts"], windows=parent["windows"], scenarios=parent["scenarios"],
                  candidates=rules, design=file_reference(design), a7_ref=archive_approved_bytes(store, a7.read_bytes()),
                  prior_publications=len(visible), central_search=hist_ref, history_original=file_reference(history_original),
                  prior_c5_lower_bound=746, historical_build=BUILD, new_plan_count=0, new_outcome_queries=0,
                  first_observed_process_utc="2026-12-11T14:46:03.7176916Z", earlier_start_or_queue=None)
    path = REPORT / "freeze.json"
    write(path, result)
    print(archive_approved_bytes(store, path.read_bytes()), flush=True)


if __name__ == "__main__":
    freeze()
