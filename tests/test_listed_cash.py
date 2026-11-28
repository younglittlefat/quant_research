from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from quant_research_backtest_service.markets.listed_cash import (
    CashDividend, CashOrder, CashTarget, Instrument, OpenQuote, Slippage, StockSplit, replay_cash, verify_cash,
)
from quant_research_backtest_service.markets.listed_cash_rules import (
    US_CHINA_TREATY, US_NRA, BrokerTerms, a_share_profile, cn_dividend_tax_rate, trade_fees, us_stock_profile,
)


D = Decimal
ZERO = D(0)
COSTLESS = Slippage(ZERO, ZERO, D(1), "engineering fixture: opening capacity")


def on(value):
    return date.fromisoformat(value)


def dates(*values):
    return tuple(map(on, values))


def cn_broker(**changes):
    return replace(
        BrokerTerms("cn-fixture", "engineering fixture: pricing", on("2022-01-01"), on("2026-11-28"),
                    D(".0003"), ZERO, D(5), None, True, None, None, None, ()),
        **changes,
    )


def us_broker(**changes):
    return replace(
        BrokerTerms("us-fixture", "engineering fixture: pricing", on("2024-01-01"), on("2026-11-28"),
                    ZERO, ZERO, ZERO, None, None, True, True, "settlement_date", ()),
        **changes,
    )


def fixture(days, code, country, *, orders=(), dividends=(), splits=(), cash="10000", price="10",
            settlements=None, quotes=None, slippage=COSTLESS, **extra):
    venue = "XSHE" if country == "CN" else "XNYS"
    if quotes is None:
        quotes = {
            (day, code): OpenQuote(D(price), D(price), 10_000, f"engineering fixture: {day}",
                                   lower_limit=D("1") if country == "CN" else None,
                                   upper_limit=D("100") if country == "CN" else None)
            for day in days
        }
    return dict(initial_cash=D(cash), sessions=days, settlement_sessions=settlements or days,
                instruments=(Instrument(code, venue, issuer_country=country),), quotes=quotes, orders=orders,
                slippage=slippage, dividends=dividends, splits=splits, **extra)


def run(profile, inputs):
    result = replay_cash(profile, **inputs)
    assert verify_cash(result, profile, **inputs)["passed"]
    return result


def test_a_share_dividend_fifo_uses_net_daily_moves_and_prior_record_position():
    days = dates("2023-01-09", "2023-01-10", "2024-01-11", "2024-01-12", "2024-01-15",
                 "2024-01-16", "2024-01-17", "2024-01-18", "2024-01-19", "2024-01-22")
    original = CashDividend("D1", "CN", days[3], days[4], days[6], D(1), "D1 rule announcement")
    second = CashDividend("D2", "CN", days[4], days[5], days[8], D(2), "D2 rule announcement")
    orders = (
        CashOrder("old", "CN", days[1], days[0], "buy", 100),
        CashOrder("new", "CN", days[3], days[2], "buy", 100),
        CashOrder("old-sale", "CN", days[5], days[4], "sell", 100),
        CashOrder("sell-and-rebuy", "CN", days[6], days[5], "sell", 100),
        CashOrder("rebuy", "CN", days[6], days[5], "buy", 100),
        CashOrder("new-sale", "CN", days[7], days[6], "sell", 100),
    )
    profile = a_share_profile(cn_broker())
    inputs = fixture(days, "CN", "CN", orders=orders, dividends=(original, second))
    result = run(profile, inputs)
    assert [row["gross"] for row in result.actions] == [D(200), D(400), D(200), D(400)]
    assert result.daily[4]["dividend_receivable"] == D(200)
    assert result.daily[5]["dividend_receivable"] == D(600)
    assert result.daily[6]["dividend_receivable"] == D(400)
    assert result.daily[6]["deferred_tax_payable"] == 0
    assert result.daily[6]["hypothetical_liquidation_tax"] == D(60)
    assert result.daily[7]["deferred_tax_payable"] == D(60)
    assert result.daily[8]["deferred_tax_payable"] == 0
    assert [row["amount"] for row in result.journal if row["type"] == "deferred_tax_accrual"] == [
        D(0), D(0), D(-20), D(-40),
    ]
    sale_day = [row for row in result.tax_lots if row["day"] == days[6]]
    assert [(row["acquired"], row["quantity"], row["dividend_basis"]) for row in sale_day] == [
        (days[3], 100, {"D1": D(100), "D2": D(200)}),
    ]
    assert result.daily[-1]["nav"] == D("10508.44")
    forged = replace(result, daily=(*result.daily[:-1], {**result.daily[-1], "nav": D(11_000)}))
    with pytest.raises(ValueError, match="cash and NAV"):
        verify_cash(forged, profile, **inputs)


