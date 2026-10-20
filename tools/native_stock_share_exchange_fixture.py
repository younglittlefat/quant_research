"""Synthetic canonical Stock exchange fixture, never Source69 or research.

The complete 2025-08-25..2025-09-22 market and closed-history target factory
come unchanged from test_stock_share_exchange.py. Only the supported single
live lot is a positive case. Multiple live lots and nonzero live tax basis
remain explicit canonical STOPs, not positive execution coverage.
"""
from __future__ import annotations

import argparse
import ast
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEST = ROOT / "tests/test_stock_share_exchange.py"
BOUNDARY = ROOT / ("reports/all-lane-period-coverage-20261006/"
    "native-Stock601989-Source69-six-role-provider-wiring-boundary-static-20261016/README.md")
CASE_ID = "synthetic-stock-BOARD-canonical-single-lot-positive-share-exchange"
START, END = "2025-08-25", "2025-09-22"
OLD, NEW = "601989.SH", "600150.SH"
SCENARIOS = [
    {"name": "normal", "cost": 1., "delay": 1, "withdrawal": False},
    {"name": "cost", "cost": 2., "delay": 1, "withdrawal": False},
    {"name": "delay", "cost": 1., "delay": 2, "withdrawal": False},
]
DEPENDENCIES = (
    "markets/cash_account.py", "markets/book.py", "markets/trading_units.py",
    "markets/execution_policy.py", "markets/share_exchange.py", "core/admission.py",
    "core/audit.py", "core/source_audit.py", "core/share_exchange_audit.py",
    "core/experiment.py",
)


def ref(path):
    path = Path(path).absolute()
    raw = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}


def checked(reference):
    if not isinstance(reference, dict) or set(reference) != {"path", "sha256", "bytes"}:
        raise ValueError("Synthetic fixture requires a strict three-key input")
    path = Path(reference["path"])
    if ref(path) != reference:
        raise ValueError("Frozen synthetic input changed: " + str(path))
    return path


def read(reference):
    return json.loads(checked(reference).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return ref(path)


def original_factory():
    """Compile only the unchanged pure market/rows functions, never test imports."""
    import numpy as np
    import pandas as pd
    from quant_research.markets.book import CashMarket
    tree = ast.parse(TEST.read_bytes(), filename=str(TEST))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("market", "rows")]
    if {n.name for n in functions} != {"market", "rows"}:
        raise ValueError("Original complete fixture factories are absent")
    constants = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Tuple):
            names = [n.id for n in node.targets[0].elts if isinstance(n, ast.Name)]
            if names in (["OLD", "NEW"], ["START", "END"]):
                constants.update(zip(names, ast.literal_eval(node.value)))
    if constants != {"OLD": OLD, "NEW": NEW, "START": START, "END": END}:
        raise ValueError("Original full fixture window/instruments changed")
    namespace = {"np": np, "pd": pd, "CashMarket": CashMarket, **constants}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(TEST), "exec"), namespace)
    return namespace


