"""Read current FIRE accounts and probe their opening-order kernels without replaying accounts."""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import subprocess
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research_backtest_service.historical_replacement import read_replacement
from quant_research_observatory.data import ObservatoryData


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LANE = "bank_fire_cashflow"
FIX = "4e6796b4c4dea16ae5b14ebe1cbab5156e59c954"
ENGINE = "markets/cash_account.py"
BOOK = "markets/book.py"
UNITS = "markets/trading_units.py"
GIT_CANDIDATES = {
    ENGINE: ("2b68e0bba", "06f936e28", "634e5afe1", "ee477720c", "bed13ceeb", "354edc20e"),
    BOOK: ("7d0771dbc", "354edc20e"),
    UNITS: ("f3f1531c9",),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def ref(path, digest, size=None):
    out = {"path": str(path), "sha256": digest}
    if size is not None:
        out["bytes"] = size
    return out


def git_source(revision, path):
    name = "src/quant_research/" + path
    commit = subprocess.check_output(["git", "rev-parse", revision], cwd=REPO, text=True).strip()
    raw = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=REPO)
    return ast.parse(raw), {"git_commit": commit, **ref(name, sha256(raw).hexdigest(), len(raw))}


@cache
def frozen_source(path, digest):
    for revision in GIT_CANDIDATES[path]:
        tree, source = git_source(revision, path)
        if source["sha256"] == digest:
            return tree, source
    raise ValueError(f"未找到能按原摘要打开的历史执行源码 {path} {digest}")


def definition(nodes, name):
    return next(node for node in nodes if isinstance(node, ast.FunctionDef) and node.name == name)


def assigned(node, name):
    return isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name


def compile_nodes(nodes, name):
    return compile(ast.Module(body=nodes, type_ignores=[]), name, "exec")


@cache
def kernel(engine_sha, book_sha, units_sha):
    """Extract the original request-size and eligibility expressions and fee helpers."""
    engine, engine_ref = frozen_source(ENGINE, engine_sha)
    book, book_ref = frozen_source(BOOK, book_sha)
    units, units_ref = frozen_source(UNITS, units_sha)
    ns = {"math": math, "np": np, "pd": pd}
    exec(compile_nodes(units.body, units_ref["path"]), ns)
    exec(compile_nodes([definition(engine.body, "transaction_cost")], engine_ref["path"]), ns)
    cash_market = next(n for n in book.body if isinstance(n, ast.ClassDef) and n.name == "CashMarket")
    block = definition(cash_market.body, "execution_block")
    exec(compile_nodes([block], book_ref["path"]), ns)
    replay = definition(engine.body, "replay")
    branch = next(n for n in ast.walk(replay) if isinstance(n, ast.If)
                  and any(assigned(x, "allocation") for x in n.orelse)
                  and any(assigned(x, "target") for x in n.orelse))
    loop = next(n for n in ast.walk(replay) if isinstance(n, ast.For)
                and ast.unparse(n.iter) == "requests.items()" and branch in ast.walk(n))
    px = next(n for n in loop.body if assigned(n, "price"))
    investable = next(n for n in ast.walk(replay) if assigned(n, "investable"))
    require(ast.unparse(px.value) == "quote['open']", "旧定量价格来源与核验预期不符")
    require(ast.unparse(investable.value) == "max(0.0, last_nav - reserve)", "旧定量资金来源与核验预期不符")
    call_block = next(n for n in ast.walk(replay) if assigned(n, "reason")
                      and ast.unparse(n.value) == "market.execution_block(day, code, quote)")
    fee = ast.unparse(definition(engine.body, "transaction_cost"))
    require("commission" in fee and "transfer" in fee, "未识别普通账费率")
    capacity = next(n for n in ast.walk(replay) if assigned(n, "capacity"))
    affordability = next(n for n in ast.walk(replay) if isinstance(n, ast.While)
                         and "available_cash" in ast.unparse(n.test))
    buy = next(n for n in ast.walk(replay) if assigned(n, "quantity")
               and ast.unparse(n.value) == "buy_quantity(min(delta, capacity), code, execution_units)")
    avail_cash = next(n for n in ast.walk(replay) if assigned(n, "available_cash"))
    recorded = next(n for n in ast.walk(replay) if isinstance(n, ast.Dict)
                    and "execution_price" in [getattr(k, "value", None) for k in n.keys]
                    and "cash_after" in [getattr(k, "value", None) for k in n.keys])
    for key, value in zip(recorded.keys, recorded.values):
        if key.value == "execution_price":
            require(ast.unparse(value) == "price", "订单成交价字段与开盘价未同源")
    return {
        "refs": {"account": engine_ref, "market": book_ref, "trading_units": units_ref},
        "source_lines": {"investable": investable.lineno, "open_price_for_sizing": px.lineno,
                         "target": branch.orelse[0].lineno, "eligibility_call": call_block.lineno,
                         "eligibility": block.lineno, "ledger": recorded.lineno, "capacity": capacity.lineno},
        "ns": ns,
        "size": compile_nodes([investable, *branch.orelse], engine_ref["path"]),
        "fill": compile_nodes([capacity, buy, avail_cash, affordability], engine_ref["path"]),
    }


