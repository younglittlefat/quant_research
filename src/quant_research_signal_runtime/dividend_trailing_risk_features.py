"""Publish monthly T anchors and changed W risk targets on their observed closes."""
from datetime import date

from quant_research_signals.dividend_core_risk_budget import income_core_allocations, risk_budget_sleeves
from quant_research_signals.dividend_leader_confirmation import leader_confirmation_weights
from quant_research_signals.dividend_profit_leaders import profit_leader_weights
from quant_research_signals.dividend_trailing_risk import (
    ROLES, TrailingRiskState, advance_trailing_risk, trailing_risk_weights,
)
from .dividend_sleeve_leadership_features import LaggedDividendSleeveFormations


class DividendTrailingRiskFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self._ordinary = None
        self._risk_state = TrailingRiskState()
        self._last_targets = {}
        self._decisions = {role: [] for role in self.roles}
        self._daily_path = []

    def _changed_targets(self, day, ordinary, sleeves, *, monthly):
        weights = trailing_risk_weights(ordinary, sleeves, self._risk_state)
        changed = {role: target for role, target in weights.items()
                   if monthly or target != self._last_targets.get(role)}
        for role in changed:
            self._decisions[role].append(day)
        self._last_targets.update(changed)
        return changed

    def _mark_previous(self, day):
        for session, returns in self._previous_marks(day):
            self._recent.append(returns)
            monthly = session == day
            friday = date.fromisoformat(f"{session[:4]}-{session[4:6]}-{session[6:]}").weekday() == 4
            prior = self._risk_state
            self._risk_state = advance_trailing_risk(prior, list(self._recent), monthly=monthly, friday=friday)
            self._daily_path.append((session, returns, self._risk_state))
            if not monthly and self._risk_state != prior:
                self.collect(session, self._changed_targets(session, self._ordinary, self._sleeves[-1][1],
                                                            monthly=False))

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        profit = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        earnings = leader_confirmation_weights(ordinary, seasonal, capital_core, banks, leaders, daily)["DSN02"]
        sleeves = risk_budget_sleeves(capital_core, profit["DSM02"], earnings, list(self._recent))
        sleeves["D"], sleeves["E"] = income_core_allocations(sleeves)
        self._ordinary = ordinary
        self.record_sleeves(sleeves, observed=("K", "V", "B", "X", "D", "E"))
        return self._changed_targets(self._anchors[-1][0], ordinary, sleeves, monthly=True)

    def event_dates(self):
        """Actual formation dates for each signed role, including its mandatory month-ends."""
        return {role: tuple(days) for role, days in self._decisions.items()}

    def daily_path(self):
        """Returns on last month's weights followed by the risk state seen on that close."""
        return tuple(self._daily_path)
