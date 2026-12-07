"""Advisory service result assembled before attestation. No standing service or extra accounts."""
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
import logging
import re

import pyarrow.parquet as pq

import pandas as pd

from quant_research.continuity.account_summary import account_pnl, trend_pnl
from quant_research.core.experiment import EvidenceError
from quant_research.core.lookahead_diagnostics import evaluate_diagnostics_2020, summarize_c1_to_c10
from .stress_native import (adverse_window, concentration, execution_samples, gaps, listed_daily, listed_pnl,
                           risk, sector_concentration)

_active = ContextVar("backtest_stress_reference", default=None)
logger = logging.getLogger(__name__)


def unavailable(reason):
    return {"status": "unavailable", "reason": reason}


def diagnostic_error(exc):
    logger.info("Advisory stress calculation unavailable", exc_info=True)
    return unavailable(f"{type(exc).__name__}: {str(exc)[:240]}")


def attempt(calculate):
    try:
        return calculate()
    except Exception as exc:
        return diagnostic_error(exc)


@contextmanager
def collect_reference(accounts):
    reference = Reference(accounts)
    token = _active.set(reference)
    try:
        yield reference
    finally:
        _active.reset(token)


def key(row):
    return row["role"], row["cohort"], row["scenario"]


def _years(name):
    return re.fullmatch(r"(?:cash_start_)?(20\d\d)", name)