def request_quantity(implementation, *, day, code, price, nav, weight, old, stock, model, cost):
    market = SimpleNamespace(stocks={code} if stock else set())
    values = {"day": day, "code": code, "price": price, "last_nav": nav, "reserve": 0.,
              "old": old, "request": {"target_weight": weight}, "market": market,
              "execution_units": model, "cost_multiple": cost}
    exec(implementation["size"], implementation["ns"], values)
    return values["delta"]


def buy_fill(implementation, *, day, code, price, cash, delta, adv, stock, model, cost):
    ns = implementation["ns"]
    step = ns["units"](code, model)[1]
    market = SimpleNamespace(stocks={code} if stock else set())
    values = {"day": day, "code": code, "price": price, "cash": cash, "delta": delta,
              "quote": {"adv20": adv}, "step": step, "reserve": 0., "market": market,
              "execution_units": model, "cost_multiple": cost, "liquidity_mode": "adv20_1pct"}
    exec(implementation["fill"], ns, values)
    return values["quantity"], values["capacity"]


def family_probe(implementation, model):
    day, code = pd.Timestamp("2022-01-05"), "600000.SH"
    market = SimpleNamespace(stocks={code}, suspensions=set())
    worlds = []
    for opening, volume in [(9.60, 1_000_000), (10.40, 1_000_000), (9.60, 0), (9.60, None)]:
        quote = {"open": opening, "pre_close": 10., "volume": np.nan if volume is None else volume,
                 "adv20": 100_000_000., "up_limit": 11., "down_limit": 9.}
        shares = request_quantity(implementation, day=day, code=code, price=opening, nav=100_500.,
                                  weight=.5, old=0, stock=True, model=model, cost=1.)
        block = implementation["ns"]["execution_block"](market, day, code, quote)
        worlds.append({"open": opening, "full_day_volume_fixture": volume, "requested_quantity": shares,
                       "opening_block": block or None})
    require([r["requested_quantity"] for r in worlds] == [5200, 4800, 5200, 5200], "改开盘价反例未区分")
    require([r["opening_block"] for r in worlds] == [None, None, "zero_volume", "zero_volume"],
            "改变全日量反例未区分")
    return {"source_refs": implementation["refs"], "source_lines": implementation["source_lines"],
            "fixture": {"nav_cny": 100_500., "weight": .5, "pre_close": 10., "ts_code": code,
                        "trade_date": "2022-01-05", "execution_units": model, "adv20_cny": 100_000_000.},
            "worlds": worlds}


