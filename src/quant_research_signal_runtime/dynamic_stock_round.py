"""Read qr-stock-source-v1 monthly panels and form anonymous close-target grids."""

from collections import OrderedDict, deque
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from threading import RLock
import os
from datetime import date
from functools import cached_property, wraps
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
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


def _declared_day(value):
    if not isinstance(value, str):
        raise ValueError("Missing adjudication date")
    return date.fromisoformat(value).isoformat()


def _adjudicated_event(entry):
    status, effect = entry["adjudication_status"], entry["account_effect"]
    record, ex, known = (
        _declared_day(entry[k]) if entry[k] is not None else None for k in ("record_date", "ex_date", "known_at")
    )
    symbol = entry["entity_id"]
    event = dict(ts_code=symbol, record_date=record, ex_date=ex,
                 event_id=f"{symbol}-{record}-{ex}", source_ref=entry["source_ref"])
    if (status, effect) == ("void_duplicate", "suppress_source_rows"):
        return None
    if (status, effect) == ("unresolved", "block_if_exposed"):
        return known, dict(event, error="unresolved_adjudicated_corporate_action")
    if status != "resolved" or not known or not record or not known < record:
        raise ValueError("Invalid action adjudication status or PIT")
    if effect == "credit_existing_share_transfer_once" and entry.get("action_type") == "existing_share_transfer":
        return known, dict(event, error="unsupported_existing_share_transfer_if_exposed")
    cash, bonus, conversion = (float(entry[k]) for k in ("cash_per_share", "stk_bo_rate", "stk_co_rate"))
    if not all(np.isfinite(x) and x >= 0 for x in (cash, bonus, conversion)):
        raise ValueError("Invalid adjudicated entitlement")
    if effect == "no_holder_entitlement" and cash == bonus == conversion == 0:
        return None
    ratio = bonus + conversion
    pay = _declared_day(entry["pay_date"]) if cash else ex
    unlock = _declared_day(entry["share_available_date"]) if entry["share_available_date"] is not None else None
    if effect != "replace_source_rows_once" or not ex or not record < ex or not pay or (ratio and not unlock):
        raise ValueError("Invalid adjudicated action terms")
    return known, dict(event, cash_per_share=cash, taxable_bonus_per_share=bonus, share_ratio=ratio,
                       pay_date=pay, share_available_date=unlock)


def _actions(frame, symbols, days, delisted, ticker_starts, adjudications=()):
    actions, issues = [], []
    first, last = days[0], days[-1]
    codes = set(symbols)
    for item in adjudications:
        if item is None:
            continue
        known, event = item
        if (event["ts_code"] not in codes or (event["record_date"] and not first <= event["record_date"] <= last)
                or (known and known >= last and "error" not in event)):
            continue
        if "error" in event:
            issues.append(event.copy())
        else:
            pay = event["pay_date"]
            actions.append(dict(event, pay_session=next((d for d in days if d >= pay), pay)))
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
                    "listing_sessions",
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
            - {"signal", "slots", "step", "lookback", "screen_limit_up", "override_role", "override_day", "listing_sessions"}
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


def close_buy_blocked(frame):
    native = frame.limit_state.eq("native") & np.isfinite(frame.up_limit) & frame.close.lt(frame.up_limit)
    evidence = frame.get("limit_evidence")
    exempt = frame.limit_state.eq("unrestricted")
    exempt &= evidence.isin(["ipo_first_five", "winddown_first"]) if evidence is not None else False
    return ~(np.isfinite(frame.close) & frame.close.gt(0) & (native | exempt))


class _FloatSignalPanel(pd.DataFrame):
    """Vectorized column median for strict float64 windows in frozen R95 declarations."""
    @property
    def _constructor(self):
        return _FloatSignalPanel

    def median(self, axis=0, skipna=True, numeric_only=False, **kwargs):
        values = self.to_numpy(copy=False)
        if axis in (0, "index") and skipna is False and not kwargs and values.dtype == np.float64 and len(self):
            return pd.Series(np.median(values, axis=0), index=self.columns)
        return super().median(axis=axis, skipna=skipna, numeric_only=numeric_only, **kwargs)


