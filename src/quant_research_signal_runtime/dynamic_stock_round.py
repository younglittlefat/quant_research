"""Read qr-stock-source-v1 monthly panels and form anonymous close-target grids."""

from collections import deque
from contextlib import contextmanager
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from .dynamic_stock_execution import ROW, pack_market


def iso(raw):
    return pd.Timestamp(raw).date().isoformat()


def select_weights(score, eligible, slots):
    values = score.where(eligible).dropna()
    if len(values) > slots:
        boundary = values.nlargest(slots).iloc[-1]
        top = values[values >= boundary]
        values = top if len(top) == slots else top[top > boundary]
    if values.empty:
        return {}
    return dict.fromkeys(values.index, 1.0 / slots)


def _actions(frame, symbols, days, delisted, ticker_starts):
    actions, issues = [], []
    first, last = days[0], days[-1]
    for symbol, day in delisted.items():
        issues.append(
            dict(
                event_id=symbol + "-delisting",
                ts_code=symbol,
                ex_date=day,
                error="unresolved_delisting_proceeds_mark_zero",
                exposure_basis="ownership_at_delisting",
                source_ref="directory.json",
            )
        )
    if frame.empty:
        return actions, issues
    # An archived later implementation cannot create a limitation before its announcement.
    frame = frame[frame.entity_id.isin(symbols) & (frame.known_at < last.replace("-", ""))]
    dated = frame.record_date.notna()
    frame = frame[~dated | frame.record_date.between(first.replace("-", ""), last.replace("-", ""))]
    for (symbol, record, ex), versions in frame.groupby(
        ["entity_id", "record_date", "ex_date"], dropna=False
    ):

        def date(v):
            return iso(v) if pd.notna(v) and v else None

        record, ex = date(record), date(ex)
        if record and (record < first or record > last):
            continue
        available = versions.loc[
            versions.known_at.map(date).map(lambda d: bool(d and record and d < record))
        ]
        terms = ("cash_div_tax", "stk_bo_rate", "stk_co_rate", "stk_div", "pay_date", "div_listdate")
        # A later ticker can carry backfilled copies of historical notices.
        if record:
            available = available.loc[
                available.source_code.map(ticker_starts).fillna("99999999") <= record.replace("-", "")
            ]
        evidence = available.copy()
        evidence[list(terms[:4])] = evidence[list(terms[:4])].fillna(0.0)
        distinct = evidence.drop_duplicates(subset=list(terms))
        ref = str(versions.iloc[0].source_ref)
        event_id = f"{symbol}-{record}-{ex}"
        if (
            record
            and ex
            and record < ex
            and len(distinct) == 1
            and not available.overlapping_implementation.any()
        ):
            r = distinct.iloc[0]
            ref = str(r.source_ref)

            def amount(key):
                return float(r[key]) if pd.notna(r[key]) else 0.0

            cash, bonus, conversion = map(amount, terms[:3])
            ratio = bonus + conversion
            pay = date(r.pay_date) if cash else ex
            unlock = date(r.div_listdate) if ratio else None
            if pay and (not ratio or unlock) and abs(amount("stk_div") - ratio) < 1e-8:
                session = next((d for d in days if d >= pay), pay)
                actions.append(
                    dict(
                        ts_code=symbol,
                        event_id=event_id,
                        record_date=record,
                        ex_date=ex,
                        pay_date=pay,
                        pay_session=session,
                        share_available_date=unlock,
                        cash_per_share=cash,
                        share_ratio=ratio,
                        taxable_bonus_per_share=bonus,
                        source_ref=ref,
                    )
                )
                continue
        issues.append(
            dict(
                event_id=event_id,
                ts_code=symbol,
                record_date=record,
                ex_date=ex,
                error="incomplete_or_conflicting_implemented_event",
                source_ref=ref,
            )
        )
    return actions, issues


_PANELS = ("price", "open", "high", "low", "close", "amount", "turnover_rate", "circ_mv")