def fixed_probe():
    engine, engine_ref = git_source(FIX, ENGINE)
    book, book_ref = git_source(FIX, BOOK)
    units, units_ref = frozen_source(UNITS, "14ba1f08f0f166dd153e54070fcef03cbbf8b62050069aae8885730d8aa724cf")
    ns = {"math": math, "np": np, "pd": pd, "PreOpenQuote": SimpleNamespace, "slippage": 0.,
          "execution_units": "a_share_board_v1", "EvidenceError": EvidenceError, "market": None,
          "dividend_income": False, "statutory_fixed": False, "cost_multiple": 1.}
    exec(compile_nodes(units.body, units_ref["path"]), ns)
    replay = definition(engine.body, "replay")
    cash_market = next(n for n in book.body if isinstance(n, ast.ClassDef) and n.name == "CashMarket")
    sizing_nodes = [definition(engine.body, "transaction_cost"), definition(replay.body, "fee_for"),
                    definition(replay.body, "affordable_target"), definition(engine.body, "audit_pre_open_quantity")]
    exec(compile_nodes(sizing_nodes, engine_ref["path"]), ns)
    exec(compile_nodes([definition(cash_market.body, "execution_block")], book_ref["path"]), ns)
    day, code = pd.Timestamp("2022-01-05"), "600000.SH"
    ns["market"] = SimpleNamespace(stocks={code}, suspensions=set(), opening_clock="pre_open_v2")
    view = SimpleNamespace(pre_close=10.)
    worlds = []
    for opening, volume in [(9.60, 1_000_000), (10.40, 1_000_000), (9.60, 0), (9.60, None)]:
        quote = {"open": opening, "pre_close": view.pre_close, "volume": np.nan if volume is None else volume,
                 "adv20": 100_000_000., "up_limit": 11., "down_limit": 9.}
        requested = ns["affordable_target"](code, view.pre_close, 50_250., day)
        ns["audit_pre_open_quantity"](requested, view, allocation=50_250., held=0, day=day, code=code,
                                     stock=True, execution_units=ns["execution_units"])
        worlds.append({"open": opening, "full_day_volume_fixture": volume, "requested_quantity": requested,
                       "opening_block": ns["execution_block"](ns["market"], day, code, quote) or None})
    try:
        ns["audit_pre_open_quantity"](5200, view, allocation=50_250., held=0, day=day, code=code,
                                     stock=True, execution_units=ns["execution_units"])
    except EvidenceError as error:
        require("pre_open_quantity" in str(error), "修复版未给出盘前股数拒绝")
    else:
        raise ValueError("修复版核账接受按同开盘价反算的委托")
    require(all(item["requested_quantity"] == 5000 and item["opening_block"] is None for item in worlds),
            "显式 PreOpenV2 未消除两个时钟反例")
    return {"account": engine_ref, "market": book_ref, "contract": "pre_open_v2",
            "worlds": worlds, "rejects_legacy_request_quantity": 5200,
            "scope": "修订在显式启用的盘前合约下有效。当前受审历史账户仍按其冻结执行版本认定。"}


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_safe(v) for v in value]
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