def materialize_inputs(out):
    out = Path(out).absolute()
    if not str(out).startswith("\\\\") or out.exists():
        raise ValueError("A fresh NAS fixture leaf is required; no D fallback")
    out.mkdir(parents=True)
    factory = original_factory()
    market = factory["market"]()
    target_rows = factory["rows"](closed_history=True)
    market_ref = save(out / "market.json", {
        "calendar": [str(d.date()) for d in market.calendar], "codes": market.codes,
        "stocks": sorted(market.stocks), "arrays": {k: v.tolist() for k, v in market.arrays.items()},
        "actions": market.actions, "action_issues": market.action_issues,
        "suspensions": [], "delisted": {}, "pauses": {},
    })
    targets_ref = save(out / "targets.json", {"columns": ["formation_date", "ts_code", "target_weight"],
        "rows": target_rows, "factory": "test_stock_share_exchange.rows(closed_history=True)"})
    code_refs = [ref(__file__), ref(TEST), ref(BOUNDARY),
                 *[ref(ROOT / "src/quant_research" / name) for name in DEPENDENCIES]]
    return save(out / "inputs.json", {
        "schema": "synthetic_stock_single_lot_share_exchange_fixture_inputs_v1",
        "bridge_ref": ref(__file__), "cases": [{"case_id": CASE_ID,
            "lane": "equity_market_neutral", "model_kind": "synthetic_canonical_StockShareExchange601989_BOARD",
            "window": {"start": START, "end": END}, "market_window": {"start": START, "end": END},
            "initial_cash": 1_000_000., "market_ref": market_ref, "targets_ref": targets_ref,
            "scenarios": SCENARIOS, "input_refs": [market_ref, targets_ref, *code_refs],
            "synthetic": True, "research_coverage_credit": 0}],
        "unsupported_positive_branches": ["multiple_live_lots", "nonzero_live_tax_basis"],
        "negative_evidence": {"test_ref": ref(TEST),
            "function": "test_live_unsupported_lots_fail_closed",
            "parameters": {"multiple": "MULTIPLE_LOTS", "tax": "NONZERO_TAX_BASIS"}},
        "Source69_six_role_or_Stock18_wholeBase_gap_resolved": False,
        "account_replays": 0, "Source_calls": 0, "Central_calls": 0,
        "financial_authority": False, "PUBLIC_authority": False,
    })