def stock_functions(roles):
    from .dynamic_etf_round import registered_signals

    declarations = {}
    for name, rule in roles.items():
        if any(type(rule.get(k)) is not int or rule[k] <= 0 for k in ("lookback", "slots", "step")):
            raise ValueError("Invalid stock formation cadence, lookback or capacity")
        if "function" in rule:
            if (
                set(rule)
                - {
                    "function",
                    "source_sha256",
                    "step",
                    "lookback",
                    "slots",
                    "parameters",
                    "market_factor",
                    "changes_only",
                    "control",
                    "prior_basis",
                    "override_day",
                    "override_role",
                }
                or rule.get("market_factor") not in (None, "anonymous_equal_weight")
                or rule.get("prior_basis", "previous_target") != "previous_target"
                or any(type(rule[k]) is not bool for k in ("changes_only", "control") if k in rule)
            ):
                raise ValueError("Unsupported registered stock role specification")
            declarations[name] = rule
        elif (
            set(rule)
            - {"signal", "slots", "step", "lookback", "screen_limit_up", "override_role", "override_day"}
            or type(rule.get("screen_limit_up", False)) is not bool
            or rule["signal"] not in ("equal", "liquidity", "momentum")
        ):
            raise ValueError("Unknown stock role specification")
    return registered_signals({"signals": declarations}, load_verified_bytes=True)


def market_increment(previous, current, members):
    """A missing terminal mark invalidates the factor for that session."""
    from math import fsum

    r = np.log(current[members] / previous[members])
    return fsum(r) / len(r) if len(r) and np.isfinite(r).all() else np.nan


class SignalWindow:
    """One bounded, chronological ring shared by all declarations in a world."""

    def __init__(self, names, size, functions):
        from inspect import Parameter, signature

        self.columns = pd.Index(names)
        self.size = size
        self.count = 0
        self.fields = {}
        for name, fn in functions.items():
            args = signature(fn).parameters
            all_inputs = any(p.kind == Parameter.VAR_KEYWORD for p in args.values())
            self.fields[name] = [k for k in _PANELS if k in args or all_inputs]
        fields = {"price"}.union(*self.fields.values())
        self.values = {k: np.empty((size, len(names))) for k in fields}
        self.members = np.empty((size, len(names)), dtype=bool)
        self.factors = np.empty(size)
        self.days = np.empty(size, dtype="datetime64[D]")

    def append(self, day, frame):
        pos = self.count % self.size
        last = (pos - 1) % self.size
        listed = frame.listed.eq(True)
        price = (
            (frame.close * frame.adj_factor)
            .where(listed & frame.close.gt(0) & frame.adj_factor.gt(0))
            .to_numpy(float)
        )
        if self.count:
            # During a proven halt, carry the total-return mark. Unknown gaps stay missing.
            halt = (listed & frame.suspend_state.eq("full_day") & frame.close.isna()).to_numpy()
            price[halt] = self.values["price"][last, halt]
        self.factors[pos] = (
            market_increment(self.values["price"][last], price, self.members[last])
            if self.count
            else np.nan
        )
        self.values["price"][pos] = price
        for k, buf in self.values.items():
            if k != "price":
                buf[pos] = frame[k].where(listed).to_numpy(float)
        self.members[pos] = frame.eligible.eq(True)
        self.blocked = (frame.limit_state.eq("native") & frame.close.ge(frame.up_limit)).to_numpy()
        self.days[pos] = np.datetime64(day)
        self.count += 1

    def choose(self, role, rule, fn, prior, *, prefix=False):
        length = rule["lookback"] + 1
        if self.count < length:
            return {}
        rows = np.arange(self.count - length, self.count) % self.size
        mask = self.members[rows[-1]]
        keep = np.flatnonzero(mask | self.columns.isin(prior))
        dates, cols = pd.DatetimeIndex(self.days[rows]), self.columns[keep]
        args = {
            k: pd.DataFrame(self.values[k][np.ix_(rows, keep)], index=dates, columns=cols)
            for k in self.fields[role]
        }
        if rule.get("market_factor"):
            factors = self.factors[rows[1:]]
            if prefix:
                factors = [
                    market_increment(self.values["price"][a], self.values["price"][b], self.members[a])
                    for a, b in zip(rows, rows[1:])
                ]
                if not np.array_equal(factors, self.factors[rows[1:]], equal_nan=True):
                    raise ValueError("Physical prefix market factor differs")
            args["market_factor"] = pd.Series(factors, index=dates[1:])
        from inspect import Parameter, signature

        params = signature(fn).parameters
        options = dict(
            eligible=pd.Series(mask[keep], index=cols),
            buy_blocked_limit_up=pd.Series(self.blocked[keep], index=cols),
            control=rule.get("control", False),
            prior=prior,
        )
        if "slots" in params:
            options["slots"] = rule["slots"]
        for key, value in options.items():
            if key in params or any(p.kind == Parameter.VAR_KEYWORD for p in params.values()):
                args[key] = value
        selected = list(fn(**args, **rule.get("parameters", {})))
        allowed = self.columns[mask & (~self.blocked | self.columns.isin(prior))]
        if (
            len(selected) > rule["slots"]
            or len(set(selected)) != len(selected)
            or not set(selected) <= set(allowed)
        ):
            raise ValueError(f"Illegal stock seats for {role}")
        return dict.fromkeys(sorted(selected), 1.0 / rule["slots"])


