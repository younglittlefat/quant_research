from decimal import Decimal
from importlib.resources import files
import json
import re

import numpy as np
import pandas as pd
import pytest

from quant_research.core.audit import audit_cash_account
from quant_research.core.experiment import EvidenceError
from quant_research.markets.book import CashMarket
from quant_research.markets.cash_account import replay, tax_rate
from quant_research.markets.dividend_income import DividendTaxBook, _date
from quant_research.markets.trading_units import BOARD


STOCK = "600000.SH"
ETF = "510880.SH"
OTHER_ETF = "510300.SH"
PRINCIPAL = 1_000_000.


def test_action_date_literals_keep_nanosecond_and_fallback_semantics():
    for value in ("20240229", "2024-02-29", "2024-02-29 00:00:00", "1677-09-22", "2262-04-11",
                  "2024-02-29T12:00:00+08:00", "1677-09-21", "2262-04-12", "20190229",
                  "2024-00-00 00:00:00", "no exchange date", None, pd.NaT, 20240229):
        expected = pd.to_datetime(value, errors="coerce")
        actual = _date(value)
        assert type(actual) is type(expected)
        if isinstance(expected, pd.Timestamp):
            assert actual == expected and actual.unit == expected.unit
        else:
            assert actual is expected


def market(dates, prices, *, stocks=(STOCK,), actions=(), issues=()):
    days = pd.DatetimeIndex(dates)
    codes = list(prices)
    close = np.column_stack([np.broadcast_to(prices[code], (len(days),)) for code in codes])
    arrays = dict(open=close.copy(), close=close, pre_close=close.copy(), volume=np.full_like(close, 1e8),
                  adv20=np.full_like(close, 1e9), up_limit=close*1.1, down_limit=close*.9)
    return CashMarket(days, codes, set(stocks), arrays, list(actions), list(issues), set(), {}, {})


def event(code, record, ex, pay, cash, event_id="D", **extra):
    return dict(event_id=event_id, ts_code=code, record_date=pd.Timestamp(record), ex_date=pd.Timestamp(ex),
                pay_date=pd.Timestamp(pay), pay_session=pd.Timestamp(pay), cash_per_share=cash,
                share_ratio=0., taxable_bonus_per_share=0., share_available_date=None,
                source_ref="golden:issuer", **extra)


class Orders:
    def __init__(self, schedule):
        self.schedule = {pd.Timestamp(day): requests for day, requests in schedule.items()}

    def requests(self, formation, day, quantities):
        return self.schedule.get(day, {})

    def on_fill(self, code, day, fill, quantity):
        pass


def buy(weight):
    return {"target_weight": weight, "reason": "golden_purchase"}


def sell(quantity):
    return {"sale_quantity": quantity, "reason": "golden_sale"}


def run(m, orders, *, initial_cash=PRINCIPAL, audit=True, **kwargs):
    result = replay(m, orders, initial_cash=initial_cash, start=m.calendar[0], end=m.calendar[-1],
                    execution_units=BOARD, dividend_income=True, **kwargs)
    if audit:
        assert audit_cash_account(result, initial_cash=initial_cash, execution_units=BOARD)["status"] == "passed"
    return result


def test_large_fill_still_defers_small_reversal_and_exact_ceiling_allows_it():
    days = pd.bdate_range("2024-01-02", periods=6)
    account = run(market(days, {STOCK: 10.}), Orders({
        days[1]: {STOCK: buy(.0105)},
        days[2]: {STOCK: sell(100)},
        days[3]: {STOCK: sell(200)},
    }))
    assert account["orders"].fill_quantity.tolist() == [1000, 0, -200]
    assert account["orders"].status.tolist() == ["filled", "adjacent_reversal_cooldown", "filled"]