class Reference:
    def __init__(self, accounts):
        normals = defaultdict(set)
        for role, cohort, scenario in map(key, accounts):
            if scenario == "normal":
                normals[role].add(cohort)
        self.main, self.sample = {}, {}
        for role, cohorts in normals.items():
            years = sorted(c for c in cohorts if _years(c))
            continuous = sorted(c for c in cohorts if "continuous" in c.lower())
            self.main[role] = (continuous or years[-1:] or sorted(cohorts))[0]
            self.sample[role] = years[-1] if years else self.main[role]
        self.metrics, self.calendars, self.profits, self.faults = {}, {}, {}, {}
        self.windows, self.sectors = {}, {}
        self.daily_2020 = {}
        self.count = len(accounts)

    def record(self, k, daily):
        def measure():
            result = risk(daily)
            if k[2] == "normal":
                self.windows[k] = attempt(lambda: adverse_window(daily))
            self.calendars[k] = pd.DatetimeIndex(daily.trade_date)
            if k[2] == "normal" and "continuous" in k[1].lower() and self.calendars[k][0] == pd.Timestamp("2020-01-02"):
                self.daily_2020[k] = daily.set_index(self.calendars[k])
            return result
        self.metrics[k] = attempt(measure)

    def observe(self, row, daily, pnl, full_replay):
        role, cohort, scenario = k = key(row)
        if cohort == self.main.get(role):
            self.record(k, daily)
            if scenario == "normal":
                self.profits[k] = attempt(lambda: concentration(daily, pnl()))
        if scenario == "normal" and cohort == self.sample.get(role):
            self.faults[k] = attempt(full_replay)

    def report(self, output, audit):
        try:
            report = self.finish(output, audit)
        except EvidenceError as exc:
            if exc.reason in ("asymmetric_data_adjudication", "wealth_identity", "fire_withdrawal_violation"):
                raise
            report = diagnostic_error(exc)
        except Exception as exc:
            report = diagnostic_error(exc)
        return {"schema": "qr-advisory-stress-v1", "purpose": "research_reference_only", **report}

    def finish(self, output, audit):
        aliases = {}
        blocked = {key(row): row.get("reason", "account unavailable") for row in audit["evaluation"].get("accounts", [])
                   if isinstance(row, dict) and row.get("status") == "unavailable" and all(x in row for x in ("role","cohort","scenario"))}
        for row in audit["accounts"]:
            role, cohort, scenario = k = key(row)
            if self.main.get(role) != cohort or k in self.metrics:
                continue
            if k in blocked:
                self.metrics[k] = unavailable(blocked[k])
                continue
            # Historical subprocesses expose verified native Parquet ledgers. Aliases reuse
            # the calculation only when the immutable computation identity matches.
            cache_key = (row["computation_id"], scenario == "normal")
            if cache_key not in aliases:
                result = attempt(lambda: self._persisted(output, row))
                if result is not None:
                    self.metrics[k] = result
                aliases[cache_key] = k
            else:
                for store in (self.metrics, self.calendars, self.profits, self.windows, self.daily_2020):
                    if aliases[cache_key] in store:
                        store[k] = store[aliases[cache_key]]
        roles = {}
        for role in sorted({r["role"] for r in audit["accounts"]}):
            if role not in self.main:
                roles[role] = unavailable("no normal account in approved matrix")
                continue
            cohort = self.main[role]
            k = role, cohort, "normal"
            normal = self.metrics[k]
            scenarios = {}
            for variant, measured in self.metrics.items():
                if variant[:2] != k[:2] or variant == k:
                    continue
                calendar = self.calendars.get(k)
                other = self.calendars.get(variant)
                if calendar is not None and other is not None and calendar.equals(other):
                    scenarios[variant[2]] = {"metrics": measured, "delta": gaps(measured, normal)}
                else:
                    scenarios[variant[2]] = measured if "reason" in measured else unavailable("normal calendar unavailable or differs")
            sample = role, self.sample[role], "normal"
            roles[role] = dict(cohort=cohort, normal=normal, verified_scenarios=scenarios,
                worst_realized_20_sessions=self.windows.get(k) or unavailable("normal daily returns unavailable"),
                sector_concentration=self.sectors.get(k) or unavailable("no frozen industry mapping for this account"),
                concentration=self.profits.get(k) or unavailable(blocked.get(k, "no reconciled instrument attribution")),
                execution_cohort=sample[1], execution=self.faults.get(sample) or unavailable(
                    blocked.get(sample, "runner does not expose native execution injection")))
        diagnostics = self._diagnostics(audit["evaluation"])
        return {"approved_accounts": self.count, **({"diagnostics_2020_by_role": diagnostics} if diagnostics else {}),
                "roles": roles, "attribution_unit": "traded_instrument_no_fund_lookthrough",
                "risk_basis": "all recorded sessions; 252 sessions/year; signed drawdown; native funding-adjusted returns",
                "sample_basis": "latest independent year if present; first/middle/last fill days; one buy per day; most frequent buy instrument",
                "concentration_basis": "account currency; yearly top positive net instrument PnL / sum of positive net instrument PnLs"}

    def _diagnostics(self, evaluation):
        reports = {}
        for (role, cohort, scenario), daily in self.daily_2020.items():
            for base in ("base:"+role, "base", "incumbent", "deployed"):
                if role == base or role.startswith("base:"):
                    continue
                other = self.daily_2020.get((base, cohort, scenario))
                if other is None or not daily.index.equals(other.index):
                    continue
                window = dict(start=str(daily.index[0].date()), end=str(daily.index[-1].date()), sessions=len(daily))
                inputs = dict(evaluation.get("diagnostic_inputs_by_role", {}).get(role, {}).get(base, {}))
                checks = {k: v for k, v in inputs.get("C3", {}).items() if k in ("cost_2x", "delay_1d")}
                for label in ("cost_2x", "delay_1d"):
                    left, right = (role, cohort, label), (base, cohort, label)
                    if all(k in self.calendars and self.calendars[k].equals(daily.index) for k in (left, right)):
                        checks[label] = dict(candidate=self.metrics[left], control=self.metrics[right])
                inputs["C3"] = dict(candidate_returns=daily.daily_return, incumbent_returns=other.daily_return, **checks)
                if "data_adjudications" in evaluation:
                    inputs["C10"] = dict(adjudications=evaluation["data_adjudications"],
                                         role_books=evaluation.get("role_books", ()))
                parent_role = (evaluation.get("parent_roles") or {}).get(role)
                parent = self.daily_2020.get((parent_role, cohort, scenario))
                if parent is not None and "gross_risk_exposure" in daily and "gross_risk_exposure" in parent:
                    inputs["C8"] = dict(candidate_returns=daily.daily_return, parent_returns=parent.daily_return,
                                        avg_exp_cand=daily.gross_risk_exposure.mean(skipna=False),
                                        avg_exp_parent=parent.gross_risk_exposure.mean(skipna=False))
                flags = evaluate_diagnostics_2020(inputs, **window)["flags"]
                concentration = self.profits.get((role, cohort, scenario)) or {}
                if "C2" in concentration:
                    sector = self.sectors.get((role, cohort, scenario)) or {}
                    flags["C2"] = {**concentration["C2"],
                                   **{k: sector[k] for k in ("top_sector_share", "sector_hhi") if k in sector}}
                reports.setdefault(role, {})[base] = summarize_c1_to_c10(flags, **window)
        return reports

    def _persisted(self, output, row):
        k = key(row)
        paths = {}
        for name in row["evidence"]:
            path = output / name
            if path.suffix == ".parquet":
                if not path.is_relative_to(output) or path.stem in paths:
                    raise ValueError("ambiguous or unsafe ledger path")
                paths[path.stem] = path
        if "daily_equity" not in paths:
            return unavailable("daily return ledger unavailable")
        def checked(name):
            path = paths[name]
            if path.resolve(strict=True) != path:
                raise ValueError("unsafe account ledger path")
            return path

        def read(name, columns):
            with pq.ParquetFile(checked(name)) as source:
                selected = [c for c in columns if c in source.schema_arrow.names]
                return source.read(columns=selected, use_threads=False).to_pandas()
        daily = read("daily_equity", ("trade_date", "daily_return", "nav_cny", "withdrawal_cny", "gross_risk_exposure"))
        self.record(k, daily)
        if row["scenario"] != "normal" or k not in self.calendars:
            return
        def attribute():
            if "positions" in paths:
                position = read("positions", ("trade_date", "ts_code", "pnl_contribution_cny", "market_value"))
                if "pnl_contribution_cny" in position and "nav_cny" in daily:
                    return concentration(daily, position)
                names = ("daily_account", "fills", "corporate_actions", "execution_contract")
                if all(name in paths for name in names):
                    tables = {name: pd.read_parquet(checked(name)) for name in names}
                    wide = trend_pnl({**tables, "positions": position})
                    pnl = wide.rename_axis(index="trade_date", columns="ts_code").stack().rename("pnl_contribution_cny").reset_index()
                    native = tables["daily_account"][["trade_date", "reported_nav"]].copy()
                    native["trade_date"] = pd.to_datetime(native.trade_date)
                    account = daily.assign(trade_date=pd.to_datetime(daily.trade_date)).merge(
                        native, on="trade_date", validate="1:1")
                    if len(account) != len(daily):
                        raise ValueError("trend valuation calendar differs")
                    return concentration(account.assign(nav_cny=account.reported_nav), pnl)
            names = ("holding_ledger", "order_ledger", "corporate_action_ledger")
            if "nav_cny" in daily and all(name in paths for name in names):
                initial = daily.nav_cny.iloc[0] / (1 + daily.daily_return.iloc[0])
                tables = {name: pd.read_parquet(checked(name)) for name in names}
                pnl = account_pnl({**tables, "daily_equity": daily}, initial_cash=initial)
                return concentration(daily, pnl)
            return unavailable("no supported instrument PnL ledger")
        self.profits[k] = attempt(attribute)


