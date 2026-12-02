"""Operator-admitted replay of the fixed, two-ETF dividend study."""

from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
from importlib.resources import files
import re

import numpy as np
import pandas as pd

from quant_research.adapters.storage import write_json
from quant_research.core.audit import audit_cash_account
from quant_research.core.evaluation import metrics
from quant_research.lanes.dividend_income import DividendTargets
from quant_research.markets import cash_account
from quant_research.markets.book import CashMarket
from quant_research.markets.trading_units import BOARD
from quant_research_signals.dividend_core_satellite import ALTERNATE, CODES, CORE, RULES

from .child import call
from .stress_reference import observe_book
from .parquet_ledger import read_ledgers, write_ledger
from .protocol import account_matrix, canonical_bytes, digest, exact_fields, parse_json, require
from .qualification import SCHEMA as QUALIFICATION_SCHEMA


LANE = "a_share_dividend_income"
RUNNER = "dividend_core_satellite"
V1 = "qr-dividend-core-satellite-v1"
V2 = "qr-dividend-core-satellite-v2"
FIRST_STUDY = "dividend-income-core-satellite-20261201"
QUOTE_FILES = {code: f"input/quotes_verified/{code}.parquet" for code in CODES}
WARMUP_FILE = "input/510880-warmup.parquet"
SOURCE_FILES = {
    "input/calendar.parquet", "input/suspensions.parquet", "input/etf_master.parquet",
    "prepared/fund-notices.json", "prepared/issues.json", WARMUP_FILE, *QUOTE_FILES.values(),
}
TABLES = ("daily_equity", "orders", "positions", "accounting", "corporate_actions",
          "corporate_action_issues", "tax_ledger", "targets")
ROLES = ("candidate", "base", "control")


class CoreSatelliteTargets(DividendTargets):
    def requests(self, formation, day, quantities):
        requests = super().requests(formation, day, quantities)
        if requests and requests[CORE]["target_weight"] == 1.:
            requests[CORE]["invest_available_cash"] = True
        return requests


def _sha(data):
    return sha256(data).hexdigest()


def _fixed_profile():
    end = "2026-11-30"
    cohorts = {"continuous": ["2020-01-01", end]}
    cohorts.update({f"cash_start_{year}": [f"{year}-01-01", f"{year}-12-31" if year < 2026 else end]
                    for year in range(2020, 2027)})
    scenarios = {"normal": [1_000_000, 1, 1], "high_cost": [1_000_000, 2, 1],
                 "delayed": [1_000_000, 1, 2], "capital_500k": [500_000, 1, 1]}
    return {"lane": LANE, "market_history_start": "2019-11-01", "core_etf": CORE,
            "alternate_etf": ALTERNATE, "cohorts": cohorts, "scenarios": scenarios}


def validate_definition(definition):
    """Return the executable study contract for an immutable submitted definition."""
    profile = _fixed_profile()
    if isinstance(definition, dict) and definition.get("schema") == V2:
        exact_fields(definition, ("schema", "study_id", "core_weight", "candidates"),
                     "invalid_dividend_variant_fields")
        study, weight, variants = (definition[key] for key in ("study_id", "core_weight", "candidates"))
        require(isinstance(study, str) and re.fullmatch(r"dividend-income-[a-z0-9]+(?:-[a-z0-9]+)*", study)
                and len(study) <= 90 and study != FIRST_STUDY, "invalid_dividend_variant_study")
        require(isinstance(weight, str) and re.fullmatch(r"0\.[0-9]{1,6}", weight) and Decimal(weight) > 0,
                "invalid_dividend_variant_core_weight")
        require(type(variants) is dict and 0 < len(variants) <= len(RULES)
                and all(isinstance(key, str) and re.fullmatch(r"[A-Z][A-Z0-9-]{0,23}", key)
                        and isinstance(rule, str) and rule in RULES for key, rule in variants.items())
                and len(set(variants.values())) == len(variants), "invalid_dividend_variant_candidates")
        sources = parse_json(files(__package__).joinpath("dividend_core_satellite_sources.json").read_bytes())
        require(set(sources) == SOURCE_FILES and all(digest(value) for value in sources.values()),
                "invalid_dividend_sources")
        return {**profile, **definition, "source_sha256": sources,
                "candidates": {key: [rule, RULES[rule]] for key, rule in variants.items()}}

    exact_fields(definition, ("schema", *profile, "study_id", "core_weight", "source_sha256", "candidates"),
                 "invalid_dividend_study_definition")
    require(definition["schema"] == V1 and definition["study_id"] == FIRST_STUDY
            and definition["core_weight"] == "0.70"
            and all(definition[key] == expected for key, expected in profile.items())
            and definition["candidates"] == {f"DCS{idx:02d}": [key, control]
                                            for idx, (key, control) in enumerate(RULES.items(), 1)},
            "dividend_study_differs_from_frozen_contract")
    sources = definition["source_sha256"]
    require(set(sources) == SOURCE_FILES and all(digest(value) for value in sources.values()),
            "invalid_dividend_sources")
    return definition