def test_stock_golden_cash_receivable_and_short_holding_tax():
    days = pd.bdate_range("2024-01-02", periods=8)
    m = market(days, {STOCK: [10., 10., 10., 9., 9., 9., 9., 9.]},
               actions=[event(STOCK, days[2], days[3], days[5], 1.)])
    orders = Orders({days[1]: {STOCK: buy(.0105)}, days[6]: {STOCK: sell(1000)}})
    r = run(m, orders)
    d = r["daily_equity"].set_index("trade_date")
    assert r["orders"].fill_quantity.tolist() == [1000, -1000]
    assert r["corporate_actions"].cash.tolist() == [1000., 1000.]
    assert d.receivable_cny.tolist() == [0., 0., 0., 1000., 1000., 0., 0., 0.]
    assert d.loc[days[3], "nav_cny"] == d.loc[days[2], "nav_cny"]
    assert d.loc[days[5], "cash_cny"] - d.loc[days[4], "cash_cny"] == 1000.
    assert d.loc[days[6], "dividend_tax_payable_cny"] == 200.
    assert d.loc[days[7], "dividend_tax_paid_cny"] == 200.
    assert d.loc[days[7], "dividend_tax_payable_cny"] == 0.
    assert d.loc[days[6], "nav_cny"] == pytest.approx(d.loc[days[7], "nav_cny"])
    row = r["tax_ledger"].iloc[0]
    assert (row.trade_date, row.deduction_due_date, row.collection_date) == (days[6], days[7], days[7])
    assert 1000. - row.tax_cny == 800.
    forged = {**r, "tax_ledger": r["tax_ledger"].assign(collection_date=days[6])}
    with pytest.raises(EvidenceError, match="before its deduction"):
        audit_cash_account(forged, initial_cash=PRINCIPAL, execution_units=BOARD)


def test_passive_base_only_buys_available_cash_after_a_gap_and_payment():
    from quant_research.lanes.dividend_income import DividendIncomeResearch
    from types import SimpleNamespace

    days = pd.bdate_range("2024-01-02", periods=8)
    m = market(days, {ETF: [10., 10., 12., 11., 11., 11., 11., 11.]}, stocks=(),
               actions=[event(ETF, days[2], days[3], days[5], 1.)])
    targets = pd.DataFrame(dict(formation_date=days[:-1], ts_code=ETF, target_weight=1., priority=0))
    account = DividendIncomeResearch.account(SimpleNamespace(market=m), "base", targets,
        start=days[0], end=days[-1], initial_cash=PRINCIPAL, multiple=1., delay=1)
    assert audit_cash_account(account, initial_cash=PRINCIPAL, execution_units=BOARD)["status"] == "passed"
    requests = account["orders"].set_index("trade_date")
    assert requests.requested_quantity.ge(0).all() and requests.fill_quantity.ge(0).all()
    assert requests.loc[days[1], "fill_quantity"] > 0
    assert requests.loc[days[2]:days[5], "fill_quantity"].eq(0).all()
    assert requests.loc[days[6], "fill_quantity"] > 0


def test_dividend_targets_execute_in_declared_order_when_weights_tie():
    from quant_research.lanes.dividend_income import DividendTargets

    day = pd.Timestamp("2024-01-31")
    targets = pd.DataFrame(dict(formation_date=[day, day], ts_code=[ETF, OTHER_ETF],
                                target_weight=[.5, .5], priority=[0, 1]))
    requests = DividendTargets(targets).requests(day, day + pd.Timedelta(days=1), {})
    assert requests[ETF]["priority"] == 0 and requests[OTHER_ETF]["priority"] == 1
    with pytest.raises(ValueError, match="priority"):
        DividendTargets(targets.assign(priority=0))


def test_record_ex_payment_are_independent_across_year_end_and_sale():
    days = pd.DatetimeIndex(["2024-12-23", "2024-12-24", "2024-12-26", "2024-12-27",
                             "2024-12-31", "2025-01-02", "2025-01-03", "2025-01-06"])
    m = market(days, {STOCK: [10., 10., 10., 10., 9., 9., 9., 9.]},
               actions=[event(STOCK, days[2], days[4], days[6], 1.)])
    continuous = run(m, Orders({days[1]: {STOCK: buy(.0105)}, days[3]: {STOCK: sell(1000)}}))
    equity = continuous["daily_equity"].set_index("trade_date")
    assert equity.receivable_cny.tolist() == [0., 0., 0., 0., 1000., 1000., 0., 0.]
    assert equity.loc[days[4], "positions"] == 0
    assert continuous["tax_ledger"].iloc[0].tax_cny == 200.
    assert continuous["tax_ledger"].iloc[0].trade_date == days[3]
    assert continuous["tax_ledger"].iloc[0].collection_date == days[4]
    assert equity.loc[days[4], "nav_cny"] - equity.loc[days[3], "nav_cny"] == 1000.
    independent = replay(m, Orders({}), start=days[5], end=days[-1], initial_cash=PRINCIPAL,
                         dividend_income=True, execution_units=BOARD)
    assert independent["corporate_actions"].empty
    assert independent["daily_equity"].cash_cny.tolist() == [PRINCIPAL]*3


