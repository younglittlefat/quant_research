"""Stream the J-batch close-only event clock over the unchanged frozen market."""
from collections import deque
from math import isfinite

from quant_research_signals.dividend_calendar_income import seasonal_bank_anchors
from quant_research_signals.dividend_income_risk import stable_stock_rows
from quant_research_signals.dividend_intramonth import (
    ROLES, IntramonthState, advance_risk, intramonth_weights, weighted_daily_return,
)
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from .dividend_calendar_income_features import DividendCalendarIncomeFormations
from .dividend_paid_history import _economic_history


class DividendIntramonthFormations(DividendCalendarIncomeFormations):
    """Use the old monthly anchors and emit only changed intramonth decisions."""

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self._base_actions = {day: events for day, events in self.fund.groupby("ex_date", sort=False)}
        self._session_index = None
        self._ordinary = self._seasonal = None
        self._recent_bank = deque(maxlen=63)
        self._recent_fund = deque(maxlen=63)
        self._state = IntramonthState()
        self._last_targets = {}
        self._anchors = []
        self._daily_path = []
        self._decisions = {role: [] for role in ROLES}

    def _fund_return(self, day, index):
        # An economic return on this session depends only on two adjacent raw
        # closes and action terms effective today, strictly disclosed before today.
        window = slice(max(0, index - 1), index + 1)
        values, _, _ = _economic_history(self.base_close.iloc[window], self.base_reference.iloc[window],
                                         self._base_actions.get(day), day, False)
        value = float(values.iat[-1])
        return value if isfinite(value) else None

    def _bank_return(self, day, index, fund_return):
        if self._ordinary is None:
            return None
        returns = {BASE: fund_return}
        for code in self._ordinary.keys() - {BASE}:
            history = self.stock(code)
            history.advance(day)
            returns[code] = float(history.gross[index] - 1.)
        return weighted_daily_return(self._ordinary, returns)

    def _publish(self, day, *, monthly):
        changed = {}
        for role, weights in intramonth_weights(self._ordinary, self._seasonal, self._state).items():
            if monthly or weights != self._last_targets.get(role):
                changed[role] = weights
                self._decisions[role].append(day)
        self._last_targets.update(changed)
        self.collect(day, changed)

    def _through(self, stop, *, monthly):
        index = self.calendar.get_loc(stop)
        if self._session_index is not None and index <= self._session_index:
            raise ValueError("intramonth dividend sessions must be observed in increasing order")
        start = index if self._session_index is None else self._session_index + 1
        for i in range(start, index + 1):
            day = self.calendar[i]
            fund = self._fund_return(day, i)
            bank = self._bank_return(day, i, fund)
            self._recent_bank.append(bank)
            self._recent_fund.append(fund)
            self._state = advance_risk(self._state, self._recent_bank, self._recent_fund)
            self._daily_path.append((day, bank, fund, self._state))
            if self._ordinary is not None and not (monthly and i == index):
                self._publish(day, monthly=False)
        self._session_index = index

    def observe(self, day, sp, financial, targets):
        # First observe today's return on the previous R. Defer today's output
        # until the monthly model is built so there is exactly one decision per role.
        self._through(day, monthly=True)
        rows, _, score = self.monthly_inputs(day, sp.loc[sp.index.isin(NAMED_BANKS)], targets)
        self._ordinary, self._seasonal, _ = seasonal_bank_anchors(stable_stock_rows(rows), score)
        self._anchors.append((day, self._ordinary, self._seasonal))
        self._publish(day, monthly=True)

    def advance(self, day):
        """Stream through a known non-anchor close before a later observe call."""
        if self._ordinary is None:
            raise ValueError("observe the initial monthly dividend anchor first")
        self._through(day, monthly=False)

    def event_dates(self):
        """Executable formation dates, separately recorded by the clock for each role."""
        return {role: tuple(days) for role, days in self._decisions.items()}

    def monthly_anchors(self):
        return tuple((day, r.copy(), m.copy()) for day, r, m in self._anchors)

    def daily_path(self):
        """The two marked returns and post-close state, including days without an order."""
        return tuple(self._daily_path)
