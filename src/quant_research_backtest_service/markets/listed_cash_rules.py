"""Dated rules and explicitly sourced broker terms for listed cash accounts."""
from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP


ZERO = Decimal("0")
CENT = Decimal("0.01")
A_SHARE = "a_share_main_board_cash_v1"
US_STOCK = "us_listed_common_stock_cash_v1"
CN_PERSONAL = "cn_domestic_personal"
US_NRA = "us_nonresident_no_treaty"
US_CHINA_TREATY = "us_nonresident_china_treaty"
RULES_THROUGH = date(2026, 11, 28)
CN_START = date(2022, 1, 1)
US_START = date(2024, 1, 1)
CN_STAMP_CHANGE = date(2023, 8, 28)
CN_TRANSFER_CHANGE = date(2022, 4, 29)
US_SETTLEMENT_CHANGE = date(2024, 5, 28)

CN_TAX_SOURCE = "https://www.mof.gov.cn/gp/xxgkml/szs/201509/t20150907_2510529.htm"
CN_TAX_FIFO_SOURCE = "https://m.mof.gov.cn/zcfb/201211/t20121116_697495.htm"
CN_TRANSFER_BEFORE = "https://www.chinaclear.cn/zdjs/editor_file/20220627143504384.pdf"
CN_TRANSFER_AFTER = "https://www.chinaclear.cn/zdjs/editor_file/20220701154723234.pdf"
CN_STAMP_SOURCE = "https://www.mof.gov.cn/jrttts/202308/t20230828_3904235.htm"
CN_SSE_FEES = "https://one.sse.com.cn/onething/gptz/"
CN_HANDLING = {
    "XSHG": "https://english.sse.com.cn/news/newsrelease/c/5725439.shtml",
    "XSHE": "https://www.szse.cn/disclosure/notice/t20230818_602805.html",
}
US_SETTLEMENT_SOURCE = "https://www.sec.gov/files/rules/final/2023/34-96930.pdf"
US_DIVIDEND_T1 = date(2024, 5, 29)
US_DIVIDEND_SOURCE = "https://www.finra.org/rules-guidance/rulebooks/finra-rules/11140"
US_DIVIDEND_TRANSITION_SOURCE = "https://www.dtcc.com/-/media/Files/PDFs/T2/T1-Conversion-Weekend-Statement.pdf"
US_TAX_SOURCE = (
    "https://www.irs.gov/individuals/international-taxpayers/"
    "federal-income-tax-withholding-and-reporting-on-other-kinds-of-us-source-income-paid-to-nonresident-aliens"
)
US_TAX_TREATY_SOURCE = "https://www.irs.gov/pub/irs-trty/china.pdf"
US_TAF_SOURCE = "https://www.finra.org/sites/default/files/2024-11/NOF-IMM-EFF-FINRA-2024-019.pdf"

# Rates are USD per million dollars of covered sales, keyed by the Rule 31 charge date.
SEC31_RATES = (
    (US_START, Decimal("8.00"), "https://www.sec.gov/newsroom/press-releases/2024-47"),
    (date(2024, 5, 22), Decimal("27.80"), "https://www.sec.gov/newsroom/press-releases/2024-47"),
    (date(2025, 5, 14), ZERO, "https://www.sec.gov/rules-regulations/fee-rate-advisories/2025-2"),
    (date(2026, 4, 4), Decimal("20.60"), "https://www.sec.gov/rules-regulations/fee-rate-advisories/2026-2"),
)


def fixed(value: Decimal, label: str, *, nonnegative: bool = True) -> None:
    if (not isinstance(value, Decimal) or not value.is_finite()
            or abs(value) >= Decimal("1e13") or value.as_tuple().exponent < -12
            or (nonnegative and value < 0)):
        raise ValueError(f"{label} must be a finite fixed-point Decimal within the supported range")


def money(value: Decimal, rounding: str = ROUND_HALF_UP) -> Decimal:
    if abs(value) >= Decimal("1e16"):
        raise OverflowError("Cash amount exceeds the fixed-point ledger range")
    return value.quantize(CENT, rounding=rounding)


@dataclass(frozen=True)
class VenueFee:
    name: str
    venue: str
    side: str
    source_ref: str
    per_share: Decimal = ZERO
    notional_rate: Decimal = ZERO


@dataclass(frozen=True)
class BrokerTerms:
    broker_id: str
    source_ref: str
    valid_from: date
    valid_through: date
    commission_rate: Decimal
    commission_per_share: Decimal
    commission_minimum: Decimal
    commission_maximum_rate: Decimal | None
    # None is inapplicable. True means included in commission with an attribution-only row.
    includes_cn_handling: bool | None
    # False records the broker absorbing an assessed fee. None is inapplicable.
    passes_sec31: bool | None
    passes_taf: bool | None
    sec_charge_basis: str | None
    # An explicit empty tuple declares no customer venue, clearing or routing charge.
    venue_fees: tuple[VenueFee, ...]
    regulatory_rounding: str = ROUND_HALF_UP
    # Ordered cumulative share ceilings and broker marginal per-share rates for each child order.
    # The last tier must be open ended. Cross-order monthly volume tiers require a separate contract.
    commission_share_tiers: tuple[tuple[int | None, Decimal], ...] = ()