def test_two_stock_lots_fifo_partial_sale_and_potential_tax():
    days = pd.DatetimeIndex(["2023-01-02", "2023-01-03", "2024-02-01", "2024-04-01",
                             "2024-04-02", "2024-04-03", "2024-04-05", "2024-04-08",
                             "2025-02-03"])
    m = market(days, {STOCK: [10., 10., 10., 10., 9., 9., 9., 9., 9.]},
               actions=[event(STOCK, days[3], days[4], days[5], 1.)])
    r = run(m, Orders({days[1]: {STOCK: buy(.0055)}, days[2]: {STOCK: buy(.0105)}, days[6]: {STOCK: sell(600)}}))
    assert r["orders"].fill_quantity.tolist() == [500, 500, -600]
    tax = r["tax_ledger"]
    assert list(zip(tax.acquired, tax.quantity, tax.rate, tax.tax_cny)) == [
        (days[1], 500, 0., 0.), (days[2], 100, .1, 10.)]
    equity = r["daily_equity"].set_index("trade_date")
    assert equity.loc[days[6], "dividend_tax_payable_cny"] == 10.
    assert equity.loc[days[6], "potential_dividend_tax_cny"] == 40.
    assert equity.loc[days[6], "net_liquidation_nav_cny"] == equity.loc[days[6], "nav_cny"] - 40.
    assert equity.loc[days[-1], "potential_dividend_tax_cny"] == 0.


@pytest.mark.parametrize(("acquired", "transferred", "rate"), [
    ("2024-01-31", "2024-02-29", .2), ("2024-01-31", "2024-03-01", .1),
    ("2024-01-31", "2025-01-31", .1), ("2024-01-31", "2025-02-01", 0.),
    ("2024-02-29", "2025-02-28", .1), ("2024-02-29", "2025-03-01", 0.),
])
def test_fifo_tax_natural_month_year_and_leap_day(acquired, transferred, rate):
    assert tax_rate(acquired, transferred) == rate


def test_fifo_stock_settlement_uses_day_net_and_multiple_dividends():
    book = DividendTaxBook(tax_rate)
    d = pd.bdate_range("2025-03-03", periods=6)
    assert book.settle(d[0], d[1], [(STOCK, 500)]) == {}
    book.record(event(STOCK, d[0], d[1], d[2], .4, "first"))
    assert book.settle(d[1], d[2], [(STOCK, -500), (STOCK, 500)]) == {}
    assert book.rows == []
    book.record(event(STOCK, d[1], d[2], d[3], .6, "second"))
    book.settle(d[2], d[3], [(STOCK, -500), (STOCK, 600)])
    assert book.potential(d[2]) == 100.
    assert book.settle(d[3], d[4], [(STOCK, -600), (STOCK, 100)]) == {STOCK: 100.}
    assert [(row["event_id"], row["acquired"], row["quantity"], row["tax_cny"]) for row in book.rows] == [
        ("first", d[0], 500, 40.), ("second", d[0], 500, 60.)]
    assert book.collect(d[3], 1000.) == 0.
    assert book.collect(d[4], 30.) == 0.
    assert book.payable == 100.
    assert book.collect(d[5], 1000.) == 100.
    assert [row["collection_date"] for row in book.rows] == [d[5]]*2
    assert book.potential(d[5]) == 0.


def etf_registry():
    return json.loads(files("quant_research").joinpath("data/dividend_income_etf_actions.json").read_text("utf-8"))