class SyntheticCanonicalStockExchangeFixture:
    computation_dependencies = DEPENDENCIES

    def __init__(self, case, payload):
        import numpy as np
        import pandas as pd
        from quant_research.core.admission import DecisionClock
        from quant_research.markets.book import CashMarket
        from quant_research.markets.share_exchange import StockShareExchange601989
        self.market = CashMarket(pd.DatetimeIndex(payload["calendar"]), payload["codes"], set(payload["stocks"]),
            {k: np.asarray(v, dtype=float) for k, v in payload["arrays"].items()}, [], [], set(), {}, {})
        self.lane, self.is_fire = "equity_market_neutral", False
        self.initial_cash, self.execution_units, self.slot_limit = 1_000_000., "a_share_board_v1", 50
        self.start, self.end, self.account_window = START, END, dict(case["window"])
        self.clock, self.stock_event = DecisionClock(), StockShareExchange601989("floor")
        self.required_instruments = ()  # Exactly the existing synthetic fixture, no new Source mandate.
        self.scenarios = [dict(s) for s in SCENARIOS]
        self.sources = {"synthetic_input_" + str(i): r["sha256"] for i, r in enumerate(case["input_refs"])}
        self.session = {"purpose": "engineering_fixture", "synthetic": True, "case_id": CASE_ID,
                        "clock": asdict(self.clock), "original_full_window": dict(case["window"]),
                        "event_protocol_sha256": self.stock_event.protocol_sha,
                        "event_source_sha256": self.stock_event.source_sha}
        self.execution_rules = {"schema": "native_benchmark_stable_execution_rules_v1",
            "native_execution_model": "canonical_StockShareExchange601989_and_cash_account",
            "engine_code_sha256": sorted(r["sha256"] for r in case["input_refs"]
                                         if Path(r["path"]).suffix == ".py"),
            "mandated_initial_cash": self.initial_cash, "execution_units": self.execution_units,
            "slot_limit": self.slot_limit, "clock": asdict(self.clock), "scenario_settings": self.scenarios,
            "liquidity_mode": "adv20_1pct", "withdrawal": False,
            "event": {"type": type(self.stock_event).__name__, "endpoint": self.stock_event.endpoint,
                "protocol_sha256": self.stock_event.protocol_sha, "source_sha256": self.stock_event.source_sha},
            "fees_and_taxes": "unchanged canonical transaction_cost and FIFO tax_rate",
            "failure_contract": "original multiple-live-lot/nonzero-live-basis/pending-entitlement STOPs unchanged"}

    @property
    def evaluation_sessions(self):
        return self.market.calendar

    def preflight(self, targets, details):
        from quant_research.markets.book import TargetPolicy
        self.stock_event.validate()
        TargetPolicy(targets, slot_limit=self.slot_limit, clock=self.clock)
        if len(self.market.calendar) != 21 or str(self.market.calendar[0].date()) != START or str(self.market.calendar[-1].date()) != END:
            raise ValueError("Synthetic fixture cannot crop its original complete window")
        return {"status": "passed", "scope": "original synthetic full-window inputs; no research admission"}

    def audit(self, result, targets, cost=1.):
        from quant_research.core.audit import audit_cash_account
        from quant_research.core.source_audit import cash_sources
        from quant_research.core.share_exchange_audit import audit_share_exchange
        audit = audit_cash_account(result, initial_cash=self.initial_cash, execution_units=self.execution_units)
        audit["sources"] = cash_sources(result, self.market, cost)
        audit["share_exchange"] = audit_share_exchange(result, self.market, self.stock_event)
        checked = audit["share_exchange"]
        if checked["old_quantity"] <= 0 or checked["selected_units"] <= 0 or checked["selected_units"] % 100 == 0:
            raise ValueError("Supported Stock positive holding/odd successor branch was not exercised")
        orders = result["orders"]
        released = orders[orders.ts_code.eq(NEW) & orders.trade_date.ge(self.stock_event.release_date) & orders.fill_quantity.lt(0)]
        if len(released) != 1 or -released.fill_quantity.iloc[0] != checked["selected_units"]:
            raise ValueError("Original full released odd-lot exit was not exercised")
        audit["synthetic_positive_branch"] = {"single_live_lot": True, "old_quantity": checked["old_quantity"],
            "selected_units": checked["selected_units"], "odd_exit": int(released.fill_quantity.iloc[0]),
            "multiple_live_lots_positive_coverage": False, "nonzero_live_basis_positive_coverage": False}
        return audit

    def replay(self, targets, details, *, cost, delay, withdrawal, account_id):
        from quant_research.markets.cash_account import replay
        from quant_research.markets.book import TargetPolicy
        if (cost, delay, withdrawal) not in ((1., 1, False), (2., 1, False), (1., 2, False)):
            raise ValueError("Only the original normal/cost/delay fixture scenarios are permitted")
        result = replay(self.market, TargetPolicy(targets, slot_limit=self.slot_limit, clock=self.clock),
            initial_cash=self.initial_cash, start=self.start, end=self.end, cost_multiple=cost,
            delay=delay, withdrawal=withdrawal, execution_units=self.execution_units, share_exchange=self.stock_event)
        audit = self.audit(result, targets, cost)
        result["frozen_targets"], result["formation_receipt"] = targets, details["receipt"]
        return result, audit


