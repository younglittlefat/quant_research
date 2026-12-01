"""Build L-batch bank peer prices and the frozen Treasury comparison series."""
from quant_research_signals.dividend_relative_value import TREASURY, relative_value_weights
from .dividend_calendar_income_features import DividendCalendarIncomeFormations
from .dividend_paid_history import _economic_history, _quote_history


class DividendRelativeValueFormations(DividendCalendarIncomeFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self.treasury = fund.loc[fund.ts_code.eq(TREASURY)]
        self.treasury_close, self.treasury_reference, _ = _quote_history(raw, TREASURY, self.calendar)

    def observe(self, day, sp, financial, targets):
        rows, daily, record_score = self.monthly_inputs(day, sp.loc[sp.sector.eq("银行")], targets)
        bond, _, _ = _economic_history(self.treasury_close, self.treasury_reference, self.treasury, day, False)
        daily[TREASURY] = bond.iloc[-126:].to_numpy()
        self.collect(day, relative_value_weights(rows, daily, record_score))