def test_etf_registry_separates_payout_dates_split_clocks_and_cutoff():
    registry = etf_registry()
    cash = registry["cash_actions"]
    assert len({row["event_id"] for row in cash}) == len(cash)
    assert sorted(row["pay_date"][:4] for row in cash if row["ts_code"] == ETF) == [
        str(year) for year in range(2016, 2027)]
    for row in cash:
        assert row["announcement_date"] <= row["record_date"] < row["ex_date"] <= row["pay_date"] <= registry["observation_cutoff"]
        assert Decimal(row["cash_per_record_share"]) * 10 == Decimal(row["announced_cash_per_10_shares"])
        assert re.fullmatch("[0-9a-f]{64}", row["source_sha256"])
        assert row["source_ref"].startswith("https://") and row["source_bytes"] > 0
    pending = {row["ts_code"]: row for row in registry["announced_after_cutoff_effect"]}
    assert pending["510050.SH"]["record_date"] == "2026-12-01"
    assert pending["512700.SH"]["record_date"] == "2026-11-30"
    assert all(row["ex_date"] > registry["observation_cutoff"] for row in pending.values())
    dividend_after_split = next(row for row in registry["unresolved_cash_actions"]
                                if row["ts_code"] == "159922.SZ" and row["record_date"] == "2024-11-29")
    assert dividend_after_split["pay_date"] is None and dividend_after_split["fund_transfer_date"] == "2024-12-03"
    assert dividend_after_split["record_share_unit"] == "post_split"
    split = next(row for row in registry["share_actions"]
                 if row["ts_code"] == "159922.SZ" and row["record_date"] == "2024-11-29")
    assert Decimal(split["post_split_shares_per_old_share"]) == Decimal("2.5")
    assert split["effective_date"] == dividend_after_split["ex_date"]
    corrections = {(row["ts_code"], row["provider_ex_date"]): row["official_ex_date"]
                   for row in registry["provider_ex_date_corrections"]}
    assert corrections == {("159919.SZ", "20210910"): "2021-09-13",
                           ("512700.SH", "20200324"): "2020-03-25"}


def test_510880_cash_uses_investor_date_and_cannot_fund_opening_trade_that_day():
    days = pd.bdate_range("2026-01-19", "2026-01-27")
    notice = next(row for row in etf_registry()["cash_actions"]
                  if row["event_id"] == "510880.SH_20260121_cash")
    action = event(ETF, notice["record_date"], notice["ex_date"], notice["pay_date"],
                   Decimal(notice["cash_per_record_share"]), notice["event_id"])
    m = market(days, {ETF: [3.18, 3.18, 3.037, 3.037, 3.037, 3.037, 3.037], OTHER_ETF: 31.1}, stocks=(),
               actions=[dict(action, source_ref=notice["source_ref"])])
    r = run(m, Orders({"2026-01-20": {ETF: buy(1.)}, "2026-01-22": {ETF: sell(1000)},
                       "2026-01-26": {OTHER_ETF: buy(1.)}, "2026-01-27": {OTHER_ETF: buy(1.)}}),
            initial_cash=3190.)
    assert r["orders"].fill_quantity.tolist() == [1000, -1000, 0, 100]
    assert r["tax_ledger"].empty
    assert r["corporate_actions"].cash.tolist() == [143., 143.]
    assert r["corporate_actions"].entitled_quantity.tolist() == [1000, 1000]
    assert r["corporate_actions"].security_type.tolist() == ["etf", "etf"]
    cash = r["accounting"].set_index("trade_date")
    assert cash.settlement_cashflow.tolist() == [0., 0., 0., 0., 0., 143., 0.]
    assert cash.receivables.tolist() == [0., 0., 143., 143., 143., 0., 0.]


def test_account_observation_is_immutable_and_delay_two_uses_formation_holdings():
    days = pd.bdate_range("2024-01-02", periods=7)
    m = market(days, {STOCK: [10., 10., 10., 10., 10., 9., 9.], ETF: 3.},
               actions=[event(STOCK, days[4], days[5], days[6], 1.)])

    class Observe(Orders):
        seen = {}

        def requests_with_account(self, formation, day, observation):
            assert observation.as_of == formation
            self.seen[day] = observation
            return self.schedule.get(day, {})

    p = Observe({days[2]: {STOCK: buy(.0105), ETF: buy(.008)}})
    r = run(m, p, delay=2)
    assert not p.seen[days[3]].held
    before_record = p.seen[days[5]]
    assert before_record.as_of == days[3]
    assert before_record.close == {STOCK: 10., ETF: 3.}
    assert before_record.lots[STOCK][0].acquired == days[2]
    assert before_record.lots[STOCK][0].available == days[3]
    assert before_record.lots[STOCK][0].taxable_per_share == 0.
    assert before_record.nav_cny == r["daily_equity"].set_index("trade_date").loc[days[3], "nav_cny"]
    assert p.seen[days[6]].lots[STOCK][0].taxable_per_share == 1.
    assert p.seen[days[6]].receivable_cny == 0.
    with pytest.raises(TypeError):
        before_record.held[STOCK] = 0