def test_a_share_fee_switches_tax_anniversaries_and_attribution():
    profile = a_share_profile(cn_broker())
    amounts = []
    for day in dates("2022-04-28", "2022-04-29", "2023-08-25", "2023-08-28"):
        rows = trade_fees(profile, venue="XSHG", day=day, settlement_day=day, side="sell",
                          quantity=10_000, price=D(10))
        amounts.append(tuple((r.amount, r.assessed_amount) for r in rows))
    assert amounts[0][3:] == ((D(2), D(2)), (D(100), D(100)))
    assert amounts[1][3] == (D(1), D(1))
    assert amounts[2][1] == (ZERO, D("4.87"))
    assert amounts[3][1] == (ZERO, D("3.41"))
    assert amounts[3][2] == (ZERO, D(2))
    assert amounts[3][-1] == (D(50), D(50))
    assert cn_dividend_tax_rate(on("2024-01-31"), on("2024-02-29")) == D(".20")
    assert cn_dividend_tax_rate(on("2024-01-31"), on("2024-03-01")) == D(".10")
    assert cn_dividend_tax_rate(on("2024-02-29"), on("2025-02-28")) == D(".10")
    assert cn_dividend_tax_rate(on("2024-02-29"), on("2025-03-01")) == ZERO
    assert cn_dividend_tax_rate(on("2024-01-31"), on("2025-01-31")) == D(".10")


def test_a_share_split_odd_lot_and_insufficient_withholding_balance():
    days = dates("2024-01-02", "2024-01-03", "2024-01-04", "2024-01-05", "2024-01-08", "2024-01-09")
    event = CashDividend("D", "CN", days[1], days[2], days[4], D(100), "fixture distribution")
    split = StockSplit("S", "CN", days[3], 1, 2, "fixture reverse split")
    orders = (
        CashOrder("buy", "CN", days[1], days[0], "buy", 100),
        CashOrder("sell", "CN", days[3], days[2], "sell", 50),
    )
    result = run(a_share_profile(cn_broker()), fixture(
        days, "CN", "CN", orders=orders, dividends=(event,), splits=(split,), cash="1006",
    ))
    assert result.fills[1]["quantity"] == 50
    assert result.daily[3]["deferred_tax_payable"] == D(2000)
    assert result.daily[4]["deferred_tax_payable"] == D(2000)
    assert result.daily[5]["deferred_tax_payable"] == 0
    assert result.daily[3]["available_cash"] == 0
    assert result.daily[4]["dividend_receivable"] == 0


def test_a_share_150_share_sale_consumes_the_whole_odd_remainder():
    days = dates("2023-01-09", "2023-01-10", "2024-01-11", "2024-01-12", "2024-01-15",
                 "2024-01-16", "2024-01-17", "2024-01-18", "2024-01-19")
    orders = (
        CashOrder("old", "CN", days[1], days[0], "buy", 200),
        CashOrder("new-before-split", "CN", days[3], days[2], "buy", 100),
        CashOrder("new-after-split", "CN", days[5], days[4], "buy", 100),
        CashOrder("sale", "CN", days[6], days[5], "sell", 150),
    )
    split = StockSplit("S", "CN", days[4], 1, 2, "fixture exact reverse split")
    event = CashDividend("D", "CN", days[5], days[6], days[7], D(1), "fixture distribution")
    result = run(a_share_profile(cn_broker()), fixture(
        days, "CN", "CN", orders=orders, dividends=(event,), splits=(split,),
    ))
    assert result.fills[-1]["quantity"] == 150
    assert result.daily[6]["dividend_receivable"] == D(250)
    assert result.daily[6]["deferred_tax_payable"] == D(10)
    assert result.daily[6]["hypothetical_liquidation_tax"] == D(20)
    assert [row for row in result.tax_lots if row["day"] == days[6]][0]["dividend_basis"] == {"D": D(100)}