class SignalWindow:
    """One bounded, chronological ring shared by all declarations in a world."""

    def __init__(self, names, size, functions):
        from inspect import Parameter, signature

        self.columns = pd.Index(names)
        self.size = size
        self.count = 0
        self.fields = {}
        self.options = {}
        for name, fn in functions.items():
            args = signature(fn).parameters
            all_inputs = any(p.kind == Parameter.VAR_KEYWORD for p in args.values())
            self.options[name] = {k for k in ("eligible", "buy_blocked_limit_up", "control", "prior", "slots")
                                  if k in args or (all_inputs and k != "slots")}
            self.fields[name] = [k for k in _PANELS if k in args or all_inputs]
        fields = {"price"}.union(*self.fields.values())
        self.values = {k: np.empty((size, len(names))) for k in fields}
        self.members = np.empty((size, len(names)), dtype=bool)
        self.factors = np.empty(size)
        self.days = np.empty(size, dtype="datetime64[D]")

    def append(self, day, frame):
        pos = self.count % self.size
        last = (pos - 1) % self.size
        listed = frame.listed.eq(True).to_numpy(bool)
        close = frame.close.to_numpy(float)
        adjustment = frame.adj_factor.to_numpy(float)
        price = close * adjustment
        price[~(listed & (close > 0) & (adjustment > 0))] = np.nan
        if self.count:
            halt = listed & frame.suspend_state.eq("full_day").to_numpy() & np.isnan(close)
            price[halt] = self.values["price"][last, halt]
        self.factors[pos] = (
            market_increment(self.values["price"][last], price, self.members[last])
            if self.count
            else np.nan
        )
        self.values["price"][pos] = price
        for k, buf in self.values.items():
            if k != "price":
                buf[pos] = frame[k].to_numpy(float)
                buf[pos, ~listed] = np.nan
        self.members[pos] = frame.eligible.eq(True)
        self.blocked = close_buy_blocked(frame).to_numpy()
        self.days[pos] = np.datetime64(day)
        self.count += 1

    def physical_prefix(self, cutoff, functions):
        """Load just the last warm+1 physically observed sessions in date order."""
        length = min(self.count, self.size)
        rows = np.arange(self.count - length, self.count) % self.size
        window = SignalWindow(self.columns, length, functions)
        window.count = length
        window.days[:] = self.days[rows]
        if window.days[-1] != np.datetime64(cutoff) or np.any(window.days > np.datetime64(cutoff)):
            raise ValueError("Future session in physical prefix")
        for field, values in self.values.items():
            np.take(values, rows, axis=0, out=window.values[field])
        window.members[:] = self.members[rows]
        window.factors[:] = self.factors[rows]
        window.blocked = self.blocked.copy()
        return window

    def choose(self, role, rule, fn, prior, *, prefix=False):
        length = rule["lookback"] + 1
        if self.count < length:
            return {}
        rows = np.arange(self.count - length, self.count) % self.size
        mask = self.members[rows[-1]]
        keep = np.flatnonzero(mask | self.columns.isin(prior))
        dates, cols = pd.DatetimeIndex(self.days[rows]), self.columns[keep]
        # Other registered callables retain vanilla pandas containers. This frozen
        # module uses strict column medians on plain double-precision panels.
        panel = (_FloatSignalPanel if rule.get("source_sha256") ==
                 "e309d1acc9e74421dfadcb9aeac41fa02cba052501cfe936425ef8b2ea03aa40" else pd.DataFrame)
        args = {
            k: panel(self.values[k][np.ix_(rows, keep)], index=dates, columns=cols)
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
        options = dict(
            eligible=pd.Series(mask[keep], index=cols),
            buy_blocked_limit_up=pd.Series(self.blocked[keep], index=cols),
            control=rule.get("control", False),
            prior=prior,
        )
        if "slots" in self.options[role]:
            options["slots"] = rule["slots"]
        for key, value in options.items():
            if key in self.options[role]:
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


def _opens_during_event(kind, timing):
    """Intervals are half-open. An unreadable event cannot establish an open."""
    if kind == "R":
        return not timing
    if kind != "S" or not isinstance(timing, str) or not timing.strip():
        return False
    clock = r"(?:[01]\d|2[0-3]):[0-5]\d"
    for part in timing.split(","):
        interval = re.fullmatch(f"({clock})\\s*-\\s*({clock})", part.strip())
        if not interval:
            return False
        start, end = interval.groups()
        if start >= end or start <= "09:30" < end:
            return False
    return True


def _opening_events(day, read, entities):
    compact = day.replace("-", "")
    events = {}
    with ZipFile(BytesIO(read(f"raw/days/{compact}.zip"))) as archive:
        for page in json.loads(archive.read("pages.json")):
            if page["api"] != "suspend_d":
                continue
            data = json.loads(archive.read(page["member"]))["data"]
            for values in data["items"]:
                row = dict(zip(data["fields"], values, strict=True))
                if row["trade_date"] != compact:
                    raise ValueError("Suspension event date differs from its source session")
                symbol = entities.get(row["ts_code"])
                events.setdefault(symbol, []).append(_opens_during_event(row["suspend_type"], row["suspend_timing"]))
    return events


def _opening_status(states, day, read, entities, events_for=None):
    status = states.map({"no_event": 0, "resumption": 0, "full_day": 2}).astype(float).fillna(3).astype("uint8")
    timed = set(states.index[states.isin(["timed_halt", "timed_resumption"])])
    if timed:
        events = _opening_events(day, read, entities) if events_for is None else events_for(day, entities)
        for symbol, open_events in events.items():
            if symbol in timed:
                status.at[symbol] = 0 if all(open_events) else 1
    return status


class FractionalPassive:
    """Frictionless index in forward-adjusted units, rebalanced at the next open."""

    def __init__(self, names):
        self.units = pd.Series(0.0, index=names)
        self.cash = 1.0
        self.pending = None
        self.formation_blocked = ()
        self.mark = pd.Series(np.nan, index=names)
        self.delisting_marks = []
        self.problem = None
        self.nav = 1.0

    def session(self, day, frame, opening_status, delistings=()):
        if self.problem:
            return
        for symbol in delistings:
            if self.units.at[symbol] != 0:
                self.delisting_marks.append((day, symbol))
                self.units.at[symbol] = 0.0
        held = self.units.ne(0)
        aligned = frame if frame.index.equals(self.units.index) else frame.reindex(self.units.index)
        adj = aligned.adj_factor.where(aligned.adj_factor.gt(0))
        opening = aligned.open.where(aligned.open.gt(0)) * adj
        closing = aligned.close.where(aligned.close.gt(0)) * adj
        halt = aligned.suspend_state.eq("full_day") & aligned.listed.eq(True)
        tradable = opening_status.reindex(aligned.index).eq(0)
        if delistings:
            tradable.loc[list(delistings)] = False
        # Units already include rights. A locked stock's daily open may be its afternoon print.
        reference = self.mark
        if "pre_close" in aligned:
            reference = (aligned.pre_close.where(aligned.pre_close.gt(0)) * adj).fillna(self.mark)
        opening = opening.where(tradable, reference.where(aligned.listed.eq(True)))
        closing = closing.mask(halt, reference)
        if self.pending is not None:
            requested = self.units.index.isin(self.pending)
            if opening[held | (requested & tradable)].isna().any():
                self.problem = day + ": missing opening mark"
                return
            capital = self.cash + (self.units[held] * opening[held]).sum()
            desired = pd.Series(self.pending, dtype=float).reindex(self.units.index, fill_value=0) * capital
            current = (self.units * opening).where(held, 0.0)
            active = opening.gt(0) & tradable
            band = aligned.limit_state.eq("native") & aligned.up_limit.gt(0) & aligned.down_limit.gt(0)
            exempt = aligned.limit_state.eq("unrestricted") & aligned.get(
                "limit_evidence", pd.Series(index=aligned.index, dtype=object)
            ).isin(["ipo_first_five", "winddown_first"])
            buy = active & (exempt | (band & aligned.open.lt(aligned.up_limit)))
            sell = active & (exempt | (band & aligned.open.gt(aligned.down_limit)))
            additions = (desired - current).clip(lower=0).where(buy & ~aligned.index.isin(self.formation_blocked), 0)
            sales = (current - desired).clip(lower=0).where(sell, 0)
            available = self.cash + sales.sum()
            if additions.sum() > available and additions.sum() > 0:
                additions *= max(0.0, available) / additions.sum()
            self.units += ((additions - sales) / opening).fillna(0.0)
            self.units.loc[sales.gt(0) & desired.eq(0)] = 0.0
            self.cash = available - additions.sum()
            self.pending = None
        held = self.units.ne(0)
        if closing[held].isna().any():
            self.problem = day + ": missing held closing mark"
            return
        self.nav = self.cash + (self.units[held] * closing[held]).sum()
        self.mark = closing


class _VerifiedPacket:
    def __init__(self, archive, reference, scratch, action_adjudications, halt_adjudications):
        self.archive = archive
        self.sha256 = reference["sha256"]
        self.size = reference["bytes"]
        self.inventory = json.loads(archive.read("member_hashes.json"))
        self.scratch = Path(scratch)
        self.month_offsets = {}
        self.frames = OrderedDict()
        self.aligned_frames = OrderedDict()
        self.open_events = {}
        self.action_entries = []
        self.halts = {}
        if json.loads(self.read("metadata.json"))["schema"] != "qr-stock-source-v1":
            raise ValueError("Unsupported stock source")
        if action_adjudications is not None:
            self.load_actions(action_adjudications)
        if halt_adjudications is not None:
            self.load_halts(halt_adjudications)

    def read(self, name):
        raw = self.archive.read(name)
        if self.inventory[name] != {"sha256": sha256(raw).hexdigest(), "bytes": len(raw)}:
            raise ValueError(f"Frozen stock member differs: {name}")
        return raw

    @cached_property
    def intervals(self):
        return [r for r in json.loads(self.read("directory.json")) if r["identity_state"] == "reconciled"]

    @cached_property
    def calendar(self):
        frame = pd.read_parquet(BytesIO(self.read("pool_width.parquet")), columns=["trade_date"])
        return [iso(d) for d in frame.trade_date]

    @cached_property
    def prior_calendar(self):
        earlier = []
        with ZipFile(BytesIO(self.read("raw/prior_calendar.zip"))) as archive:
            for page in json.loads(archive.read("pages.json")):
                data = json.loads(archive.read(page["member"]))["data"]
                for values in data["items"]:
                    row = dict(zip(data["fields"], values, strict=True))
                    if row["exchange"] == "SSE":
                        earlier.append(iso(row["cal_date"]))
        return sorted(earlier) + self.calendar

    @cached_property
    def dividends(self):
        return pd.read_parquet(BytesIO(self.read("implemented_dividends.parquet"))).reset_index(drop=True)

    @cached_property
    def ticker_entities(self):
        return {r["ticker"]:r["entity_id"] for r in self.intervals}

    def opening_events(self, day, entities):
        if day not in self.open_events:
            self.open_events[day] = _opening_events(day, self.read, self.ticker_entities)
        return self.open_events[day]

    def load_actions(self, pack):
        member = "implemented_dividends.parquet"
        if (pack["schema"] != "qr-stock-action-adjudications-v1" or pack["source_sha256"] != self.sha256
                or pack["source_member"] != member or pack["source_member_sha256"] != self.inventory[member]["sha256"]):
            raise ValueError("Action adjudication source differs")
        fields = ["entity_id", "record_date", "ex_date"]
        groups = {} if self.dividends.empty else self.dividends.groupby(fields, dropna=False).indices
        by_key = {tuple(None if pd.isna(v) else v for v in key): list(rows) for key, rows in groups.items()}
        suppressed = []
        for entry in pack["action_adjudications"]:
            key = tuple(entry["source_key"][k] for k in fields)
            indices = sorted(row["row_index"] for row in entry["source_rows"])
            if (not indices or any(type(i) is not int for i in indices)
                    or key[0] != entry["entity_id"] or by_key.pop(key, None) != indices):
                raise ValueError("Action adjudication source rows differ")
            suppressed.extend(indices)
            self.action_entries.append(_adjudicated_event(entry))
        self.dividends = self.dividends.drop(index=suppressed)

    def load_halts(self, pack):
        if pack["schema"] != "qr-stock-halt-adjudications-v1" or pack["source_sha256"] != self.sha256:
            raise ValueError("Halt adjudication source differs")
        for entry in [*pack.get("halt_intervals", []), *pack.get("halt_adjudications", [])]:
            if entry["adjudication_status"] != "resolved" or entry["proven_full_session_halt"] is not True:
                continue
            start, end = ((entry["trade_date"],) * 2 if "trade_date" in entry
                          else (entry["start_date"], entry["end_date"]))
            start, end = _declared_day(start), _declared_day(end)
            if not _declared_day(entry["known_at"]) <= start <= end:
                raise ValueError("Halt adjudication PIT or interval differs")
            for day in self.calendar:
                if start <= day <= end:
                    self.halts.setdefault(day, set()).add(entry["entity_id"])

    def month(self, month):
        # One verified Parquet decode and one date partition per packet. Evicted
        # pandas frames reload from the private Arrow file, even across cohorts.
        import pyarrow as pa
        import pyarrow.parquet as pq
        path = self.scratch / (month + ".arrow")
        if month not in self.month_offsets:
            columns = set(_PANELS) | {
                "entity_id", "trade_date", "listed", "eligible", "adj_factor", "median_amount20_cny",
                "limit_state", "up_limit", "down_limit", "limit_evidence", "suspend_state", "pre_close",
                "ordinary_share", "vol", "action_terms_known", "st_state",
            }
            parquet = pq.ParquetFile(BytesIO(self.read(f"market/{month}.parquet")))
            table = parquet.read(columns=sorted(columns.intersection(parquet.schema.names)), use_threads=False)
            if not table["trade_date"].to_pandas().is_monotonic_increasing:
                table = table.sort_by([("trade_date", "ascending")])
            sizes = table["trade_date"].to_pandas().value_counts(sort=False).sort_index()
            offsets = {}
            pos = 0
            for raw, size in sizes.items():
                offsets[iso(raw)] = (pos, int(size))
                pos += int(size)
            expected = [d for d in self.calendar if d[:7].replace("-", "") == month]
            if list(offsets) != expected:
                raise ValueError("Monthly stock sessions differ from the source calendar")
            with pa.OSFile(str(path), "wb") as out, pa.ipc.new_file(out, table.schema) as writer:
                writer.write_table(table)
            self.month_offsets[month] = offsets
        return path, self.month_offsets[month]

    def aligned_month(self, month, names, scope):
        """Encode the reconciled projection once. The monthly IPC numeric columns are mmap-backed."""
        import pyarrow as pa
        cache_key = (month, *scope)
        if cache_key in self.aligned_frames:
            self.aligned_frames.move_to_end(cache_key)
            return self.aligned_frames[cache_key]
        key = ("aligned", *scope)
        with self.lock:
            index = self.pools.setdefault(key, {})
            if month not in index:
                days = [d for d in self.calendar if d[:7].replace("-", "") == month]
                path = self.scratch / f"aligned-{list(self.pools).index(key)}-{month}.arrow"
                batches = []
                for _, raw in self.days([month], days[0], days[-1]):
                    batches.append(raw.drop(columns="trade_date", errors="ignore").reindex(names).reset_index(drop=True))
                frame = pd.concat(batches, ignore_index=True)
                for field in ("suspend_state", "limit_state", "limit_evidence"):
                    if field in frame:
                        frame[field] = frame[field].astype("category")
                table = pa.Table.from_pandas(frame, preserve_index=False)
                with pa.OSFile(str(path), "wb") as out, pa.ipc.new_file(out, table.schema) as writer:
                    writer.write_table(table)
                index[month] = path, days
            path, days = index[month]
        with pa.memory_map(str(path), "r") as source:
            frame = pa.ipc.open_file(source).read_all().to_pandas(split_blocks=True, use_threads=False)
        self.aligned_frames[cache_key] = frame, days
        if len(self.aligned_frames) > 2:
            self.aligned_frames.popitem(last=False)
        return frame, days

    def aligned_days(self, months, first, last, names, scope):
        for month in months:
            if not first[:7].replace("-", "") <= month <= last[:7].replace("-", ""):
                continue
            frame, days = self.aligned_month(month, names, scope)
            for i, day in enumerate(days):
                if first <= day <= last:
                    row = frame.iloc[i * len(names):(i + 1) * len(names)]
                    row.index = names
                    yield day, row

    def rebuilt_month(self, month, names, maturity, listings, calendar_positions, key):
        """Compute each trailing window in calendar order on the projected entity axis."""
        with self.lock:
            index = self.pools.setdefault(key, {})
            if month not in index:
                first = next(i for i, d in enumerate(self.calendar) if d[:7].replace("-", "") == month)
                days = [d for d in self.calendar[first:] if d[:7].replace("-", "") == month]
                history = self.calendar[max(0, first - 19):first] + days
                months = sorted({d[:7].replace("-", "") for d in history})
                amounts = np.empty((len(history), len(names)))
                qualified = np.empty((len(days), len(names)), dtype=bool)
                for i, (day, source) in enumerate(self.aligned_days(months, history[0], days[-1], names, key[:2])):
                    frame = source
                    listed = frame.listed.eq(True).to_numpy()
                    amounts[i] = np.where(frame.suspend_state.eq("full_day"), 0.,
                                          np.where(listed, frame.amount.to_numpy(float) * 1000, np.nan))
                    if day >= days[0]:
                        qualified[i + len(days) - len(history)] = (
                            listed & frame.ordinary_share.eq(True) & frame.vol.gt(0)
                            & frame.close.gt(0) & frame.amount.gt(0) & frame.action_terms_known.eq(True)
                            & frame.st_state.eq(0) & frame.suspend_state.isin(["no_event", "resumption"])
                            & (calendar_positions[day] - listings + 1 >= maturity)
                        )
                fields = np.dtype([("median", "<f8"), ("eligible", "?")])
                path = self.scratch / f"pool-{list(self.pools).index(key)}-{month}.npy"
                result = np.lib.format.open_memmap(path, mode="w+", dtype=fields, shape=qualified.shape)
                offset = len(history) - len(days)
                windows = np.lib.stride_tricks.sliding_window_view(amounts, 20, axis=0) if len(history) >= 20 else ()
                for i, day in enumerate(days):
                    stop = offset + i + 1
                    window = amounts[:stop].T if stop < 20 else windows[stop - 20]
                    median = np.median(window, axis=1)
                    valid = qualified[i] & (stop >= 20) & np.isfinite(window).all(1) & ((window > 0).sum(1) >= 18)
                    threshold = max(20_000_000., np.quantile(median[valid], .2)) if valid.any() else 20_000_000.
                    result[i]["median"] = median
                    result[i]["eligible"] = valid & (median >= threshold)
                del result
                index[month] = path, {d: i for i, d in enumerate(days)}
            path, positions = index[month]
        return np.load(path, mmap_mode="r"), positions

    def days(self, months, first, last):
        import pyarrow as pa
        for month in months:
            with self.lock:
                path, offsets = self.month(month)
            with pa.memory_map(str(path), "r") as source:
                table = None
                for day, (offset, size) in offsets.items():
                    if not first <= day <= last:
                        continue
                    frame = self.frames.pop(day, None)
                    if frame is None:
                        if table is None:
                            table = pa.ipc.open_file(source).read_all()
                        frame = table.slice(offset, size).to_pandas().set_index("entity_id", verify_integrity=True)
                        for symbol in self.halts.get(day, ()):
                            if symbol not in frame.index or frame.at[symbol, "listed"] != True:
                                continue
                            quotes = frame.loc[symbol, ["open", "close"]].to_numpy(float)
                            if (np.isfinite(quotes) & (quotes > 0)).any():
                                raise ValueError("Halt adjudication conflicts with traded quote")
                            if np.isnan(quotes).all():
                                frame.at[symbol, "suspend_state"] = "full_day"
                    self.frames[day] = frame
                    if len(self.frames) > 32:
                        self.frames.popitem(last=False)
                    yield day, frame


_ALL_BOARDS = object()


def board_scope(declaration):
    if "boards" not in declaration:
        return {}
    if declaration["boards"] != ["main"]:
        raise ValueError("Unsupported stock boards")
    return {"boards": ["main"]}


def projected_intervals(intervals, boards):
    if boards is _ALL_BOARDS:
        return intervals
    board_scope({"boards": boards})
    by_entity = {}
    for row in intervals:
        board = row.get("board")
        if board not in ("main", "star", "chinext") or by_entity.setdefault(row["entity_id"], board) != board:
            raise ValueError("Unknown or inconsistent reconciled stock board")
    return [row for row in intervals if row["board"] in boards]


def _signature(stream):
    stat = os.fstat(stream.fileno())
    changed = stat.st_ctime_ns
    if os.name == "nt":
        # Windows st_ctime is creation time. NT ChangeTime also advances after
        # an in-place edit followed by restoration of the old LastWriteTime.
        import ctypes
        import msvcrt
        basic = (ctypes.c_longlong * 5)()
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        if not ctypes.windll.kernel32.GetFileInformationByHandleEx(handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)):
            raise ctypes.WinError()
        changed = basic[3]
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, changed