def prepare(request):
    import pandas as pd
    if request.get("mandate", {}).get("purpose") != "engineering_fixture" or request.get("account_cache") is not None:
        raise ValueError("This synthetic Stock bridge grants no research or shared-cache authority")
    config = request["config"]
    if set(config) != {"case_id", "inputs_manifest_ref"} or config["case_id"] != CASE_ID:
        raise ValueError("Unknown Stock synthetic fixture")
    manifest = read(config["inputs_manifest_ref"])
    if manifest["bridge_ref"] != ref(__file__) or len(manifest["cases"]) != 1:
        raise ValueError("Frozen Stock fixture bridge/inventory changed")
    case = manifest["cases"][0]
    for reference in case["input_refs"]:
        checked(reference)
    payload = read(case["market_ref"])
    if payload["actions"] or payload["action_issues"] or payload["suspensions"] or payload["delisted"] or payload["pauses"]:
        raise ValueError("Do not add financial events to this original single-lot fixture")
    adapter = SyntheticCanonicalStockExchangeFixture(case, payload)
    raw = read(case["targets_ref"])
    targets = pd.DataFrame(raw["rows"], columns=raw["columns"])
    targets["formation_date"] = pd.to_datetime(targets.formation_date)
    dates = pd.DatetimeIndex(targets.formation_date.drop_duplicates())
    details = {"receipt": pd.DataFrame({"formation_date": dates}), "decisions": dates,
               "purpose": "engineering_fixture", "synthetic": True}
    adapter.preflight(targets, details)
    return {"adapter": adapter, "targets": targets, "details": details, "sessions": adapter.evaluation_sessions,
            "source_refs": [*case["input_refs"], config["inputs_manifest_ref"]], "engineering_only": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    from quant_research.continuity.provider_pool import _engineering_offline, derive_execution_contract
    from quant_research.continuity.execution import prepare as standard_prepare
    from quant_research.core.experiment import canonical_hash
    from quant_research.runner import account_identity
    from quant_research.adapters.storage import json_value
    from quant_research.markets.share_exchange import ShareExchangeState, StockShareExchange601989
    from quant_research.markets.cash_account import Lot
    import pandas as pd
    started = datetime.now(timezone.utc).isoformat()
    with _engineering_offline():
        manifest_ref = materialize_inputs(args.out)
        provider = {"entrypoint": ref(__file__), "function": "prepare", "dependencies": [],
                    "config": {"case_id": CASE_ID, "inputs_manifest_ref": manifest_ref}}
        request = {"lane": "equity_market_neutral", "window": {"start": START, "end": END},
            "execution": {"initial_cash": 1_000_000.}, "constraints": {"max_gross": 1.},
            "mandate": {"purpose": "engineering_fixture"}}
        prepared = standard_prepare(provider, request, ROOT)
        job = {"provider": provider, "request": request, "scenarios": SCENARIOS}
        contract = derive_execution_contract(prepared, job, ["execution_rules"])
        computation = {name: ref(ROOT / "src/quant_research" / name)["sha256"] for name in DEPENDENCIES}
        identities = {s["name"]: json_value(account_identity(prepared["adapter"], prepared["targets"], prepared["details"],
            cost=s["cost"], delay=s["delay"], withdrawal=s["withdrawal"], computation_files=computation)) for s in SCENARIOS}
        negative = {}
        for kind in ("multiple", "tax"):
            lots = defaultdict(list)
            lots[OLD] = [Lot(OLD, 1000, pd.Timestamp("2025-09-02"), pd.Timestamp("2025-09-03"), .1 if kind == "tax" else 0.)]
            if kind == "multiple":
                lots[OLD].append(Lot(OLD, 1000, pd.Timestamp("2025-09-03"), pd.Timestamp("2025-09-04")))
            state = ShareExchangeState(StockShareExchange601989(), prepared["adapter"].market)
            expected = "EXCHANGE_MULTIPLE_LOTS_UNSUPPORTED" if kind == "multiple" else "EXCHANGE_NONZERO_TAX_BASIS_UNSUPPORTED"
            try:
                state.capture(state.event.record_date, lots, {})
            except ValueError as exc:
                if str(exc) != expected:
                    raise
                negative[kind] = {"expected_original_STOP": expected, "actual_exception": str(exc), "passed": True}
            else:
                raise AssertionError("Canonical unsupported branch unexpectedly became admitted")
        proof_ref = save(args.out / "prepare-contract-proof.json", {"status": "passed_prepare_and_contract_only",
            "first_prepare_UTC": started, "finished_UTC": datetime.now(timezone.utc).isoformat(),
            "inputs_ref": manifest_ref, "execution_contract": contract,
            "scenario_NI": identities, "scenario_AID": {k: canonical_hash(v) for k, v in identities.items()},
            "calendar_sessions": len(prepared["sessions"]), "negative_guard_checks": negative,
            "actual_cash_replays": 0, "positive_runtime_audit_verified": False,
            "Source69_six_role_or_Stock18_wholeBase_gap_resolved": False,
            "DB_calls": 0, "research_authority": False, "PUBLIC_authority": False})
    print(json.dumps({"inputs_ref": manifest_ref, "prepare_contract_proof_ref": proof_ref}), flush=True)


if __name__ == "__main__":
    main()
