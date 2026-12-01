"""Prepare the existing paid history and trailing returns for dividend competition."""
import pandas as pd

from quant_research_signals.dividend_competition import competition_weights
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from .dividend_broader_features import PaidStockFormations
from .dividend_paid_history import _economic_history, _quote_history


class DividendCompetitionFormations(PaidStockFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.base_close, self.base_reference, _ = _quote_history(raw, BASE, self.calendar)
        self.last_day = None

    def observe(self, day, sp, financial, targets):
        index = self.calendar.get_loc(day)
        if self.last_day is not None and day <= self.last_day:
            raise ValueError("dividend competition observations must follow the exchange calendar")
        last_year = (pd.Timestamp(day) + pd.Timedelta(days=1)).year - 1
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns = {BASE: base.iloc[-126:].to_numpy()}
        rows = []
        for r, history, adv in self.eligible(day, sp, targets, NAMED_BANKS):
            code = r.Index
            rows.append(dict(code=code, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                             stable_yield=r.stable_yield, adv20=adv,
                             dps_by_year=history.annual_payments(day, last_year)))
            daily_returns[code] = history.gross[max(0, index - 125):index + 1] - 1.
        weights = competition_weights(rows, daily_returns)
        self.last_day = day
        self.collect(day, weights)
