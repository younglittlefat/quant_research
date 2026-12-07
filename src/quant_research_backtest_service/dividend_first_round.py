"""Replay the original mixed-stock/ETF dividend study from operator-frozen source inputs."""
from contextlib import contextmanager
from hashlib import sha256
from math import fsum
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.adapters.storage import file_hash, write_json
from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.dividend_income import DividendIncomeResearch, DividendTargets, INITIAL_CASH, LANE
from quant_research.markets.trading_units import BOARD
from quant_research_signal_runtime.dividend_features import build, normalize_events
from quant_research_signal_runtime.dividend_research import role_market, summarize
from quant_research_signal_runtime.dividend_sources import persist
from .stress_reference import observe_book
from .parquet_ledger import read_ledgers, write_ledger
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
REPLAY_OWNER_TIMES = ("account_seconds", "parquet_encode_seconds", "ledger_write_seconds")


def matrix(roles=ROLES):
    return [dict(role=r, scenario=s, cohort=c) for r in roles for s in SCENARIOS for c in COHORTS]


def bounds(cohort):
    start = "2020-01-01" if cohort == "continuous" else f"{cohort}-01-01"
    end = "2026-11-30" if cohort in ("continuous", "2026") else f"{cohort}-12-31"
    return start, end


@contextmanager
def inputs(archive, execution, *, approved=(INPUT, PACKET)):
    source, packet = approved
    require(execution == {"input_zip_sha256": source, "packet_sha256": packet}, "first_round_inputs_differ")
    with TemporaryDirectory(prefix="qr-dividend-input-") as temp:
        root = Path(temp)
        with ZipFile(archive.resolve(source)) as zipfile:
            for info in zipfile.infolist():
                target = (root / info.filename).resolve()
                require(target.is_relative_to(root) and info.filename.split("/")[0] in ("input", "prepared", "protocol"),
                        "unsafe_dividend_input_member")
            zipfile.extractall(root)
        require(file_hash(root / "prepared/manifest.json") == packet, "first_round_manifest_differs")
        yield root


def _signals(root, observer_factory=None):
    raw = root / "input"
    require((raw / "record_share_upper_bounds.parquet").is_file(), "missing_frozen_share_bounds")
    stocks, funds = normalize_events(raw)
    observer = observer_factory(raw, stocks, funds) if observer_factory else None
    targets, features, coverage = build(raw, stocks, funds, observe=observer.observe if observer else None,
                                       reproduce_legacy_taxonomy=True)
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


def _account(adapter, row, targets, *, run=None):
    cost, delay, capital = SCENARIOS[row["scenario"]]
    start, end = bounds(row["cohort"])
    if run is not None:
        return run(start=start, end=end, initial_cash=capital, multiple=cost, delay=delay)
    return adapter.account(row["role"], targets, start=start, end=end, initial_cash=capital,
                           multiple=cost, delay=delay)


def liquidation_gap(row, exc):
    return (row["role"] == "etf_equal" and row["cohort"] in ("continuous", "2026")
            and exc.layer == "valuation" and exc.reason == "unexplained held quote gap"
            and exc.context == {"day": "2026-02-13 00:00:00", "instrument": "560890.SH"})


def role_accounts(adapter, roles, *, prepare=False):
    full = adapter.market
    try:
        for role in roles:
            target = adapter.role_targets(role)
            adapter.market = role_market(full, set(target.ts_code))
            run = adapter.prepare_accounts(role, target) if prepare else None
            for row in matrix((role,)):
                yield row, target, run
    finally:
        adapter.market = full


def _identical_roles(adapter, roles):
    """Share only within this frozen execution, with the same ordinary policy and entire target stream.

    Equal ordered streams imply the same role_market including source issues for unheld names.
    The passive reinvestment and tax-lot policies have different account semantics.
    """
    owners, groups = {}, {}
    for role in roles:
        owner = role
        if DividendIncomeResearch.account_policy(role) is DividendTargets:
            raw = adapter.role_targets(role).to_parquet(index=False)
            owner = owners.setdefault(sha256(raw).digest(), role)
        groups.setdefault(owner, []).append(role)
    return groups