class Audit:
    def __init__(self):
        self.archive = ObservatoryData()

    def blob(self, item):
        source = self.archive.resolve_ref(item)
        raw = source.read_bytes()
        require(sha256(raw).hexdigest() == item["sha256"] and len(raw) == item.get("bytes", len(raw)),
                f"归档对象摘要或字节数不符 {item['sha256']}")
        return raw

    def doc(self, item):
        return json.loads(self.blob(item).decode("utf-8-sig"))

    def table(self, manifest, refs, key, columns=None):
        entry = manifest["tables"][key]
        raw = self.blob(refs[key])
        require(refs[key]["sha256"] == entry["sha256"], f"{key} 与原账户清单不符")
        data = pq.read_table(BytesIO(raw), columns=columns, use_threads=False)
        require(data.num_rows == entry["rows"], f"{key} 行数与原账户清单不符")
        return data.to_pandas(use_threads=False)

    def original_refs(self, row, account):
        root = Path(row["account_root"]) / "accounts" / account["account_id"]
        manifest_ref = ref(root / "manifest.json", account["manifest_sha256"])
        manifest = self.doc(manifest_ref)
        return manifest, manifest_ref, {k: ref(root / v["file"], v["sha256"])
                                        for k, v in manifest["tables"].items()}

    def service_refs(self, row, result, role, account, out):
        checked = read_replacement(result, comparison_id=row["comparison_id"], lane=LANE,
                                   task_id=row["run_id"], original_plan_ref=row["plan_ref"],
                                   store=self.archive.store)
        receipt = checked["manifest"]
        registered = checked["accounts"][role]
        frozen = result["service_supersession"]["account_refs"][role]
        require(registered["account_id"] == account["account_id"], "签回候选普通账户标识不同")
        manifest = self.doc(frozen["manifest_ref"])
        out["service"] = {"run_id": receipt["run_id"], "environment": receipt["environment"],
                          "receipt_schema": receipt["schema"], "build_sha256": receipt["build_sha256"],
                          "artifact_ref": receipt["artifact_ref"], "audit_version": receipt["audit_version"],
                          "verified_full_role_matrix": len(receipt["accounts"]), "verified_current_tables": True,
                          "verification_ref": frozen["verification_ref"]}
        return manifest, frozen["manifest_ref"], frozen["tables"]

    def first_order(self, implementation, manifest, refs, orders, identity, out):
        fills = orders[orders["fill_quantity"].fillna(0).ne(0)]
        if fills.empty:
            raise ValueError("原订单表没有成交，无法验证同开盘价的实际股数与成交")
        day = fills.iloc[0]["trade_date"]
        trading_orders = orders[orders["trade_date"].eq(day)]
        require(day == fills["trade_date"].min(), "订单表未按交易日排序")
        accounting = self.table(manifest, refs, "accounting", ["trade_date", "cash_before", "reported_nav",
                                                             "external_cashflow"])
        mark = accounting.loc[accounting["trade_date"].eq(day)]
        earlier = accounting.loc[accounting["trade_date"].lt(day)]
        require(len(mark) == 1, "首单缺唯一当日现金账")
        initial = float(identity["initial_cash"])
        nav = float(earlier.iloc[-1]["reported_nav"]) if len(earlier) else initial
        cash = float(mark.iloc[0]["cash_before"])
        require(math.isclose(cash, initial, rel_tol=0., abs_tol=1e-6) and math.isclose(nav, initial,
                rel_tol=0., abs_tol=1e-6), "首批普通账的期前资金并非空仓原本金")
        require(not trading_orders["old_quantity"].ne(0).any(), "首批委托存在既有股数")
        weights = self.table(manifest, refs, "frozen_targets", ["formation_date", "ts_code", "target_weight"])
        target_rows = self.table(manifest, refs, "targets",
                                 ["target_id", "formation", "ts_code", "target_weight", "requested_quantity"])
        traded = target_rows.loc[target_rows["target_id"].isin(trading_orders["target_id"])]
        require(not traded["target_id"].duplicated().any(), "首批交易目标标识重复")
        by_target = traded.set_index("target_id")
        relevant = weights.loc[weights["formation_date"].isin(trading_orders["formation"])]
        require(not relevant.duplicated(["formation_date", "ts_code"]).any(), "冻结形成目标重复")
        by_signal = relevant.set_index(["formation_date", "ts_code"])["target_weight"]
        out["refs"].update({k: refs[k] for k in ("accounting", "frozen_targets", "targets")})
        out["first_actual_order"] = fills.iloc[0].to_dict()
        out["first_batch"] = {"cash_at_open_cny": cash, "prior_nav_cny": nav, "prior_nav_date":
                              earlier.iloc[-1]["trade_date"] if len(earlier) else None,
                              "trade_date": day, "order_count": len(trading_orders), "samples": []}
        proofs = out["first_batch"]["samples"]
        units, cost = identity["execution_units"], float(identity["cost"])
        ns = implementation["ns"]
        for order in trading_orders.itertuples(index=False):
            price, qty = order.execution_price, order.fill_quantity
            observed_cash_before = cash
            if qty:
                cash -= qty * price + order.fee_cny + order.dividend_tax_cny
            require(math.isclose(cash, order.cash_after, rel_tol=0., abs_tol=1e-6),
                    f"首批订单现金链无法闭合 {order.target_id}")
            if qty <= 0 or not math.isfinite(price) or price <= 0 or order.target_id not in by_target.index:
                continue
            target = by_target.loc[order.target_id]
            weight = by_signal.get((order.formation, order.ts_code))
            if weight is None or not weight > 0 or not math.isclose(weight, target["target_weight"],
                    rel_tol=0., abs_tol=1e-12) or order.requested_quantity != target["requested_quantity"]:
                continue
            require(target["formation"] == order.formation and target["ts_code"] == order.ts_code
                    and order.formation < day, "形成目标未绑定该开盘成交")
            # The archived source audit binds the raw execution price. Classify the
            # stock/fund fee branch by a unique exact match to that order's booked fee.
            possible = [stock for stock in (False, True) if math.isclose(
                ns["transaction_cost"](qty * price, day, stock, False, cost), order.fee_cny,
                rel_tol=0., abs_tol=1e-8)]
            if len(possible) != 1:
                continue
            sizing = dict(day=day, code=order.ts_code, nav=nav, weight=weight, old=order.old_quantity,
                          stock=possible[0], model=units, cost=cost)
            reconstructed = request_quantity(implementation, price=price, **sizing)
            if reconstructed != order.requested_quantity:
                continue
            fill, capacity = buy_fill(implementation, day=day, code=order.ts_code, price=price,
                                      cash=observed_cash_before, delta=reconstructed, adv=order.adv20_cny,
                                      stock=possible[0], model=units, cost=cost)
            if fill != qty:
                continue
            changed_price = price * 1.04
            changed_quantity = request_quantity(implementation, price=changed_price, **sizing)
            if changed_quantity == reconstructed:
                changed_price = price * .91
                changed_quantity = request_quantity(implementation, price=changed_price, **sizing)
            if changed_quantity == reconstructed:
                continue
            proofs.append({"order": order._asdict(), "weight": weight, "allocation_cny": nav * weight,
                           "available_cash_before_order_cny": observed_cash_before,
                           "stock_fee_branch": possible[0], "same_open_requested_quantity": reconstructed,
                           "same_open_filled_quantity": fill, "adv_capacity_quantity": capacity,
                           "counterfactual_open": changed_price,
                           "counterfactual_requested_quantity": changed_quantity})
        out["first_batch"]["positive_fills"] = int(trading_orders["fill_quantity"].gt(0).sum())
        out["first_batch"]["exact_positive_fills"] = len(proofs)
        return bool(proofs)

    def blocked(self, row, result, out):
        reason = result.get("reason") or result.get("error")
        if reason:
            out["original_reason"] = str(reason).strip().splitlines()[-1][:430]
        if result.get("accounts_executed") == 0:
            out["reason"] = "原回执因日频持仓及黄金载体超出当时合同而阻断，候选账户执行数为零。"
            return
        out["reason"] = "当前阻断回执未绑定候选普通账。"
        if "required new-rule participation failed" in (reason or ""):
            out["reason"] = "原格因 511260.SH 缺少新规则买入而阻断。回执的保留账户标识与工作量候选标识待核。"
        elif "Base lacks a target known before cohort entry" in (reason or ""):
            out["reason"] = "原格起账日前缺已知的基准目标，当前回执未交付普通候选账户。"
        elif "native pool stopped" in (reason or ""):
            out["reason"] = "原格在资金作业中止后保留为阻断，当前回执未交付带摘要的普通候选账户。"
        workload_ref = result.get("workload_ref") or row.get("workload_ref")
        if not workload_ref:
            return
        try:
            workload = self.doc(workload_ref)
            out["refs"]["workload"] = workload_ref
            account = workload["native_accounts"][row["candidate_role"]]
            aid, identity = account["account_id"], account["identity"]
            out["planned_candidate_account_id"] = aid
            path = Path(row["account_root"]) / "accounts" / aid / "manifest.json"
            actual = self.archive.original_path({"path": str(path)})
            if not actual.is_file():
                return
            raw = actual.read_bytes()
            manifest_ref = ref(path, sha256(raw).hexdigest(), len(raw))
            manifest = json.loads(raw)
            require(identity == manifest["identity"] and canonical_hash(identity) == aid,
                    "留存账户身份与阻断格冻结工作量不同")
            files = identity["computation_files"]
            impl = kernel(files[ENGINE], files[BOOK], files[UNITS])
            refs = {k: ref(path.parent / v["file"], v["sha256"]) for k, v in manifest["tables"].items()}
            partial = {"role": row["candidate_role"], "account_id": aid, "execution_sha256": files[ENGINE],
                       "source_refs": impl["refs"], "refs": {"manifest": manifest_ref, "orders": refs["orders"]},
                       "boundary": "核验阻断格工作量绑定的留存候选账；清单摘要由留存文件计算。"}
            out["partial_account"] = partial
            orders = self.table(manifest, refs, "orders")
            partial["same_open_reproduced"] = self.first_order(impl, manifest, refs, orders, identity, partial)
        except (KeyError, ValueError, RuntimeError, OSError, StopIteration) as error:
            out["partial_read_error"] = str(error)

    def cell(self, row):
        current = row.get("result_ref")
        out = {"comparison_id": row["comparison_id"], "cohort": row["cohort"], "role": row["candidate_role"],
               "account_id": None, "execution_sha256": None, "result_ref": current,
               "result_sha256": (current or {}).get("sha256"), "delivery_status": row["status"],
               "status": "limited", "refs": {}}
        try:
            result = self.doc(current)
            require(result.get("delivery_comparison_id") == row["comparison_id"], "原结果未绑定当前比较编号")
            out["result_verified"] = True
            accounts = result.get("accounts") or result.get("account_refs") or {}
            role = row["candidate_role"]
            account = accounts.get(role)
            if account is None and not role.endswith(":normal") and role + ":normal" in accounts:
                role += ":normal"
                account = accounts[role]
            if not account:
                if result.get("corrected_result_ref"):
                    out["refs"]["corrected_result"] = result["corrected_result_ref"]
                    out["refs"]["original_result"] = result.get("original_result_ref")
                    corrected = self.doc(result["corrected_result_ref"])
                    out["corrected_comparison_id"] = corrected["delivery_comparison_id"]
                    out["reason"] = ("当前引用为年因子过期的撤销通知，未交付本格候选普通账。"
                                     "已核修正结果，按其独立比较编号处理。")
                    return out
                self.blocked(row, result, out)
                return json_safe(out)
            out.update(role=role, account_id=account["account_id"])
            identity = account["identity"]
            files = identity["computation_files"]
            out.update(engine=identity["engine"], execution_sha256=files.get(ENGINE),
                       book_sha256=files.get(BOOK), units_sha256=files.get(UNITS),
                       order_delay=identity.get("delay"), execution_units=identity["execution_units"],
                       source_identities=identity["sources"])
            require(identity["withdrawal"] is False and identity["delay"] == 1 and float(identity["cost"]) == 1.,
                    "选定的角色不是普通、不提款、下一交易日的候选账户")
            require(math.isclose(float(identity["initial_cash"]), float(row["initial_cash"])),
                    "当前比较的独立本金与候选普通账不符")
            if result.get("service_supersession"):
                manifest, manifest_ref, refs = self.service_refs(row, result, role, account, out)
            else:
                manifest, manifest_ref, refs = self.original_refs(row, account)
            require(manifest_ref["sha256"] == account["manifest_sha256"]
                    and manifest["identity"] == identity
                    and canonical_hash(identity) == account["account_id"], "实账清单与结果账户身份不符")
            out["refs"]["manifest"] = manifest_ref
            out["manifest_verified"] = True
            implementation = kernel(files[ENGINE], files[BOOK], files[UNITS])
            out["source_refs"] = implementation["refs"]
            source_audit = manifest.get("audit", {}).get("sources", {})
            audited_adv = (source_audit.get("liquidity_mode") == "adv20_1pct"
                           or ("liquidity_mode" not in source_audit
                               and "raw fills, fees, ADV capacity" in source_audit.get("scope", "")))
            require(source_audit.get("status") == "passed" and audited_adv,
                    "缺开盘原始成交价与前序 ADV 的账户来源核验")
            out["price_and_capacity_source_audit"] = source_audit
            orders = self.table(manifest, refs, "orders")
            out["refs"]["orders"] = refs["orders"]
            out["orders_count"] = len(orders)
            if orders.empty:
                out["reason"] = "候选普通账户订单表为空，缺真实开盘委托供反例比对。"
                return out
            rejected = orders.loc[orders["status"].eq("zero_volume") & orders["requested_quantity"].fillna(0).ne(0)]
            out["full_day_volume_blocked_nonzero_requests"] = len(rejected)
            if len(rejected):
                out["full_day_volume_block_sample"] = rejected.iloc[0].to_dict()
            exact = self.first_order(implementation, manifest, refs, orders, identity, out)
            if exact or len(rejected):
                out["status"] = "fail"
                out["findings"] = (["same_open_order_sizing"] if exact else []) + (
                    ["actual_full_day_volume_block"] if len(rejected) else [])
                out["reason"] = ("同一开盘价用于候选普通账的委托定量和模拟成交。固定形成权重、前期净值及买前现金，"
                                 "改变该开盘价可改变委托股数。" if exact else "")
                if len(rejected):
                    out["reason"] += f" 冻结账有 {len(rejected)} 笔非零委托因全天成交量字段被阻断。"
            else:
                out["reason"] = "旧源含同开盘定量与全天量分支，首批买单未完成权重、数量、费用和实际成交的联合复算。"
        except (KeyError, ValueError, RuntimeError, OSError, StopIteration) as error:
            out["reason"] = f"核验受限：{error}"
            if not out.get("result_verified") and row.get("workload_ref"):
                self.recover_workload(row, out)
        return json_safe(out)

    def recover_workload(self, row, out):
        for key in ("plan_ref", "workload_ref"):
            if not row.get(key):
                continue
            try:
                doc = self.doc(row[key])
                out["refs"][key] = row[key]
                if key == "workload_ref":
                    out["workload_result_path"] = doc.get("result_path")
                    normal = (doc.get("native_accounts") or {}).get("candidate")
                    if isinstance(normal, dict):
                        out["workload_candidate_account_id"] = normal.get("account_id")
            except (KeyError, ValueError, RuntimeError, OSError) as error:
                out[f"{key}_error"] = str(error)


