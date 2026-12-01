"""Resolve each annual capital input from its own point-in-time field history."""
import pandas as pd

from quant_research_signals.dividend_broader import _finite, _positive
from quant_research_signals.dividend_calendar_income import historical_record_months, seasonal_bank_anchors
from quant_research_signals.dividend_capital_quality import CapitalFeatures, book_growth_target, capital_quality_weights
from quant_research_signals.dividend_income_risk import named_bank_rows, stable_stock_rows
from quant_research_signals.dividend_sectors import BASE, NAMED_BANKS
from .dividend_broader_features import _Statements
from .dividend_calendar_income_features import DividendCalendarIncomeFormations, stock_record_score
from .dividend_paid_history import _economic_history


_STATEMENT_FIELDS = {
    "income": ("n_income_attr_p", "comp_type"),
    "balance": ("total_hldr_eqy_exc_min_int", "total_assets", "total_share"),
    "cashflow": ("n_cashflow_act",),
}


def _capital_ratio(equity, assets):
    return equity / assets if _positive(equity) and _positive(assets) else None


class CapitalStatements:
    def __init__(self, raw):
        dates = ["ts_code", "end_date", "ann_date", "f_ann_date"]
        self.fields = {}
        for table, fields in _STATEMENT_FIELDS.items():
            rows = pd.read_parquet(raw / (table + ".parquet"), columns=[*dates, *fields])
            for field in fields:
                # A simultaneous conflict in one field cannot disqualify another.
                self.fields[field] = _Statements(rows, [field])

    def advance(self, day):
        for source in self.fields.values():
            source.advance(day)

    def _at(self, field, code, period):
        return self.fields[field].visible.get((code, period), (None,))[0]

    def _per_share(self, value, code, period, day, history):
        shares = self._at("total_share", code, period)
        if not _positive(value) or not _positive(shares):
            return None
        amount = history.restate(period, day, value / shares)
        return amount if _positive(amount) else None

    def features(self, code, sector, day, period, earliest_period, history):
        if not isinstance(period, str) or not period.endswith("1231") or not earliest_period <= period < day:
            return CapitalFeatures()
        company = self._at("comp_type", code, period)
        bank = company == "2" and sector == "银行"
        ordinary = company == "1" and sector not in ("银行", "非银金融")
        if not (bank or ordinary):
            return CapitalFeatures()
        profit = self._at("n_income_attr_p", code, period)
        eps = self._per_share(profit, code, period, day, history)
        if ordinary:
            operating_cash = self._at("n_cashflow_act", code, period)
            return CapitalFeatures(ordinary=True, profit=profit, eps=eps,
                                   operating_cash=operating_cash if _finite(operating_cash) else None)
        prior = str(int(period[:4]) - 1) + "1231"
        if self._at("comp_type", code, prior) != company:
            return CapitalFeatures(bank=True, profit=profit, eps=eps)
        prior_profit = self._at("n_income_attr_p", code, prior)
        equity = self._at("total_hldr_eqy_exc_min_int", code, period)
        prior_equity = self._at("total_hldr_eqy_exc_min_int", code, prior)
        return CapitalFeatures(
            bank=True, profit=profit, prior_profit=prior_profit, eps=eps,
            prior_eps=self._per_share(prior_profit, code, prior, day, history),
            book_per_share=self._per_share(equity, code, period, day, history),
            prior_book_per_share=self._per_share(prior_equity, code, prior, day, history),
            equity_ratio=_capital_ratio(equity, self._at("total_assets", code, period)),
            prior_equity_ratio=_capital_ratio(prior_equity, self._at("total_assets", code, prior)),
        )


def named_bank_anchors(observer, statements, day, sp, financial, targets):
    """Prepare the frozen R/H04/K02 anchors without evaluating any satellite universe."""
    index = observer.calendar.get_loc(day)
    statements.advance(day)
    months = historical_record_months(day)
    start = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
    rows = []
    daily = {}
    for data, history, adv in observer.eligible(day, sp.loc[sp.index.isin(NAMED_BANKS)], targets, NAMED_BANKS):
        code = data.Index
        period = financial.at[code, "end_date"] if code in financial.index else None
        rows.append(dict(code=code, sector=data.sector, price=data.price, yield_ttm=data.yield_ttm,
                         stable_yield=data.stable_yield, adv20=adv,
                         record_income_score=stock_record_score(history, day, months, data.price),
                         capital=statements.features(code, data.sector, day, period, start, history)))
        daily[code] = history.gross[max(0, index - 125):index + 1] - 1.
    stable = stable_stock_rows(rows)
    banks = named_bank_rows(stable)
    ordinary, seasonal, _ = seasonal_bank_anchors(stable, observer.issuer.score(day, months))
    capital_core = book_growth_target(ordinary, seasonal, banks.values())
    base, _, _ = _economic_history(observer.base_close, observer.base_reference, observer.fund, day, False)
    daily[BASE] = base.iloc[-126:].to_numpy()
    return ordinary, seasonal, capital_core, banks, daily


class DividendCapitalQualityFormations(DividendCalendarIncomeFormations):
    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self.statements = CapitalStatements(raw)
        self.state = None

    def observe(self, day, sp, financial, targets):
        if day not in self.calendar or (self.last_day is not None and day <= self.last_day):
            raise ValueError("capital quality formations must follow the exchange calendar")
        if financial.index.has_duplicates:
            raise ValueError("duplicate latest annual report in dividend capital quality")
        self.statements.advance(day)
        start = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        months = historical_record_months(day)
        rows = []
        for data, history, adv in self.eligible(day, sp, targets, NAMED_BANKS):
            code = data.Index
            period = financial.at[code, "end_date"] if code in financial.index else None
            capital = self.statements.features(code, data.sector, day, period, start, history)
            record = stock_record_score(history, day, months, data.price) if code in NAMED_BANKS else None
            rows.append(dict(code=code, sector=data.sector, price=data.price, yield_ttm=data.yield_ttm,
                             stable_yield=data.stable_yield, adv20=adv, record_income_score=record, capital=capital))
        weights, self.state = capital_quality_weights(day, rows, self.issuer.score(day, months), self.state)
        self.last_day = day
        self.collect(day, weights)