class FractionalPassive:
    """Frictionless index in forward-adjusted units, rebalanced at the next open."""

    def __init__(self, names):
        self.units = pd.Series(0.0, index=names)
        self.cash = 1.0
        self.pending = None
        self.mark = self.units.copy()
        self.problem = None
        self.nav = 1.0

    def session(self, day, frame):
        if self.problem:
            return
        held = self.units.ne(0)
        aligned = frame.reindex(self.units.index)
        adj = aligned.adj_factor.where(aligned.adj_factor.gt(0))
        opening = aligned.open.where(aligned.open.gt(0)) * adj
        closing = aligned.close.where(aligned.close.gt(0)) * adj
        halt = aligned.suspend_state.eq("full_day") & aligned.listed.eq(True)
        opening = opening.mask(halt, self.mark)
        closing = closing.mask(halt, self.mark)
        if self.pending is not None:
            requested = self.units.index.isin(self.pending)
            if opening[held | (requested & ~halt)].isna().any():
                self.problem = day + ": missing opening mark"
                return
            capital = self.cash + (self.units[held] * opening[held]).sum()
            tradable = opening.gt(0) & ~halt
            locked_value = (self.units[held & halt] * opening[held & halt]).sum()
            desired = pd.Series(self.pending, dtype=float).reindex(self.units.index, fill_value=0) * capital
            desired = desired.where(tradable, 0.0)
            if desired.sum() > capital - locked_value and desired.sum() > 0:
                desired *= max(0.0, capital - locked_value) / desired.sum()
            self.units.loc[tradable] = desired[tradable] / opening[tradable]
            self.cash = capital - locked_value - desired.sum()
            self.pending = None
        held = self.units.ne(0)
        if closing[held].isna().any():
            self.problem = day + ": missing held closing mark"
            return
        self.nav = self.cash + (self.units[held] * closing[held]).sum()
        self.mark = closing


@dataclass(frozen=True)
class _VerifiedPacket:
    archive: ZipFile
    sha256: str
    size: int


@contextmanager
def verified_packet(path, reference):
    if isinstance(path, _VerifiedPacket):
        if reference != {"bytes": path.size, "sha256": path.sha256}:
            raise ValueError("Frozen stock source digest differs")
        yield path
        return
    with Path(path).open("rb") as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
        if {"sha256": digest.hexdigest(), "bytes": stream.tell()} != reference:
            raise ValueError("Frozen stock source digest differs")
        with ZipFile(stream) as archive:
            yield _VerifiedPacket(archive, reference["sha256"], reference["bytes"])


