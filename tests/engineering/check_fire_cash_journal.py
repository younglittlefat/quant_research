"""Read sealed FIRE books and independently reconcile their cash journal."""
import argparse
from collections import Counter, defaultdict
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import perf_counter
import json
import re

import pandas as pd


ZERO = Decimal(0)
CENT = Decimal(".01")
CASH_PHASES = {"ex_entitlement", "weekend_pay_open", "pay_close"}


def anniversary(day, months):
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def money(value):
    number = Decimal(str(value))
    if not number.is_finite():
        raise ValueError(f"Non-finite financial journal amount {value}")
    return number


def local_day(value):
    result = pd.Timestamp(value)
    if pd.isna(result):
        raise ValueError("Financial journal row lacks a date")
    return result.date()


def canonical_hash(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                             allow_nan=False).encode("utf-8")).hexdigest()


def checkpoint(path):
    raw = path.read_bytes()
    payload = json.loads(raw)
    if payload["sha256"] != canonical_hash(payload["payload"]):
        raise ValueError(f"Stage checkpoint SHA differs: {path}")
    return payload, sha256(raw).hexdigest()


def source_bytes(path, metadata):
    payload = path.read_bytes()
    if len(payload) != metadata["byte_size"] or sha256(payload).hexdigest() != metadata["sha256"]:
        raise ValueError(f"Journal source differs from archived identity: {path}")
    return payload


def is_equity(code):
    if re.fullmatch(r"(?:6\d{5}\.SH|[03]\d{5}\.SZ)", code):
        return True
    if re.fullmatch(r"(?:5\d{5}\.SH|1\d{5}\.SZ)", code):
        return False
    raise ValueError(f"Unclassified security outside the frozen FIRE bank stock and ETF basket: {code}")


