"""Form calendar-income scores from historic stock and issuer ETF record dates."""
from math import prod

from quant_research_signals.dividend_calendar_income import (
    _is_date, calendar_income_weights, historical_record_months, record_income_score, record_month_amounts,
)
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from .dividend_broader_features import PaidStockFormations
from .dividend_features import fund_registry
from .dividend_paid_history import _economic_history, _quote_history


def stock_record_score(history, day, months, price):
    def restate(record, cash):
        return history.restate(record, day, cash)

    amounts = record_month_amounts(day, months, history.cash_rows, restate)
    return record_income_score(amounts, price)


class IssuerRecordHistory:
    """Use only the reports attributed to this ETF's issuer for cash and units."""

    def __init__(self, fund, close, reference, *, discovery_from, observation_cutoff):
        self.close, self.reference = close, reference
        self.coverage_start = discovery_from.replace("-", "")
        self.coverage_end = observation_cutoff.replace("-", "")
        base = fund.loc[fund.ts_code.eq(BASE) & fund.publication.map(_is_date)]
        attributed = base.source_ref.notna() & base.source_ref.ne("")
        self.issuer = base.loc[attributed]
        self.unconfirmed = base.loc[~attributed]

    def score(self, day, months):
        if months[0] + "01" < self.coverage_start or day > self.coverage_end:
            return None
        _, terms, unresolved = _economic_history(self.close, self.reference, self.issuer, day, False)
        issuer = self.issuer.loc[self.issuer.publication.lt(day)]
        rows = [(r.record_date, r.ex_date, r.pay_date, r.cash_per_share, r.conflict or r.ex_date in unresolved)
                for r in issuer.itertuples(index=False)]
        # Provider-only amounts are never credited. A visible unidentified action can
        # still prevent an inference that the relevant record month had zero cash.
        pending = self.unconfirmed.loc[self.unconfirmed.publication.lt(day)]
        rows.extend((r.record_date, r.ex_date, r.pay_date, None, True) for r in pending.itertuples(index=False))

        def restate(record, cash):
            if any(record < ex <= day for ex in unresolved):
                return None
            return cash / prod(1 + shares for ex, (_, shares) in terms.items() if record < ex <= day)

        amounts = record_month_amounts(day, months, rows, restate)
        return record_income_score(amounts, self.close.at[day])


class DividendCalendarIncomeFormations(PaidStockFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.base_close, self.base_reference, _ = _quote_history(raw, BASE, self.calendar)
        registry = fund_registry()
        self.issuer = IssuerRecordHistory(fund, self.base_close, self.base_reference,
                                          discovery_from=registry["discovery_from"],
                                          observation_cutoff=registry["observation_cutoff"])
        self.last_day = None

    def monthly_inputs(self, day, sp, targets):
        """Prepare the visible inputs needed by the month-end calendar policy."""
        index = self.calendar.get_loc(day)
        if self.last_day is not None and day <= self.last_day:
            raise ValueError("dividend calendar observations must follow the exchange calendar")
        months = historical_record_months(day)
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns = {BASE: base.iloc[-126:].to_numpy()}
        rows = []
        for r, history, adv in self.eligible(day, sp, targets, NAMED_BANKS):
            code = r.Index
            rows.append(dict(code=code, sector=r.sector, price=r.price, yield_ttm=r.yield_ttm,
                             stable_yield=r.stable_yield, adv20=adv,
                             record_income_score=stock_record_score(history, day, months, r.price)))
            daily_returns[code] = history.gross[max(0, index - 125):index + 1] - 1.
        self.last_day = day
        return rows, daily_returns, self.issuer.score(day, months)

    def observe(self, day, sp, financial, targets):
        weights = calendar_income_weights(*self.monthly_inputs(day, sp, targets))
        self.collect(day, weights)