def prepare_cohort(
    packet,
    source_ref,
    output,
    *,
    start,
    end,
    roles,
    face_values,
    workers=1,
    world="normal",
    excluded_symbol=None,
    prefix_days=(),
    audit=None,
    theory=None,
    factor_trace=None,
):
    """Form on monthly slices, then pack the execution union for the native service."""
    functions = stock_functions(roles)
    if world not in ("normal", "prefix", "u6", "u7"):
        raise ValueError("Unsupported stock formation world")
    if not roles or not 1 <= workers <= 8:
        raise ValueError("Invalid stock formation inventory")
    with verified_packet(packet, source_ref) as verified:
        archive = verified.archive
        inventory = json.loads(archive.read("member_hashes.json"))

        def read(name):
            raw = archive.read(name)
            if inventory[name] != {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)}:
                raise ValueError(f"Frozen stock member differs: {name}")
            return raw

        if json.loads(read("metadata.json"))["schema"] != "qr-stock-source-v1":
            raise ValueError("Unsupported stock source")
        intervals = [r for r in json.loads(read("directory.json")) if r["identity_state"] == "reconciled"]
        directory = {r["entity_id"]: r for r in intervals}
        ticker_starts = {r["ticker"]: r.get("valid_from", r.get("listing", "")) for r in intervals}
        if excluded_symbol is not None and excluded_symbol not in directory:
            raise ValueError("Unknown excluded stock")
        names = [s for s in directory if s != excluded_symbol]
        if world == "u6":
            names.reverse()
        labels = [f"blind_{i}" for i in range(len(names))] if world == "u6" else names
        restore = dict(zip(labels, names))
        alias = dict(zip(names, labels))
        prior_seats = {r: frozenset() for r in roles}
        inspected = {r: [] for r in roles}
        offset = pd.Timedelta(days=863 if world == "u7" else 0)
        calendar = [
            iso(d)
            for d in pd.read_parquet(BytesIO(read("pool_width.parquet")), columns=["trade_date"]).trade_date
        ]
        dates = [d for d in calendar if start <= d <= end]
        if not dates or dates[0] != start or dates[-1] != end or calendar != sorted(set(calendar)):
            raise ValueError("Stock cohort calendar differs")
        begin = calendar.index(start)
        warm = max(20, max(role["lookback"] for role in roles.values()))
        months = sorted(
            {
                d[:7].replace("-", "")
                for d in calendar[
                    max(0, begin - warm - (20 if excluded_symbol else 0)) : calendar.index(end) + 1
                ]
            }
        )

        if excluded_symbol:
            # The changed cross-section changes the percentile boundary as well as the factor.
            from bisect import bisect_left

            with ZipFile(BytesIO(read("raw/prior_calendar.zip"))) as prior_archive:
                earlier = []
                for page in json.loads(prior_archive.read("pages.json")):
                    data = json.loads(prior_archive.read(page["member"]))["data"]
                    for values in data["items"]:
                        row = dict(zip(data["fields"], values, strict=True))
                        if row["exchange"] == "SSE":
                            earlier.append(iso(row["cal_date"]))
            full_calendar = sorted(earlier) + calendar
            calendar_positions = {d: i for i, d in enumerate(full_calendar)}
            listings = np.array(
                [
                    bisect_left(
                        full_calendar,
                        iso(directory[s]["listing"]) if directory[s].get("listing") else "9999-12-31",
                    )
                    for s in names
                ]
            )
            amounts = deque(maxlen=20)

        window = SignalWindow(labels, warm + 1, functions) if functions else None
        signal_columns = {
            "trade_date",
            "entity_id",
            "listed",
            "eligible",
            "close",
            "adj_factor",
            "median_amount20_cny",
        }
        if functions or any(r.get("screen_limit_up") for r in roles.values()):
            signal_columns.update(("limit_state", "up_limit", "suspend_state"))
        if functions:
            signal_columns.update(k for cols in window.fields.values() for k in cols if k != "price")
        if theory is not None:
            signal_columns.update(("open", "suspend_state"))
        if excluded_symbol:
            signal_columns.update(
                ("ordinary_share", "vol", "action_terms_known", "st_state", "suspend_state", "amount")
            )

        def days(columns, selected_months=months):
            for month in selected_months:
                from pyarrow.parquet import ParquetFile

                parquet = ParquetFile(BytesIO(read(f"market/{month}.parquet")))
                wanted = set(columns)
                if "limit_evidence" not in parquet.schema.names:
                    wanted.discard("limit_evidence")
                block = parquet.read(columns=sorted(wanted)).to_pandas()
                actual = [iso(d) for d in block.trade_date.unique() if iso(d) <= end]
                expected = [d for d in calendar if d[:7].replace("-", "") == month and d <= end]
                if sorted(actual) != expected:
                    raise ValueError("Monthly stock sessions differ from the source calendar")
                for raw, group in block.groupby("trade_date", sort=True):
                    day = iso(raw)
                    if day <= end:
                        yield day, group.set_index("entity_id", verify_integrity=True)

        factor_hash = sha256()
        indices = {
            r: FractionalPassive(names)
            for r in roles
            if theory is not None and roles[r].get("signal") == "equal"
        }
        momentum = any(r.get("signal") == "momentum" for r in roles.values())
        history = deque(maxlen=warm + 1)
        grids = {role: {} for role in roles}
        observed = []
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for day, frame in days(signal_columns):
                if excluded_symbol is not None:
                    frame = frame.reindex(names)
                    actual_amount = frame.amount.where(frame.listed.eq(True))
                    amounts.append(
                        actual_amount.mask(frame.suspend_state.eq("full_day"), 0.0).to_numpy(float)
                    )
                    qualified = (
                        frame.listed.eq(True)
                        & frame.ordinary_share.eq(True)
                        & frame.vol.gt(0)
                        & frame.close.gt(0)
                        & frame.amount.gt(0)
                        & frame.action_terms_known.eq(True)
                        & frame.st_state.eq(0)
                        & frame.suspend_state.isin(["no_event", "resumption"])
                        & (calendar_positions[day] - listings + 1 >= 100)
                    )
                    valid = np.array(amounts)
                    qualified &= (
                        (len(valid) == 20)
                        & np.isfinite(valid).all(axis=0)
                        & ((valid > 0).sum(axis=0) >= 18)
                    )
                    median = frame.median_amount20_cny
                    threshold = median[qualified].quantile(0.2)
                    frame["eligible"] = qualified & median.ge(max(20_000_000.0, threshold))
                    frame = frame.loc[frame.listed.notna()]
                if world == "u6":
                    frame = frame.iloc[::-1]
                if window:
                    window.append((pd.Timestamp(day) + offset).date(), frame.reindex(names))
                    if factor_trace is not None:
                        factor_hash.update(
                            window.factors[(window.count - 1) % window.size].astype("<f8").tobytes()
                        )
                if momentum:
                    close = (frame.close * frame.adj_factor).where(frame.listed).reindex(names)
                    history.append(close)
                if day < start:
                    continue
                i = len(observed)
                observed.append(day)
                for index in indices.values():
                    index.session(day, frame)

                def form(item):
                    role, cfg = item
                    if i % cfg["step"] or day == end:
                        return
                    if world == "prefix" and (prefix_days == "all" or day in prefix_days):
                        inspected[role].append(day)
                    if role in functions:
                        prior = prior_seats[role]
                        weights = window.choose(role, cfg, functions[role], prior, prefix=world == "prefix")
                        chosen = frozenset(weights)
                        if chosen != prior or not cfg.get("changes_only", False):
                            grids[role][day] = {restore[s]: w for s, w in weights.items()}
                        prior_seats[role] = chosen
                        return
                    score = frame.median_amount20_cny
                    eligible = frame.eligible
                    if cfg.get("screen_limit_up"):
                        blocked = frame.limit_state.eq("native") & frame.close.ge(frame.up_limit)
                        eligible = eligible & (~blocked | frame.index.isin(prior_seats[role]))
                    if cfg["signal"] == "equal":
                        weights = dict.fromkeys(frame.index[eligible], 1 / max(1, int(eligible.sum())))
                    else:
                        if cfg["signal"] == "momentum":
                            lag = cfg["lookback"]
                            score = close / history[-lag - 1] - 1 if len(history) > lag else close * np.nan
                        weights = select_weights(score, eligible, cfg["slots"])
                    grids[role][day] = weights
                    if cfg.get("screen_limit_up"):
                        prior_seats[role] = frozenset(weights)

                previous = prior_seats.copy()
                list(pool.map(form, roles.items()))
                for role, rule in roles.items():
                    if rule.get("override_day") == day:
                        peer = rule["override_role"]
                        if peer not in roles or i % rule["step"] or i % roles[peer]["step"] or day == end:
                            raise ValueError("LOO requires a shared formation event")
                        if peer in functions:
                            weights = dict.fromkeys(
                                (restore[s] for s in prior_seats[peer]), 1 / roles[peer]["slots"]
                            )
                        else:
                            weights = grids[peer][day].copy()
                        if role in functions or rule.get("screen_limit_up"):
                            blocked = frame.index[
                                frame.limit_state.eq("native") & frame.close.ge(frame.up_limit)
                            ]
                            held = (
                                {restore[s] for s in previous[role]}
                                if role in functions
                                else previous[role]
                            )
                            for s in set(blocked) - held:
                                weights.pop(s, None)
                        chosen = (
                            frozenset(alias[s] for s in weights)
                            if role in functions
                            else frozenset(weights)
                        )
                        grids[role].pop(day, None)
                        if chosen != previous[role] or not rule.get("changes_only", False):
                            grids[role][day] = weights
                        prior_seats[role] = chosen
                for role, index in indices.items():
                    index.pending = grids[role].get(day)
        if theory is not None:
            years = (pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25
            for role, index in indices.items():
                theory[role] = dict(
                    total_return=None if index.problem else index.nav - 1,
                    calendar_cagr=None if index.problem or not years else index.nav ** (1 / years) - 1,
                    limitation=index.problem,
                )
        if factor_trace is not None and window is not None:
            factor_trace.update(sha256=factor_hash.hexdigest(), sessions=window.count)
        if audit is not None:
            audit.update(inspected)
        if observed != dates:
            raise ValueError("Monthly stock members do not cover the funded calendar")
        if output is None:
            return None, grids, dates
        symbols = sorted({s for g in grids.values() for weights in g.values() for s in weights})
        if not symbols:
            symbols = names[:1]  # cash-only calendar carrier
        if world == "u6":
            symbols.reverse()
        instruments = []
        for s in symbols:
            record = directory[s]
            lot = record["board"]
            if lot not in ("star", "main", "chinext") or (record["lot_min"], record["lot_step"]) != (
                (200, 1) if lot == "star" else (100, 100)
            ):
                raise ValueError(f"Unknown board lot rule for {s}")
            # Exchange comes from the frozen directory ticker, before anonymization.
            exchange = {"SH": "SSE", "SZ": "SZSE"}[record["ticker"].split(".")[-1]]
            face = face_values.get(s)
            if (
                exchange == "SSE"
                and start < "2015-08-01"
                and record.get("listing", "") < "20150801"
                and not face
            ):
                raise ValueError(f"Frozen nominal share value required for {s}")
            instruments.append(
                dict(
                    ledger_id=int.from_bytes(sha256(s.encode()).digest()[:8], "big"),
                    exchange=exchange,
                    face_value=face or 1.0,
                    board_lot_rule="star" if lot == "star" else "main",
                )
            )
        delisted = {
            s: iso(directory[s]["delisting_exclusive"])
            for s in symbols
            if directory[s]["delisting_exclusive"]
        }
        events, issues = _actions(
            pd.read_parquet(BytesIO(read("implemented_dividends.parquet"))),
            symbols,
            dates,
            delisted,
            ticker_starts,
        )
        # Use a disk-backed execution matrix to permit a full-market passive at bounded heap size.
        from tempfile import TemporaryDirectory

        with TemporaryDirectory(dir=Path(output).parent) as scratch:
            matrix = np.memmap(
                Path(scratch) / "quotes.bin", mode="w+", dtype=ROW, shape=(len(dates), len(symbols))
            )
            prior = deque(maxlen=20)
            evidence = {}
            try:
                execution_months = sorted(
                    {d[:7].replace("-", "") for d in calendar[max(0, begin - 20) : calendar.index(end) + 1]}
                )
                for day, frame in days(
                    {
                        "trade_date",
                        "entity_id",
                        "listed",
                        "open",
                        "high",
                        "low",
                        "close",
                        "pre_close",
                        "vol",
                        "amount",
                        "up_limit",
                        "down_limit",
                        "limit_state",
                        "suspend_state",
                        "limit_evidence",
                    },
                    selected_months=execution_months,
                ):
                    f = frame.reindex(symbols)
                    amount = (1000 * f.amount).where(f.listed.eq(True))
                    amount = amount.mask(f.suspend_state.eq("full_day"), 0.0)
                    if day >= start:
                        row = matrix[dates.index(day)]
                        for key in ("open", "high", "low", "close", "pre_close", "up_limit", "down_limit"):
                            row[key] = f[key].where(f.listed.eq(True)).to_numpy(float)
                        row["volume"] = f.vol.to_numpy(float) * 100
                        row["adv20"] = np.mean(prior, axis=0) if len(prior) == 20 else np.nan
                        state = f.limit_state.map({"unrestricted": 2, "native": 1, "missing": 0})
                        if (f.limit_state.notna() & state.isna()).any():
                            raise ValueError("Unsupported source limit state")
                        state = state.where(f.listed.eq(True), 0)
                        row["limit_status"] = state.fillna(0)
                        for symbol in f.index[state.eq(2)]:
                            reason = f.at[symbol, "limit_evidence"]
                            if reason not in ("ipo_first_five", "winddown_first"):
                                raise ValueError("Unsubstantiated unlimited stock session")
                            evidence.setdefault(symbol, {})[day] = reason
                        row["halt_status"] = np.where(
                            f.suspend_state.eq("full_day"),
                            2,
                            np.where(
                                f.suspend_state.isin(["no_event", "resumption"]),
                                0,
                                np.where(f.suspend_state.isin(["timed_halt", "timed_resumption"]), 1, 3),
                            ),
                        )
                    prior.append(amount.to_numpy(float))
                if world in ("u6", "u7"):
                    # Carry entity-bound ledger order, lot sizes and exchange with each renamed column.
                    aliases = dict(zip(names, labels))

                    def project_date(d):
                        return iso(pd.Timestamp(d) + offset) if d else d

                    for event in [*events, *issues]:
                        event["ts_code"] = aliases[event["ts_code"]]
                        for field in (
                            "record_date",
                            "ex_date",
                            "pay_date",
                            "pay_session",
                            "share_available_date",
                        ):
                            if field in event:
                                event[field] = project_date(event[field])
                    delisted = {aliases[s]: project_date(d) for s, d in delisted.items()}
                    evidence = {
                        aliases[s]: {project_date(d): v for d, v in rows.items()}
                        for s, rows in evidence.items()
                    }
                    symbols = [aliases[s] for s in symbols]
                    dates = [project_date(d) for d in dates]
                    grids = {
                        r: {
                            project_date(d): {aliases[s]: w for s, w in weights.items()}
                            for d, weights in grid.items()
                        }
                        for r, grid in grids.items()
                    }
                reference = pack_market(
                    output,
                    sessions=dates,
                    codes=symbols,
                    instruments=instruments,
                    read_shard=lambda a, b: matrix[:, a:b],
                    source_ref=source_ref,
                    actions=events,
                    action_issues=issues,
                    delisted=delisted,
                    unlimited_evidence=evidence,
                )
            finally:
                matrix._mmap.close()
        return reference, grids, dates