def _path_signature(path):
    with path.open("rb") as stream:
        return _signature(stream)



def _verify_stream(stream, reference):
    digest = sha256()
    for chunk in iter(lambda: stream.read(1 << 20), b""):
        digest.update(chunk)
    if {"sha256": digest.hexdigest(), "bytes": stream.tell()} != reference:
        raise ValueError("Frozen stock source digest differs")


class PacketCache:
    """Private, batch-scoped decoded files. Workers receive only completed indexes."""
    def __init__(self, root):
        self.root = Path(root)
        self.entries = {}
        self.lock = RLock()

    def attach(self, path, reference, stream, packs):
        stamp = _signature(stream)
        key = (str(path.resolve()), reference["sha256"], reference["bytes"], stamp)
        supplement_key = tuple(sha256(json.dumps(p, sort_keys=True).encode()).digest() for p in packs)
        with self.lock:
            if key not in self.entries:
                _verify_stream(stream, reference)
                if stamp != _path_signature(path):
                    raise ValueError("Frozen stock source changed during verification")
                self.entries[key] = {}
            versions = self.entries[key]
            if supplement_key not in versions:
                folder = self.root / str(list(self.entries).index(key)) / str(len(versions))
                folder.mkdir(parents=True)
                versions[supplement_key] = (folder, {}, {})
            return versions[supplement_key]


