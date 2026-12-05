"""Adapt authenticated historical trend decisions to the engineering replay CLI.

The source spec is the output of trend_historical_fixture.py's freeze step.
This fixture prepares and compares files. The caller invokes the account CLI.
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, time
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

SCHEMA = "qr-trend-v2-formed-orders-v1"
TABLES = ("daily_account", "fills", "positions", "corporate_actions")
QUOTE_FIELDS = ("open", "close", "high", "low", "pre_close", "up_limit", "down_limit")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(reference):
    raw = Path(reference["path"]).read_bytes()
    require(len(raw) == reference["bytes"] and sha256(raw).hexdigest() == reference["sha256"],
            "frozen reference differs: " + reference["path"])
    return raw


def parquet(reference, columns=None):
    return pq.read_table(pa.BufferReader(pinned(reference)), columns=columns)


def session(value):
    if isinstance(value, datetime):
        require(value.tzinfo is None and value.time() == time.min, "non-session timestamp")
        return value.date().isoformat()
    require(isinstance(value, str), "invalid session")
    if len(value) == 19 and value.endswith(" 00:00:00"):
        value = value[:10]
    require(date.fromisoformat(value).isoformat() == value, "noncanonical session")
    return value


def formed_orders(decisions, sessions, lag):
    require(lag in (1, 2) and sessions == sorted(set(sessions)) and len(sessions) >= 2,
            "invalid execution calendar")
    require(len(decisions) == len(sessions) - 1, "missing formation session")
    orders = {}
    for index, row in enumerate(decisions):
        day = session(row["formation_date"])
        executes = index + lag < len(sessions)
        require(day == sessions[index] and row["execution_in_window"] is executes,
                "decision calendar or execution-window flag differs")
        incoming = json.loads(row["result_json"])["orders"]
        require(isinstance(incoming, list), "decision orders are not a list")
        used = set()
        sequence = []
        for order in incoming:
            symbol, direction, shares = order["symbol"], order["action"], order["shares"]
            require(isinstance(symbol, str) and bool(symbol) and direction in ("sell", "buy")
                    and type(shares) is int and 0 < shares < 2**63
                    and (symbol, direction) not in used, "invalid original decision order")
            used.add((symbol, direction))
            sequence.append({"symbol": symbol, "side": direction, "shares": shares})
        if executes and sequence:
            # Same execution priority as trend_replay.rs: sells, then buys,
            # with instrument order within each side. Keep the formation date
            # as the map key so the engine still owns the execution lag.
            orders[day] = sorted(sequence, key=lambda order: (order["side"] == "buy", order["symbol"]))
    return orders


def projected_market(case, sessions):
    eligible_days = set(sessions)
    cols = ["trade_date", "ts_code", "source_admitted", "valuation_only", "volume_shares",
            *QUOTE_FIELDS]
    quotes = {}
    for row in parquet(case["quotes"], cols).to_pylist():
        if not row["source_admitted"]:
            continue
        day = session(row["trade_date"])
        if day not in eligible_days:
            continue
        symbol = row["ts_code"]
        book = quotes.setdefault(day, {})
        require(symbol not in book and isinstance(symbol, str) and bool(symbol), "duplicate or invalid quote")
        book[symbol] = {field: row[field] for field in QUOTE_FIELDS} | {
            "volume": row["volume_shares"], "valuation_only": row["valuation_only"],
        }
        require(all(value is None or type(value) is bool or isfinite(value)
                    for value in book[symbol].values()), "nonfinite source quote")
    require(quotes.keys() == eligible_days, "source quotes do not cover funded sessions")

    events = []
    for raw in json.loads(pinned(case["events"])):
        event = {key: raw[key] for key in ("kind", "symbol", "ex_date")}
        if raw["kind"] == "split":
            event["basis"] = {"ratio": str(raw["share_ratio"]), "rounding": raw["rounding"]}
        elif raw["kind"] == "cash_dividend":
            event.update({key: raw[key] for key in ("record_date", "pay_date", "cash_per_share")})
            basis = raw.get("entitlement_basis")
            if basis is not None:
                require(basis["status"] == "confirmed" and basis["effective_date"] == raw["ex_date"],
                        "unconfirmed dividend entitlement basis")
                basis = {"ratio": str(basis["ratio"]), "rounding": basis["rounding"]}
            event["entitlement_basis"] = basis
        else:
            raise ValueError("unsupported frozen event: " + raw["kind"])
        events.append(event)
    return quotes, events


def load_case(args):
    raw = args.spec.read_bytes()
    require(sha256(raw).hexdigest() == args.spec_sha, "historical spec digest differs")
    spec = json.loads(raw)
    require(spec["schema"] == "qr-trend-historical-account-freeze-v1"
            and spec["environment"] == "engineering", "unexpected historical freeze")
    selected = [case for case in spec["cases"] if case["item"] == args.item]
    require(len(selected) == 1, "historical item must select one frozen account")
    case = selected[0]
    manifest = json.loads(pinned(case["manifest"]))
    identity = manifest["identity"]
    refs = case["reference_tables"]
    signed = {Path(ref["path"]).name: ref for ref in case["account"]["evidence"]}
    for table in (*TABLES, "decisions", "execution_contract"):
        expected = signed[table + ".parquet"]
        require(all(refs[table][key] == expected[key] for key in ("sha256", "bytes"))
                and manifest["tables"][table]["sha256"] == expected["sha256"],
                "account manifest, signed reference and table differ: " + table)
    for key, source in (("runtime", "native_runtime"), ("quotes", "quotes"), ("events", "events")):
        require(case[key]["sha256"] == identity["sources"][source], "signed market reference differs")
    return case, identity


def signed_slippage(contract):
    bps = contract["slippage_bps"] if "slippage_bps" in contract else 5.0 * contract["cost"]
    require(type(bps) in (int, float) and 0 <= bps < 10_000, "invalid signed slippage")
    return float(bps)


def prepare(args, case, identity):
    runtime = json.loads(pinned(case["runtime"]))
    sessions = [session(day) for day in runtime["dates"]]
    contract, = parquet(case["reference_tables"]["execution_contract"]).to_pylist()
    require(identity["engine"] in ("PeriodTrend", "SignalTrend")
            and contract["engine_version"] == "trend_cash_share_v2_decimal"
            and identity["account_window"]["start"] == sessions[0]
            and identity["account_window"]["end"] == sessions[-1]
            and contract["initial_cash"] == runtime["initial_cash"]
            and all(contract[key] == identity[key] for key in ("delay", "cost", "initial_cash"))
            and contract["cost"] in (1, 2), "signed account execution terms differ")
    lag = contract["delay"]
    cols = ["formation_date", "execution_in_window", "result_json"]
    orders = formed_orders(parquet(case["reference_tables"]["decisions"], cols).to_pylist(), sessions, lag)
    quotes, events = projected_market(case, sessions)
    for index, day in enumerate(sessions):
        if day in orders:
            require(all(order["symbol"] in quotes[sessions[index + lag]] for order in orders[day]),
                    "source quote missing at the original execution time")
    data = {"schema": SCHEMA, "initial_cash": contract["initial_cash"], "delay": lag,
            "slippage_bps": signed_slippage(contract), "sessions": sessions, "quotes": quotes,
            "orders": orders, "corporate_actions": events}
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True).encode()
    if args.output is not None:
        with args.output.open("xb") as stream:
            stream.write(raw)
    return {"status": "prepared" if args.output else "checked", "item": args.item,
            "original_run_id": case["run_id"], "input_sha256": sha256(raw).hexdigest(),
            "input_bytes": len(raw), "sessions": len(sessions), "delay": lag,
            "slippage_bps": data["slippage_bps"],
            "orders": sum(map(len, orders.values())), "signed_reference_tables": list(TABLES)}


def compare(args, case):
    from trend_replay_fixture import compare_table

    actual = json.loads(args.replay_output.read_bytes())
    tables = {name: compare_table(actual[name], parquet(case["reference_tables"][name]).to_pandas())
              for name in TABLES}
    return {"item": args.item, "original_run_id": case["run_id"], "tables": tables,
            "matches": all(not result["mismatches"] for result in tables.values())}


def self_test():
    assert signed_slippage({"cost": 1.0}) == 5.0
    assert signed_slippage({"cost": 1.0, "slippage_bps": 25}) == 25.0
    sessions = ["2024-01-02", "2024-01-03", "2024-01-04"]
    sell = {"symbol": "510500.SH", "action": "sell", "shares": 300, "fill_quantity": 0}
    buy = {"symbol": "510300.SH", "action": "buy", "shares": 100, "fill_quantity": 70}
    decisions = [{"formation_date": day, "execution_in_window": index == 0,
                  "result_json": json.dumps({"orders": [buy, sell]})}
                 for index, day in enumerate(sessions[:-1])]
    assert formed_orders(decisions, sessions, 2) == {
        sessions[0]: [{"symbol": sell["symbol"], "side": "sell", "shares": 300},
                      {"symbol": buy["symbol"], "side": "buy", "shares": 100}]
    }
    decisions[1]["execution_in_window"] = True
    try:
        formed_orders(decisions, sessions, 2)
    except ValueError as error:
        assert "execution-window" in str(error)
    else:
        raise AssertionError("accepted an order scheduled outside the account window")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("self-test")
    for command in ("prepare", "compare"):
        sub = commands.add_parser(command)
        sub.add_argument("--spec", type=Path, required=True)
        sub.add_argument("--spec-sha", required=True)
        sub.add_argument("--item", required=True)
        if command == "prepare":
            sub.add_argument("--output", type=Path)
        else:
            sub.add_argument("--replay-output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "self-test":
        self_test()
        print("synthetic formed order conversion passed")
        return 0
    case, identity = load_case(args)
    result = prepare(args, case, identity) if args.command == "prepare" else compare(args, case)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("matches", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())