def matrix(definition):
    accounts = [{"role": role, "cohort": cohort, "scenario": scenario}
                for cohort in sorted(definition["cohorts"]) for scenario in sorted(definition["scenarios"])
                for role in ROLES]
    account_matrix(accounts, bare=True)
    return accounts


def _date_index(series):
    return pd.DatetimeIndex(pd.to_datetime(series, format="%Y%m%d"))


def load_market(raw, definition):
    """Derive the cash-account and signal views from the pinned source bytes."""
    require(set(raw) == SOURCE_FILES and
            all(_sha(content) == definition["source_sha256"][name] for name, content in raw.items()),
            "dividend_source_hash_differs")

    def parquet(name):
        return pd.read_parquet(BytesIO(raw[name]))

    calendar_table = parquet("input/calendar.parquet")
    calendar = _date_index(calendar_table.loc[calendar_table.is_open.astype(int).eq(1), "cal_date"])
    end = pd.Timestamp(definition["cohorts"]["continuous"][1])
    sessions = calendar[calendar >= definition["market_history_start"]]
    require(sessions[0] == pd.Timestamp(definition["market_history_start"]) and sessions[-1] == end
            and calendar.is_monotonic_increasing and not calendar.has_duplicates, "invalid_dividend_calendar")

    master = parquet("input/etf_master.parquet").set_index("ts_code").loc[list(CODES)]
    require(len(master) == 2 and master.delist_date.isna().all(), "dividend_etf_listing_differs")
    listed = dict(zip(master.index, _date_index(master.list_date)))
    notice = parse_json(raw["prepared/fund-notices.json"])
    coverage = pd.Timestamp(notice["discovery_from"])
    require(pd.Timestamp(notice["observation_cutoff"]) == end, "dividend_notice_cutoff_differs")
    for key in ("unresolved_cash_actions", "share_actions"):
        require(not any(event["ts_code"] in CODES for event in notice[key]), "unresolved_dividend_study_action")
    require(not any(event["ts_code"] in CODES for event in parse_json(raw["prepared/issues.json"])),
            "unresolved_dividend_study_issue")

    actions, dividends = [], []
    ids = set()
    for item in notice["cash_actions"]:
        code = item["ts_code"]
        if code not in CODES:
            continue
        record = pd.Timestamp(item["record_date"])
        ex = pd.Timestamp(item["ex_date"])
        pay = pd.Timestamp(item["pay_date"])
        announced = pd.Timestamp(item["announcement_date"])
        visible = calendar[calendar.searchsorted(announced, side="right")]
        amount = float(item["cash_per_record_share"])
        event_id = item["event_id"]
        require(event_id not in ids and visible <= record < ex <= pay <= end
                and listed[code] <= record and np.isfinite(amount) and amount > 0
                and digest(item["source_sha256"]) and bool(item["source_ref"]), "invalid_dividend_study_event")
        ids.add(event_id)
        dividends.append({"code": code, "id": event_id, "visible": str(visible.date()),
                          "record": str(record.date()), "ex": str(ex.date()), "pay": str(pay.date()),
                          "amount": amount, "source_sha256": item["source_sha256"]})
        if ex >= sessions[0]:
            actions.append({"event_id": event_id, "ts_code": code, "record_date": record, "ex_date": ex,
                            "pay_date": pay, "pay_session": calendar[calendar.searchsorted(pay)],
                            "share_available_date": ex, "cash_per_share": item["cash_per_record_share"],
                            "share_ratio": 0, "taxable_bonus_per_share": 0, "source_ref": item["source_ref"],
                            "distribution_type": "fund_notice"})

    suspended_rows = parquet("input/suspensions.parquet")
    suspended_rows = suspended_rows[suspended_rows.ts_code.isin(CODES) & suspended_rows.suspend_type.eq("S")]
    # The two ETF series have no suspension exceptions in the frozen source.
    # A future partial-day suspension requires separate opening and valuation evidence.
    require(suspended_rows.empty, "unsupported_dividend_study_suspension")
    fields = ("open", "close", "pre_close", "volume", "adv20", "up_limit", "down_limit")
    arrays = {field: np.full((len(sessions), len(CODES)), np.nan) for field in fields}
    closes = {}
    action_ex = {(row["code"], pd.Timestamp(row["ex"])) for row in dividends}
    history_fields = ["open", "close", "pre_close", "volume", "amount"]
    warmup = parquet(WARMUP_FILE)
    require(warmup.ts_code.eq(CORE).all(), "wrong_dividend_warmup_symbol")
    warmup.index = _date_index(warmup.trade_date)
    require(warmup.index.equals(calendar[calendar <= pd.Timestamp("2019-12-31")])
            and np.isfinite(warmup[history_fields]).all().all()
            and warmup[history_fields].gt(0).all().all(), "invalid_dividend_warmup")
    breaks = (warmup.close.shift() - warmup.pre_close).abs().gt(.00101)
    require(all((CORE, day) in action_ex for day in warmup.index[breaks]), "unexplained_dividend_warmup_reference")
    for column, code in enumerate(CODES):
        prices = parquet(QUOTE_FILES[code])
        require(prices.ts_code.eq(code).all(), "wrong_dividend_source_symbol")
        prices.index = _date_index(prices.trade_date)
        prices = prices.sort_index()
        require(not prices.index.has_duplicates and prices.index.equals(sessions[sessions >= listed[code]]),
                "dividend_etf_source_session_gaps")
        require(np.isfinite(prices[history_fields]).all().all()
                and prices[history_fields].gt(0).all().all(),
                "invalid_dividend_raw_quote")
        reference_breaks = (prices.close.shift() - prices.pre_close).abs().gt(.00101)
        require(all((code, day) in action_ex for day in prices.index[reference_breaks]),
                "unexplained_dividend_etf_reference_reset")
        prices["adv20"] = (prices.amount * 1000).rolling(20, min_periods=20).mean().shift()
        prices = prices.reindex(sessions)
        for field in fields:
            arrays[field][:, column] = prices[field].astype(float)
        signal_close = prices.close
        if code == CORE:
            overlap = warmup.index.intersection(prices.index)
            require(len(overlap) == 43 and warmup.loc[overlap, history_fields].equals(
                prices.loc[overlap, history_fields]), "dividend_warmup_overlap_differs")
            signal_close = pd.concat([warmup.loc[warmup.index < sessions[0], "close"], prices.close])
        closes[code] = [float(value) if np.isfinite(value) else None for value in signal_close.reindex(calendar)]

    market = CashMarket(sessions, list(CODES), set(), arrays, actions, [], set(), {}, {})
    history = {"sessions": [str(day.date()) for day in calendar], "close": closes, "distributions": dividends,
               "conversions": [], "cash_history_start": {code: str(max(coverage, listed[code]).date())
                                                            for code in CODES}}
    return market, history


