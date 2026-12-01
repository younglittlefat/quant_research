"""Point-in-time inputs shared by the five dividend income/risk mechanisms."""
from quant_research_signals.dividend_income_risk import BASE, NAMED_BANKS, income_risk_weights
from .dividend_broader_features import PaidStockFormations
from .dividend_paid_history import _economic_history, _quote_history


class IncomeRiskFormations(PaidStockFormations):
    weight_model = staticmethod(income_risk_weights)

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.base_close, self.base_reference, _ = _quote_history(raw, BASE, self.calendar)
        self.state = None

    def observe(self, day, sp, financial, targets):
        index = self.calendar.get_loc(day)
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns = {BASE: base.iloc[-126:].to_numpy()}
        # Consuming eligible advances the shared 24-formation membership once. Names
        # supplied separately for the bank anchor do not enter that membership.
        eligible = list(self.eligible(day, sp, targets, NAMED_BANKS))
        rolling = set.union(*self.pool)
        rows = []
        for r, history, adv in eligible:
            code = r.Index
            rows.append(dict(code=code, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                             stable_yield=r.stable_yield, adv20=adv, in_rolling_pool=code in rolling))
            daily_returns[code] = history.gross[max(0, index - 125):index + 1] - 1.
        weights, self.state = self.weight_model(day, rows, daily_returns, self.state)
        self.collect(day, weights)
