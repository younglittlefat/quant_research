"""Generate fresh, synthetic native listed-cash inputs for an engineering service install."""
from __future__ import annotations

import argparse
from datetime import date, datetime, time
from decimal import Decimal
import json
from pathlib import Path
from zoneinfo import ZoneInfo


DAYS = (
    "2025-03-03", "2025-03-04", "2025-03-05", "2025-03-06", "2025-03-07",
    "2025-03-10", "2025-03-11", "2025-03-12", "2025-03-13",
)
DEFINITION = {
    "schema": "qr-listed-cash-definition-v1", "mechanism": "trailing_rank_v1",
    "lookback_sessions": 1, "pick_count": 1, "rebalance_every": 3, "gross_weight": "0.55",
}


def fixture_documents(country, *, treaty=False):
    cn = country == "CN"
    timezone = ZoneInfo("Asia/Shanghai" if cn else "America/New_York")
    venue = "XSHE" if cn else "XNYS"
    codes = tuple(f"{country}-{letter}" for letter in ("A", "B"))

    def timestamp(day, minute):
        return datetime.combine(date.fromisoformat(day), time(15 if cn else 16, minute), timezone).isoformat()

    sessions = [{"day": day, "decision_at": timestamp(day, 15), "source_ref": f"fixture: {venue} session"} for day in DAYS]
    listings = [
        {
            "instrument_id": code, "listed_from": DAYS[0], "listing_visible_at": timestamp("2025-02-28", 0),
            "last_trade_day": DAYS[6] if index == 0 else None,
            "last_trade_visible_at": timestamp(DAYS[5], 5) if index == 0 else None,
            "source_ref": f"fixture: {code} historical notices",
        }
        for index, code in enumerate(codes)
    ]
    prices_a = ("10", "11", "11", "11", "5.5", "5.5", "5.5")
    prices_b = ("10", "10", "10", "10", "9", "9", "9", "9", "9")
    closes, quotes = [], []
    for code, prices in zip(codes, (prices_a, prices_b)):
        for day, price in zip(DAYS, prices):
            source = f"fixture: unadjusted {day} {code} observation"
            closes.append({"instrument_id": code, "day": day, "available_at": timestamp(day, 1), "close": price,
                           "source_ref": source})
            quote = {"instrument_id": code, "day": day, "open_price": price, "close_price": price,
                     "lagged_shares": 100_000, "source_ref": source}
            if cn:
                quote.update(lower_limit=str(Decimal(price) * Decimal("0.9")), upper_limit=str(Decimal(price) * Decimal("1.1")))
            quotes.append(quote)
    history = {"schema": "qr-listed-cash-history-v1", "source_ref": "fixture: PIT observations and listing notices",
               "sessions": sessions, "listings": listings, "closes": closes}
    broker = {
        "broker_id": f"{country}-engineering-only", "source_ref": "fixture: price schedule exercise",
        "valid_from": "2025-01-01", "valid_through": "2025-12-31",
        "commission_rate": "0.0003" if cn else "0", "commission_per_share": "0",
        "commission_minimum": "5" if cn else "0", "commission_maximum_rate": None,
        "includes_cn_handling": True if cn else None, "passes_sec31": None if cn else True,
        "passes_taf": None if cn else True, "sec_charge_basis": None if cn else "settlement_date", "venue_fees": [],
    }
    profile = {
        "profile_id": "a_share_main_board_cash_v1" if cn else "us_listed_common_stock_cash_v1",
        "currency": "CNY" if cn else "USD", "broker": broker,
        "tax_status": "cn_domestic_personal" if cn else (
            "us_nonresident_china_treaty" if treaty else "us_nonresident_no_treaty"),
    }
    if treaty and not cn:
        profile.update(treaty_valid_from="2025-01-01", treaty_valid_through="2025-12-31",
                       treaty_source_ref="fixture: valid W-8BEN")
    market = {
        "schema": "qr-listed-cash-input-v1", "signal_ref": None,
        "account_id": country + "-native-fixture", "initial_cash": "10000.00",
        "profile": profile, "sessions": list(DAYS[2:8]), "settlement_sessions": list(DAYS),
        "instruments": [
            {**{key: row[key] for key in ("instrument_id", "listed_from", "last_trade_day")},
             "venue": venue, "issuer_country": country} for row in listings
        ],
        "quotes": quotes,
        "dividends": [
            {"action_id": "DIV", "instrument_id": codes[0], "record_day": DAYS[2 if cn else 3], "ex_day": DAYS[3],
             "pay_day": DAYS[5], "per_share": "0.20", "available_at": timestamp(DAYS[1], 5),
             "source_ref": "fixture: ordinary dividend notice"},
        ],
        "splits": [
            {"action_id": "SPLIT", "instrument_id": codes[0], "ex_day": DAYS[4], "numerator": 2, "denominator": 1,
             "available_at": timestamp(DAYS[2], 0), "source_ref": "fixture: whole-share split notice"},
        ],
        "slippage": {"half_spread_bps": "0", "impact_bps": "0", "participation": "1",
                     "source_ref": "fixture: fixed open model and lagged capacity"},
        "max_stale_sessions": 0,
    }
    return DEFINITION.copy(), history, market


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, country, treaty in (("a-share", "CN", False), ("us-standard", "US", False), ("us-treaty", "US", True)):
        output = args.output / name
        output.mkdir(exist_ok=True)
        for file, data in zip(("definition", "history", "market-input"), fixture_documents(country, treaty=treaty)):
            with (output / f"{file}.json").open("x", encoding="utf-8") as stream:
                json.dump(data, stream, ensure_ascii=False, indent=2)
                stream.write("\n")


if __name__ == "__main__":
    main()