_batch_cache = ContextVar("stock_packet_cache", default=None)


@contextmanager
def packet_cache():
    with TemporaryDirectory() as root:
        cache = PacketCache(root)
        token = _batch_cache.set(cache)
        try:
            yield cache
        finally:
            _batch_cache.reset(token)


@contextmanager
def verified_packet(path, reference, *, action_adjudications=None, halt_adjudications=None):
    if isinstance(path, _VerifiedPacket):
        if action_adjudications is not None or halt_adjudications is not None:
            raise ValueError("Cannot replace verified packet supplements")
        if reference != {"bytes": path.size, "sha256": path.sha256}:
            raise ValueError("Frozen stock source digest differs")
        if _path_signature(path.source_path) != path.source_stamp:
            with path.source_path.open("rb") as stream:
                _verify_stream(stream, reference)
            raise ValueError("Frozen stock source changed during formation")
        yield path
        return
    path = Path(path)
    cache = _batch_cache.get()
    if cache is None:
        with packet_cache(), verified_packet(path, reference, action_adjudications=action_adjudications,
                                             halt_adjudications=halt_adjudications) as packet:
            yield packet
        return
    with path.open("rb") as stream:
        folder, offsets, pools = cache.attach(path, reference, stream, (action_adjudications, halt_adjudications))
        with ZipFile(stream) as archive:
            packet = _VerifiedPacket(archive, reference, folder, action_adjudications, halt_adjudications)
            packet.month_offsets, packet.pools, packet.lock = offsets, pools, cache.lock
            packet.source_path, packet.source_stamp = path, _signature(stream)
            try:
                yield packet
            except BaseException as error:
                # Windows cannot unlink a mapped IPC file held by an unwound traceback.
                from traceback import clear_frames
                clear_frames(error.__traceback__)
                raise
            finally:
                packet.aligned_frames.clear()
                packet.frames.clear()
            if _path_signature(path) != packet.source_stamp:
                raise ValueError("Frozen stock source changed during formation")