def _read(archive, ref):
    exact_fields(ref, ("sha256", "bytes"), "invalid_dividend_source_ref")
    require(digest(ref["sha256"]) and type(ref["bytes"]) is int and ref["bytes"] > 0,
            "invalid_dividend_source_ref")
    raw = archive.resolve(ref["sha256"]).read_bytes()
    require(len(raw) == ref["bytes"] and _sha(raw) == ref["sha256"], "dividend_source_ref_changed")
    return raw


def _targets(decisions, mechanism, weight):
    rows = []
    for row in decisions:
        choice = row["choices"][mechanism]
        core = 1. if choice == CORE else weight
        rows.append((row["formation_date"], CORE, core, 0))
        if choice == ALTERNATE:
            rows.append((row["formation_date"], ALTERNATE, 1. - weight, 1))
    return pd.DataFrame(rows, columns=["formation_date", "ts_code", "target_weight", "priority"])


def _setup(execution, output, archive, trial):
    fields = ("definition_ref", "candidate", "sources")
    template_field = "template_plan_sha256"
    exact_fields(execution, (*fields, template_field) if template_field in execution else fields,
                 "invalid_dividend_study_execution")
    definition = validate_definition(parse_json(_read(archive, execution["definition_ref"])))
    if template_field in execution:
        require(definition["schema"] == V2 and digest(execution[template_field]), "invalid_dividend_study_template")
    candidate = execution["candidate"]
    require(candidate in definition["candidates"] and trial == f"{definition['study_id']}:{candidate}",
            "dividend_study_trial_differs")
    market, input_history = load_market({name: _read(archive, ref) for name, ref in execution["sources"].items()},
                                        definition)
    decisions = call("dividend-core-signal", input_history, output / "signal-generator.log")
    rule, control = definition["candidates"][candidate]
    mechanisms = {"candidate": rule, "control": control, "base": "base"}
    targets = {role: _targets(decisions, mechanism, float(definition["core_weight"]))
               for role, mechanism in mechanisms.items()}
    return definition, market, decisions, mechanisms, targets