@pytest.mark.parametrize(("tax_status", "rate"), [(US_NRA, D(".30")), (US_CHINA_TREATY, D(".10"))])
def test_us_settlement_transition_and_nonresident_dividend(tax_status, rate):
    days = dates("2024-05-23", "2024-05-24", "2024-05-28", "2024-05-29", "2024-05-30", "2024-05-31", "2024-06-03")
    div = CashDividend("DIV", "US", days[3], days[3], days[5], D(1), "ordinary US dividend fixture")
    orders = (
        CashOrder("buy", "US", days[1], days[0], "buy", 100),
        CashOrder("sell", "US", days[3], days[2], "sell", 100),
        CashOrder("buy-blocked", "US", days[3], days[2], "buy", 100),
        CashOrder("buy-funded", "US", days[4], days[3], "buy", 100),
    )
    treaty = dict(treaty_valid_from=days[0], treaty_valid_through=days[-1], treaty_source_ref="fixture W-8BEN")
    profile = us_stock_profile(us_broker(), tax_status=tax_status, **(treaty if tax_status == US_CHINA_TREATY else {}))
    result = run(profile, fixture(days, "US", "US", orders=orders, dividends=(div,), cash="1001"))
    assert [row["settlement_day"] for row in result.fills] == [days[3], days[4], days[5]]
    assert [row["quantity"] for row in result.fills] == [100, 100, 100]
    assert result.orders[2]["status"] == "expired"
    assert result.actions[0]["gross"] == D(100)
    assert result.actions[0]["rate"] == rate
    assert result.actions[1]["net"] == D(100) * (1 - rate)
    assert result.daily[2]["settled_cash"] == D(1001)
    assert result.daily[2]["available_cash"] == D(1)
    assert result.daily[3]["withholding_payable"] == D(100) * rate
    assert result.daily[-1]["nav"] == D("1000.95") + D(100) * (1 - rate)


def test_us_conversion_day_ex_dividend_blackout_and_double_settlement():
    days = dates("2024-05-23", "2024-05-24", "2024-05-28", "2024-05-29", "2024-05-30")
    orders = (
        CashOrder("buy", "US", days[1], days[0], "buy", 100),
        CashOrder("sell", "US", days[2], days[1], "sell", 100),
    )
    profile = us_stock_profile(us_broker(), tax_status=US_NRA)
    early = CashDividend("DIV", "US", days[2], days[1], days[4], D(1), "transition record-date fixture")
    result = run(profile, fixture(days, "US", "US", orders=orders, dividends=(early,)))
    assert result.actions == ()
    assert [row["settlement_day"] for row in result.fills] == [days[3], days[3]]
    with pytest.raises(ValueError, match="ordinary US dividend calendar"):
        replay_cash(profile, **fixture(days, "US", "US", orders=orders, dividends=(replace(early, ex_day=days[2]),)))


def test_us_fee_charge_dates_taf_cap_and_treaty_expiration():
    profile = us_stock_profile(us_broker(), tax_status=US_CHINA_TREATY,
                               treaty_valid_from=on("2025-04-01"), treaty_valid_through=on("2026-04-01"),
                               treaty_source_ref="fixture W-8BEN")
    totals = []
    for day, settlement in (
        ("2024-05-20", "2024-05-21"), ("2024-05-20", "2024-05-22"), ("2025-05-13", "2025-05-14"),
        ("2026-04-02", "2026-04-03"), ("2026-04-02", "2026-04-06"),
    ):
        lines = trade_fees(profile, venue="XNYS", day=on(day), settlement_day=on(settlement),
                           side="sell", quantity=100_000, price=D(10))
        totals.append(tuple(f.amount for f in lines[1:]))
    assert totals == [(D(8), D("8.30")), (D("27.80"), D("8.30")), (ZERO, D("8.30")),
                      (ZERO, D("9.79")), (D("20.60"), D("9.79"))]
    assert profile.withholding(on("2026-04-01"))[0] == D(".10")
    assert profile.withholding(on("2026-04-02"))[0] == D(".30")