def test_unresolved_held_right_blocks_audit_even_after_sale():
    days = pd.bdate_range("2024-01-02", periods=7)
    unknown = event(STOCK, days[2], days[4], days[5], None)
    m = market(days, {STOCK: 10., ETF: 3.}, actions=[unknown],
               issues=[dict(ts_code=ETF, record_date=days[2], error="unresolved unheld ETF share conversion")])
    r = run(m, Orders({days[1]: {STOCK: buy(.0105)}, days[3]: {STOCK: sell(1000)}}), audit=False)
    assert r["corporate_action_issues"].set_index("ts_code").affects_positions.to_dict() == {ETF: False, STOCK: True}
    assert r["positions"].position_after.max() == 1000
    assert r["corporate_actions"].empty
    with pytest.raises(EvidenceError, match="held corporate action unresolved"):
        audit_cash_account(r, initial_cash=PRINCIPAL, execution_units=BOARD)


@pytest.mark.parametrize("multiple", [1., 2.])
def test_mixed_cost_uses_adverse_fill_prices_and_fixed_statutory_rates(multiple):
    days = pd.bdate_range("2023-08-24", "2023-08-30")
    m = market(days, {STOCK: 10., ETF: 3.})
    r = run(m, Orders({days[1]: {STOCK: buy(.0105), ETF: buy(.0033)},
                       days[2]: {STOCK: sell(1000), ETF: sell(1000)}}),
            cost_multiple=multiple)
    slips = .0005 * multiple
    for row in r["orders"].itertuples():
        sale = row.fill_quantity < 0
        stock = row.ts_code == STOCK
        assert row.execution_price == pytest.approx(row.raw_open_price * (1-slips if sale else 1+slips))
        notional = abs(row.fill_quantity) * row.execution_price
        assert row.slippage_cny == pytest.approx(abs(row.fill_quantity) * row.raw_open_price * slips)
        commission = max(5., notional*.001*multiple)
        statutory = notional*(.00001 + (.0005 if sale else 0.)) if stock else 0.
        assert row.fee_cny == pytest.approx(commission+statutory)


def reverse_split_event(**changes):
    source = next(row for row in etf_registry()["share_actions"]
                  if row["event_id"] == "510100.SH_20250310_split")
    action = {key: source[key] for key in ("ts_code", "event_id", "source_ref", "source_sha256", "record_date")}
    action.update(action_type="etf_reverse_split", ex_date=source["effective_date"],
                  conversion_ratio=source["post_split_shares_per_old_share"],
                  conversion_rounding=source["investor_rounding"],
                  conversion_confirmation_sha256=source["confirmation"]["source_sha256"])
    return {**action, **changes}


def test_confirmed_etf_reverse_split_uses_account_ceiling_and_no_cash_or_tax():
    code = "510100.SH"
    days = pd.bdate_range("2025-02-28", "2025-03-12")
    dates = pd.Timestamp("2025-03-10"), pd.Timestamp("2025-03-11")
    m = market(days, {code: np.where(days < dates[0], 10., 20.)}, stocks=(),
               actions=[reverse_split_event()])
    requests = {day: {code: buy(float(i + .5) * .001)}
                for i, day in enumerate(pd.bdate_range("2025-03-03", "2025-03-07"), start=1)}
    requests[dates[1]] = {code: sell(249)}
    r = run(m, Orders(requests))
    orders = r["orders"]
    assert orders.fill_quantity.tolist() == [100] * 5 + [-249]
    assert not orders.trade_date.eq(dates[0]).any()
    assert orders.dividend_tax_cny.sum() == 0.
    assert r["tax_ledger"].empty
    action = r["corporate_actions"].iloc[0]
    assert r["corporate_actions"].phase.tolist() == ["etf_reverse_split"]
    assert action.entitled_quantity == action.shares_before == 500
    # Each 100-share lot would individually round to 50; the confirmed rule
    # rounds the single investor balance, producing 249 shares.
    assert action.shares == -251 and action.shares_after == 249 and action.cash == 0.
    assert action.conversion_ratio == "0.49719902"
    assert pd.isna(action.pay_date)
    session = r["positions"].loc[r["positions"].trade_date.eq(dates[0])].iloc[0]
    assert (session.position_before, session.position_adjustment, session.position_after) == (500, -251, 249)
    equity = r["daily_equity"].set_index("trade_date")
    assert equity.at[dates[0], "cash_cny"] == equity.at[pd.Timestamp("2025-03-07"), "cash_cny"]
    assert equity.at[dates[0], "receivable_cny"] == 0.
    assert equity.at[dates[0], "nav_cny"] - equity.at[pd.Timestamp("2025-03-07"), "nav_cny"] == -20.