def _account_options(definition, row):
    start, end = definition["cohorts"][row["cohort"]]
    capital, multiple, delay = definition["scenarios"][row["scenario"]]
    return {"start": start, "end": end, "initial_cash": float(capital), "cost_multiple": float(multiple),
            "delay": delay, "dividend_income": True, "execution_units": BOARD}


def replay(execution, output, archive, build, trial):
    definition, market, decisions, _, targets = _setup(execution, output, archive, trial)
    write_json(output / "formation.json", decisions, compact=True)
    policies = {role: CoreSatelliteTargets(frame) for role, frame in targets.items()}
    for index, row in enumerate(matrix(definition)):
        path = output / f"account-{index:03}"
        path.mkdir()
        result = cash_account.replay(market, policies[row["role"]], **_account_options(definition, row))
        for table in TABLES:
            write_ledger(path / (table + ".parquet"), result[table])
    return {"build": build, "trial": trial, "accounts": len(matrix(definition)),
            "formation_sha256": _sha(canonical_bytes(decisions))}


def _account_summary(book, audit, sessions, included, mechanism, role):
    daily = book["daily_equity"]
    orders = book["orders"]
    positions = book["positions"]
    actions = book["corporate_actions"]
    paid = actions[actions.phase.isin(("pay_close", "weekend_pay_open"))] if len(actions) else actions
    value = paid.groupby("ts_code").cash.sum().to_dict() if len(paid) else {}
    cash_by_month = (paid.groupby(paid.trade_date.dt.strftime("%Y-%m")).cash.sum().to_dict()
                     if len(paid) else {})
    years = {str(year): metrics(frame.daily_return)
             for year, frame in daily.groupby(daily.trade_date.dt.year)}
    return {**metrics(daily.daily_return), "first_session": str(sessions[0].date()),
            "last_session": str(sessions[-1].date()), "ending_wealth_cny": float(daily.nav_cny.iloc[-1]),
            "net_cash_dividends_cny": float(sum(value.values()) - daily.dividend_tax_paid_cny.sum()),
            "ending_potential_tax_cny": float(daily.potential_dividend_tax_cny.iloc[-1]),
            "ending_receivable_cny": float(daily.receivable_cny.iloc[-1]),
            "paid_by_instrument": {key: float(amount) for key, amount in value.items()},
            "cash_dividends_by_month_cny": {key: float(amount) for key, amount in cash_by_month.items()},
            "year_segments": years,
            "fees_and_tax_cny": float(orders.fee_cny.sum() + orders.dividend_tax_cny.sum()),
            "slippage_cny": float(orders.slippage_cny.sum()),
            "turnover_over_average_nav": float(daily.traded_cny.sum() / daily.nav_cny.mean()),
            "alternate_eligible_formations": sum(row["alternate_eligible"] for row in included),
            "alternate_target_formations": sum(row["choices"][mechanism] == ALTERNATE for row in included),
            "cash_satellite_formations": sum(row["choices"][mechanism] == "cash" for row in included),
            "alternate_holding_sessions": int(positions.loc[positions.ts_code.eq(ALTERNATE) &
                                                             positions.position_after.gt(0), "trade_date"].nunique())
                                           if len(positions) else 0,
            "average_cash_fraction": float((daily.cash_cny / daily.nav_cny).mean()),
            "audit_residual_cny": audit["max_residual_cny"], "role": role}