def listing_positions(packet, directory, names):
    from bisect import bisect_left

    full = packet.prior_calendar
    listings = [bisect_left(full, iso(directory[s]["listing"])) if directory[s].get("listing")
                else len(full) for s in names]
    return np.asarray(listings), {d: i for i, d in enumerate(full)}


def prewarm_packet(packet, spec):
    """Finish the private mmap inventory before handing it to spawned readers."""
    boards = board_scope(spec)
    intervals = projected_intervals(packet.intervals, boards.get("boards", _ALL_BOARDS))
    directory = {r["entity_id"]: r for r in intervals}
    excluded = spec.get("excluded_symbol")
    names = pd.Index([s for s in directory if s != excluded])
    maturity, = {r.get("listing_sessions", 100) for r in spec["roles"].values()}
    rebuild = bool(boards or excluded or maturity != 100 or packet.halts or spec.get("full_physical_prefixes"))
    if rebuild:
        listings, positions = listing_positions(packet, directory, names)
    warm = max(20, max(rule["lookback"] for rule in spec["roles"].values()))
    months = set()
    for start, end in spec["periods"].values():
        first = packet.calendar[max(0, packet.calendar.index(start) - warm)]
        months.update(d[:7].replace("-", "") for d in packet.calendar if first[:7] <= d[:7] <= end[:7])
    for month in sorted(months):
        packet.month(month)
        if rebuild:
            packet.rebuilt_month(month, names, maturity, listings, positions, (bool(boards), excluded, maturity))