def check(run_root, destination, verified_bundle_sha256):
    started = datetime.now(timezone.utc)
    tick = perf_counter()
    replay, replay_sha = checkpoint(run_root / "replay.json")
    verification, verification_sha = checkpoint(run_root / "verification.json")
    if (replay["run_id"] != run_root.name or replay["run_id"] != verification["run_id"]
            or replay["plan_sha256"] != verification["plan_sha256"]
            or verification["payload"]["replay_sha256"] != replay["sha256"]):
        raise ValueError("Sealed account stages identify different replay runs or plans")
    payload = replay["payload"]
    if not re.fullmatch(r"[a-f0-9]{32}", payload["attempt"]):
        raise ValueError("Malformed historical replay attempt")
    root = run_root / payload["attempt"]
    raw_bundle = (root / "artifact_bundle.json").read_bytes()
    bundle_sha256 = sha256(raw_bundle).hexdigest()
    if bundle_sha256 != verified_bundle_sha256:
        raise ValueError("Journal bundle SHA differs from the separately verified service attestation")
    bundle = json.loads(raw_bundle)
    if bundle["schema"] != 1:
        raise ValueError("Unsupported archived journal bundle schema")
    archived = bundle["files"]
    expected = {name: {"sha256": entry["sha256"], "bytes": entry["byte_size"]} for name, entry in archived.items()}
    if expected != verification["payload"]["files"]:
        raise ValueError("Bundle member SHA/size matrix differs from independent service checkpoint")
    refs = payload["receipt"]["accounts"]
    account_roles = defaultdict(list)
    distinct = {}
    for role, ref in refs.items():
        aid = ref["account_id"]
        if canonical_hash(ref["identity"]) != aid or (aid in distinct and distinct[aid] != ref):
            raise ValueError(f"Historical FIRE account or role aliases disagree: {aid}")
        distinct[aid] = ref
        account_roles[aid].append(role)
    required_tables = ("accounting", "corporate_actions", "daily_equity", "orders", "positions", "tax_ledger")
    totals, checks, counts = Counter(), Counter(), Counter()
    examples = defaultdict(list)
    maximum = defaultdict(Decimal)

    def compare(key, wanted, recorded, context, *, tolerance=CENT):
        checks[key] += 1
        delta = recorded - wanted
        maximum[key] = max(maximum[key], abs(delta))
        if abs(delta) > tolerance:
            counts[key] += 1
            if len(examples[key]) < 3:
                examples[key].append({**context, "expected": str(wanted), "reported": str(recorded), "delta": str(delta)})

    for aid, ref in sorted(distinct.items()):
        identity = ref["identity"]
        if identity["engine"] != "SignalFire" or not identity["fire"]:
            raise ValueError(f"Unexpected account type for FIRE cash journal: {aid}")
        relative = f"accounts/{aid}"
        manifest_entry = archived[f"{relative}/manifest.json"]
        if manifest_entry["sha256"] != ref["manifest_sha256"]:
            raise ValueError(f"Replay and bundle bind different account manifests: {aid}")
        manifest = json.loads(source_bytes(root / relative / "manifest.json", manifest_entry))
        if manifest["identity"] != identity or manifest["audit"]["status"] != "passed":
            raise ValueError(f"Historical FIRE account identity or original audit differs: {aid}")
        books = {}
        for name in required_tables:
            table = manifest["tables"][name]
            if table["file"] != Path(table["file"]).name:
                raise ValueError(f"Journal table path leaves account: {aid} {name}")
            entry = archived[f"{relative}/{table['file']}"]
            if entry["sha256"] != table["sha256"]:
                raise ValueError(f"Journal table does not match its bundle identity: {aid} {name}")
            frame = pd.read_parquet(BytesIO(source_bytes(root / relative / table["file"], entry)))
            if len(frame) != table["rows"] or list(frame.columns) != table["columns"]:
                raise ValueError(f"Journal table schema changed: {aid} {name}")
            books[name] = frame

        equity = {local_day(row.trade_date): row for row in books["daily_equity"].itertuples()}
        dates = [local_day(day) for day in books["accounting"]["trade_date"]]
        if (list(equity) != dates or len(equity) != len(books["daily_equity"]) or not dates
                or dates != sorted(set(dates))):
            raise ValueError(f"FIRE accounting and daily equity calendars differ: {aid}")
        sessions = set(dates)
        for name in ("tax_ledger", "orders", "corporate_actions", "positions"):
            if any(local_day(day) not in sessions for day in books[name]["trade_date"]):
                raise ValueError(f"FIRE {name} row outside the account calendar: {aid}")

        notional, fee_sum, tax_sum, market_value = (defaultdict(Decimal) for _ in range(4))
        tax_calculated, tax_recorded, lot_units, sell_units = (defaultdict(Decimal) for _ in range(4))
        settlements, accrued = defaultdict(Decimal), defaultdict(Decimal)
        context = {"account": aid, "roles": sorted(account_roles[aid])}
        for row in books["tax_ledger"].itertuples():
            bought, sale = local_day(row.acquired), local_day(row.trade_date)
            rate = (Decimal(".20") if sale <= anniversary(bought, 1) else
                    Decimal(".10") if sale <= anniversary(bought, 12) else ZERO)
            quantity, basis = money(row.quantity), money(row.taxable_per_share)
            if not is_equity(row.ts_code) or quantity <= 0 or basis < 0 or bought > sale:
                raise ValueError(f"Invalid FIRE tax lot {aid} {row.ts_code} {sale}")
            key = (sale, row.ts_code)
            wanted = rate * quantity * basis
            tax_calculated[key] += wanted
            lot_units[key] += quantity
            totals["tax_lots"] += 1
            details = {**context, "instrument": row.ts_code, "sale": sale.isoformat(), "acquired": bought.isoformat(),
                       "shares": str(quantity), "per_share_basis": str(basis)}
            compare("tax_rate_difference", rate, money(row.rate), details, tolerance=ZERO)
            compare("tax_difference_over_cent", wanted, money(row.tax_cny), details)
        for row in books["orders"].itertuples():
            if not row.fill_quantity:
                continue
            day = local_day(row.trade_date)
            key = (day, row.ts_code)
            totals["fills"] += 1
            detail = {**context, "instrument": row.ts_code, "day": day.isoformat(), "order": row.target_id}
            formation = pd.Timestamp(row.formation)
            checks["orders_with_future_formation"] += 1
            if pd.isna(formation) or formation.date() >= day:
                counts["orders_with_future_formation"] += 1
                if len(examples["orders_with_future_formation"]) < 3:
                    examples["orders_with_future_formation"].append({**detail, "formation": str(row.formation)})
            size, price = money(row.fill_quantity), money(row.execution_price)
            gross = abs(size) * price
            fee = max(Decimal(5), gross * Decimal(".001"))
            if is_equity(row.ts_code):
                fee += gross * (Decimal(".00002") if day < date(2022, 4, 29) else Decimal(".00001"))
                if size < 0:
                    fee += gross * (Decimal(".001") if day < date(2023, 8, 28) else Decimal(".0005"))
            fee *= money(identity["cost"])
            compare("fee_difference_over_cent", fee, money(row.fee_cny), detail)
            fee_sum[day] += fee
            notional[day] += size * price
            sell_units[key] += max(ZERO, -size)
            tax_recorded[key] += money(row.dividend_tax_cny)
        for day, code in sorted(set(tax_calculated) | set(tax_recorded)):
            key = (day, code)
            details = {**context, "instrument": code, "day": day.isoformat()}
            if lot_units[key] > sell_units[key]:
                raise ValueError(f"Tax lot shares exceed sales: {aid} {code} {day}")
            compare("tax_to_order_difference_over_cent", tax_calculated[key], tax_recorded[key], details)
            tax_sum[day] += tax_calculated[key]

        for row in books["corporate_actions"].itertuples():
            phase = row.phase
            totals["corporate_action_rows"] += 1
            if phase not in CASH_PHASES:
                if money(row.cash):
                    raise ValueError(f"Unsupported nonzero corporate-action cash phase {phase} in {aid}")
                continue
            day = local_day(row.trade_date)
            cash = money(row.cash)
            if phase == "ex_entitlement":
                accrued[day] += cash
            else:
                settlements[day] += cash
        for row in books["positions"].itertuples():
            day = local_day(row.trade_date)
            totals["position_rows"] += 1
            value = money(row.position_after) * money(row.valuation_price) if row.position_after else ZERO
            compare("position_value_difference_over_cent", value, money(row.market_value),
                    {**context, "day": day.isoformat(), "instrument": row.ts_code})
            market_value[day] += value

        cash, receivable = money(identity["initial_cash"]), ZERO
        for day, row in zip(dates, books["accounting"].itertuples()):
            totals["account_days"] += 1
            details = {**context, "day": day.isoformat()}
            daily = equity[day]
            external = -money(daily.withdrawal_cny)
            cost = fee_sum[day] + tax_sum[day]
            compare("opening_cash_difference_over_cent", cash, money(row.cash_before), details)
            compare("fill_notional_difference_over_cent", notional[day], money(row.signed_fill_notional), details)
            compare("cost_total_difference_over_cent", cost, money(row.cost), details)
            compare("external_flow_difference_over_cent", external, money(row.external_cashflow), details)
            compare("settlement_difference_over_cent", settlements[day], money(row.settlement_cashflow), details)
            compare("market_value_difference_over_cent", market_value[day], money(row.market_value), details)
            cash += -notional[day] - cost + external + settlements[day]
            receivable += accrued[day] - settlements[day]
            nav = cash + market_value[day] + receivable
            compare("receivables_difference_over_cent", receivable, money(row.receivables), details)
            compare("cash_bridge_difference_over_cent", cash, money(row.cash_after), details)
            compare("cash_to_daily_equity_difference_over_cent", cash, money(daily.cash_cny), details)
            compare("nav_difference_over_cent", nav, money(row.reported_nav), details)
            compare("nav_to_daily_equity_difference_over_cent", nav, money(daily.nav_cny), details)

    result = {
        "schema": "fire_cash_journal_review_v2", "run_id": replay["run_id"], "plan_sha256": replay["plan_sha256"],
        "replay_checkpoint_sha256": replay_sha, "verification_checkpoint_sha256": verification_sha,
        "sealed_bundle_sha256": bundle_sha256, "accounts": len(distinct), "roles": len(refs),
        **totals, "tolerance_cny": str(CENT),
        "checks": {key: {"rows_checked": checks[key], "differences": counts[key],
                         "max_absolute_difference": str(maximum[key]), "examples": examples[key]} for key in sorted(checks)},
        "difference_total": sum(counts.values()), "started_at": started.isoformat(),
        "ended_at": datetime.now(timezone.utc).isoformat(), "wall_seconds": perf_counter() - tick,
        "scope": "Cash, fee, tax rate and amount, receivable timing and recorded position valuation from sealed journals. "
                 "Uses journal execution prices, dividend cash/lot basis and withdrawals as inputs.",
    }
    with destination.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, ensure_ascii=False, allow_nan=False)
        out.write("\n")
    print(json.dumps({"run_id": result["run_id"], "accounts": result["accounts"], "roles": result["roles"],
                      "checks": {k: v["differences"] for k, v in result["checks"].items()},
                      "report_sha256": sha256(destination.read_bytes()).hexdigest()}, ensure_ascii=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--verified-bundle-sha256", required=True,
                        help="Artifact SHA-256 from the independently verified service attestation")
    args = parser.parse_args()
    check(args.run_root, args.destination, args.verified_bundle_sha256)