def _comparisons(evaluations, definition):
    by_key = {(row["cohort"], row["scenario"], row["role"]): row for row in evaluations}
    comparisons = []
    for cohort in sorted(definition["cohorts"]):
        for scenario in sorted(definition["scenarios"]):
            candidate, base, control = (by_key[cohort, scenario, role] for role in ROLES)
            annual = candidate["annual_return"] - base["annual_return"]
            total = candidate["total_return"] - base["total_return"]
            drawdown = abs(candidate["max_drawdown"]) - abs(base["max_drawdown"])
            net_cash = candidate["net_cash_dividends_cny"] - base["net_cash_dividends_cny"]
            comparisons.append({"cohort": cohort, "scenario": scenario, "annual_return_gap": annual,
                                "total_return_gap": total, "drawdown_magnitude_gap": drawdown,
                                "net_cash_dividends_gap_cny": net_cash,
                                "volatility_gap": candidate["annual_volatility"] - base["annual_volatility"],
                                "dual_improvement": annual > 0 and total > 0 and drawdown < 0,
                                "joint_lane_improvement": (
                                    total >= 0 and drawdown <= 0 and net_cash >= 0
                                    and (total > 0 or drawdown < 0 or net_cash > 0)),
                                "control_total_return_gap": candidate["total_return"] - control["total_return"],
                                "control_drawdown_magnitude_gap": (abs(candidate["max_drawdown"])
                                                                   - abs(control["max_drawdown"])),
                                "control_net_cash_dividends_gap_cny": (candidate["net_cash_dividends_cny"]
                                                                       - control["net_cash_dividends_cny"])})
    return comparisons


def verify(execution, output, receipt, archive, build, trial):
    definition, market, decisions, mechanisms, targets = _setup(execution, output, archive, trial)
    require(receipt == {"build": build, "trial": trial, "accounts": len(matrix(definition)),
                        "formation_sha256": _sha(canonical_bytes(decisions))}
            and canonical_bytes(parse_json((output / "formation.json").read_bytes())) == canonical_bytes(decisions),
            "dividend_formation_readback_differs")
    accounts, evaluations = [], []
    decision_by_day = {pd.Timestamp(row["formation_date"]): row for row in decisions}
    for index, row in enumerate(matrix(definition)):
        path = output / f"account-{index:03}"
        book = {table: frame for table, frame, _ in read_ledgers(path, TABLES)}
        options = _account_options(definition, row)
        sessions = market.calendar[(market.calendar >= options["start"]) & (market.calendar <= options["end"])]
        require(pd.DatetimeIndex(book["daily_equity"].trade_date).equals(sessions), "dividend_account_dates_differ")
        audit = audit_cash_account(book, initial_cash=options["initial_cash"], execution_units=BOARD)
        included = [decision_by_day[day] for session in sessions
                    if (day := market.prior_session(session, options["delay"])) in decision_by_day]
        _verify_orders(book, market, options, targets[row["role"]], row["role"], sessions)
        _verify_distributions(book, market, sessions)
        summary = _account_summary(book, audit, sessions, included, mechanisms[row["role"]], row["role"])
        write_json(path / "audit.json", {**audit, "summary": summary}, compact=True)
        def stress_replay(fault):
            stressed = cash_account.replay(market, CoreSatelliteTargets(targets[row["role"]]),
                                           execution_fault=fault, **options)
            audit_cash_account(stressed, initial_cash=options["initial_cash"], execution_units=BOARD)
            return stressed["daily_equity"]
        observe_book(row, book, stress_replay)
        evaluations.append({**summary, **row, "initial_cash_cny": options["initial_cash"]})
        evidence = ["formation.json", f"{path.name}/audit.json",
                    *(f"{path.name}/{table}.parquet" for table in TABLES)]
        accounts.append({**row, "computation_id": _sha(canonical_bytes([receipt, execution, row])),
                         "evidence": evidence})
    return {"accounts": accounts, "audit_version": "dividend_core_satellite_v1",
            "evaluation": {"scope": "independent_engineering_two_etf", "accounts": evaluations,
                           "comparisons": _comparisons(evaluations, definition),
                           "qualification": {
                               "schema": QUALIFICATION_SCHEMA, "basis": "operator_frozen_raw_etf_inputs",
                               "production_adoption_certified": False, "live_opening_tradability_certified": False,
                               "source_sha256": definition["source_sha256"],
                               "limitations": ["historical_exploration", "opening_auction_depth_unobserved",
                                               "underlying_fund_cash_attribution_unverified"]}}}


