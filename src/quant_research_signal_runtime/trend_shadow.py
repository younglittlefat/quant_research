"""Read-only, paired trend order observations. No broker or production signal writer."""
import argparse
from datetime import datetime, time as daytime
import json
import math
import os
from pathlib import Path
import uuid
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime.trend_provider import declared_close_orders
from quant_research_signals.trend import low_correlation_cash_until_ready, weighted_target

TZ = ZoneInfo("Asia/Shanghai")
BASE = "trend_current_default_family_mix"
POLICIES = ("LOW", "TREND58")


def now():
    return datetime.now(TZ)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    """Publish complete JSON once. On Windows rename refuses an existing destination."""
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False, default=str), encoding="utf-8")
        os.rename(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def weights_at(frame, symbols, day):
    """One real formation on its original phase; the second schedule slot has no price."""
    day = pd.Timestamp(day)
    rows = frame.loc[frame.trade_date <= day]
    prices = rows.pivot(index="trade_date", columns="ts_code", values="adjusted_close")[symbols].tail(64)
    amount = rows.pivot(index="trade_date", columns="ts_code", values="amount_cny").loc[prices.index, symbols]
    require(len(prices) == 64 and prices.index[-1] == day and
            np.isfinite(prices).all().all() and (prices > 0).all().all(), "incomplete 64-close window")
    require(np.isfinite(amount).all().all() and (amount >= 0).all().all() and
            amount.iloc[1:].sum().gt(0).all(), "invalid observed turnover")
    returns = prices.pct_change(fill_method=None)
    sigma = returns.rolling(63).std() * np.sqrt(252)
    values = dict(prices=prices, returns=returns, sigma=sigma,
                  sessions=pd.DatetimeIndex([day, day + pd.Timedelta(days=1)]))
    low = low_correlation_cash_until_ready(values, arm="trend", policy_config_sha256="shadow",
                                          source_gate_sha256="shadow").targets["trend"].loc[day]
    magnitude = (returns * amount).iloc[1:].sum() / amount.iloc[1:].sum()
    selected = sigma.loc[day].gt(0) & magnitude.gt(0)
    vol_weight = weighted_target(values, day, selected, 1 / sigma.loc[day, selected])
    return {"LOW": low.to_dict(), "TREND58": vol_weight.to_dict()}


def rows(sql, args):
    with CentralStore().connection() as con, con.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        cur.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
        cur.execute(sql, args)
        cols = [v[0] for v in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def prices_on(symbols, day):
    values = rows("SELECT ts_code,close_price FROM instrument_daily WHERE data_type='etf' "
                  "AND trade_date=%s AND ts_code IN (" + ",".join(["%s"]*len(symbols)) + ")",
                  (day.replace("-", ""), *symbols))
    prices = {v["ts_code"]: float(v["close_price"]) for v in values}
    require(set(prices) == set(symbols) and all(math.isfinite(v) and v > 0 for v in prices.values()),
            "incomplete actual closing quotes")
    return prices


def cash_estimate(orders, prices, cash):
    totals = dict(commission=0., slippage=0., cash_after=float(cash))
    for order in sorted(orders, key=lambda o: o["action"] == "buy"):
        sign = 1 if order["action"] == "buy" else -1
        gross = prices[order["symbol"]] * order["shares"]
        execution_value = gross * (1 + sign * .0005)
        fee = max(5., execution_value * .0003)
        totals["commission"] += fee
        totals["slippage"] += gross * .0005
        totals["cash_after"] -= sign * execution_value + fee
    return {k: round(v, 4) for k, v in totals.items()}


def switch_preview(weights, seed, prices):
    value = seed["cash"] + sum(p["shares"] * prices[s] for s, p in seed["holdings"].items())
    out = {}
    for policy, target in weights.items():
        orders = declared_close_orders(target, seed["holdings"], value, prices.__getitem__)
        out[policy] = dict(weights=target, orders=orders, close_nav=value,
                           estimate=cash_estimate(orders, prices, seed["cash"]))
    return out


def source_query():
    from quant_research_observatory.refresh_evidence import _provider_query
    return _provider_query("D:/git/backtesting/doc/tushare_token.txt")


def formation_market(root, cfg, day, execution_day):
    anchor = cfg["market_end"]
    require(file_hash(root / "seed-market.parquet") == cfg["seed_market_sha256"], "seed market changed")
    frozen = pd.read_parquet(root / "seed-market.parquet")
    symbols = cfg["symbols"]
    query = source_query()
    pair_dates = cfg["calendar"]
    expected = [d.replace("-", "") for d in pair_dates if anchor <= d <= day]
    frames = []
    for symbol in symbols:
        args = dict(ts_code=symbol, start_date=expected[0], end_date=expected[-1])
        bars = query("fund_daily", **args, fields="ts_code,trade_date,close,amount")
        factors = query("fund_adj", **args, fields="ts_code,trade_date,adj_factor")
        joined = bars.merge(factors, on=["ts_code", "trade_date"], validate="one_to_one").sort_values("trade_date")
        require(set(joined.ts_code) == {symbol} and list(joined.trade_date) == expected, "missing ETF source day " + symbol)
        old = frozen[(frozen.trade_date == pd.Timestamp(anchor)) & (frozen.ts_code == symbol)].iloc[0]
        require(joined.iloc[0].close == old.close and joined.iloc[0].adj_factor == old.adj_factor and
                np.isclose(joined.iloc[0].amount * 1000, old.amount_cny, atol=.001, rtol=0), "market source overlap differs")
        joined["trade_date"] = pd.to_datetime(joined.trade_date)
        joined["adjusted_close"] = joined.close * joined.adj_factor
        joined["amount_cny"] = joined.amount * 1000
        frames.append(joined.iloc[1:])
    extension = pd.concat(frames, ignore_index=True)
    market = pd.concat([frozen, extension], ignore_index=True)
    # The paper account holds its initial ETF through its single scheduled rebalance.
    for symbol in cfg["seed"]["holdings"]:
        events = query("fund_div", ts_code=symbol, fields="ts_code,record_date,ex_date,pay_date")
        require(set(events.columns) >= {"ts_code","record_date","ex_date","pay_date"}
                and set(events.ts_code) <= {symbol}, "invalid dividend response")
        event_dates = events[["record_date","ex_date","pay_date"]].fillna("").astype(str)
        start, end = cfg["seed"]["as_of_date"].replace("-", ""), execution_day.replace("-", "")
        require(not ((event_dates > start) & (event_dates <= end)).any().any(), "held ETF dividend needs reconciliation")
        factor = query("fund_adj", ts_code=symbol, start_date=start, end_date=day.replace("-", ""),
                       fields="ts_code,trade_date,adj_factor")
        require(set(factor.ts_code) == {symbol} and sorted(factor.trade_date) ==
                [d.replace("-", "") for d in pair_dates if cfg["seed"]["as_of_date"] <= d <= day]
                and factor.adj_factor.notna().all() and factor.adj_factor.nunique() == 1,
                "held ETF action or missing factor needs reconciliation")
    return weights_at(market, symbols, day), json.loads(extension.to_json(orient="records", date_format="iso"))


def evening(root, cfg, day, pair):
    dest = root / (day + "-signal.json")
    if dest.exists():
        return
    require(now().time() >= daytime(15), "signal before close")
    natural = {p: [] for p in POLICIES}
    record = dict(formation=day, execution=pair["execution"], due=pair["due"], orders=natural,
                  seed_snapshot=cfg["seed"]["snapshot_id"])
    if pair["due"] or day == cfg["seed"]["as_of_date"]:
        if pair["due"]:
            weights, record["formation_source"] = formation_market(root, cfg, day, pair["execution"])
        else:
            weights = cfg["last_weights"]
        prices = prices_on(sorted(set(cfg["symbols"]) | set(cfg["seed"]["holdings"])), day)
        record["closing_prices"] = prices
        result = switch_preview(weights, cfg["seed"], prices)
        if pair["due"]:
            record["natural_rebalance"] = result
            record["orders"] = {p: result[p]["orders"] for p in POLICIES}
        else:
            require(abs(result["LOW"]["close_nav"] - cfg["seed"]["total_value"]) < .011, "seed NAV not reconciled")
            record["midcycle_switch_scenario"] = result
    stamp = now()
    require(stamp.date().isoformat() == day and stamp.time() <= daytime(23,59,59), "missed signal cutoff")
    save(dest, {**record, "captured_at": stamp.isoformat()})


def pair_base(formation, execution):
    runs = rows("SELECT run_id,as_of_date,finished_at,status,order_count FROM daily_signal_run "
                "WHERE strategy_id=%s AND as_of_date=%s AND status='success' ORDER BY updated_at DESC",
                (BASE, formation))
    for run in runs:
        finished = datetime.fromisoformat(run["finished_at"]).astimezone(TZ)
        if datetime.fromisoformat(formation+"T15:00:00+08:00") <= finished < datetime.fromisoformat(execution+"T09:30:00+08:00"):
            orders = rows("SELECT symbol,action,shares FROM daily_signal_order_intent WHERE run_id=%s "
                          "AND strategy_id=%s AND intent_type='actionable' ORDER BY id", (run["run_id"], BASE))
            require(len(orders) == run["order_count"], "Base actionable order count differs")
            return {**run, "orders": orders}
    raise ValueError("no timely production Base signal for this formation")


def assess_book(orders, book, execution, captured, cash=None, closes=None):
    checks = []
    available = cash
    for o in sorted(orders, key=lambda v: v["action"] == "buy"):
        sym, qty, buy = o["symbol"], int(o["shares"]), o["action"] == "buy"
        row = book.get(sym)
        if row is None:
            checks.append({"symbol": sym, "passed": False, "reason": "missing book"})
            continue
        tick = datetime.strptime(str(row["DATE"]) + " " + row["TIME"], "%Y%m%d %H:%M:%S").replace(tzinfo=TZ)
        side = "A1" if buy else "B1"
        price, depth, op = float(row[side+"_P"]), float(row[side+"_V"]) * 100, float(row["OPEN"])
        age = (captured - tick).total_seconds()
        previous = float(row["PRE_CLOSE"])
        bid, ask = float(row["B1_P"]), float(row["A1_P"])
        close_matched = closes is None or math.isclose(previous, closes[sym], abs_tol=.00051, rel_tol=0)
        usable = (tick.date().isoformat() == execution and tick.time() >= daytime(9,30)
                  and captured.time() <= daytime(9,30,25) and 0 <= age <= 10
                  and 0 < bid <= ask and op > 0 and depth >= qty and previous > 0
                  and abs(op / previous - 1) < .095 and close_matched)
        spread = (1 if buy else -1) * (price / op - 1) * 10000 if op > 0 else None
        fee = max(5., qty * price * .0003)
        cash_ok = True
        if available is not None and usable:
            after = available + (-1 if buy else 1) * qty * price - fee
            cash_ok = after >= 0
            if cash_ok:
                available = after
        checks.append(dict(symbol=sym, side=o["action"], shares=qty, quote_time=tick.isoformat(),
                           age_seconds=age, touch=price, displayed_shares=depth, opening_print=op,
                           adverse_bps=spread, assumed_commission=fee, cash_ok=cash_ok,
                           previous_close_matched=close_matched,
                           passed=bool(usable and cash_ok and spread is not None and spread <= 5. + 1e-8)))
    return checks


def opening(root, cfg, day, pair):
    import time
    import tushare
    dest = root / (day + "-open.json")
    if dest.exists():
        return
    deadline = datetime.fromisoformat(day+"T09:30:25+08:00")
    require(now().time() >= daytime(9,29,45), "outside scheduled opening observation")
    require(now() <= deadline, "opening evidence window missed")
    signal = read(root / (pair["formation"] + "-signal.json"))
    require(signal["execution"] == day and datetime.fromisoformat(signal["captured_at"]).date().isoformat()
            == pair["formation"], "unpaired candidate clock")
    try:
        base = pair_base(pair["formation"], day)
    except (ValueError, OSError) as exc:
        # Preserve the candidates' unrecoverable live quotes even if the Base signal is absent.
        base = {"orders": [], "missing": True, "reason": str(exc)}
    roles = {**signal["orders"], "Base": base["orders"]}
    for p, item in signal.get("midcycle_switch_scenario", {}).items():
        roles["switch_preview_"+p] = item["orders"]
    symbols = sorted({o["symbol"] for orders in roles.values() for o in orders})
    if now() < deadline.replace(second=1):
        time.sleep(max(0., (deadline.replace(second=1) - now()).total_seconds()))
    # A quiet day still pairs the actual timely Base and the prior evening's two no-order signals.
    attempts = []
    if symbols:
        while now() <= deadline:
            frame = tushare.realtime_quote(ts_code=",".join(symbols), src="sina")
            captured = now()
            book = {} if frame is None else frame.set_index("TS_CODE")[
                ["DATE","TIME","OPEN","PRE_CLOSE","B1_P","B1_V","A1_P","A1_V"]].to_dict("index")
            checks = {k: assess_book(v, book, day, captured, None if k == "Base" else cfg["seed"]["cash"],
                                     None if k == "Base" else signal.get("closing_prices"))
                      for k,v in roles.items()}
            attempts.append(dict(captured_at=captured.isoformat(), quotes=book, checks=checks))
            # Keep the first contemporaneous observation, even if its depth or cost fails.
            if all(str(x["DATE"]) == day.replace("-", "") and str(x["TIME"]) >= "09:30:00" for x in book.values()) and set(book) == set(symbols):
                break
            if (deadline - now()).total_seconds() < 3:
                break
            time.sleep(1.)
    require(not symbols or attempts, "opening snapshot unavailable")
    checks = attempts[-1]["checks"] if attempts else {k: [] for k in roles}
    save(dest, dict(captured_at=now().isoformat(), base=base, formation=pair["formation"],
                    signal_sha256=file_hash(root / (pair["formation"] + "-signal.json")), orders=roles,
                    attempts=attempts, passed={k:all(v["passed"] for v in vs) for k,vs in checks.items()},
                    scheduled_rebalance=pair["due"], observed_fills=False))


def progress(root, cfg):
    result = {p: dict(paired=0, within_cost_and_depth=0, actual_rebalance_signals=0,
                      natural_order_count=0, switch_preview_at_open=None) for p in POLICIES}
    missing = []
    for pair in cfg["pairs"]:
        path = root / (pair["execution"] + "-open.json")
        if not path.exists():
            if now() > datetime.fromisoformat(pair["execution"]+"T09:30:25+08:00"):
                missing.append(pair["execution"])
            continue
        opened = read(path)
        require(opened["signal_sha256"] == file_hash(root / (pair["formation"]+"-signal.json")),
                "signal/open binding changed")
        for policy in POLICIES:
            counts = result[policy]
            paired = bool(opened["base"].get("run_id"))
            counts["paired"] += int(paired)
            counts["within_cost_and_depth"] += int(paired and opened["passed"][policy])
            counts["actual_rebalance_signals"] += int(pair["due"] and bool(opened["orders"][policy]))
            counts["natural_order_count"] += len(opened["orders"][policy])
            if "switch_preview_" + policy in opened["passed"]:
                counts["switch_preview_at_open"] = opened["passed"]["switch_preview_" + policy]
    for counts in result.values():
        counts["operational_pass"] = (counts["within_cost_and_depth"] == len(cfg["pairs"])
                                      and counts["actual_rebalance_signals"] >= 1
                                      and counts["switch_preview_at_open"] is True)
    return dict(as_of=now().isoformat(), scheduled=len(cfg["pairs"]), missing_open=missing, policies=result)


def main():
    import traceback
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("action", choices=["close","open","clock","status"])
    args=p.parse_args()
    root=args.root
    cfg=read(root/"study.json")
    if args.action == "status":
        print(json.dumps(progress(root, cfg), ensure_ascii=False))
        return
    today=now().date().isoformat()
    action=args.action if args.action != "clock" else ("close" if now().hour >= 15 else "open")
    field="formation" if action=="close" else "execution"
    pair=next((r for r in cfg["pairs"] if r[field]==today), None)
    if pair is None:
        return
    try:
        if file_hash(root / "study.json") != (root / "study.sha256").read_text().strip():
            raise ValueError("frozen study changed")
        if args.action == "clock" and not (root / "scheduled-host.json").exists():
            proof = rows("SELECT as_of_date,payload_sha256 FROM daily_signal_portfolio_snapshot "
                         "WHERE strategy_id=%s AND snapshot_id=%s", (BASE, cfg["seed"]["snapshot_id"]))
            require(len(proof) == 1 and proof[0]["payload_sha256"] == cfg["seed"]["payload_sha256"],
                    "scheduled host cannot verify original portfolio")
            save(root / "scheduled-host.json", dict(captured_at=now().isoformat(), seed=proof[0]))
        (evening if action=="close" else opening)(root,cfg,today,pair)
        if action == "open" and today == cfg["pairs"][-1]["execution"] and not (root/"final-observation.json").exists():
            save(root/"final-observation.json", progress(root, cfg))
    except Exception:
        stamp=now().strftime("%H%M%S%f")
        save(root / f"{today}-{action}-{stamp}-failure.json",dict(at=now().isoformat(),error=traceback.format_exc()))
        raise


if __name__ == "__main__":
    main()

