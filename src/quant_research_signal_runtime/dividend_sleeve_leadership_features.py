"""Mark lagged, frozen dividend sleeve targets before choosing the next month's mix."""
from collections import deque

from quant_research_signals.dividend_calendar_income import _allocate
from quant_research_signals.dividend_intramonth import weighted_daily_return
from quant_research_signals.dividend_profit_leaders import NETWORK_SECTORS, _by_income, profit_leader_weights
from quant_research_signals.dividend_sectors import BASE
from quant_research_signals.dividend_sleeve_leadership import ROLES, THIRD, sleeve_leadership_weights
from .dividend_paid_history import _economic_history
from .dividend_profit_leader_features import DividendProfitLeaderFormations


class LaggedDividendSleeveFormations(DividendProfitLeaderFormations):
    """Mark each session on the portfolios last published before that session."""

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self._base_actions = dict(tuple(self.fund.groupby('ex_date', sort=False)))
        self._recent = deque(maxlen=126)
        self._prior = {}
        self._sleeves = []

    def _conflict_roles(self, leader):
        return self.roles

    def _previous_marks(self, day):
        if not self._prior:
            return
        codes = set().union(*(weights.keys() for weights in self._prior.values())) - {BASE}
        for i in range(self.calendar.get_loc(self.last_day) + 1, self.calendar.get_loc(day) + 1):
            date = self.calendar[i]
            adjacent = slice(i - 1, i + 1)
            fund, _, _ = _economic_history(self.base_close.iloc[adjacent], self.base_reference.iloc[adjacent],
                                           self._base_actions.get(date), date, False)
            values = {BASE: float(fund.iat[-1])}
            for code in sorted(codes):
                security = self.stock(code)
                security.advance(date)
                values[code] = float(security.gross[i] - 1.)
            yield date, {name: weighted_daily_return(weights, values) for name, weights in self._prior.items()}

    def _mark_previous(self, day):
        for _, values in self._previous_marks(day):
            self._recent.append(values)

    def observe(self, day, sp, financial, targets):
        self._mark_previous(day)
        super().observe(day, sp, financial, targets)

    def record_sleeves(self, portfolios, observed=None):
        self._prior = portfolios if observed is None else {name: portfolios[name] for name in observed}
        self._sleeves.append((self._anchors[-1][0], portfolios.copy()))

    def monthly_sleeves(self):
        return tuple(self._sleeves)


class DividendSleeveLeadershipFormations(LaggedDividendSleeveFormations):
    roles = ROLES

    def weight_model(self, ordinary, seasonal, capital_core, banks, leaders, daily):
        matched = profit_leader_weights(ordinary, seasonal, capital_core, banks, leaders, daily)
        network = []
        for sector in NETWORK_SECTORS:
            rows = [row for row in leaders if row['sector'] == sector]
            if rows:
                network.append(min(rows, key=lambda row: (-row['profit'], *_by_income(row)))['code'])
        self.record_sleeves({'K': capital_core, 'V': matched['DSM02'], 'G': matched['DSM04'],
                             'U': _allocate(capital_core, network, THIRD)})
        return sleeve_leadership_weights(ordinary, self._prior, list(self._recent))
