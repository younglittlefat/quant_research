"""Construct frozen-time inputs for the fixed bank-slot challenger batch."""
import pandas as pd

from quant_research_signals.dividend_broader import _finite, _positive
from quant_research_signals.dividend_challenger import BASE, NAMED_BANKS, challenger_weights
from .dividend_broader_features import PaidStockFormations, _Statements
from .dividend_paid_history import _economic_history, _quote_history


class BankStatements:
    """Keep separate histories for each metric's financial input fields."""

    def __init__(self, raw):
        dates = ["ts_code", "end_date", "ann_date", "f_ann_date"]
        book_fields = ["total_hldr_eqy_exc_min_int", "total_share"]
        assets_fields = ["total_assets"]
        earnings_fields = ["n_income_attr_p", "comp_type"]
        balance = pd.read_parquet(raw / "balance.parquet", columns=[*dates, *book_fields, *assets_fields])
        earnings = pd.read_parquet(raw / "income.parquet", columns=[*dates, *earnings_fields])
        balance = balance.loc[balance.ts_code.isin(NAMED_BANKS)]
        earnings = earnings.loc[earnings.ts_code.isin(NAMED_BANKS)]
        self.book = _Statements(balance, book_fields)
        self.assets = _Statements(balance, assets_fields)
        self.earnings = _Statements(earnings, earnings_fields)

    def advance(self, day):
        for source in (self.book, self.assets, self.earnings):
            source.advance(day)

    def features(self, code, period, day, period_start, price, history):
        if not isinstance(period, str) or not period.endswith("1231") or not period_start <= period < day:
            return None, None
        key = code, period
        equity, shares = self.book.visible.get(key, (None, None))
        book_to_price = None
        if _positive(equity) and _positive(shares):
            per_share = history.restate(period, day, equity / shares)
            if _positive(per_share):
                book_to_price = per_share / price
        profit, company = self.earnings.visible.get(key, (None, None))
        assets, = self.assets.visible.get(key, (None,))
        asset_profitability = profit / assets if company == "2" and _finite(profit) and _positive(assets) else None
        return book_to_price, asset_profitability


class ChallengerFormations(PaidStockFormations):
    """Read the unchanged R1 market archive and form all ten target roles together."""

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock)
        self.statements = BankStatements(raw)
        self.fund = fund.loc[fund.ts_code.eq(BASE)]
        self.base_close, self.base_reference, _ = _quote_history(raw, BASE, self.calendar)
        self.state = None
        self.last_index = None

    def observe(self, day, sp, financial, targets):
        index = self.calendar.get_loc(day)
        if self.last_index is not None and index <= self.last_index:
            raise ValueError("dividend challenger observations must follow the exchange calendar")
        if financial.index.has_duplicates:
            raise ValueError("duplicate dividend challenger annual statement")
        self.statements.advance(day)
        base, _, _ = _economic_history(self.base_close, self.base_reference, self.fund, day, False)
        daily_returns = {BASE: base.iloc[-126:].to_numpy()}
        eligible = list(self.eligible(day, sp, targets, NAMED_BANKS))
        rolling = set.union(*self.pool)
        start = (pd.Timestamp(day) - pd.DateOffset(months=18)).strftime("%Y%m%d")
        rows = []
        for data, history, adv in eligible:
            code = data.Index
            book = asset_profitability = None
            if code in NAMED_BANKS and code in financial.index:
                book, asset_profitability = self.statements.features(
                    code, financial.at[code, "end_date"], day, start, data.price, history)
            rows.append(dict(code=code, sector=data.sector, price=data.price, yield_ttm=data.yield_ttm,
                             stable_yield=data.stable_yield, adv20=adv, in_rolling_pool=code in rolling,
                             book_to_price=book, bank_asset_profitability=asset_profitability))
            daily_returns[code] = history.gross[max(0, index - 125):index + 1] - 1.
        elapsed = None if self.last_index is None else index - self.last_index
        weights, self.state = challenger_weights(day, rows, daily_returns, elapsed_sessions=elapsed, previous=self.state)
        self.last_index = index
        self.collect(day, weights)
