"""The registered listed-market trailing rank operator and its point-in-time input contract."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_FLOOR, localcontext
from fractions import Fraction
from zoneinfo import ZoneInfo

from .listed_cash import CashTarget
from .listed_cash_rules import ZERO, fixed


DEFINITION_SCHEMA = "qr-listed-cash-definition-v1"
HISTORY_SCHEMA = "qr-listed-cash-history-v1"
TRAILING_RANK = "trailing_rank_v1"


def _fields(row, keys, label):
    if type(row) is not dict or set(row) != set(keys):
        raise ValueError(f"{label}: missing or unsupported fields")


def _source(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label}: data source is required")


def _day(value, label):
    if type(value) is not str:
        raise ValueError(f"{label}: ISO local date required")
    day = date.fromisoformat(value)
    if day.isoformat() != value:
        raise ValueError(f"{label}: canonical ISO local date required")
    return day


def _clock(value, label):
    if type(value) is not str:
        raise ValueError(f"{label}: offset-aware ISO timestamp required")
    clock = datetime.fromisoformat(value.removesuffix("Z") + "+00:00" if value.endswith("Z") else value)
    if clock.utcoffset() is None:
        raise ValueError(f"{label}: explicit timezone offset required")
    return clock


def _decimal(value, label):
    if type(value) is not str:
        raise ValueError(f"{label}: fixed decimal string required")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{label}: invalid fixed decimal") from exc
    fixed(amount, label)
    return amount


def _definition(data):
    _fields(data, ("schema", "mechanism", "lookback_sessions", "pick_count", "rebalance_every", "gross_weight"),
            "Approved listed-market definition")
    if data["schema"] != DEFINITION_SCHEMA or data["mechanism"] != TRAILING_RANK:
        raise ValueError("Unsupported listed-market signal mechanism")
    lookback, count, frequency = (data[k] for k in ("lookback_sessions", "pick_count", "rebalance_every"))
    if any(type(x) is not int for x in (lookback, count, frequency)) or not (
            1 <= lookback <= 252 and 1 <= count <= 100 and 1 <= frequency <= 252):
        raise ValueError("Invalid trailing-rank lookback, rank count or rebalance frequency")
    budget = _decimal(data["gross_weight"], "Trailing-rank weight budget")
    if not ZERO < budget <= 1:
        raise ValueError("Trailing-rank weight budget is outside (0, 1]")
    return lookback, count, frequency, budget


def _history(history, instruments):
    _fields(history, ("schema", "source_ref", "sessions", "listings", "closes"), "Listed-market signal history")
    if history["schema"] != HISTORY_SCHEMA:
        raise ValueError("Unsupported listed-market signal history")
    _source(history["source_ref"], "Listed-market historical snapshot")
    country = {item.issuer_country for item in instruments}
    if country not in ({"CN"}, {"US"}):
        raise ValueError("Listed-market signal requires one admitted local universe")
    timezone = ZoneInfo("Asia/Shanghai" if country == {"CN"} else "America/New_York")
    clocks = {}
    for row in history["sessions"]:
        _fields(row, ("day", "decision_at", "source_ref"), "Market session")
        day = _day(row["day"], "Market session")
        _source(row["source_ref"], f"{day} tradable calendar")
        decision = _clock(row["decision_at"], f"{day} decision clock")
        if decision.astimezone(timezone).date() != day or day in clocks:
            raise ValueError(f"{day}: duplicate or mismatched trading decision clock")
        clocks[day] = (decision, row["source_ref"])
    days = tuple(clocks)
    if not days or tuple(sorted(days)) != days:
        raise ValueError("Signal data requires an ascending trading calendar")
    by_code = {item.instrument_id: item for item in instruments}
    listings = {}
    for row in history["listings"]:
        _fields(row, ("instrument_id", "listed_from", "listing_visible_at", "last_trade_day",
                      "last_trade_visible_at", "source_ref"), "PIT listing")
        code = row["instrument_id"]
        if code not in by_code or code in listings:
            raise ValueError(f"{code}: missing master-data link or duplicate PIT listing")
        first = _day(row["listed_from"], f"{code} first trade")
        last = _day(row["last_trade_day"], f"{code} last trade") if row["last_trade_day"] is not None else None
        first_notice = _clock(row["listing_visible_at"], f"{code} listing availability")
        last_notice = _clock(row["last_trade_visible_at"], f"{code} last trade availability") if last is not None else None
        _source(row["source_ref"], f"{code} PIT listing")
        if (first != by_code[code].listed_from or last != by_code[code].last_trade_day
                or (last is None and row["last_trade_visible_at"] is not None)
                or (last is not None and last < first) or first_notice.astimezone(timezone).date() > first):
            raise ValueError(f"{code}: listing dates, visibility and execution master differ")
        listings[code] = (first, last, first_notice, last_notice, row["source_ref"])
    if set(listings) != set(by_code):
        raise ValueError("Signal history needs a point-in-time listing for every execution instrument")
    closes = defaultdict(list)
    unique_versions = set()
    for row in history["closes"]:
        _fields(row, ("instrument_id", "day", "available_at", "close", "source_ref"), "PIT raw close")
        code = row["instrument_id"]
        day = _day(row["day"], f"{code} close day")
        available = _clock(row["available_at"], f"{day} {code} close timestamp")
        label = f"{day} {code} raw close"
        _source(row["source_ref"], label)
        value = None if row["close"] is None else _decimal(row["close"], label)
        version = (code, day, available)
        if (code not in listings or day not in clocks or version in unique_versions
                or available.astimezone(timezone).date() < day or (value is not None and value <= 0)):
            raise ValueError(f"{label}: invalid security, clock, value or duplicate revision")
        first, last, *_ = listings[code]
        if day < first or (last is not None and day > last):
            raise ValueError(f"{label}: outside historical listing period")
        unique_versions.add(version)
        closes[code, day].append((available, value, row["source_ref"]))
    for versions in closes.values():
        versions.sort(key=lambda item: item[0])
    return days, clocks, listings, closes, timezone


def generate_targets(definition, history, *, sessions, instruments, quotes, splits):
    """Calculate frozen rebalance signals with only the latest observations visible at each decision."""
    lookback, count, frequency, gross = _definition(definition)
    days, clocks, listings, closes, timezone = _history(history, instruments)
    sessions = tuple(sessions)
    if not sessions:
        raise ValueError("No execution sessions for the listed-market signal")
    start = bisect_left(days, sessions[0])
    if start <= lookback or days[start:start + len(sessions)] != sessions:
        raise ValueError("Signal history must cover the contiguous execution calendar and all warm-up sessions")
    splits_by_code = defaultdict(list)
    for split in splits:
        label = f"{split.ex_day} {split.instrument_id} {split.action_id}"
        visible = split.available_at
        if (type(visible) is not datetime or visible.utcoffset() is None
                or visible.astimezone(timezone).date() >= split.ex_day
                or split.instrument_id not in listings or split.numerator <= 0 or split.denominator <= 0):
            raise ValueError(f"{label}: execution split lacks PIT timing or a valid ratio")
        splits_by_code[split.instrument_id].append(split)

    def observed(code, day, decision):
        versions = closes.get((code, day), ())
        idx = bisect_right(versions, decision, key=lambda item: item[0])
        if not idx:
            raise ValueError(f"{day} {code}: no authorized close observation visible at {decision.isoformat()}")
        return versions[idx - 1]

    targets, decisions = [], []
    prior_selection = set()
    for run_index, day in enumerate(sessions):
        formation = days[start + run_index - 1]
        decision, clock_source = clocks[formation]
        rebalance = run_index % frequency == 0
        forced_exit = {
            code for code in prior_selection
            if (last := listings[code][1]) is not None and formation < last <= day and listings[code][3] <= decision
        }
        if not rebalance and not forced_exit:
            continue
        prior = days[start + run_index - 1 - lookback]
        ranking, scored = [], {}
        if rebalance:
            for code, (first, last, listing_visible, last_visible, listing_source) in sorted(listings.items()):
                if listing_visible > decision or first > formation:
                    continue
                if (last is not None and last < formation and last_visible > decision):
                    raise ValueError(f"{formation} {code}: last-trade availability lags an effective listing exit")
                if last is not None and last <= day and last_visible <= decision:
                    continue
                if first > prior:
                    continue
                from_at, from_close, from_source = observed(code, prior, decision)
                to_at, to_close, to_source = observed(code, formation, decision)
                if from_close is None or to_close is None:
                    scored[code] = {"status": "declared_close_unavailable", "sources": [from_source, to_source]}
                    continue
                factor = Fraction(1)
                adjustment_ids = []
                for split in splits_by_code[code]:
                    if prior < split.ex_day <= formation:
                        if split.available_at > decision:
                            raise ValueError(f"{formation} {code}: split adjustment unavailable at decision")
                        factor *= Fraction(split.numerator, split.denominator)
                        adjustment_ids.append(split.action_id)
                rank = Fraction(to_close) * factor / Fraction(from_close) - 1
                scored[code] = {
                    "status": "scored", "return_numerator": rank.numerator, "return_denominator": rank.denominator,
                    "from_close": str(from_close), "to_close": str(to_close), "from_available_at": from_at.isoformat(),
                    "to_available_at": to_at.isoformat(), "sources": [from_source, to_source],
                    "adjustments": sorted(adjustment_ids), "listing_source": listing_source,
                }
                ranking.append((rank, code))
            selected = [code for _, code in sorted(ranking, key=lambda item: (-item[0], item[1]))[:count]]
            with localcontext() as context:
                context.prec = 48
                weight = (gross / len(selected)).quantize(Decimal("0.000000000001"), rounding=ROUND_FLOOR) if selected else ZERO
        else:
            selected, weight = [], ZERO
        emitted = {}
        for code in sorted(set(selected) | (prior_selection - set(selected) if rebalance else forced_exit)):
            target_weight = weight if code in selected else ZERO
            if target_weight:
                mark = quotes.get((formation, code))
                if mark is None or mark.close_price != Decimal(scored[code]["to_close"]):
                    raise ValueError(f"{formation} {code}: execution sizing mark differs from PIT signal close")
            targets.append(CashTarget(f"{day}:{code}", code, day, formation, target_weight))
            emitted[code] = str(target_weight)
        prior_selection |= set(selected)
        prior_selection = {code for code in prior_selection if listings[code][1] is None
                           or listings[code][1] >= day or listings[code][3] > decision}
        decisions.append({
            "formation": formation.isoformat(), "execute_on": day.isoformat(), "decision_at": decision.isoformat(),
            "rebalance": rebalance, "clock_source": clock_source, "lookback_start": prior.isoformat(),
            "scores": scored, "targets": emitted,
        })
    return tuple(targets), {
        "schema": "qr-listed-cash-signal-evidence-v1", "definition": definition, "history_source": history["source_ref"],
        "method": "split_adjusted_price_return_excluding_distributions", "decisions": decisions,
    }
