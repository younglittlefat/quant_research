"""Replay the original mixed-stock/ETF dividend study from operator-frozen source inputs."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.dividend_income import DividendIncomeResearch, INITIAL_CASH, LANE
from quant_research.markets.trading_units import BOARD
from quant_research_signal_runtime.dividend_features import build, normalize_events
from quant_research_signal_runtime.dividend_research import role_market, summarize
from quant_research_signal_runtime.dividend_sources import persist
from .protocol import parse_json, require

TRIAL = "dividend-income-20261201:first-round"
INPUT = "51ca639c465e6dbb668d1e4a7222b5e87de7f1c76f828a6f299fba92dce42947"
PACKET = "8f2485cf556c43b004b67d353a3c8c58e610188278630e5b3ad5665f9f5557c2"
ROLES = ("DIV01", "DIV02", "DIV03", "DIV04", "DIV05", "base", "ttm", "sector_ttm",
         "same_sector", "stable_ex_bank", "etf_equal", "fixed_mix")
COHORTS = ("continuous", *(str(year) for year in range(2020, 2027)))
SCENARIOS = {"normal": (1., 1, INITIAL_CASH), "high_cost": (2., 1, INITIAL_CASH),
             "delayed": (1., 2, INITIAL_CASH), "capital_500k": (1., 1, 500_000.)}
TABLES = ("daily_equity", "orders", "positions", "tax_ledger", "corporate_actions",
          "corporate_action_issues", "accounting", "targets")


def matrix(roles=ROLES):
    return [dict(role=r, scenario=s, cohort=c) for r in roles for s in SCENARIOS for c in COHORTS]


def bounds(cohort):
    start = "2020-01-01" if cohort == "continuous" else f"{cohort}-01-01"
    end = "2026-11-30" if cohort in ("continuous", "2026") else f"{cohort}-12-31"
    return start, end


@contextmanager
def inputs(archive, execution):
    require(execution == {"input_zip_sha256": INPUT, "packet_sha256": PACKET}, "first_round_inputs_differ")
    with TemporaryDirectory(prefix="qr-dividend-input-") as temp:
        root = Path(temp)
        with ZipFile(archive.resolve(INPUT)) as zipfile:
            for info in zipfile.infolist():
                target = (root / info.filename).resolve()
                require(target.is_relative_to(root) and info.filename.split("/")[0] in ("input", "prepared", "protocol"),
                        "unsafe_dividend_input_member")
            zipfile.extractall(root)
        require(file_hash(root / "prepared/manifest.json") == PACKET, "first_round_manifest_differs")
        yield root


def _signals(root, observer_factory=None):
    raw = root / "input"
    require((raw / "record_share_upper_bounds.parquet").is_file(), "missing_frozen_share_bounds")
    stocks, funds = normalize_events(raw)
    observer = observer_factory(raw, stocks, funds) if observer_factory else None
    targets, features, coverage = build(raw, stocks, funds, observe=observer.observe if observer else None)
    # The archived formation is a parity witness. The recomputed values drive execution.
    for name, frame in (("targets", targets), ("features", features), ("coverage", coverage)):
        frozen = pd.read_parquet(root / "prepared" / (name + ".parquet"))
        pd.testing.assert_frame_equal(frame, frozen, check_exact=True)
    targets["formation_date"] = pd.to_datetime(targets.formation_date)
    yields = {pd.Timestamp(day): frame.set_index("ts_code").yield_ttm.dropna().to_dict()
              for day, frame in features.groupby("formation_date")}
    if observer is not None:
        targets = pd.concat([targets.loc[targets.role.eq("base")], observer.targets()], ignore_index=True)
        targets["formation_date"] = pd.to_datetime(targets.formation_date)
    return targets, yields


def _account(adapter, row, targets):
    cost, delay, capital = SCENARIOS[row["scenario"]]
    start, end = bounds(row["cohort"])
    return adapter.account(row["role"], targets, start=start, end=end, initial_cash=capital,
                           multiple=cost, delay=delay)


def liquidation_gap(row, exc):
    return (row["role"] == "etf_equal" and row["cohort"] in ("continuous", "2026")
            and exc.layer == "valuation" and exc.reason == "unexplained held quote gap"
            and exc.context == {"day": "2026-02-13 00:00:00", "instrument": "560890.SH"})


def role_accounts(adapter, roles):
    full = adapter.market
    try:
        for role in roles:
            target = adapter.role_targets(role)
            adapter.market = role_market(full, set(target.ts_code))
            for row in matrix((role,)):
                yield row, target
    finally:
        adapter.market = full


def replay_accounts(adapter, roles, execution, output, *, accept_gap):
    formation = output / "formation.parquet"
    persist(formation, adapter.packet["targets"])
    for row, target in role_accounts(adapter, roles):
        path = output / row["role"] / row["scenario"] / row["cohort"]
        path.mkdir(parents=True)
        try:
            tables = _account(adapter, row, target)
        except EvidenceError as exc:
            if not accept_gap(row, exc):
                raise
            write_json(path / "blocked.json", {**row, "status": "unavailable", "reason": str(exc)})
            continue
        require(set(tables) == set(TABLES), "dividend_tables_differ")
        for name, table in tables.items():
            persist(path / (name + ".parquet"), table)
    return {"accounts": len(matrix(roles)), "formation": file_hash(formation), "inputs": execution}


def replay(archive, execution, output):
    with inputs(archive, execution) as root:
        adapter = DividendIncomeResearch(LANE, Context(root))
        adapter.packet["targets"], adapter.packet["yields"] = _signals(root)
        return replay_accounts(adapter, ROLES, execution, output, accept_gap=liquidation_gap)


def verified_summary(row, tables, _target, calendar):
    capital = SCENARIOS[row["scenario"]][2]
    audit = audit_cash_account(tables, initial_cash=capital, execution_units=BOARD)
    details = summarize(tables, capital)
    daily = tables["daily_equity"]
    start, end = bounds(row["cohort"])
    dates = calendar[(calendar >= start) & (calendar <= end)]
    require(pd.DatetimeIndex(daily.trade_date).equals(dates) and audit["status"] == "passed"
            and details["vendor_only_etf_payments"] == 0, "dividend_account_audit_failed")
    nav = daily.nav_cny.to_numpy()
    require(np.allclose(nav / np.r_[capital, nav[:-1]] - 1, daily.daily_return, rtol=0, atol=1e-12),
            "dividend_net_return_differs")
    orders = tables["orders"]
    require(row["role"] != "base" or (orders.ts_code.eq("510880.SH").all() and orders.fill_quantity.ge(0).all()),
            "dividend_passive_contract_differs")
    return {**row, "status": "verified", "metrics": details, "audit": audit}


def verify_accounts(adapter, roles, execution, output, receipt, *, accept_gap, evaluate, scope, audit_version):
    require(receipt == {"accounts": len(matrix(roles)), "formation": file_hash(output / "formation.parquet"),
                        "inputs": execution}, "dividend_replay_receipt_differs")
    pd.testing.assert_frame_equal(pd.read_parquet(output / "formation.parquet"), adapter.packet["targets"], check_exact=True)
    accounts, summaries = [], []
    for row, target in role_accounts(adapter, roles):
        path = output / row["role"] / row["scenario"] / row["cohort"]
        blocked = path / "blocked.json"
        if blocked.is_file():
            try:
                _account(adapter, row, target)
            except EvidenceError as exc:
                require(accept_gap(row, exc) and parse_json(blocked.read_bytes()) ==
                        {**row, "status": "unavailable", "reason": str(exc)}, "unverified_dividend_gap")
            else:
                raise ValueError("The blocked account replay unexpectedly succeeded")
            summary = parse_json(blocked.read_bytes())
            evidence = [blocked]
        else:
            tables = {name: pd.read_parquet(path / (name + ".parquet")) for name in TABLES}
            summary = evaluate(row, tables, target, adapter.market.calendar)
            evidence = [path / (name + ".parquet") for name in TABLES]
        write_json(path / "audit.json", summary, compact=True)
        accounts.append({**row, "computation_id": canonical_hash([execution, receipt["formation"], row]),
                         "evidence": ["formation.parquet", *(p.relative_to(output).as_posix()
                                      for p in [*evidence, path / "audit.json"])]})
        summaries.append(summary)
    return {"accounts": accounts, "audit_version": audit_version,
            "evaluation": {"accounts": summaries, "scope": scope,
                           "qualification": {"basis": "operator_frozen_raw_inputs_and_regenerated_signals",
                                             "production_adoption_certified": False,
                                             "live_opening_tradability_certified": False}}}


def verify(archive, execution, output, receipt):
    with inputs(archive, execution) as root:
        adapter = DividendIncomeResearch(LANE, Context(root))
        return verify_accounts(adapter, ROLES, execution, output, receipt, accept_gap=liquidation_gap,
                               evaluate=verified_summary, scope="first_round_historical_replay",
                               audit_version="dividend_mixed_history_v1")