def test_a_share_partial_fills_limit_queue_and_slippage_cost():
    days = dates("2024-02-01", "2024-02-02", "2024-02-05", "2024-02-06")
    orders = (
        CashOrder("1", "CN", days[1], days[0], "buy", 300),
        CashOrder("2", "CN", days[1], days[0], "buy", 100),
        CashOrder("3", "CN", days[2], days[1], "sell", 200),
    )
    quote = OpenQuote(D(10), D(10), 1000, "lagged fixture", lower_limit=D(9), upper_limit=D(11))
    quotes = {(day, "CN"): quote for day in days}
    quotes[days[2], "CN"] = replace(quote, open_price=D(9))
    inputs = fixture(days, "CN", "CN", orders=orders, quotes=quotes,
                     slippage=Slippage(D(10), D(0), D(".20"), "fixture calibration"))
    profile = a_share_profile(cn_broker())
    result = run(profile, inputs)
    assert [row["status"] for row in result.orders] == ["partial_expired", "expired", "expired"]
    assert result.orders[2]["reason"] == "limit_queue_unknown"
    assert result.fills[0]["quantity"] == 200
    assert result.fills[0]["slippage"] == D(2)
    assert result.fills[0]["fees"] == D("5.02")
    assert result.daily[1]["nav"] == D("9992.98")
    assert result.daily[1]["settled_cash"] == D(10_000)
    assert result.daily[2]["settled_cash"] == D("7992.98")
    prefix = inputs | {"sessions": days[:2], "orders": orders[:2]}
    assert run(profile, prefix).daily == result.daily[:2]
    tampered = {**result.fills[0], "slippage": ZERO}
    with pytest.raises(ValueError, match="monetary fill"):
        verify_cash(replace(result, fills=(tampered,)), profile, **inputs)


def test_unsupported_security_and_missing_settlement_fail_with_context():
    days = dates("2024-01-02", "2024-01-03")
    orders = (CashOrder("buy", "US", days[1], days[0], "buy", 100),)
    profile = us_stock_profile(us_broker(), tax_status=US_NRA)
    inputs = fixture(days, "US", "US", orders=orders)
    with pytest.raises(ValueError, match="2024-01-03 US: settlement calendar"):
        replay_cash(profile, **inputs)
    inputs["instruments"] = (Instrument("US", "XNYS", security_type="ADR", issuer_country="US"),)
    with pytest.raises(ValueError, match="US: unsupported venue, board, issuer domicile or security type"):
        replay_cash(profile, **inputs)


def test_approved_targets_size_from_prior_raw_close_and_reconciled_nav():
    days = dates("2025-03-03", "2025-03-04", "2025-03-05", "2025-03-06", "2025-03-07")
    targets = (
        CashTarget("first-weight", "US", days[1], days[0], D(".5")),
        CashTarget("next-weight", "US", days[2], days[1], D(".6")),
        CashTarget("liquidate", "US", days[3], days[2], ZERO),
    )
    engine_inputs = fixture(days, "US", "US", cash="1000", targets=targets)
    engine_inputs["quotes"][days[1], "US"] = OpenQuote(D(10), D(12), 10_000, "fixed opening/closing prices")
    profile = us_stock_profile(us_broker(), tax_status=US_NRA)
    result = run(profile, engine_inputs)
    assert [f["quantity"] for f in result.fills] == [50, 5, 55]
    assert [row["formation_nav"] for row in result.targets] == [D(1000), D(1100), D(1000)]
    assert [row["formation_close"] for row in result.targets] == [D(10), D(12), D(10)]
    assert [row["signed_order_quantity"] for row in result.targets] == [50, 5, -55]
    assert result.daily[-1]["market_value"] == ZERO
    altered = {**result.targets[1], "formation_nav": D(1000)}
    with pytest.raises(ValueError, match="target sizing"):
        verify_cash(replace(result, targets=(result.targets[0], altered, result.targets[2])), profile, **engine_inputs)


def test_independent_orders_compete_for_available_cash():
    days = dates("2025-03-03", "2025-03-04", "2025-03-05")
    orders = (
        CashOrder("a-first", "CN", days[1], days[0], "buy", 100),
        CashOrder("b-second", "CN", days[1], days[0], "buy", 100),
    )
    result = run(a_share_profile(cn_broker()), fixture(days, "CN", "CN", cash="2009", orders=orders))
    assert [row["filled_quantity"] for row in result.orders] == [100, 0]
    assert result.daily[1]["trade_payable"] == D("1005.01")
    assert result.daily[1]["withdrawable_cash"] == D("1003.99")