def _pack_aligned_quotes(packet, months, names, scope, symbols, dates, matrix):
    """Fill the native layout from the verified monthly columns in execution order."""
    columns = names.get_indexer(symbols)
    if np.any(columns < 0):
        raise ValueError("Execution union contains an unknown stock")
    prior = np.empty((0, len(symbols)), dtype=float)
    output_rows = {day: i for i, day in enumerate(dates)}
    evidence = {}
    for month in months:
        frame, days = packet.aligned_month(month, names, scope)
        shape = (len(days), len(names))

        def select(values):
            return np.ascontiguousarray(values.reshape(shape)[:, columns])

        def numeric(field):
            return select(frame[field].to_numpy(float))

        listed = select(frame.listed.eq(True).to_numpy(bool))
        halt = select(frame.suspend_state.eq("full_day").to_numpy(bool))
        amounts = np.where(halt, 0., np.where(listed, numeric("amount") * 1000, np.nan))
        history = np.concatenate((prior, amounts))
        rows = [j for j, day in enumerate(days) if day in output_rows]
        if rows:
            first, last = rows[0], rows[-1]
            section = slice(first, last + 1)
            dest = matrix[output_rows[days[first]]:output_rows[days[last]] + 1]
            for field in ("open", "high", "low", "close", "pre_close", "up_limit", "down_limit"):
                dest[field] = np.where(listed[section], numeric(field)[section], np.nan)
            dest["volume"] = numeric("vol")[section] * 100
            limits = select(frame.limit_state.map({"unrestricted": 2, "native": 1, "missing": 0}).to_numpy(float))
            if np.any(select(frame.limit_state.notna().to_numpy())[section] & np.isnan(limits[section])):
                raise ValueError("Unsupported source limit state")
            status = np.where(listed[section] & np.isfinite(limits[section]), limits[section], 0)
            dest["limit_status"] = status
            unrestricted = np.argwhere(status == 2)
            if len(unrestricted):
                reasons = select(frame.limit_evidence.to_numpy())[section]
                for j, k in unrestricted:
                    reason = reasons[j, k]
                    if reason not in ("ipo_first_five", "winddown_first"):
                        raise ValueError("Unsubstantiated unlimited stock session")
                    evidence.setdefault(symbols[k], {})[days[first+j]] = reason
            opening = select(frame.suspend_state.map({"no_event":0,"resumption":0,"full_day":2}).to_numpy(float))
            opening = np.where(np.isfinite(opening), opening, 3).astype("uint8")
            timed = select(frame.suspend_state.isin(["timed_halt","timed_resumption"]).to_numpy(bool))
            for j in rows:
                day = days[j]
                until = len(prior) + j
                # Keep the original C-contiguous 20 x entity reduction and its rounding.
                dest["adv20"][j-first] = history[until-20:until].mean(axis=0) if until >= 20 else np.nan
                if timed[j].any():
                    events = packet.opening_events(day, {})
                    for k in np.flatnonzero(timed[j]):
                        if symbols[k] in events:
                            opening[j,k] = 0 if all(events[symbols[k]]) else 1
            dest["halt_status"] = opening[section]
        prior = history[-20:].copy()
    return evidence


