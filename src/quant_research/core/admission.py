"""Pure, explicit admission rules shared by CLI and direct campaign callers."""
from dataclasses import dataclass
from datetime import time
from functools import lru_cache
from zoneinfo import ZoneInfo
import re

import numpy as np
import pandas as pd

from .experiment import EvidenceError


@dataclass(frozen=True)
class DecisionClock:
    decision_time: str = '23:59'
    execution_time: str = '09:30'
    timezone: str = 'Asia/Shanghai'

    def __post_init__(self):
        time.fromisoformat(self.decision_time)
        time.fromisoformat(self.execution_time)
        ZoneInfo(self.timezone)

    def at(self, days, *, execution=False):
        values = pd.DatetimeIndex(days)
        values = values.tz_localize(self.timezone) if values.tz is None else values.tz_convert(self.timezone)
        t = time.fromisoformat(self.execution_time if execution else self.decision_time)
        return values.normalize() + pd.Timedelta(hours=t.hour, minutes=t.minute, seconds=t.second)

    def publications(self, values):
        result = pd.DatetimeIndex(pd.to_datetime(values))
        return result.tz_localize(self.timezone) if result.tz is None else result.tz_convert(self.timezone)

    def next_available_session(self, dates, calendar):
        """First exchange session strictly after each release, or NaT beyond the calendar."""
        sessions = pd.DatetimeIndex(calendar)
        positions = sessions.searchsorted(pd.DatetimeIndex(dates), side='right')
        return sessions.insert(len(sessions), pd.NaT).take(positions)

    def external_known_at(self, values, *, source_timezone, close_time='16:00'):
        stamps = pd.DatetimeIndex(pd.to_datetime(values, format='mixed'))
        if stamps.tz is None:
            close = time.fromisoformat(close_time)
            # A daily close cannot be published before that market's closing bell.
            close_stamps = stamps.normalize() + pd.Timedelta(hours=close.hour, minutes=close.minute,
                                                             seconds=close.second)
            stamps = stamps.where(stamps >= close_stamps, close_stamps).tz_localize(source_timezone)
        return stamps.tz_convert(self.timezone)

    def assert_no_future_leak(self, decision_ts, available_ts):
        cutoff, available = self.publications([decision_ts])[0], self.publications([available_ts])[0]
        if pd.isna(cutoff) or pd.isna(available) or available > cutoff:
            raise EvidenceError('timing', 'publication_after_decision', decision=str(cutoff), available=str(available))

    def check_execution(self, formation, execution):
        if isinstance(formation, pd.Timestamp) and isinstance(execution, pd.Timestamp):
            decision, fill = self._at_timestamp(formation, False), self._at_timestamp(execution, True)
        else:
            decision, fill = self.at([formation])[0], self.at([execution], execution=True)[0]
        if decision >= fill:
            raise EvidenceError('timing', 'decision does not precede execution',
                                formation=str(formation), execution=str(execution), clock=self.__dict__)

    @lru_cache(maxsize=8192)
    def _at_timestamp(self, day, execution):
        """Immutable clock and timestamp fully determine this original timezone conversion."""
        return self.at([day], execution=execution)[0]

    def require_native_open(self):
        if self.timezone != 'Asia/Shanghai' or self.execution_time != '09:30':
            raise EvidenceError('timing', 'native China daily-open engine cannot execute an arbitrary intraday clock', clock=self.__dict__)


def normalized_formula(text):
    return re.sub(r'\s+', '', text).casefold()


def memory_admission(designs, decisions, *, sources, reopening=None, verified_changes=None):
    matched = []
    for design in designs:
        hits = [d for d in decisions if d['lane'] == design.lane and
                (d['formula_key'] == design.formula_key or
                 normalized_formula(d['formula']) == normalized_formula(design.formula))]
        if not hits:
            continue
        contract = (reopening or {}).get(design.item_id)
        if not contract:
            raise EvidenceError('research_memory', 'closed or observed definition requires new evidence',
                                item=design.item_id, previous=[d['item_id'] for d in hits])
        if not contract.get('explanation') or not contract.get('evidence_refs') or not contract.get('mechanism_review'):
            raise EvidenceError('research_memory', 'incomplete reopening contract', item=design.item_id)
        kind = contract.get('change_type')
        if kind == 'economic_mechanism':
            changed = all(normalized_formula(design.formula) != normalized_formula(d['formula']) for d in hits)
        elif kind in {'prospective_data', 'verified_source_correction'}:
            receipt=(verified_changes or {}).get(design.item_id,{})
            changed = all(sources != d['source_identities'] for d in hits) and receipt.get('status')=='verified'
            changed = changed and {r['previous_item'] for r in receipt.get('comparisons',[])}=={d['item_id'] for d in hits}
        else:
            changed = False
        if not changed:
            raise EvidenceError('research_memory', 'relabeling is not new evidence', item=design.item_id)
        matched.append({'item': design.item_id, 'previous': [d['item_id'] for d in hits], 'change_type': kind,
                        'source_change':(verified_changes or {}).get(design.item_id)})
    return {'status': 'passed', 'reopenings': matched, 'semantic_review': 'required human mechanism review; no automatic semantic novelty claim'}


def allocation_feasibility(targets, marks, *, initial_cash, required_instruments=(), lot_size=100, reserve_fraction=0.):
    """Screen the first formation using information already observable then.

    This is a necessary starting-capital condition, not a claim that future
    orders will fill. Execution and actual sleeve participation are audited too.
    """
    first = targets.iloc[0] if isinstance(targets, pd.DataFrame) else targets
    investable = initial_cash * (1 - reserve_fraction)
    rows = []
    for code, weight in first.items():
        if weight <= 0:
            continue
        price = float(marks.get(code, np.nan))
        if not np.isfinite(price) or price <= 0:
            raise EvidenceError('execution_feasibility', 'formation mark unavailable', instrument=code)
        minimum = price * lot_size + max(5., price * lot_size * .001)
        rows.append({'instrument': code, 'target_weight': float(weight), 'mark': price,
                     'allocation': investable * weight, 'minimum_lot_cost': minimum,
                     'minimum_initial_capital': minimum / weight / (1-reserve_fraction),
                     'one_lot_possible': bool(investable * weight >= minimum)})
    failed = [r for r in rows if r['instrument'] in required_instruments and not r['one_lot_possible']]
    missing = set(required_instruments) - {r['instrument'] for r in rows}
    if failed or missing:
        raise EvidenceError('execution_feasibility', 'required sleeve cannot be implemented at declared capital',
                            failed=failed, missing=sorted(missing))
    return {'status': 'passed', 'basis': 'first-formation observable mark; minimum lot plus estimated fee', 'allocations': rows}