def strategy_row(strategy, cells):
    failed = [cell for cell in cells if cell["status"] == "fail"]
    manifests = sum(bool(cell.get("manifest_verified")) for cell in cells)
    results = sum(bool(cell.get("result_verified")) for cell in cells)
    if failed:
        by_sizing = [cell for cell in failed if "same_open_order_sizing" in cell["findings"]]
        by_volume = [cell for cell in failed if "actual_full_day_volume_block" in cell["findings"]]
        reason = f"{len(failed)}/{len(cells)} 格候选普通账有执行时钟反例。"
        if by_sizing:
            sample = by_sizing[0]["first_batch"]["samples"][0]
            order = sample["order"]
            reason += (f" {len(by_sizing)} 格复算出同一开盘价定量并成交，例如 {order['trade_date']} "
                       f"{order['ts_code']} 以 {order['execution_price']:g} 元定量 "
                       f"{order['requested_quantity']:g} 股并成交 {order['fill_quantity']:g} 股。")
        if by_volume:
            reason += f" {len(by_volume)} 格原账有全天成交量字段阻断的非零委托。"
        else:
            reason += " 冻结源码的全天量扰动能改变开盘资格，本次未见以全天量阻断的非零委托。"
    else:
        detail = next((cell.get("reason") for cell in cells if cell.get("reason")), "未取得可核比较格。")
        reason = f"执行时钟证据受限。{detail}"
    reason += f" 已核 {results}/{len(cells)} 份当前结果与 {manifests} 份普通账清单。无法由这些反例确定净收益偏差方向。"
    return {"strategy_id": strategy["id"], "item_id": strategy["item_id"],
            "status": "fail" if failed else "limited", "reason": reason,
            "affected_comparisons": [cell["comparison_id"] for cell in failed], "evidence": cells}


