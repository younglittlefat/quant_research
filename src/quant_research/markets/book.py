from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

import numpy as np
import pandas as pd

from quant_research.core.experiment import EvidenceError
from quant_research.core.admission import DecisionClock


@dataclass(frozen=True)
class NativeShareExchange:
    """Explicit raw-share research model; tax inheritance is not tax certification.

    Legal record/termination dates belong in the source contract. ``release_date``
    is the model release at the evidenced first listing, not a registration fact.
    """
    event_id: str
    old_code: str
    new_code: str
    lock_start: pd.Timestamp
    release_date: pd.Timestamp
    ratio: str
    last_old_price: float
    lock_known_at: pd.Timestamp
    release_known_at: pd.Timestamp
    source_sha256: str
    tax_model: str

    def __post_init__(self):
        for name in ('lock_start', 'release_date', 'lock_known_at', 'release_known_at'):
            object.__setattr__(self, name, pd.Timestamp(getattr(self, name)))
        if (not self.event_id or self.old_code == self.new_code or
                Fraction(self.ratio) <= 0 or not np.isfinite(self.last_old_price) or self.last_old_price <= 0 or
                self.release_date < self.lock_start or self.lock_known_at > self.lock_start or
                self.release_known_at > self.release_date or len(self.source_sha256) != 64 or
                any(c not in '0123456789abcdef' for c in self.source_sha256) or
                self.tax_model != 'explicit_inherit_acquired_and_total_taxable_v1'):
            raise EvidenceError('corporate_action', 'invalid or undeclared native exchange model')


@dataclass
class CashMarket:
    """In-memory native cash-security inputs; contains no source I/O."""
    calendar: pd.DatetimeIndex
    codes: list[str]
    stocks: set[str]
    arrays: dict[str, np.ndarray]
    actions: list[dict]
    action_issues: list[dict]
    suspensions: set[tuple]
    delisted: dict
    pauses: dict
    share_exchanges: tuple[NativeShareExchange, ...] = ()

    def __post_init__(self):
        if self.calendar.has_duplicates or not self.calendar.is_monotonic_increasing:
            raise EvidenceError("source", "invalid market calendar")
        if len(self.codes) != len(set(self.codes)):
            raise EvidenceError("source", "duplicate instruments")
        self.day_index = {d: i for i, d in enumerate(self.calendar)}
        self.code_index = {c: i for i, c in enumerate(self.codes)}
        seen_ids, seen_codes = set(), set()
        for event in self.share_exchanges:
            if (event.event_id in seen_ids or event.old_code in seen_codes or
                    event.old_code not in self.stocks or event.new_code not in self.stocks or
                    event.old_code not in self.code_index or event.new_code not in self.code_index or
                    event.release_date not in self.day_index):
                raise EvidenceError('corporate_action', 'duplicate or unsupported native exchange')
            seen_ids.add(event.event_id)
            seen_codes.add(event.old_code)
        if seen_codes & {e.new_code for e in self.share_exchanges}:
            raise EvidenceError('corporate_action', 'chained native exchanges require a separate contract')
        for name, values in self.arrays.items():
            if values.shape != (len(self.calendar), len(self.codes)):
                raise EvidenceError("source", "misaligned quote matrix", field=name, shape=values.shape)

    def next_session(self, day):
        index = self.calendar.searchsorted(day, side="right")
        return self.calendar[index] if index < len(self.calendar) else pd.Timestamp(day)+pd.Timedelta(days=366)

    def prior_session(self, day, delay=1):
        index = self.day_index[pd.Timestamp(day)]-delay
        return self.calendar[index] if index >= 0 else pd.Timestamp.min

    def quote(self, day, code):
        i, j = self.day_index[pd.Timestamp(day)], self.code_index[code]
        return {name: values[i, j] for name, values in self.arrays.items()}

    def execution_block(self, day, code, quote):
        if any(e.old_code == code and day >= e.lock_start for e in self.share_exchanges):
            return 'share_exchange_old_right_locked'
        if (day, code) in self.suspensions:
            return "suspended"
        if not np.isfinite(quote["open"]) or quote["open"] <= 0:
            return "missing_execution_quote"
        if not np.isfinite(quote["volume"]) or quote["volume"] <= 0:
            return "zero_volume"
        if not np.isfinite(quote["adv20"]) or quote["adv20"] <= 0:
            return "missing_prior_liquidity"
        if code in self.stocks:
            if not np.isfinite(quote["up_limit"]) or not np.isfinite(quote["down_limit"]):
                return "missing_native_limit"
            if quote["open"] >= quote["up_limit"]-1e-6 or quote["open"] <= quote["down_limit"]+1e-6:
                return "stock_price_limit"
        else:
            if not np.isfinite(quote["pre_close"]) or quote["pre_close"] <= 0:
                return "missing_fund_reference"
            if abs(quote["open"]/quote["pre_close"]-1) >= .095:
                return "conservative_fund_band"
        return ""

    def stale(self, day, code):
        return not np.isfinite(self.arrays["close"][self.day_index[day], self.code_index[code]])

    def mark(self, day, code, last_marks):
        for event in self.share_exchanges:
            if event.old_code == code and day >= event.lock_start:
                return event.last_old_price
        price = self.arrays["close"][self.day_index[day], self.code_index[code]]
        if np.isfinite(price) and price > 0:
            return price
        if code in self.delisted and day >= self.delisted[code]:
            return 0.
        if ((day, code) in self.suspensions or (code in self.pauses and day >= self.pauses[code])) and code in last_marks:
            return last_marks[code]
        raise EvidenceError("valuation", "unexplained held quote gap", day=str(day), instrument=code)


class TargetPolicy:
    """Frozen formation targets; no trades between explicit decision dates."""
    def __init__(self, targets: pd.DataFrame, *, slot_limit=100000, clock=None):
        self.clock = clock or DecisionClock()
        self.clock.require_native_open()
        self.slot_limit = slot_limit
        frame = targets.copy()
        frame["formation_date"] = pd.to_datetime(frame.formation_date)
        if frame.duplicated(["formation_date", "ts_code"]).any():
            raise EvidenceError("signal", "duplicate formation target")
        if not np.isfinite(frame.target_weight).all() or frame.target_weight.lt(0).any() or frame.groupby("formation_date").target_weight.sum().gt(1+1e-9).any():
            raise EvidenceError("signal", "invalid long-only target weights")
        if "available_at" in frame and (self.clock.publications(frame.available_at) > self.clock.at(frame.formation_date)).any():
            raise EvidenceError("timing", "target uses information after formation")
        self.groups = {day: g.sort_values(["target_weight", "ts_code"], ascending=[False, True]) for day, g in frame.groupby("formation_date")}

    def requests(self, formation, day, quantities):
        if formation not in self.groups:
            return {}
        self.clock.check_execution(formation, day)
        group = self.groups[formation]
        requests = {r.ts_code: {"target_weight": float(r.target_weight), "priority": i, "reason": "frozen_formation"} for i, r in enumerate(group.itertuples())}
        for code in quantities:
            if code not in requests:
                requests[code] = {"target_weight": 0., "reason": "target_out_exit"}
        return requests

    def on_fill(self, code, day, filled, quantity):
        return None
