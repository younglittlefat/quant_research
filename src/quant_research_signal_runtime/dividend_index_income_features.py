"""Read contemporaneous index identity, issuer cash and original ETF quotes."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

import pandas as pd

from quant_research_signals.dividend_broader import _finite, _positive
from quant_research_signals.dividend_calendar_income import _is_date
from quant_research_signals.dividend_index_income import (
    INDEX_FAMILIES, ROLES, IndexFund, index_income_weights, index_representatives,
)
from .dividend_calendar_income_features import DividendCalendarIncomeFormations
from .dividend_capital_quality_features import CapitalStatements, named_bank_anchors
from .dividend_paid_history import _economic_history, _quote_history


_EVIDENCE = Path(__file__).parents[1] / "quant_research/data/dividend_index_benchmark_evidence.json"
_SCHEMA = "dividend_index_benchmark_evidence_v1"


class BenchmarkTimeline:
    """Version the benchmark by disclosure and effective dates, not current master membership."""

    def __init__(self, document):
        if document["schema"] != _SCHEMA or not isinstance(document["mappings"], list):
            raise ValueError("unknown dividend index evidence schema")
        self.records = defaultdict(list)
        for row in document["mappings"]:
            pub = row["publication"]
            effective = row["effective_date"]
            if (not (_is_date(pub) and _is_date(effective)) or not row["ts_code"] or not row["index_code"]
                    or not row["source_ref"] or not re.fullmatch("[0-9a-f]{64}", row["source_sha256"])):
                raise ValueError("invalid dividend index disclosure record")
            self.records[row["ts_code"]].append((effective, pub, row["index_code"]))

    def index_on(self, code, day):
        visible = [(effective, pub, index) for effective, pub, index in self.records.get(code, ())
                   if pub < day and effective <= day]
        if not visible:
            return None
        state = max((effective, pub) for effective, pub, _ in visible)
        indexes = {index for effective, pub, index in visible if (effective, pub) == state}
        return indexes.pop() if len(indexes) == 1 else None

    def in_scope(self, day):
        return {code for code in self.records if self.index_on(code, day) in INDEX_FAMILIES}


def issuer_cash_actions(fund):
    """Retain complete currency-per-record-share obligations backed by issuer notices."""
    valid = []
    for row in fund.itertuples(index=False):
        if (isinstance(row.source_ref, str) and row.source_ref and not row.conflict
                and _positive(row.cash_per_share)
                and all(_is_date(value) for value in (row.publication, row.record_date, row.ex_date, row.pay_date))
                and row.record_date < row.ex_date <= row.pay_date):
            valid.append((row.ts_code, row.publication, row.ex_date, row.pay_date))
    return tuple(valid)


def recently_paid(actions, day):
    cutoff = (pd.Timestamp(day) - pd.DateOffset(years=1)).strftime("%Y%m%d")
    return {code for code, publication, ex, pay in actions if publication < day and ex <= day and cutoff < pay <= day}


class DividendIndexIncomeFormations(DividendCalendarIncomeFormations):
    """Use the common bank anchor and the entire contemporaneous ETF snapshot."""

    def __init__(self, raw, stock, fund):
        super().__init__(raw, stock, fund)
        self.capital = CapitalStatements(raw)
        evidence = _EVIDENCE.read_bytes()
        self.index_evidence_sha256 = sha256(evidence).hexdigest()
        self.benchmarks = BenchmarkTimeline(json.loads(evidence))
        self.master = pd.read_parquet(raw / "etf_master.parquet", columns=["ts_code", "list_date", "delist_date"])
        self.master = self.master.set_index("ts_code", verify_integrity=True)
        self.cash_actions = issuer_cash_actions(fund)
        actions = fund.copy()
        # A provider-only row may flag an unresolved day but contributes no cash
        # or shares to any eligible fund's economic return.
        actions.loc[actions.source_ref.fillna("").eq(""), "conflict"] = True
        self.actions = {code: rows for code, rows in actions.groupby("ts_code", sort=False)}
        self.fund_quotes = {}
        self._quote_conflicts = []
        self._coverage = []
        self._representatives = []
        self._anchors = []

    def _quotes(self, code):
        if code not in self.fund_quotes:
            path = self.raw / "quotes_verified" / (code + ".parquet")
            self.fund_quotes[code] = _quote_history(self.raw, code, self.calendar) if path.is_file() else None
        return self.fund_quotes[code]

    def _tradeable(self, code, day, monthly, index_code):
        quote = self._quotes(code)
        if quote is None:
            return None, "missing_daily_history"
        close, _, adv20 = quote
        mark = close.at[day]
        if not _positive(mark):
            return None, "no_positive_daily_trade"
        if mark != monthly:
            self._quote_conflicts.append(dict(day=day, code=code, index_code=index_code,
                                              monthly_close=float(monthly), daily_close=float(mark), roles=ROLES))
            return None, "conflicting_daily_monthly_close"
        amount = adv20.at[day]
        if not _finite(amount):
            return None, "adv20_unavailable"
        if amount < 5_000_000:
            return None, "adv20_below_minimum"
        return amount, "eligible"

    def _funds_at(self, day):
        panel = pd.read_parquet(self.raw / "monthly_verified" / (day + ".parquet"),
                                columns=["ts_code", "data_type", "close_price", "volume"])
        panel = panel.loc[panel.data_type.eq("etf")].set_index("ts_code", verify_integrity=True)
        paid = recently_paid(self.cash_actions, day)
        relevant = paid | self.benchmarks.in_scope(day)
        eligible = []
        for code in sorted(relevant):
            index_code = self.benchmarks.index_on(code, day)
            if code not in self.master.index:
                reason = "etf_metadata_unavailable"
            else:
                start, end = self.master.loc[code, ["list_date", "delist_date"]]
                if not _is_date(start):
                    reason = "listing_date_unavailable"
                elif start > day or (_is_date(end) and end <= day):
                    reason = "not_listed"
                elif code not in panel.index:
                    reason = "missing_monthly_quote"
                elif not all(_positive(value) for value in panel.loc[code, ["close_price", "volume"]]):
                    reason = "no_positive_monthly_trade"
                elif code not in paid:
                    reason = "no_issuer_cash_paid"
                elif index_code is None:
                    reason = "index_history_unknown"
                elif index_code not in INDEX_FAMILIES:
                    reason = "known_outside_families"
                else:
                    amount, reason = self._tradeable(code, day, panel.at[code, "close_price"], index_code)
                    if amount is not None:
                        eligible.append(IndexFund(code, index_code, amount, start))
            self._coverage.append((day, code, index_code, reason))
        return index_representatives(eligible)

    def observe(self, day, sp, financial, targets):
        if day not in self.calendar or (self.last_day is not None and day <= self.last_day):
            raise ValueError("dividend index formations require increasing exchange session dates")
        if financial.index.has_duplicates:
            raise ValueError("duplicate latest annual report in dividend index formation")
        ordinary, seasonal, capital_core, _, daily = named_bank_anchors(self, self.capital, day, sp, financial, targets)
        self._anchors.append((day, ordinary, seasonal, capital_core))
        representatives = self._funds_at(day)
        self._representatives.append((day, representatives))
        for fund in representatives:
            close, reference, _ = self._quotes(fund.code)
            values, _, _ = _economic_history(close, reference, self.actions.get(fund.code), day, False)
            daily[fund.code] = values.iloc[-126:].to_numpy()
        weights = index_income_weights(ordinary, capital_core, representatives, daily)
        self.collect(day, weights)
        self.last_day = day

    def eligibility_records(self):
        return tuple(self._coverage)

    def monthly_representatives(self):
        return tuple(self._representatives)

    def monthly_anchors(self):
        return tuple((day, r.copy(), m.copy(), k.copy()) for day, r, m, k in self._anchors)

    def targets(self):
        if self._quote_conflicts:
            raise ValueError(f"unresolved ETF formation prices; no targets released: {self._quote_conflicts!r}")
        return super().targets()