def replay_accounts(adapter, roles, execution, output, *, accept_gap):
    started = perf_counter()
    formation = output / "formation.parquet"
    persist(formation, adapter.packet["targets"])
    groups = _identical_roles(adapter, roles)
    owner_work = {owner: {**dict.fromkeys(REPLAY_OWNER_TIMES, 0.), "fresh_accounts": 0,
                          "reused_accounts_by_role": dict.fromkeys(members[1:], 0)}
                  for owner, members in groups.items()}
    work = dict(fresh_accounts=0, reused_accounts=0, ledger_files=0, ledger_bytes=0)
    for row, target, run in role_accounts(adapter, groups, prepare=True):
        owner = row["role"]
        role_work = owner_work[owner]
        members = [{**row, "role": role} for role in groups[owner]]
        paths = [output / item["role"] / item["scenario"] / item["cohort"] for item in members]
        for path in paths:
            path.mkdir(parents=True)
        work["fresh_accounts"] += 1
        role_work["fresh_accounts"] += 1
        work["reused_accounts"] += len(members) - 1
        for role in role_work["reused_accounts_by_role"]:
            role_work["reused_accounts_by_role"][role] += 1
        tick = perf_counter()
        try:
            tables = _account(adapter, row, target, run=run)
        except EvidenceError as exc:
            if not all(accept_gap(item, exc) for item in members):
                raise
            role_work["account_seconds"] += perf_counter() - tick
            for item, path in zip(members, paths):
                write_json(path / "blocked.json", {**item, "status": "unavailable", "reason": str(exc)})
            continue
        role_work["account_seconds"] += perf_counter() - tick
        require(set(tables) == set(TABLES), "dividend_tables_differ")
        for name, table in tables.items():
            primary, *copies = [path / (name + ".parquet") for path in paths]
            size, encoding, writing = write_ledger(primary, table, mirrors=copies)
            role_work["parquet_encode_seconds"] += encoding
            # The shared encode is timed once. This write clock includes the physical mirrors.
            role_work["ledger_write_seconds"] += writing
            work["ledger_files"] += len(paths)
            work["ledger_bytes"] += size * len(paths)
    formation_hash = file_hash(formation)
    work.update({key: fsum(row[key] for row in owner_work.values()) for key in REPLAY_OWNER_TIMES})
    work["owner_work"] = owner_work
    work["total_seconds"] = perf_counter() - started
    return {"accounts": len(matrix(roles)), "formation": formation_hash, "inputs": execution, "replay_work": work}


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


def _verify_replay_work(work, groups, total_accounts):
    def seconds(value):
        return type(value) in (int, float) and np.isfinite(value) and value >= 0

    counts = {"fresh_accounts", "reused_accounts", "ledger_files", "ledger_bytes"}
    times = {*REPLAY_OWNER_TIMES, "total_seconds"}
    fields = counts | times
    require(isinstance(work, dict) and work.keys() in (fields, fields | {"owner_work"})
            and all(type(work[k]) is int and work[k] >= 0 for k in counts)
            and all(seconds(work[k]) for k in times)
            and work["fresh_accounts"] == len(matrix(groups))
            and work["reused_accounts"] == total_accounts - work["fresh_accounts"],
            "dividend_replay_work_differs")
    if "owner_work" not in work:
        return
    owners = work["owner_work"]
    role_accounts_count = len(matrix(("owner",)))
    require(isinstance(owners, dict) and owners.keys() == groups.keys(), "dividend_replay_owner_work_differs")
    for owner, row in owners.items():
        require(isinstance(row, dict) and row.keys() == {*REPLAY_OWNER_TIMES, "fresh_accounts", "reused_accounts_by_role"}
                and type(row["fresh_accounts"]) is int and row["fresh_accounts"] == role_accounts_count
                and all(seconds(row[key]) for key in REPLAY_OWNER_TIMES), "dividend_replay_owner_work_differs")
        reused = row["reused_accounts_by_role"]
        require(isinstance(reused, dict) and reused.keys() == set(groups[owner][1:])
                and all(type(value) is int and value == role_accounts_count for value in reused.values()),
                "dividend_replay_owner_work_differs")
    require(all(work[key] == fsum(row[key] for row in owners.values()) for key in REPLAY_OWNER_TIMES),
            "dividend_replay_owner_work_differs")


