"""Reconcile archived ActualDailyETF ledgers against their frozen raw market inputs."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import pandas as pd


D = Decimal
ZERO = D(0)
CENT = D(".01")
FRACTION = D("1e-9")
TABLES = ("daily_equity", "order_ledger", "holding_ledger", "corporate_action_ledger",
          "dividend_entitlements", "frozen_targets", "formation_receipt")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def canonical(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def checked_bytes(path, ref):
    raw = path.read_bytes()
    size = ref.get("bytes", ref.get("byte_size", len(raw)))
    require(sha256(raw).hexdigest() == ref["sha256"] and len(raw) == size, f"Archived bytes differ: {path}")
    return raw


def number(value):
    result = D(str(value))
    require(result.is_finite(), f"Non-finite ledger value: {value}")
    return result


def local_day(value):
    stamp = pd.Timestamp(value)
    require(not pd.isna(stamp) and stamp.tz is None and stamp == stamp.normalize(), f"Invalid session date: {value}")
    return stamp.date()


def sibling(root, name):
    require(Path(name).name == name, f"File name leaves evidence directory: {name}")
    return root / name


def unique(rows, key):
    index = {}
    for row in rows:
        value = key(row)
        require(value not in index, f"Duplicate ledger key: {value}")
        index[value] = row
    return index


def group_days(frame, session_set):
    result = defaultdict(list)
    for row in frame.itertuples(index=False):
        day = local_day(row.trade_date)
        require(day in session_set, f"Ledger date outside cohort: {day}")
        result[day].append(row)
    return result


class Findings:
    def __init__(self):
        self.totals = Counter()
        self.checks = {}

    def check(self, field, condition, **context):
        self.compare(field, 1, int(condition), ZERO, **context)

    def compare(self, field, expected, actual, tolerance=CENT, **context):
        row = self.checks.setdefault(field, dict(checked=0, differences=0, max_difference=ZERO, examples=[]))
        expected, actual = number(expected), number(actual)
        difference = abs(expected - actual)
        row["checked"] += 1
        row["max_difference"] = max(row["max_difference"], difference)
        if difference > tolerance:
            row["differences"] += 1
            if len(row["examples"]) < 4:
                row["examples"].append(dict(context, expected=str(expected), actual=str(actual)))

    def summary(self):
        return {"activity": self.totals,
                "checks": {key: {**value, "max_difference": str(value["max_difference"])}
                           for key, value in sorted(self.checks.items())},
                "difference_total": sum(row["differences"] for row in self.checks.values())}


def market_source(config, dependencies, sessions):
    root = Path(config["snapshot_root"])
    manifest = json.loads((root / "manifest.json").read_bytes())
    require(manifest["schema"] == "quant_snapshot.v1" and manifest["domain"] == "etf"
            and canonical(manifest) == config["snapshot_identity"], "Frozen market identity differs")
    source_refs = {}

    def get(key, parquet=False):
        ref = manifest["entries"][key]
        path = sibling(root, ref["file"])
        raw = checked_bytes(path, ref)
        source_refs[key] = {"path": str(path), "sha256": ref["sha256"], "bytes": len(raw)}
        if parquet:
            return pd.read_parquet(BytesIO(raw))
        return json.loads(raw)

    manifest_ref = next(ref for ref in dependencies if Path(ref["path"]).resolve() == (root / "manifest.json").resolve())
    checked_bytes(root / "manifest.json", manifest_ref)
    source_refs["manifest"] = manifest_ref
    base, other = get("base_quotes", True), get("etf_quotes", True)
    base_codes = set(base.ts_code)
    extra = other.loc[~other.ts_code.isin(base_codes), ["trade_date", "ts_code", "raw_open", "raw_close", "raw_volume"]]
    extra = extra.rename(columns={"raw_open": "open", "raw_close": "close", "raw_volume": "volume"})
    raw = pd.concat([base[["trade_date", "ts_code", "open", "close", "volume"]], extra])
    def selected(frame):
        return frame.loc[frame.trade_date.dt.date.isin(sessions)].itertuples(index=False)

    def quote_key(row):
        return local_day(row.trade_date), row.ts_code

    quotes = unique(selected(raw), quote_key)
    marks = unique(selected(get("execution_marks", True)), quote_key)
    dividends, splits = [], []
    for prefix, is_base in (("base", True), ("actions", False)):
        dividends.extend(event for event in get(prefix + "_cash_events")
                         if (event["ts_code"] in base_codes) == is_base)
        splits.extend(event for event in get(prefix + "_share_actions")
                      if (event["ts_code"] in base_codes) == is_base)
    return quotes, marks, dividends, splits, get("post_split_dividend_basis"), source_refs


def adjusted_shares(shares, event):
    ratio = number(event["ratio"])
    require(ratio > 0 and ratio != 1, "Invalid source share-action ratio")
    if type(event["ratio"]) is int and event["ratio"] >= 2:
        return shares * int(ratio)
    directions = {"floor_integer": ROUND_FLOOR, "ceiling_integer": ROUND_CEILING,
                  "ceiling_integer_after_decimal_multiplication": ROUND_CEILING}
    return int((shares * ratio).to_integral_value(rounding=directions[event["rounding"]]))


def choose_actions(dividends, splits, codes, sessions):
    records, ex_dates, payments, effective_dates, statuses = (defaultdict(list) for _ in range(5))
    first, last = sessions[0], sessions[-1]
    session_set = set(sessions)
    for event in sorted(dividends, key=lambda event: (local_day(event["record_date"]), event["event_id"])):
        if event["ts_code"] not in codes or local_day(event["record_date"]) not in session_set:
            continue
        record, ex, pay = map(local_day, (event["record_date"], event["ex_date"], event["pay_date"]))
        require(event["status"] == "confirmed" and event["action_type"] == "cash_dividend"
                and record < ex <= pay and number(event["cash_per_share"]) > 0, "Invalid frozen cash event")
        records[record].append(event)
        statuses[event["event_id"]].append(event)
        if first <= ex <= last:
            require(ex in session_set, "Frozen dividend ex date outside observed sessions")
            ex_dates[ex].append(event)
        for day in sessions:
            if day >= pay:
                payments[day].append(("pay_close" if day == pay else "pay_close_non_session", event))
                break
    for event in splits:
        effective, record = local_day(event["effective_date"]), local_day(event["record_date"])
        if event["ts_code"] in codes and effective in session_set and record in session_set:
            require(event["status"] == "confirmed" and record <= effective, "Invalid frozen share action")
            effective_dates[effective].append(event)
    require(all(len(events) == 1 for events in statuses.values()), "Duplicate frozen dividend IDs")
    return records, ex_dates, payments, effective_dates, {key: events[0] for key, events in statuses.items()}


def reconcile(identity, books, market, findings, account):
    cash = prior_nav = number(identity["initial_cash"])
    initial = cash
    receivable = ZERO
    shares, entitled, recognized, paid = {}, {}, set(), set()
    calendar = [local_day(value) for value in books["daily_equity"].trade_date]
    targets = books["frozen_targets"].set_index("formation_date")
    receipts = books["formation_receipt"]
    require(calendar and calendar == sorted(set(calendar))
            and calendar == [local_day(value) for value in targets.index]
            and calendar == [local_day(value) for value in receipts.formation_date],
            "Daily accounts and frozen formations must share the official cohort sessions")
    require(identity["engine"] == "ActualDailyETF" and not identity["fire"] and not identity["withdrawal"]
            and identity["execution_session"]["clock"] == "first_tradable_print" and identity["delay"] in (1, 2),
            "Unsupported account semantics for this reconciliation")
    expected_bps = 20 if identity["cost"] > 1 else 5
    orders = group_days(books["order_ledger"], set(calendar))
    holdings = group_days(books["holding_ledger"], set(calendar))
    actual_actions = unique(books["corporate_action_ledger"].itertuples(index=False),
                            lambda row: (local_day(row.posting_session), row.event_id, row.phase))
    actual_dividends = unique(books["dividend_entitlements"].itertuples(index=False), lambda row: row.event_id)
    decisions = {local_day(day) for day in identity["decision_dates"]}
    require(decisions.issubset(calendar), "Decision date outside the account calendar")
    quotes, marks, dividends, splits, basis = market
    records, ex_dates, payments, effective_dates, expected_dividends = choose_actions(
        dividends, splits, set(targets.columns), calendar)
    recorded_marks = {}

    def action(event, day, phase, when, count, amount, **split):
        key = (day, event["event_id"], phase)
        recorded = actual_actions.pop(key, None)
        detail = dict(account=account, day=day.isoformat(), event_id=event["event_id"], phase=phase)
        findings.check("corporate_action_present", recorded is not None, **detail)
        if recorded is None:
            return
        findings.check("corporate_action_date_carrier", local_day(recorded.trade_date) == when
                       and recorded.ts_code == event["ts_code"], **detail)
        findings.compare("corporate_action_shares", count, recorded.entitled_shares, ZERO, **detail)
        findings.compare("corporate_action_cash_per_share", event.get("cash_per_share", 0),
                         recorded.cash_per_share, FRACTION, **detail)
        findings.compare("corporate_action_entitlement_cny", amount, recorded.entitlement_cny, **detail)
        findings.compare("corporate_action_cash_cny", cash, recorded.cash_after, **detail)
        findings.compare("corporate_action_receivable_cny", receivable, recorded.receivable_after, **detail)
        for field, expected in split.items():
            findings.compare("split_" + field, expected, getattr(recorded, field), ZERO, **detail)

    def mark(day, code, opening=False):
        key = day, code, opening
        if key in recorded_marks:
            return recorded_marks[key]
        raw, frozen = quotes.get((day, code)), marks[(day, code)]
        value = number(frozen.valuation_open if opening else frozen.valuation_close)
        require(value > 0, f"Missing frozen valuation for held position: {day} {code}")
        reported = None if raw is None else raw.open if opening else raw.close
        if not pd.isna(reported) and (not opening or bool(frozen.eligible)):
            findings.compare("raw_open_mark" if opening else "raw_close_mark", reported, value, FRACTION,
                             account=account, day=day.isoformat(), code=code)
        else:
            findings.totals["fallback_valuation_marks"] += 1
        recorded_marks[key] = value
        return value

    for index, (day, daily, receipt) in enumerate(zip(calendar, books["daily_equity"].itertuples(index=False),
                                                      receipts.itertuples(index=False))):
        detail = dict(account=account, day=day.isoformat())
        findings.totals["account_days"] += 1
        weights = [number(value) for value in targets.iloc[index]]
        findings.check("valid_frozen_target_weights", min(weights) >= 0 and sum(weights) <= 1 + FRACTION, **detail)
        for field in ("basis_date", "raw_estimation_date"):
            observed_date = getattr(receipt, field, None)
            if observed_date is not None and not pd.isna(observed_date) and observed_date != "":
                findings.check("formation_uses_nonfuture_basis", local_day(observed_date) <= day, basis_column=field, **detail)

        for event in effective_dates[day]:
            code = event["ts_code"]
            before = shares.get(code, 0)
            after = adjusted_shares(before, event)
            if after:
                shares[code] = after
            else:
                shares.pop(code, None)
            action(event, day, "split_pre_open", day, before, ZERO, shares_before=before,
                   shares_after=after, shares_delta=after-before, split_ratio=event["ratio"])
        for phase, event in payments[day]:
            if phase == "pay_close_non_session":
                eid = event["event_id"]
                count, amount = entitled[eid]
                require(eid in recognized, "Non-session payment precedes entitlement recognition")
                cash += amount
                receivable -= amount
                paid.add(eid)
                findings.totals["positive_dividend_payments"] += int(amount > 0)
                action(event, day, phase, local_day(event["pay_date"]), count, amount)
        for event in ex_dates[day]:
            eid = event["event_id"]
            count, amount = entitled[eid]
            receivable += amount
            recognized.add(eid)
            action(event, day, "ex_receivable", day, count, amount)

        opening = dict(shares)
        open_marks = {code: mark(day, code, opening=True) for code in shares}
        open_nav = cash + receivable + sum(shares[code] * value for code, value in open_marks.items())
        findings.compare("opening_spendable_cash_cny", cash, daily.cash_available_at_open_cny, **detail)
        findings.compare("opening_nav_cny", open_nav, daily.open_nav_cny, **detail)
        total_fees = turnover = ZERO
        fill_pnl = ZERO
        traded_codes = set()
        for order in orders[day]:
            findings.totals["orders"] += 1
            code = order.ts_code
            od = dict(detail, code=code)
            formation = local_day(order.signal_date)
            lag = identity["delay"]
            findings.check("order_uses_declared_prior_formation", index >= lag and formation == calendar[index-lag]
                           and formation in decisions, **od)
            size, request = number(order.filled_shares), number(order.requested_shares)
            side = order.side
            findings.check("order_quantity_direction", code not in traded_codes and request != 0
                           and request == int(request) and size == int(size) and abs(size) <= abs(request)
                           and side == ("buy" if request > 0 else "sell") and (not size or size * request > 0), **od)
            traded_codes.add(code)
            fee = ZERO
            if size:
                findings.totals["fills"] += 1
                price = number(order.execution_price)
                quote, frozen = quotes[(day, code)], marks[(day, code)]
                findings.check("fill_has_eligible_raw_price", bool(frozen.eligible) and quote.volume > 0 and price > 0, **od)
                findings.compare("fill_price_raw_cny_per_share", quote.open, price, FRACTION, **od)
                notional = abs(size) * price
                fee = max(D(5), D(".0003") * notional) + D(expected_bps-3) / 10_000 * notional
                cash -= size * price + fee
                new_shares = shares.get(code, 0) + int(size)
                findings.check("long_only_and_funded_fill", new_shares >= 0 and cash >= -CENT, **od)
                if new_shares:
                    shares[code] = new_shares
                else:
                    shares.pop(code, None)
                turnover += notional
                fill_pnl += size * (mark(day, code) - price)
            total_fees += fee
            findings.compare("order_friction_cny", fee, order.commission_cny, **od)
            findings.compare("cash_after_order_cny", cash, order.cash_after, **od)

        for event in records[day]:
            eid = event["event_id"]
            count = shares.get(event["ts_code"], 0)
            if eid in basis:
                declarations = basis[eid]
                require(declarations["ts_code"] == event["ts_code"] and local_day(declarations["record_date"]) == day,
                        "Dividend's post-split share basis differs from frozen declaration")
                count = adjusted_shares(count, declarations)
            amount = count * number(event["cash_per_share"])
            entitled[eid] = count, amount
            findings.totals["positive_dividend_entitlements"] += int(amount > 0)
            action(event, day, "record_close", day, count, amount)
        for phase, event in payments[day]:
            if phase == "pay_close":
                eid = event["event_id"]
                count, amount = entitled[eid]
                require(eid in recognized, "Dividend payment precedes entitlement recognition")
                cash += amount
                receivable -= amount
                paid.add(eid)
                findings.totals["positive_dividend_payments"] += int(amount > 0)
                action(event, day, phase, day, count, amount)

        values = {code: amount * mark(day, code) for code, amount in shares.items()}
        close_nav = cash + receivable + sum(values.values())
        opening_positions_pnl = sum(shares_at_open * (mark(day, code) - open_marks[code])
                                    for code, shares_at_open in opening.items())
        bridge = open_nav + opening_positions_pnl + fill_pnl - total_fees
        findings.compare("intraday_self_financing_bridge_cny", bridge, daily.nav_cny, **detail)
        findings.compare("closing_cash_cny", cash, daily.cash_cny, **detail)
        findings.compare("closing_dividend_receivable_cny", receivable, daily.receivable_cny, **detail)
        findings.compare("closing_nav_cny", close_nav, daily.nav_cny, **detail)
        findings.compare("normalized_nav", close_nav / initial, daily.nav, FRACTION, **detail)
        findings.compare("daily_return", close_nav / prior_nav - 1, daily.daily_return, FRACTION, **detail)
        findings.compare("cash_weight", cash / close_nav, daily.cash_weight, FRACTION, **detail)
        findings.compare("turnover", turnover / open_nav, daily.turnover, FRACTION, **detail)
        findings.compare("daily_friction_cny", total_fees, daily.commission_cny, **detail)
        findings.compare("cost_bps_scenario", expected_bps, daily.cost_bps, ZERO, **detail)
        daily_holdings = unique(holdings[day], lambda row: row.ts_code)
        findings.check("complete_end_of_day_positions", set(daily_holdings) == set(shares)
                       and daily.position_count == len(shares), **detail)
        for code in set(daily_holdings) & set(shares):
            position = daily_holdings[code]
            findings.compare("position_shares", shares[code], position.shares, ZERO, code=code, **detail)
            findings.compare("position_mark_cny", values[code], position.market_value_cny, code=code, **detail)
            findings.compare("position_weight", values[code] / close_nav, position.weight, FRACTION, code=code, **detail)
        prior_nav = close_nav

    require(not actual_actions, f"Unexpected corporate actions: {list(actual_actions)[:4]}")
    require(set(actual_dividends) == set(expected_dividends), "Archived entitlements differ from the frozen event universe")
    for eid, event in expected_dividends.items():
        current = actual_dividends[eid]
        count, amount = entitled[eid]
        detail = dict(account=account, event_id=eid)
        findings.totals["dividend_entitlements"] += 1
        findings.check("dividend_entitlement_source_and_dates", current.ts_code == event["ts_code"]
                       and current.status == event["status"] and current.action_type == event["action_type"]
                       and all(local_day(getattr(current, key)) == local_day(event[key])
                               for key in ("record_date", "ex_date", "pay_date")), **detail)
        findings.check("dividend_recognized_and_paid_status", bool(current.recognized) == (eid in recognized)
                       and bool(current.paid) == (eid in paid), **detail)
        findings.compare("dividend_entitlement_shares", count, current.entitled_shares, ZERO, **detail)
        findings.compare("dividend_entitlement_cny", amount, current.entitlement_cny, **detail)
        findings.compare("dividend_rate_cny_per_raw_share", event["cash_per_share"], current.cash_per_share, FRACTION, **detail)


def load_books(manifest, fetch):
    books = {}
    for field in TABLES:
        entry = manifest["tables"][field]
        table = pd.read_parquet(BytesIO(fetch(entry["file"], entry)))
        require(len(table) == entry["rows"] and list(table.columns) == entry["columns"],
                f"Table schema differs: {field}")
        books[field] = table
    return books


def original_books(row):
    for account in row["account_inventory"]:
        ref = account["manifest_ref"]
        path = Path(ref["path"])
        yield account["name"], account["account_id"], json.loads(checked_bytes(path, ref)), (
            lambda name, entry, root=path.parent: checked_bytes(sibling(root, name), entry))


def service_books(row, record_path, release):
    from quant_research.adapters.central import CentralStore
    from quant_research_backtest_service.protocol import plan_filename, verify_attestation

    record_bytes = record_path.read_bytes()
    record = json.loads(record_bytes)
    settings = json.loads((release / "installation.json").read_bytes())
    require(record["event"] == "verified" and record["trial_id"] == row["comparison_id"]
            and settings["environment"] == "engineering", "Collector evidence or service environment differs")
    path = release / "plans" / plan_filename(record["trial_id"], record["definition_sha256"])
    plan = json.loads(path.read_bytes())
    require(canonical(plan) == record["plan_sha256"], "Registered operator plan differs from receipt")
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    envelope = record["envelope"]
    with store.batch_connections():
        resolved = {}

        def resolve(digests):
            paths = store.resolve_many(digests)
            resolved.update(paths)
            return paths

        manifest = verify_attestation(envelope, {settings["key_id"]: settings["public_key_hex"]},
            environment="engineering", trial_id=row["comparison_id"], task_id=plan["task_id"], lane=row["lane"],
            definition_sha256=record["definition_sha256"], plan_revision=plan["plan_revision"],
            expected_accounts=plan["accounts"], resolve_many=resolve, build_sha256=settings["build_sha256"],
            run_id=record["run_id"], plan_sha256=record["plan_sha256"])
        readback_source = {"run_id": manifest["run_id"], "plan_sha256": manifest["plan_sha256"],
                           "signed_archive": manifest["artifact_ref"], "record_sha256": sha256(record_bytes).hexdigest()}
        yield readback_source
        for account in manifest["accounts"]:
            name = account["role"] + ":" + account["scenario"]
            identity = account["computation_id"]
            refs = {item["path"].split("/")[-1]: item for item in account["evidence"]
                    if item["path"].startswith(f"accounts/{identity}/") and item["path"].count("/") == 2}
            require("manifest.json" in refs, f"Signed account lacks its manifest: {name}")
            entry = refs["manifest.json"]
            body = json.loads(checked_bytes(resolved[entry["sha256"]], entry))

            def fetch(name, table, refs=refs):
                ref = refs[name]
                require(ref["sha256"] == table["sha256"], "Account table SHA differs from signed receipt")
                return checked_bytes(resolved[ref["sha256"]], ref)

            yield name, identity, body, fetch


def run(args):
    tick = perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    data = json.loads(checked_bytes(args.inventory, {"sha256": args.inventory_sha256}))
    rows = [row for row in data["rows"] if row["item_id"] == args.strategy and row["cohort"] == args.cohort]
    require(len(rows) == 1, "An exact admitted original comparison is required")
    row = rows[0]
    require(row["lane"] == "adaptive_etf_rotation", "Only ActualDailyETF comparisons are covered")
    source = row["execution"]["request_ref"]
    plan_ref = row["execution"]["plan_ref"]
    original_plan = json.loads(checked_bytes(Path(plan_ref["path"]), plan_ref))
    sessions = tuple(map(local_day, original_plan["delivery_contract"]["sessions"]))
    request = json.loads(checked_bytes(Path(source["path"]), source))
    packet_ref = request["providers"]["candidate"]["config"]["packet_ref"]
    packet = json.loads(checked_bytes(Path(packet_ref["path"]), packet_ref))
    freeze = packet["cohorts"][args.cohort]
    config = freeze["base_config"]
    quotes, marks, dividends, splits, basis, refs = market_source(config, freeze["dependencies"], sessions)
    findings = Findings()
    identities = {}
    roles = {}
    if args.receipt:
        accounts = service_books(row, args.receipt, args.release)
        source_info = next(accounts)
    else:
        accounts = original_books(row)
        source_info = {"original_run_id": row["run_id"], "original_result_ref": row["result_ref"]}
    for role, account, manifest, fetch in accounts:
        require(role not in roles, f"Duplicate signed or historical account role: {role}")
        roles[role] = account
        if account in identities:
            require(manifest == identities[account], "Alias account reports different books")
            continue
        identity = manifest["identity"]
        require(canonical(identity) == account and identity["execution_sources"]["etf"] == config["snapshot_identity"]
                and identity["initial_cash"] == original_plan["initial_cash"]
                and identity["account_window"] == freeze["window"], "Account identity or cohort source differs")
        books = load_books(manifest, fetch)
        require(tuple(map(local_day, books["daily_equity"].trade_date)) == sessions, "Original cohort sessions differ")
        reconcile(identity, books, (quotes, marks, dividends, splits, basis), findings, account)
        identities[account] = manifest
    require(set(roles) == {item["name"] for item in row["account_inventory"]}, "Original logical role matrix differs")
    receipt = {"schema": "qr-independent-aer-ledger-v1", "trial_id": row["comparison_id"], "strategy": args.strategy,
               "cohort": args.cohort, "scope": "raw-price ETF account ledger and declared T+N formation chronology",
               "auditor_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
               "units": {"cash": "CNY", "prices": "CNY per raw share", "cash_dividend": "CNY per raw entitlement share",
                         "nav": "CNY or normalized NAV as identified", "daily_return": "NAV return fraction"},
               "market_refs": refs, "original_inventory_sha256": args.inventory_sha256,
               "account_roles": roles, "distinct_accounts": len(identities), **source_info, **findings.summary(),
               "started_at": started, "finished_at": datetime.now(timezone.utc).isoformat(),
               "wall_seconds": perf_counter()-tick,
               "limits": ["No independent recomputation of signals, first-vintage data, or opening depth.",
                          "Source share-action and cash-announcement entries are verified archive inputs.",
                          "Zero positive entitlements or payments mean the sampled accounts did not exercise positive cash dividends."]}
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--inventory-sha256", required=True)
    parser.add_argument("--strategy", default="AER255-01")
    parser.add_argument("--cohort", default="cash_start_2020")
    parser.add_argument("--receipt", type=Path)
    parser.add_argument("--release", type=Path)
    args = parser.parse_args()
    require(bool(args.receipt) == bool(args.release), "A signed collector receipt requires its installed release")
    receipt = run(args)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(receipt, file, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        file.write("\n")
    summary = {key: receipt.get(key) for key in ("run_id", "distinct_accounts", "activity", "difference_total", "wall_seconds")}
    print(json.dumps({**summary, "report_sha256": sha256(args.output.read_bytes()).hexdigest()}))
    return int(receipt["difference_total"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