@dataclass(frozen=True)
class CashProfile:
    profile_id: str
    currency: str
    broker: BrokerTerms
    tax_status: str
    treaty_valid_from: date | None = None
    treaty_valid_through: date | None = None
    treaty_source_ref: str | None = None

    def __post_init__(self) -> None:
        terms = self.broker
        if (not terms.broker_id or not terms.source_ref or type(terms.valid_from) is not date
                or type(terms.valid_through) is not date or terms.valid_from > terms.valid_through):
            raise ValueError("Broker terms require ID, source and a valid effective interval")
        if terms.regulatory_rounding not in (ROUND_HALF_UP, ROUND_CEILING):
            raise ValueError("Unsupported broker regulatory rounding")
        for key in ("commission_rate", "commission_per_share", "commission_minimum"):
            fixed(getattr(terms, key), key)
        cap = terms.commission_maximum_rate
        if cap is not None:
            fixed(cap, "commission maximum rate")
        if terms.commission_rate >= 1 or (cap is not None and not ZERO < cap <= 1):
            raise ValueError("Invalid commission rate or maximum")
        if terms.commission_share_tiers:
            tiers = terms.commission_share_tiers
            ceilings = [limit for limit, _ in tiers[:-1]]
            if (terms.commission_per_share or tiers[-1][0] is not None
                    or any(type(x) is not int or x <= 0 for x in ceilings)
                    or ceilings != sorted(set(ceilings))):
                raise ValueError("Invalid marginal order commission schedule")
            for _, rate in tiers:
                fixed(rate, "tier commission rate")
        if self.profile_id == A_SHARE:
            if (self.currency != "CNY" or self.tax_status != CN_PERSONAL
                    or type(terms.includes_cn_handling) is not bool
                    or any(x is not None for x in (terms.sec_charge_basis, terms.passes_sec31, terms.passes_taf))
                    or terms.commission_per_share or terms.commission_share_tiers
                    or terms.commission_rate > Decimal("0.003")):
                raise ValueError("Unsupported A-share broker or tax terms")
        elif self.profile_id == US_STOCK:
            if (self.currency != "USD" or terms.includes_cn_handling is not None
                    or self.tax_status not in (US_NRA, US_CHINA_TREATY)
                    or type(terms.passes_sec31) is not bool or type(terms.passes_taf) is not bool
                    or terms.sec_charge_basis not in ("settlement_date", "trade_date")):
                raise ValueError("Unsupported US common-stock broker or tax terms")
        else:
            raise ValueError(f"Unsupported profile {self.profile_id}")
        if self.tax_status == US_CHINA_TREATY:
            if (type(self.treaty_valid_from) is not date or type(self.treaty_valid_through) is not date
                    or self.treaty_valid_from > self.treaty_valid_through or not self.treaty_source_ref):
                raise ValueError("Treaty account requires verified documentation, source and broker effective dates")
        elif any(x is not None for x in (self.treaty_valid_from, self.treaty_valid_through, self.treaty_source_ref)):
            raise ValueError("Treaty documentation does not apply to the declared tax profile")
        if type(terms.venue_fees) is not tuple or len({(f.venue, f.side, f.name) for f in terms.venue_fees}) != len(terms.venue_fees):
            raise ValueError("Broker venue terms require an explicit sequence of unique fee lines")
        for fee in terms.venue_fees:
            if not fee.name or fee.venue not in self.venues or fee.side not in ("buy", "sell") or not fee.source_ref:
                raise ValueError("Invalid broker venue fee")
            fixed(fee.per_share, fee.name, nonnegative=False)
            fixed(fee.notional_rate, fee.name, nonnegative=False)
            if abs(fee.notional_rate) >= 1:
                raise ValueError("Invalid broker venue rate")

    @property
    def venues(self) -> tuple[str, ...]:
        return ("XSHG", "XSHE") if self.profile_id == A_SHARE else ("XNYS", "XNAS", "XASE")

    def check_session(self, day: date) -> None:
        first = CN_START if self.profile_id == A_SHARE else US_START
        if not first <= day <= RULES_THROUGH:
            raise ValueError(f"{day}: dated exchange and tax coverage missing for {self.profile_id}")
        if not self.broker.valid_from <= day <= self.broker.valid_through:
            raise ValueError(f"{day}: broker terms missing for {self.broker.broker_id}")

    def settlement_lag(self, trade_day: date) -> int:
        return 2 if self.profile_id == US_STOCK and trade_day < US_SETTLEMENT_CHANGE else 1

    def withholding(self, pay_day: date) -> tuple[Decimal, str]:
        if self.profile_id == A_SHARE:
            return ZERO, CN_TAX_SOURCE
        if self.tax_status == US_CHINA_TREATY and self.treaty_valid_from <= pay_day <= self.treaty_valid_through:
            return Decimal("0.10"), US_TAX_TREATY_SOURCE
        return Decimal("0.30"), US_TAX_SOURCE