def observe_book(row, book, replay, *, owner=None, sector_inputs=None):
    active = _active.get()
    if active is None:
        return
    if owner is not None and row["role"] != owner:
        k = key(row)
        original = owner, k[1], k[2]
        if original in active.metrics or original in active.faults:
            for store in (active.metrics, active.calendars, active.profits, active.faults, active.windows, active.sectors,
                          active.daily_2020):
                if original in store:
                    store[k] = store[original]
            return
    def run():
        orders = book["orders"]
        fills = ((r.trade_date, r.ts_code, r.fill_quantity > 0)
                 for r in orders.loc[orders.fill_quantity.ne(0)].itertuples())
        return execution_samples(book["daily_equity"], fills, replay, diagnostic_error)
    active.observe(row, book["daily_equity"], lambda: book["positions"], run)
    if sector_inputs is not None and row["scenario"] == "normal" and row["cohort"] == active.main.get(row["role"]):
        active.sectors[key(row)] = attempt(lambda: sector_concentration(book["daily_equity"], book["positions"], *sector_inputs()))


def observe_listed(row, book, capital, replay):
    active = _active.get()
    if active is None or row["cohort"] not in (active.main.get(row["role"]), active.sample.get(row["role"])):
        return
    try:
        daily = listed_daily(book, capital)
    except Exception as exc:
        active.metrics[key(row)] = diagnostic_error(exc)
        return
    def run():
        fills = ((r["day"], r["instrument_id"], r["side"] == "buy") for r in book.fills)
        return execution_samples(daily, fills, lambda fault: listed_daily(replay(fault), capital), diagnostic_error)
    active.observe(row, daily, lambda: listed_pnl(book), run)


def observe_trend(row, book, replay):
    """Add native trend attribution and delayed-order fault probes to the advisory stress result."""
    active = _active.get()
    if active is None or row["cohort"] not in (active.main.get(row["role"]), active.sample.get(row["role"])):
        return
    daily = book["daily_equity"].copy()
    marks = book["daily_account"][["trade_date", "reported_nav"]].copy()
    daily["trade_date"] = pd.to_datetime(daily.trade_date)
    marks["trade_date"] = pd.to_datetime(marks.trade_date)
    daily = daily.merge(marks, on="trade_date", validate="1:1")
    daily["nav_cny"] = daily.reported_nav

    def pnl():
        wide = trend_pnl(book)
        return wide.rename_axis(index="trade_date", columns="ts_code").stack().rename(
            "pnl_contribution_cny").reset_index()

    def probes():
        fills = ((fill.trade_date, fill.ts_code, fill.fill_quantity > 0)
                 for fill in book["fills"].loc[book["fills"].fill_quantity.ne(0)].itertuples())
        return execution_samples(daily, fills, replay, diagnostic_error)

    # Each trend trial is one cohort, so the generic sampler would otherwise
    # repeat full fault replays for every annual cohort and the continuous book.
    # Keep risk and attribution everywhere; use the latest annual cash start for
    # the execution sensitivity sample.
    execution_probe = (probes if row["cohort"] == "cash_start_2026" else
                       lambda: unavailable("trend execution faults sampled on cash_start_2026"))
    active.observe(row, daily, pnl, execution_probe)