def _own_packet(call):
    @wraps(call)
    def prepare(packet, source_ref, output, **kwargs):
        # Let all daily array views leave the formation frame before releasing
        # the owning mmap directory (mandatory for Windows file sharing).
        with verified_packet(packet, source_ref) as archive:
            return call(archive, source_ref, output, **kwargs)
    return prepare


@_own_packet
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
    boards=_ALL_BOARDS,
    prefix_days=(),
    audit=None,
    theory=None,
    factor_trace=None,
    terminal_formation=False,
    rebuild_membership=False,
    physical_targets=None,
    cutoff_factors=None,
    expected_factors=None,
):
    """Form on monthly slices, then pack the execution union for the native service."""
    functions = stock_functions(roles)
    maturities = {rule.get("listing_sessions", 100) for rule in roles.values()}
    if len(maturities) != 1 or not maturities <= {90, 100, 110}:
        raise ValueError("All stock roles must share a supported listing maturity")
    maturity = maturities.pop()
    if world not in ("normal", "prefix", "u6", "u7"):
        raise ValueError("Unsupported stock formation world")
    if not roles or not 1 <= workers <= 8:
        raise ValueError("Invalid stock formation inventory")
    with verified_packet(packet, source_ref) as verified:
        # A newly evidenced zero can qualify a resumed name under the 18/20
        # liquidity rule, changing the percentile threshold for other stocks.
        # The frozen eligible column predates the supplement in every world.
        rebuild_pool = boards is not _ALL_BOARDS or excluded_symbol is not None or maturity != 100 or rebuild_membership or bool(verified.halts)
        read = verified.read
        intervals = projected_intervals(verified.intervals, boards)
        directory = {r["entity_id"]: r for r in intervals}
        entities = {r["ticker"]: r["entity_id"] for r in intervals}
        ticker_starts = {r["ticker"]: r.get("valid_from", r.get("listing", "")) for r in intervals}
        if excluded_symbol is not None and excluded_symbol not in directory:
            raise ValueError("Unknown excluded stock")
        names = [s for s in directory if s != excluded_symbol]
        if world == "u6":
            names.reverse()
        labels = [f"blind_{i}" for i in range(len(names))] if world == "u6" else names
        name_index = pd.Index(names)
        restore = dict(zip(labels, names))
        alias = dict(zip(names, labels))
        prior_seats = {r: frozenset() for r in roles}
        inspected = {r: [] for r in roles}
        offset = pd.Timedelta(days=863 if world == "u7" else 0)
        calendar = verified.calendar
        dates = [d for d in calendar if start <= d <= end]
        if not dates or dates[0] != start or dates[-1] != end or calendar != sorted(set(calendar)):
            raise ValueError("Stock cohort calendar differs")
        begin = calendar.index(start)
        warm = max(20, max(role["lookback"] for role in roles.values()))
        first_signal_month = calendar[max(0, begin - warm)][:7]
        first_signal = next(i for i, day in enumerate(calendar) if day[:7] == first_signal_month)
        months = sorted(
            {
                d[:7].replace("-", "")
                for d in calendar[
                    max(0, first_signal - (20 if rebuild_pool else 0)) : calendar.index(end) + 1
                ]
            }
        )

        pool_names = pd.Index(list(reversed(names)) if world == "u6" else names)
        pool_key = (boards is not _ALL_BOARDS, excluded_symbol, maturity)
        if rebuild_pool:
            # The changed cross-section changes the percentile boundary as well as the factor.
            listings, calendar_positions = listing_positions(verified, directory, pool_names)
            pool_month = None

        window = SignalWindow(labels, warm + 1, functions) if functions else None
        factor_hash = sha256()
        indices = {
            r: FractionalPassive(names)
            for r in roles
            if theory is not None and roles[r].get("signal") == "equal"
        }
        exits = {}
        if indices:
            from bisect import bisect_left

            for symbol in names:
                effective = directory[symbol].get("delisting_exclusive")
                if effective and start <= iso(effective) <= end:
                    exits.setdefault(dates[bisect_left(dates, iso(effective))], []).append(symbol)
        momentum = any(r.get("signal") == "momentum" for r in roles.values())
        history = deque(maxlen=warm + 1)
        grids = {role: {} for role in roles}
        observed = []
        # Each segment exposes only daily slices through its terminal formation.
        # Prior seats advance only after the preceding cutoff has matched.
        steps = {r["step"] for r in roles.values()}
        cutoffs = [day for i, day in enumerate(dates[:-1]) if any(i % step == 0 for step in steps)]
        cutoff_set = set(cutoffs)

        def source_days(segment, first, last):
            if rebuild_pool:
                return verified.aligned_days(segment, max(first, calendar[first_signal]), last, pool_names, pool_key[:2])
            return verified.days(segment, first, last)

        def formation_days():
            if physical_targets is None:
                yield from source_days(months, calendar[first_signal] if rebuild_pool else calendar[0], end)
                return
            lower = calendar[0]
            for cutoff in [*cutoffs, end]:
                segment = [m for m in months if lower[:7].replace("-", "") <= m <= cutoff[:7].replace("-", "")]
                yield from source_days(segment, lower, cutoff)
                if cutoff in cutoff_set:
                    for role in roles:
                        if grids[role].get(cutoff) != physical_targets[role].get(cutoff):
                            raise ValueError("Physical prefix targets differ: " + cutoff)
                    if window is not None and factor_hash.hexdigest() != expected_factors[cutoff]:
                        raise ValueError("Physical prefix factors differ: " + cutoff)
                lower = iso(pd.Timestamp(cutoff) + pd.Timedelta(days=1))

        with (ThreadPoolExecutor(max_workers=workers) if workers > 1 else nullcontext()) as pool:
            for day, frame in formation_days():
                if rebuild_pool:
                    if day < calendar[first_signal]:
                        continue
                    month = day[:7].replace("-", "")
                    if month != pool_month:
                        pooled, positions = verified.rebuilt_month(month, pool_names, maturity, listings,
                                                                   calendar_positions, pool_key)
                        pool_month = month
                    values = pooled[positions[day]]
                    update = {"eligible": values["eligible"]}
                    if verified.halts or boards is not _ALL_BOARDS:
                        update["median_amount20_cny"] = values["median"]
                    frame = frame.copy(deep=False)
                    for field, column in update.items():
                        frame[field] = column
                    aligned = frame.iloc[::-1] if world == "u6" else frame
                else:
                    if world == "u6":
                        frame = frame.iloc[::-1]
                    aligned = frame.reindex(name_index) if window else None
                if window:
                    window.append((pd.Timestamp(day) + offset).date(), aligned)
                    if factor_trace is not None or cutoff_factors is not None or expected_factors is not None:
                        factor_hash.update(
                            window.factors[(window.count - 1) % window.size].astype("<f8").tobytes()
                        )
                if cutoff_factors is not None and day in cutoff_set:
                    cutoff_factors[day] = factor_hash.hexdigest()
                if momentum:
                    close = (frame.close * frame.adj_factor).where(frame.listed).reindex(name_index)
                    history.append(close)
                if day < start:
                    continue
                i = len(observed)
                observed.append(day)
                if indices:
                    status = _opening_status(frame.suspend_state, day, read, entities, verified.opening_events)
                    for index in indices.values():
                        index.session(day, frame, status, exits.get(day, ()))

                selection_window = window
                if physical_targets is not None and day in cutoff_set and window is not None:
                    selection_window = window.physical_prefix(day, functions)

                def form(item):
                    role, cfg = item
                    if i % cfg["step"] or (day == end and not terminal_formation):
                        return
                    if world == "prefix" and (prefix_days == "all" or day in prefix_days):
                        inspected[role].append(day)
                    if role in functions:
                        prior = prior_seats[role]
                        weights = selection_window.choose(role, cfg, functions[role], prior, prefix=world == "prefix")
                        chosen = frozenset(weights)
                        if chosen != prior or not cfg.get("changes_only", False):
                            grids[role][day] = {restore[s]: w for s, w in weights.items()}
                        prior_seats[role] = chosen
                        return
                    score = frame.median_amount20_cny
                    eligible = frame.eligible
                    if cfg.get("screen_limit_up"):
                        blocked = close_buy_blocked(frame)
                        eligible = eligible & (~blocked | frame.index.isin(prior_seats[role]))
                    if cfg["signal"] == "equal":
                        weights = dict.fromkeys(frame.index[eligible], 1 / max(1, int(frame.eligible.sum())))
                    else:
                        if cfg["signal"] == "momentum":
                            lag = cfg["lookback"]
                            score = close / history[-lag - 1] - 1 if len(history) > lag else close * np.nan
                        weights = select_weights(score, eligible, cfg["slots"])
                    grids[role][day] = weights
                    if cfg.get("screen_limit_up"):
                        prior_seats[role] = frozenset(weights)

                previous = prior_seats.copy()
                if day in cutoff_set or terminal_formation and day == end:
                    if pool is None:
                        for item in roles.items():
                            form(item)
                    else:
                        list(pool.map(form, roles.items()))
                for role, rule in roles.items():
                    if rule.get("override_day") == day:
                        peer = rule["override_role"]
                        if peer not in roles or i % rule["step"] or i % roles[peer]["step"] or (day == end and not terminal_formation):
                            raise ValueError("LOO requires a shared formation event")
                        if peer in functions:
                            weights = dict.fromkeys(
                                (restore[s] for s in prior_seats[peer]), 1 / roles[peer]["slots"]
                            )
                        else:
                            weights = grids[peer][day].copy()
                        if role in functions or rule.get("screen_limit_up"):
                            blocked = frame.index[close_buy_blocked(frame)]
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
                    if index.pending is not None:
                        index.formation_blocked = frame.index[close_buy_blocked(frame)]
        if theory is not None:
            years = (pd.Timestamp(end) - pd.Timestamp(start)).days / 365.25
            for role, index in indices.items():
                theory[role] = dict(
                    total_return=None if index.problem else index.nav - 1,
                    calendar_cagr=None if index.problem or not years else index.nav ** (1 / years) - 1,
                    limitation=index.problem,
                    unresolved_delistings_marked_zero=index.delisting_marks,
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
            verified.dividends,
            symbols,
            dates,
            delisted,
            ticker_starts,
            verified.action_entries,
        )
        # Use a disk-backed execution matrix to permit a full-market passive at bounded heap size.
        with TemporaryDirectory(dir=Path(output).parent) as scratch:
            matrix = np.memmap(
                Path(scratch) / "quotes.bin", mode="w+", dtype=ROW, shape=(len(dates), len(symbols))
            )
            try:
                execution_months = sorted(
                    {d[:7].replace("-", "") for d in calendar[max(0, begin - 20) : calendar.index(end) + 1]}
                )
                evidence = _pack_aligned_quotes(verified, execution_months, pool_names, pool_key[:2],
                                                symbols, dates, matrix)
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
