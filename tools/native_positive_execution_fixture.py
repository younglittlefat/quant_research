"""Explicit synthetic positive 601989 exchange fixtures for offline A/B only.

The data factory and complete windows come from the existing c91/share-exchange
fixtures. Replay and audit delegate to the real FIRERound6/FIREReference methods.
This is a new engineering NI, never a strategy, admission, or research delivery.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tools/research/all-lane-period-coverage-20261006/pilot-fire/c91/native_fixture_checks.py"
BASELINE = FIXTURE.parent.parent / "c87/cash_account_original.py"
TEST = ROOT / "tests/test_share_exchange.py"
SCENARIOS = [
    {"name": "normal", "cost": 1., "delay": 1, "withdrawal": False},
    {"name": "cost", "cost": 2., "delay": 1, "withdrawal": False},
    {"name": "delay", "cost": 1., "delay": 2, "withdrawal": False},
]


def _sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _ref(path):
    path = Path(path).absolute()
    return {"path": str(path), "sha256": _sha(path), "bytes": path.stat().st_size}


def _checked(reference):
    if set(reference) != {"path", "sha256", "bytes"}:
        raise ValueError("Fixture input needs an exact three-key ref")
    path = Path(reference["path"])
    if path.stat().st_size != reference["bytes"] or _sha(path) != reference["sha256"]:
        raise ValueError("Frozen positive-fixture input changed: " + str(path))
    return path


def _read(reference):
    return json.loads(_checked(reference).read_bytes())


def _save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
    return _ref(path)


def _factory():
    # Load the original fixture at its real path. Its guarded main is not run;
    # only market()/div() are used, never its original/private replay functions.
    name = "_original_c91_positive_fixture_" + _sha(FIXTURE)
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, FIXTURE)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        exec(compile(FIXTURE.read_bytes(), str(FIXTURE), "exec"), module.__dict__)
    return sys.modules[name]


def _code_refs():
    from quant_research.lanes.fire_reference import FIREReference
    relative = [*FIREReference.computation_dependencies, "lanes/fire_complements.py",
                "markets/share_exchange.py", "core/share_exchange_audit.py",
                "core/audit.py", "core/source_audit.py"]
    paths = [FIXTURE, BASELINE, TEST, *[ROOT / "src/quant_research" / p for p in relative]]
    return [_ref(path) for path in dict.fromkeys(paths)]


def enumerate_cases(root=None):
    """Two explicit synthetic models, preserving their original full windows."""
    return [
        {"case_id": "fixture-positive-exchange-round6-original-lot-tax",
         "lane": "bank_fire_cashflow", "model_kind": "synthetic_FIRERound6_formation",
         "window": {"start": "2025-09-01", "end": "2025-09-22"},
         "market_window": {"start": "2025-09-01", "end": "2025-09-22"},
         "initial_cash": 100000., "native_class": "quant_research.lanes.fire_complements.FIRERound6",
         "fixture_origin": "c91.released_tax_ancestry full market/window and original .261/exit targets",
         "authority_scope": {"purpose": "engineering_fixture", "synthetic": True,
                             "research_or_financial_authority": False}},
        {"case_id": "fixture-positive-exchange-reference-daily-carry",
         "lane": "bank_fire_cashflow", "model_kind": "synthetic_FIREReference_daily_carry",
         "window": {"start": "2025-09-02", "end": "2025-09-22"},
         "market_window": {"start": "2025-09-01", "end": "2025-09-22"},
         "initial_cash": 100000., "native_class": "quant_research.lanes.fire_reference.FIREReference",
         "fixture_origin": "test_fire_adapters_preserve_all_tables_and_run_complete_exchange_audit(True)",
         "authority_scope": {"purpose": "engineering_fixture", "synthetic": True,
                             "research_or_financial_authority": False}},
    ]


def materialize_inputs(out_NAS):
    """Freeze only small synthetic inputs; no account replay or timing test."""
    out = Path(out_NAS)
    if not str(out).startswith("\\\\"):
        raise ValueError("Fixture outputs must be direct NAS UNC paths; no fallback")
    fx = _factory()
    code = _code_refs()
    cases = enumerate_cases()
    for case in cases:
        tax = "round6" in case["case_id"]
        action = dict(fx.div(record="2025-09-16", ex="2025-09-17", pay="2025-09-18"),
                      ts_code=fx.NEW, event_id="fixture_postrelease_div")
        market = fx.market([action] if tax else [])
        # Only existing fixture market/div factories above, unchanged arrays.
        # Timestamp serialization is explicit and reversible; no Parquet kernel.
        payload = {"calendar": [str(d.date()) for d in market.calendar],
                   "codes": market.codes, "stocks": sorted(market.stocks),
                   "arrays": {k: a.tolist() for k, a in market.arrays.items()},
                   "actions": [{k: str(v.date()) if hasattr(v, "date") else v for k, v in a.items()}
                               for a in market.actions],
                   "action_issues": [], "suspensions": [], "delisted": {}, "pauses": {}}
        case["market_ref"] = _save(out / case["case_id"] / "market.json", payload)
        rows = [["2025-09-01", fx.OLD, .261], ["2025-09-18" if tax else "2025-09-04", fx.OLD, 0.]]
        case["targets_ref"] = _save(out / case["case_id"] / "targets.json", {
            "columns": ["formation_date", "ts_code", "target_weight"], "rows": rows,
            "receipt": {"formation_date": [r[0] for r in rows]},
            "purpose": "synthetic engineering fixture; not a strategy target or Source result"})
        case["input_refs"] = [case["market_ref"], case["targets_ref"], *code]
        case["provider"] = {"entrypoint": _ref(__file__), "function": "prepare",
                            "config": {"case_id": case["case_id"], "inputs_manifest_ref": None},
                            "dependencies": []}
        case["scenarios"] = [dict(s) for s in SCENARIOS]
    return _save(out / "inputs.json", {
        "schema": "synthetic_positive_execution_fixture_inputs_v1", "bridge_ref": _ref(__file__),
        "cases": cases, "source_refs": code,
        "negative_tests_reference_only": {"ref": _ref(TEST), "functions": [
            "test_positive_event_rejects_missing_clock_session",
            "test_positive_event_needs_real_successor_even_when_not_in_targets"]},
        "replay_calls": 0, "Central_calls": 0, "native_strategy_coverage_credit": 0,
        "future_research_authority": False})


class _SyntheticFixtureInputs:
    """Construction only; actual replay/audit remain the native class methods."""
    def _initialize_fixture(self, case, payload, refs):
        import numpy as np
        import pandas as pd
        from quant_research.core.admission import DecisionClock
        from quant_research.markets.book import CashMarket
        from quant_research.markets.share_exchange import ShareExchange601989
        actions = []
        dates = ("record_date", "ex_date", "pay_date", "pay_session", "share_available_date")
        for original in payload["actions"]:
            action = dict(original)
            for name in dates:
                action[name] = pd.Timestamp(action[name])
            actions.append(action)
        self.market = CashMarket(pd.DatetimeIndex(payload["calendar"]), payload["codes"], set(payload["stocks"]),
            {k: np.asarray(a, dtype=float) for k, a in payload["arrays"].items()}, actions,
            payload["action_issues"], set(), {}, {})
        self.lane, self.is_fire = "bank_fire_cashflow", True
        self.initial_cash = case["initial_cash"]
        self.start, self.end = case["window"]["start"], case["window"]["end"]
        self.account_window = dict(case["window"])
        self.execution_units = "round_lot_100"
        self.clock, self.share_exchange = DecisionClock(), ShareExchange601989()
        self.required_instruments = ()  # Exactly the existing explicit fixture, not a FIRE mandate.
        self.scenarios = [dict(s) for s in SCENARIOS]
        self.fixture_case = case
        self.sources = {"synthetic_fixture_bridge": _sha(__file__),
                        **{"input_" + str(i): r["sha256"] for i, r in enumerate(refs)}}
        self.session = {"purpose": "engineering_fixture", "synthetic": True,
                        "original_native_class": case["native_class"], "case_id": case["case_id"],
                        "original_fixture_market_window": case["market_window"],
                        "not_native_research_coverage": True}
        # Stable rules exclude the synthetic values/window/case name. Those
        # remain exactly bound by sources/session and the complete account NI.
        self.execution_rules = {
            "schema": "native_benchmark_stable_execution_rules_v1",
            "native_execution_model": case["native_class"],
            "engine_code_sha256": sorted({_sha(__file__), *[r["sha256"] for r in refs
                                                          if Path(r["path"]).suffix == ".py"]}),
            "ordered_roles": [{"ordinal": i, "role_type": "positive_share_exchange_fixture",
                               "cost": s["cost"], "delay": s["delay"], "withdrawal": s["withdrawal"]}
                              for i, s in enumerate(SCENARIOS)],
            "mandated_initial_cash": self.initial_cash,
            "execution_units": self.execution_units, "slot_limit": 14 if "round6" in case["case_id"] else 100000,
            "preflight_reserve_fraction": .08,
            "symbol_count": len(payload["codes"]), "required_instrument_count": len(self.required_instruments),
            "execution_policy": "original formation TargetPolicy" if "round6" in case["case_id"] else "original DailyCarryPolicy",
            "clock": {k: getattr(self.clock, k) for k in ("decision_time", "execution_time", "timezone")},
            "fee_contract": "original cash_account.transaction_cost and FIFO dividend tax, pinned engine SHA",
            "liquidity_mode": "adv20_1pct",
            "reserve_contract": "original cash_account withdrawal reserve rules; current scenarios prohibit withdrawal",
            "rights_contract": "original full cash/source/share-exchange audit and explicit positive odd-exit branch assertions",
            "share_exchange": {"old_code": self.share_exchange.old_code, "new_code": self.share_exchange.new_code,
                               "endpoint": self.share_exchange.endpoint, "protocol_sha256": self.share_exchange.protocol_sha,
                               "frozen_source_sha256": self.share_exchange.source_sha},
            "failure_contract": "all original clock/successor/cash/rights failures propagate",
        }

    def audit(self, result, targets, cost=1.):
        # Keep the complete real cash/source/rights audit. Additional branch
        # assertions run only when Root later replays this synthetic case.
        from quant_research.lanes.fire_reference import FIREReference
        audit = FIREReference.audit(self, result, targets, cost)
        event = audit["share_exchange"]
        selected = event["selected_units"]
        if event["old_quantity"] <= 0 or selected <= 0 or selected % 100 == 0:
            raise ValueError("Positive fixture did not exercise its old holding and odd successor units")
        orders = result["orders"]
        exits = orders[orders.ts_code.eq("600150.SH") & orders.fill_quantity.lt(0)]
        if len(exits) != 1 or -exits.fill_quantity.iloc[0] != selected:
            raise ValueError("Positive fixture did not close all released odd successor units")
        evidence = {"synthetic_engineering_fixture": True, "old_quantity": event["old_quantity"],
                    "selected_units": selected, "odd_successor_exit": int(exits.fill_quantity.iloc[0]),
                    "exit_date": str(exits.trade_date.iloc[0].date()),
                    "dividend_and_FIFO_tax_required": "round6" in self.fixture_case["case_id"]}
        if evidence["dividend_and_FIFO_tax_required"]:
            tax = result["tax_ledger"]
            buys = orders[orders.ts_code.eq("601989.SH") & orders.fill_quantity.gt(0)]
            if len(tax) != 1 or len(buys) != 1 or tax.quantity.iloc[0] != selected or not tax.tax_cny.gt(0).all():
                raise ValueError("Original postrelease dividend/FIFO-tax fixture branch absent")
            if tax.acquired.iloc[0] != buys.trade_date.iloc[0]:
                raise ValueError("Released successor lot lost original acquisition date")
            if not result["corporate_actions"].phase.eq("pay_close").any():
                raise ValueError("Original postrelease dividend fixture has no actual payment")
            evidence.update(inherited_acquired=str(tax.acquired.iloc[0].date()),
                            actual_tax_cny=float(tax.tax_cny.sum()))
        audit["synthetic_positive_branch"] = evidence
        return audit


def _adapter(case, market, refs):
    from quant_research.lanes.fire_reference import FIREReference
    from quant_research.lanes.fire_complements import FIRERound6
    # Stable explicit bridge class names are part of the new synthetic NI.
    native = FIRERound6 if "round6" in case["case_id"] else FIREReference
    name = "SyntheticPositiveFIRERound6Fixture" if native is FIRERound6 else "SyntheticPositiveFIREReferenceFixture"
    cls = globals().get(name)
    if cls is None:
        cls = type(name, (_SyntheticFixtureInputs, native), {"__module__": __name__})
        globals()[name] = cls
    result = object.__new__(cls)
    result._initialize_fixture(case, market, refs)
    return result


def prepare(request):
    """Standard offline provider; no financial/research authority is accepted."""
    import pandas as pd
    config = request["config"]
    manifest_ref = config["inputs_manifest_ref"]
    manifest = _read(manifest_ref)
    if manifest["bridge_ref"] != _ref(__file__):
        raise ValueError("Positive fixture bridge changed after freezing")
    case = next(c for c in manifest["cases"] if c["case_id"] == config["case_id"])
    for reference in case["input_refs"]:
        _checked(reference)
    adapter = _adapter(case, _read(case["market_ref"]), case["input_refs"])
    raw = _read(case["targets_ref"])
    targets = pd.DataFrame(raw["rows"], columns=raw["columns"])
    targets.formation_date = pd.to_datetime(targets.formation_date)
    details = {"receipt": pd.DataFrame({"formation_date": pd.to_datetime(raw["receipt"]["formation_date"])}),
               "decisions": pd.DatetimeIndex(targets.formation_date),
               "purpose": "engineering_fixture", "synthetic": True}
    adapter.preflight(targets, details)
    return {"adapter": adapter, "targets": targets, "details": details,
            "sessions": adapter.evaluation_sessions,
            "source_refs": [*case["input_refs"], manifest_ref, _ref(__file__)],
            "engineering_only": True, "native_strategy_coverage_credit": 0}