def _verify_orders(book, market, options, targets, role, sessions):
    orders = book["orders"]
    require(len(orders) > 0, "dividend_missing_initial_trade")
    by_day = {day: dict(zip(frame.ts_code, frame.target_weight))
              for day, frame in targets.groupby(pd.to_datetime(targets.formation_date))}
    observed = book["targets"]
    require(not orders.duplicated(["trade_date", "ts_code"]).any()
            and orders.set_index("target_id").requested_quantity.equals(
                observed.set_index("target_id").requested_quantity), "dividend_duplicate_or_unmatched_orders")
    positions = book["positions"]
    previous = {}
    if len(positions):
        held = positions.loc[positions.position_before.gt(0), ["trade_date", "ts_code"]]
        for day, code in held.itertuples(index=False, name=None):
            previous.setdefault(day, set()).add(code)
    expected = []
    for day in sessions:
        formation = market.prior_session(day, options["delay"])
        if formation in by_day:
            expected.extend((day, formation, code, by_day[formation].get(code, 0.))
                            for code in (set(by_day[formation]) | previous.get(day, set())))
    require(set(expected) == set(observed[["trade_date", "formation", "ts_code", "target_weight"]]
                                 .itertuples(index=False, name=None)), "dividend_executed_targets_differ")
    for order in orders.itertuples():
        formation = market.prior_session(order.trade_date, options["delay"])
        require(formation == order.formation and formation in by_day and order.ts_code in CODES,
                "dividend_open_order_clock_differs")
        if role == "base" or by_day[formation].get(CORE) == 1. and order.ts_code == CORE:
            require(order.ts_code == CORE and order.requested_quantity >= 0 and order.fill_quantity >= 0,
                    "dividend_full_core_sale")
        quote = market.quote(order.trade_date, order.ts_code)
        quantity = order.fill_quantity
        if quantity:
            require(not market.execution_block(order.trade_date, order.ts_code, quote),
                    "dividend_fill_on_blocked_quote")
            expected_price = quote["open"] * (1 + np.sign(quantity) * .0005 * options["cost_multiple"])
            expected_fee = max(5., abs(quantity) * expected_price * .001 * options["cost_multiple"])
            require(np.isclose(expected_price, order.execution_price, rtol=0, atol=1e-10)
                    and np.isclose(expected_fee, order.fee_cny, rtol=0, atol=1e-8)
                    and order.dividend_tax_cny == 0, "dividend_etf_open_cost_differs")


def _verify_distributions(book, market, sessions):
    positions = book["positions"]
    closing = positions.set_index(["trade_date", "ts_code"]).position_after.to_dict() if len(positions) else {}
    actions = book["corporate_actions"]
    expected = {}
    pending = {}
    settlements = {day: 0. for day in sessions}
    for event in market.actions:
        code, event_id = event["ts_code"], event["event_id"]
        quantity = closing.get((event["record_date"], code), 0)
        ex, pay = event["ex_date"], event["pay_session"]
        if not quantity or ex not in settlements:
            continue
        amount = float((Decimal(int(quantity)) * Decimal(event["cash_per_share"]))
                       .quantize(Decimal(".01"), rounding=ROUND_HALF_UP))
        expected[(event_id, "ex_entitlement")] = (ex, code, quantity, amount)
        if pay in settlements:
            phase = "weekend_pay_open" if event["pay_date"] < pay else "pay_close"
            expected[(event_id, phase)] = (pay, code, quantity, amount)
            settlements[pay] += amount
        pending[event_id] = (ex, pay, amount)
    actual = {}
    for row in actions.itertuples():
        key = (row.event_id, row.phase)
        require(key not in actual, "dividend_duplicate_cash_right")
        actual[key] = (row.trade_date, row.ts_code, row.entitled_quantity, row.cash)
    require(actual == expected, "dividend_distribution_entitlement_differs")
    account = book["daily_equity"]
    ledger = book["accounting"]
    due = [sum(amount for ex, pay, amount in pending.values() if ex <= day < pay) for day in sessions]
    require(np.allclose(ledger.settlement_cashflow, list(settlements.values()), rtol=0, atol=1e-8)
            and np.allclose(account.receivable_cny, due, rtol=0, atol=1e-8), "dividend_cash_right_clock_differs")