@pytest.mark.parametrize(("patch", "record_gap", "reason"), [
    ({"conversion_confirmation_sha256": None}, False, "lacks original and confirmation"),
    ({"conversion_ratio": "1.2"}, False, "supported ratio"),
    ({"pay_date": "2025-03-10", "cash_per_share": 0.1}, False, "separately evidenced noncash"),
    ({}, True, "adjacent observed record"),
])
def test_etf_reverse_split_unresolved_evidence_does_not_adjust_lots(patch, record_gap, reason):
    code = "510100.SH"
    labels = ["2025-03-06", "2025-03-07"] + (["2025-03-08"] if record_gap else []) + ["2025-03-10", "2025-03-11"]
    days = pd.DatetimeIndex(labels)
    m = market(days, {code: 10.}, stocks=(), actions=[reverse_split_event(**patch)])
    schedule = {days[1]: {code: buy(.0105)}}
    if record_gap:
        schedule[days[2]] = {code: sell(1000)}
    r = run(m, Orders(schedule), audit=False)
    assert r["positions"].position_adjustment.eq(0).all()
    issue = r["corporate_action_issues"].iloc[0]
    assert issue.affects_positions and reason in issue.error
    with pytest.raises(EvidenceError, match="held corporate action unresolved"):
        audit_cash_account(r, initial_cash=PRINCIPAL, execution_units=BOARD)


def test_dividend_batch_reuses_validated_source_and_keeps_account_state_independent(monkeypatch):
    from types import SimpleNamespace
    from quant_research.lanes.dividend_income import DividendIncomeResearch, PassiveDividendFund
    from quant_research.markets import dividend_income

    days = pd.bdate_range("2024-01-02", periods=8)
    fund_market = market(days, {ETF: [10., 10., 12., 11., 11., 11., 11., 11.]}, stocks=(),
                         actions=[event(ETF, days[2], days[3], days[5], 1.)])
    targets = pd.DataFrame(dict(formation_date=days[:-1], ts_code=ETF, target_weight=1., priority=0))
    options = [dict(start=days[0], end=days[-1], initial_cash=capital, multiple=cost, delay=delay)
               for capital, cost, delay in [(PRINCIPAL, 1., 1), (PRINCIPAL / 2, 2., 2), (PRINCIPAL, 1., 1)]]
    expected = [replay(fund_market, PassiveDividendFund(targets), start=o["start"], end=o["end"],
                       initial_cash=o["initial_cash"], cost_multiple=o["multiple"], delay=o["delay"],
                       dividend_income=True, execution_units=BOARD) for o in options]
    prepared = []
    original = dividend_income.prepare_actions
    def counted(m):
        prepared.append(m)
        return original(m)
    monkeypatch.setattr(dividend_income, "prepare_actions", counted)
    run = DividendIncomeResearch.prepare_accounts(SimpleNamespace(market=fund_market), "base", targets)
    for opts, reference in zip(options, expected):
        result = run(**opts)
        assert result.keys() == reference.keys()
        for key in result:
            pd.testing.assert_frame_equal(result[key], reference[key], check_exact=True)
    assert prepared == [fund_market]
    foreign = market(days, {ETF: [10.] * len(days)}, stocks=())
    with pytest.raises(ValueError, match="different frozen market"):
        dividend_income.DividendSchedule(fund_market).for_market(foreign)


def test_fractional_bonus_issue_is_isolated_between_prepared_accounts():
    from quant_research.lanes.dividend_income import DividendTargets
    from quant_research.markets.dividend_income import DividendSchedule

    days = pd.bdate_range("2024-01-02", periods=8)
    bonus = {**event(STOCK, days[2], days[3], days[5], 0.), "share_ratio": .00125, "share_available_date": days[4]}
    m = market(days, {STOCK: [10.] * len(days)}, actions=[bonus])
    targets = pd.DataFrame(dict(formation_date=[days[0]], ts_code=[STOCK], target_weight=[.5], priority=[0]))
    policy = DividendTargets(targets)
    opts = dict(initial_cash=20000., start=days[0], end=days[-1], dividend_income=True, execution_units=BOARD)
    gold = replay(m, policy, **opts)
    message = "fractional bonus allocation lacks an investor treatment"
    assert gold["corporate_action_issues"].error.tolist() == [message]
    schedule = DividendSchedule(m)
    for ignored in range(2):
        result = replay(m, policy, dividend_schedule=schedule, **opts)
        for name in gold:
            pd.testing.assert_frame_equal(result[name], gold[name], check_exact=True)
    assert not schedule.for_market(m)[1]