def independent_prices(cells):
    path = HERE / "price-readback.json"
    if not path.is_file():
        return None
    raw = path.read_bytes()
    prices = {row["comparison_id"]: row for row in json.loads(raw)}
    exact = different = 0
    for cell in cells:
        check = prices.get(cell["comparison_id"])
        if not check or not check.get("matches") or not cell.get("first_actual_order"):
            continue
        if (check.get("result_sha256"), check.get("account_id"), check.get("orders_sha256")) != (
                cell["result_sha256"], cell["account_id"], cell["refs"]["orders"]["sha256"]):
            continue
        order = cell["first_actual_order"]
        quotes = [q for q in check["matches"] if q["code"] == order["ts_code"] and q["day"] == order["trade_date"]]
        if len(quotes) != 1:
            continue
        matches = math.isclose(quotes[0]["market_open"], order["execution_price"], rel_tol=0., abs_tol=1e-8)
        exact += int(matches)
        different += int(not matches)
        cell["independent_open_price"] = quotes[0]["market_open"]
        cell["independent_preclose_price"] = quotes[0]["pre_close"]
    return {"ref": ref(path.relative_to(REPO), sha256(raw).hexdigest(), len(raw)),
            "first_fills_equal_to_independent_open": exact, "first_fills_different": different,
            "scope": "独立日行情用结果、账户与订单表摘要一并匹配。该对照补充冻结原账的来源核验。"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", default=10, type=int)
    parser.add_argument("--sample", type=int, help="Read a bounded sample and print counts without writing")
    parser.add_argument("--retry-limited", action="store_true", help="Read unresolved comparisons again")
    args = parser.parse_args()
    scope_bytes = (HERE / "scope.json").read_bytes()
    scope = json.loads(scope_bytes)
    require(scope["lane"] == LANE, "任务范围不是 FIRE")
    scope_sha = sha256(scope_bytes).hexdigest()
    selected = scope["comparisons"]
    if args.sample:
        selected = selected[:args.sample]
    by_id = defaultdict(list)
    audit = Audit()
    existing = {}
    if args.retry_limited:
        prior = json.loads((HERE / "timing.json").read_bytes())
        require(prior["scope_sha256"] == scope_sha, "重试范围与上次审计不同")
        existing = {cell["comparison_id"]: cell for row in prior["rows"] for cell in row["evidence"]
                    if cell["status"] == "fail"}
    review = [row for row in selected if row["comparison_id"] not in existing]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for idx, (row, cell) in enumerate(zip(review, pool.map(audit.cell, review)), 1):
            existing[row["comparison_id"]] = cell
            if idx % 50 == 0:
                print(f"{idx}/{len(review)}", flush=True)
    for row in selected:
        by_id[row["candidate_id"]].append(existing[row["comparison_id"]])
    cells = [cell for group in by_id.values() for cell in group]
    counts = Counter(cell["status"] for cell in cells)
    print(dict(counts), flush=True)
    if args.sample:
        print(Counter(c["reason"] for c in cells if c["status"] != "fail"))
        return
    families = {}
    for cell in cells:
        if cell.get("source_refs"):
            key = "/".join(cell[x] for x in ("execution_sha256", "book_sha256", "units_sha256", "execution_units"))
            if key not in families:
                families[key] = family_probe(kernel(cell["execution_sha256"], cell["book_sha256"],
                                                    cell["units_sha256"]), cell["execution_units"])
            cell["implementation_probe"] = key
    cross_check = independent_prices(cells)
    rows = [strategy_row(strategy, by_id[strategy["id"]]) for strategy in scope["strategies"]]
    require(sum(len(row["evidence"]) for row in rows) == len(scope["comparisons"]),
            "冻结比较格未全部回填策略")
    output = {"source_revision": scope["source_revision"], "scope_sha256": scope_sha,
              "coverage": {"strategies": len(rows), "comparisons": len(cells),
                           "result_verified": sum(bool(c.get("result_verified")) for c in cells),
                           "candidate_manifest_verified": sum(bool(c.get("manifest_verified")) for c in cells),
                           "service_receipts_verified": sum(bool(c.get("service")) for c in cells),
                           "withdrawn_cells": sum(bool(c.get("corrected_comparison_id")) for c in cells),
                           "blocked_cells": sum(c["delivery_status"] == "blocked" for c in cells),
                           "partial_accounts_with_same_open_sample": sum(
                               bool(c.get("partial_account", {}).get("same_open_reproduced")) for c in cells),
                           "full_day_volume_blocked_nonzero_requests": sum(
                               c.get("full_day_volume_blocked_nonzero_requests", 0) for c in cells),
                           "status": dict(counts)},
              "implementation_probes": families,
              "independent_prices": cross_check,
              "repair": fixed_probe(),
              "boundary": "首批订单、归档账表和冻结函数反例。未重算账户、未估计收益偏差或实盘集合竞价成交率。",
              "rows": rows}
    (HERE / "timing.json").write_text(json.dumps(output, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
                                      encoding="utf-8")


if __name__ == "__main__":
    main()
