"""Point-in-time sector, paid-quarter and portfolio-risk inputs for the dividend lane."""

import pandas as pd

from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS, sector_weights
from .dividend_broader_features import PaidStockFormations
from .dividend_search_features import _economic_history, _quote_history


class SectorFormations(PaidStockFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.base_close, self.base_reference, _ = _quote_history(raw, BASE, self.calendar)

    def observe(self, day, sp, financial, targets):
        index = self.calendar.get_loc(day)
        last_year = (pd.Timestamp(day) + pd.Timedelta(days=1)).year - 1
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns = {BASE: base.iloc[-63:].to_numpy()}
        rows = []
        for r, history, adv in self.eligible(day, sp, targets, NAMED_BANKS):
            code = r.Index
            rows.append(dict(code=code, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                             stable_yield=r.stable_yield, adv20=adv, trailing_wealth=history.wealth(index),
                             quarterly_dps=history.quarterly_payments(day, last_year)))
            daily_returns[code] = history.gross[max(0, index - 62):index + 1] - 1.
        self.collect(day, sector_weights(day, rows, daily_returns=daily_returns))