def a_share_profile(broker: BrokerTerms) -> CashProfile:
    return CashProfile(A_SHARE, "CNY", broker, CN_PERSONAL)


def us_stock_profile(
    broker: BrokerTerms, *, tax_status: str, treaty_valid_from: date | None = None,
    treaty_valid_through: date | None = None, treaty_source_ref: str | None = None,
) -> CashProfile:
    return CashProfile(US_STOCK, "USD", broker, tax_status, treaty_valid_from, treaty_valid_through, treaty_source_ref)


def _anniversary(day: date, months: int) -> date:
    year, month0 = divmod(day.year * 12 + day.month - 1 + months, 12)
    month = month0 + 1
    return date(year, month, min(day.day, monthrange(year, month)[1]))


def cn_dividend_tax_rate(acquired: date, transferred: date) -> Decimal:
    """Holding-period cutoff for 2015-101-covered registrations in the supported period."""
    if transferred <= _anniversary(acquired, 1):
        return Decimal("0.20")
    if transferred <= _anniversary(acquired, 12):
        return Decimal("0.10")
    return ZERO


@dataclass(frozen=True)
class TradeFee:
    name: str
    amount: Decimal
    assessed_amount: Decimal
    rate: Decimal
    basis: Decimal
    charge_day: date
    source_ref: str
    inclusion: str


def trade_fees(
    profile: CashProfile, *, venue: str, day: date, settlement_day: date, side: str,
    quantity: int, price: Decimal,
) -> tuple[TradeFee, ...]:
    """One modeled child execution per parent order at open, with per-order minimum."""
    if not quantity:
        return ()
    terms = profile.broker
    notional = quantity * price
    commission = notional * terms.commission_rate + quantity * terms.commission_per_share
    previous = 0
    for ceiling, rate in terms.commission_share_tiers:
        end = quantity if ceiling is None else min(ceiling, quantity)
        commission += (end - previous) * rate
        previous = end
        if previous == quantity:
            break
    commission = max(commission, terms.commission_minimum)
    if terms.commission_maximum_rate is not None:
        commission = min(commission, notional * terms.commission_maximum_rate)
    commission = money(commission)
    fees = [TradeFee("commission", commission, commission, terms.commission_rate, notional,
                     day, terms.source_ref, "charged")]

    def add(name, rate, basis, source, *, inclusion="charged", charge_day=day, maximum=None):
        value = rate * basis
        if maximum is not None:
            value = min(value, maximum)
        amount = money(value, terms.regulatory_rounding)
        fees.append(TradeFee(name, amount if inclusion == "charged" else ZERO, value,
                             rate, Decimal(basis), charge_day, source, inclusion))

    if profile.profile_id == A_SHARE:
        current = day >= CN_STAMP_CHANGE
        inclusion = "included_in_commission" if terms.includes_cn_handling else "charged"
        add("exchange_handling", Decimal("0.0000341" if current else "0.0000487"),
            notional, CN_HANDLING[venue], inclusion=inclusion)
        add("securities_management", Decimal("0.00002"), notional, CN_SSE_FEES, inclusion=inclusion)
        current_transfer = day >= CN_TRANSFER_CHANGE
        add("transfer", Decimal("0.00001" if current_transfer else "0.00002"), notional,
            CN_TRANSFER_AFTER if current_transfer else CN_TRANSFER_BEFORE)
        if side == "sell":
            add("stamp", Decimal("0.0005" if current else "0.001"), notional, CN_STAMP_SOURCE)
    elif side == "sell":
        charge_day = settlement_day if terms.sec_charge_basis == "settlement_date" else day
        if not US_START <= charge_day <= RULES_THROUGH:
            raise ValueError(f"{day}: SEC fee coverage missing on charge date {charge_day}")
        _, per_million, source = next(row for row in reversed(SEC31_RATES) if row[0] <= charge_day)
        add("sec_section_31", per_million / 1_000_000, notional, source, charge_day=charge_day,
            inclusion="charged" if terms.passes_sec31 else "broker_absorbed")
        rate, cap = ((Decimal("0.000195"), Decimal("9.79")) if day.year >= 2026
                     else (Decimal("0.000166"), Decimal("8.30")))
        add("finra_taf", rate if price >= rate else ZERO, quantity, US_TAF_SOURCE, maximum=cap,
            inclusion="charged" if terms.passes_taf else "broker_absorbed")
    for fee in terms.venue_fees:
        if fee.venue == venue and fee.side == side:
            if fee.per_share:
                add("broker_" + fee.name + "_shares", fee.per_share, quantity, fee.source_ref)
            if fee.notional_rate or not fee.per_share:
                add("broker_" + fee.name + "_notional", fee.notional_rate, notional, fee.source_ref)
    return tuple(fees)