def verify_accounts(adapter, roles, execution, output, receipt, *, accept_gap, evaluate, scope, audit_version):
    started = perf_counter()
    work = receipt.get("replay_work")
    expected = {"accounts": len(matrix(roles)), "formation": file_hash(output / "formation.parquet"), "inputs": execution}
    # Already completed legacy replay checkpoints carry the original three-field receipt.
    groups = _identical_roles(adapter, roles) if work is not None else {role: [role] for role in roles}
    if work is not None:
        _verify_replay_work(work, groups, expected["accounts"])
        expected["replay_work"] = work
    require(receipt == expected, "dividend_replay_receipt_differs")
    pd.testing.assert_frame_equal(pd.read_parquet(output / "formation.parquet"), adapter.packet["targets"], check_exact=True)
    owners = {member: owner for owner, members in groups.items() for member in members}
    alias_evidence = {}
    read_files = read_bytes = 0
    read_seconds = audit_seconds = 0.
    accounts, summaries = [], []
    for row, target, _ in role_accounts(adapter, roles):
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
            tick = perf_counter()
            tables, hashes = {}, []
            owner = owners[row["role"]]
            for name, frame, data in read_ledgers(path, TABLES):
                tables[name] = frame
                read_files += 1
                read_bytes += len(data)
                if len(groups[owner]) > 1:
                    hashes.append(sha256(data).digest())
            if hashes:
                key = (owner, row["scenario"], row["cohort"])
                require(alias_evidence.setdefault(key, hashes) == hashes, "dividend_shared_account_evidence_differs")
            read_seconds += perf_counter() - tick
            tick = perf_counter()
            summary = evaluate(row, tables, target, adapter.market.calendar)
            audit_seconds += perf_counter() - tick
            if summary.get("status") != "unavailable":
                def stress_replay(fault):
                    run = adapter.prepare_accounts(row["role"], target)
                    cost, delay, capital = SCENARIOS[row["scenario"]]
                    start, end = bounds(row["cohort"])
                    book = run(start=start, end=end, initial_cash=capital, multiple=cost,
                               delay=delay, execution_fault=fault)
                    audit_cash_account(book, initial_cash=capital, execution_units=BOARD)
                    return book["daily_equity"]
                def sector_inputs():
                    if "stress_industry" not in adapter.packet:
                        adapter.packet["stress_industry"] = pd.read_parquet(adapter.stress_industry_path,
                            columns=["ts_code", "in_date", "out_date", "l1_name"])
                    return adapter.packet["stress_industry"], adapter.market.stocks
                observe_book(row, tables, stress_replay, owner=owner,
                             sector_inputs=sector_inputs if hasattr(adapter, "stress_industry_path") else None)
            evidence = [path / (name + ".parquet") for name in TABLES]
        write_json(path / "audit.json", summary, compact=True)
        computation = {**row, "role": owners[row["role"]]}
        accounts.append({**row, "computation_id": canonical_hash([execution, receipt["formation"], computation]),
                         "evidence": ["formation.parquet", *(p.relative_to(output).as_posix()
                                      for p in [*evidence, path / "audit.json"])]})
        summaries.append(summary)
    evaluation = {"accounts": summaries, "scope": scope,
                  "qualification": {"basis": "operator_frozen_raw_inputs_and_regenerated_signals",
                                    "production_adoption_certified": False, "live_opening_tradability_certified": False}}
    if work is not None:
        require((read_files, read_bytes) == (work["ledger_files"], work["ledger_bytes"]), "dividend_ledger_volume_differs")
        evaluation["replay_work"] = work
        evaluation["verification_work"] = {"ledger_read_decode_seconds": read_seconds, "account_audit_seconds": audit_seconds,
                                           "total_seconds": perf_counter() - started}
    return {"accounts": accounts, "audit_version": audit_version, "evaluation": evaluation}


def verify(archive, execution, output, receipt):
    with inputs(archive, execution) as root:
        adapter = DividendIncomeResearch(LANE, Context(root))
        adapter.stress_industry_path = root / "input/industry.parquet"
        return verify_accounts(adapter, ROLES, execution, output, receipt, accept_gap=liquidation_gap,
                               evaluate=verified_summary, scope="first_round_historical_replay",
                               audit_version="dividend_mixed_history_v1")
