"""Read-only per-comparison review of legacy trend opening execution.

The review consumes the already generated scope and timing readback.  It does
not form an account, submit an order, or change central research state.
"""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import sys

import pyarrow.parquet as parquet

HERE = Path(__file__).resolve().parent / "trend_following"
sys.path.insert(0, str(HERE))
from timing import Audit, ref_hash, require


V2 = "trend_cash_share_v2_decimal"
V3 = "trend_cash_share_v3_open_target"
CONTRACTS = {V2, V3}
LOT = 100
OPEN_SHOCK = 0.04


def table_ref(manifest_ref, manifest, name):
    descriptor = manifest["tables"][name]
    return {
        "path": str(Path(manifest_ref["path"]).parent / descriptor["file"]),
        "sha256": descriptor["sha256"],
        **({"bytes": descriptor["bytes"]} if "bytes" in descriptor else {}),
    }


@lru_cache(maxsize=8)
def source_rows(audit, digest, path=None, size=None):
    ref = {"sha256": digest, **({"path": path} if path else {}), **({"bytes": size} if size else {})}
    raw = audit.blob(ref)
    fields = ("trade_date", "ts_code", "open", "close", "pre_close", "high", "low",
              "volume_shares", "volume", "valuation_only", "up_limit", "down_limit")
    file = parquet.ParquetFile(BytesIO(raw))
    rows = file.read(columns=[f for f in fields if f in file.schema.names], use_threads=False).to_pylist()
    quotes = {}
    for row in rows:
        key = str(row.pop("trade_date"))[:10], row.pop("ts_code")
        require(key not in quotes, f"冻结行情重复 {key}")
        quotes[key] = row
    return quotes


@lru_cache(maxsize=8)
def archived_market_packet(audit, path):
    raw = audit.reader.original_path({"path": path}).read_bytes()
    return {"path": path, "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}, json.loads(raw)


def quote_for(quotes, day, symbol):
    return quotes[day, symbol]


def size_at_open(weight, cash, opening, minimum_order_notional=0.0):
    quantity = math.floor(weight * cash / opening / LOT) * LOT
    if quantity and quantity * opening < minimum_order_notional:
        return 0
    return quantity


def order_ref_bundle(manifest_ref, manifest, evidence):
    names = ["fills", "decisions", "targets", "execution_contract"]
    refs = {name: table_ref(manifest_ref, manifest, name) for name in names}
    refs["fills"] = evidence["orders_ref"]
    return refs


def find_first_fill(fills, evidence):
    expected = evidence["first_fill"]
    matches = [
        row for row in fills
        if row.get("order_id") == expected["order_id"]
        and row.get("trade_date") == expected["trade_date"]
        and row.get("ts_code") == expected["ts_code"]
    ]
    require(len(matches) == 1, "首笔成交未能在候选普通 fills 表中唯一定位")
    row = matches[0]
    require(row == expected, "timing.json 首笔成交与候选普通 fills 表不一致")
    return row


def decision_for(decisions, formation_date):
    rows = [row for row in decisions if row["formation_date"] == formation_date]
    require(len(rows) == 1, f"形成日没有唯一决策 {formation_date}")
    row = rows[0]
    return row, json.loads(row["result_json"]), json.loads(row["portfolio_json"])


def frozen_requests(decisions, fills, first):
    actual = Counter((r["formation_date"], r["ts_code"], r["side"], abs(r["requested_quantity"]))
                     for r in fills)
    expected = Counter()
    sample = None
    for row in decisions:
        if not row["execution_in_window"]:
            continue
        for order in json.loads(row["result_json"])["orders"]:
            key = row["formation_date"], order["symbol"], order["action"].lower(), int(order["shares"])
            expected[key] += 1
            if key == (first["formation_date"], first["ts_code"], first["side"], abs(first["requested_quantity"])):
                sample = order
    require(actual == expected and sample is not None, "v2 委托与形成日冻结数量未逐笔对应")
    return sample


def quantity_contrast_v3(first, core, cash, policy, formation_quote, opening_quote):
    positions = core["target_portfolio"]["target_positions"]
    target = positions[first["ts_code"]]
    weight = float(target.get("target_weight", target.get("weight", 0.0)))
    minimum = float(policy["minimum_order_notional"])
    opening = float(opening_quote["open"])
    down = opening * (1.0 - OPEN_SHOCK)
    up = opening * (1.0 + OPEN_SHOCK)
    actual = int(first["requested_quantity"])
    require(first["side"] == "buy" and actual > 0, "v3 首笔证据不是可复核的买入委托")
    require(
        actual == size_at_open(weight, cash, opening, minimum),
        "v3 首笔实际委托不能由冻结目标和实际开盘价复算",
    )
    down_quantity = size_at_open(weight, cash, down, minimum)
    up_quantity = size_at_open(weight, cash, up, minimum)
    previous_close = float(formation_quote["close"])
    preopen = size_at_open(weight, cash, previous_close, minimum)
    return {
        "target_weight": weight,
        "cash_state_used": cash,
        "actual_requested_quantity": actual,
        "opening_price": opening,
        "open_minus_4pct": down,
        "open_plus_4pct": up,
        "requested_at_open_minus_4pct": down_quantity,
        "requested_at_open_plus_4pct": up_quantity,
        "down_delta_vs_actual": down_quantity - actual,
        "up_delta_vs_actual": up_quantity - actual,
        "formation_close": previous_close,
        "close_sized_requested_quantity_in_all_worlds": preopen,
        "minimum_order_notional": minimum,
        "quantity_sensitive": down_quantity != up_quantity,
        "state_boundary": "first executable order starts from the frozen empty account",
    }


def quantity_contrast_v2(first, formation_quote, opening_quote):
    actual = int(first["requested_quantity"])
    require(actual != 0, "v2 首笔实际委托数量为空")
    return {
        "actual_requested_quantity": actual,
        "opening_price": float(opening_quote["open"]),
        "open_minus_4pct": float(opening_quote["open"]) * (1.0 - OPEN_SHOCK),
        "open_plus_4pct": float(opening_quote["open"]) * (1.0 + OPEN_SHOCK),
        "requested_at_open_minus_4pct_with_frozen_order": actual,
        "requested_at_open_plus_4pct_with_frozen_order": actual,
        "down_delta_vs_actual": 0,
        "up_delta_vs_actual": 0,
        "formation_close": float(formation_quote["close"]),
        "formation_date": first["formation_date"],
        "state_boundary": "the candidate order quantity is carried from formation to the later opening fill",
    }


def bar_guard_on_orders(fills, quotes):
    daily_field_only = 0
    guard_rejections = 0
    for row in fills:
        quote = quote_for(quotes, row["trade_date"], row["ts_code"])
        opening = quote["open"]
        require(opening == row["open"], "委托开盘价与冻结行情不符")
        non_daily = bool(quote.get("valuation_only", False)) or abs(opening / quote["pre_close"] - 1) >= .095
        volume = quote.get("volume_shares", quote.get("volume"))
        daily_bar = volume <= 0 or quote["high"] == quote["low"]
        rejected = row["reason"] == "conservative_daily_bar_guard"
        require(rejected == ((non_daily or daily_bar) and row["reason"] != "cancel_pre_split_quantity"),
                "全日量价保护及其它拒绝原因不能从冻结行情复现")
        guard_rejections += rejected
        daily_field_only += rejected and daily_bar and not non_daily
    return guard_rejections, daily_field_only


def bind_account(audit, scope_row, evidence):
    comparison_id = scope_row["comparison_id"]
    result_ref = scope_row["result_ref"]
    result = audit.doc(result_ref)
    require(result.get("delivery_comparison_id", comparison_id) == comparison_id, "结果比较号不符")
    require(ref_hash(result_ref) == evidence["result_sha256"], "结果摘要不符")
    manifest_ref = evidence["manifest_ref"]
    manifest = audit.doc(manifest_ref)
    require(manifest["audit"]["status"] == "passed", "候选普通账户清单审计未通过")
    identity = manifest["identity"]
    role = scope_row["candidate_role"]
    trial = None
    if scope_row.get("plan_ref"):
        book = result["accounts"][role]
    else:
        archive_ref = result["artifact_manifest_ref"]
        archive = audit.doc(archive_ref)["files"]
        account_ref = {"sha256": archive["accounts.json"]["sha256"]}
        account_index = audit.doc(account_ref)
        require(account_index["plan_hash"] == result["plan_hash"] == scope_row["plan_hash"],
                "当前试验结果未绑定冻结计划")
        book = account_index["accounts"][role + ":normal"]
        request_ref = {"sha256": archive["request.json"]["sha256"]}
        trial = {"artifact_ref": archive_ref, "accounts_ref": account_ref, "request_ref": request_ref}
    require(book["manifest_sha256"] == manifest_ref["sha256"]
            and book["account_id"] == evidence["account_id"] and book["identity"] == identity,
            "当前结果未绑定候选普通账清单")
    require(identity["cost"] == 1 and identity["delay"] == 1 and not identity["withdrawal"],
            "候选账户不是普通情景")
    return manifest, trial


def review_comparison(audit, scope_row, evidence):
    contract = evidence["execution_contract"]
    version = contract["engine_version"]
    comparison_id = scope_row["comparison_id"]
    result_ref = scope_row["result_ref"]
    manifest_ref = evidence["manifest_ref"]
    manifest, trial = bind_account(audit, scope_row, evidence)
    identity = manifest["identity"]
    fills_ref = evidence["orders_ref"]
    require(fills_ref["sha256"] == manifest["tables"]["fills"]["sha256"], "fills 摘要与清单不符")
    fills = audit.table(fills_ref)
    require(len(fills) == evidence["order_rows"], "普通 fills 行数不符")
    first = find_first_fill(fills, evidence)
    require(first["formation_date"] < first["trade_date"], "实际成交没有在形成日之后")
    decisions_ref = table_ref(manifest_ref, manifest, "decisions")
    contract_ref = table_ref(manifest_ref, manifest, "execution_contract")
    require(audit.table(contract_ref) == [contract], "冻结普通账执行合同不符")
    decisions = audit.table(decisions_ref)
    decision_row, core, portfolio = decision_for(decisions, first["formation_date"])
    quote_digest = identity.get("sources", {}).get("quotes") or identity.get("execution_session", {}).get("quotes")
    require(quote_digest, "候选普通账户没有冻结行情摘要")
    source = frozen_route(audit, scope_row, identity, evidence, quote_digest, version, trial)
    plan_ref = scope_row["plan_ref"]
    market_path = Path(plan_ref["path"]) if plan_ref else None
    if market_path and market_path.parents[4].name == "research-trend-disagreement-20261118":
        packet_path = market_path.parents[4] / "frozen-v1" / scope_row["item_id"] / "packet.json"
        packet_ref, packet = archived_market_packet(audit, str(packet_path))
        quote_ref = packet["cohorts"][scope_row["cohort"]]["references"]["quotes"]
        require(quote_ref["sha256"] == quote_digest, "行情包路径未绑定计划及普通账的行情摘要")
        source.update(market_ref=quote_ref, market_packet_ref=packet_ref)
        quotes = source_rows(audit, quote_digest, quote_ref["path"], quote_ref["bytes"])
    else:
        quotes = source_rows(audit, quote_digest)
    formation_quote = quote_for(quotes, first["formation_date"], first["ts_code"])
    opening_quote = quote_for(quotes, first["trade_date"], first["ts_code"])
    rejections, daily_only = bar_guard_on_orders(fills, quotes)
    require(rejections == evidence["full_day_guard_rejections"], "全日量价保护总数不符")
    require(abs(float(first["open"]) - float(opening_quote["open"])) < 1e-12, "成交开盘价与冻结行情不符")
    side = 1 if first["side"] == "buy" else -1
    slip = contract.get("slippage_bps", 5 * contract["cost"])
    price_factor = 1 + side * slip / 10000
    require(math.isclose(first["execution_price"], opening_quote["open"] * price_factor,
                         rel_tol=0, abs_tol=1e-10), "成交价不能由同日开盘及冻结滑点复算")

    if version == V3:
        require(core.get("orders") == [] and core.get("rebalance") is True,
                "v3 形成日没有冻结目标决策")
        require(not portfolio["holdings"] and portfolio["cash"] == identity["initial_cash"]
                and portfolio["total_value"] == portfolio["cash"]
                and fills[0]["trade_date"] == first["trade_date"], "v3 首成交前状态不是空仓起账")
        actions_ref = table_ref(manifest_ref, manifest, "corporate_actions")
        require(all(row["cash_paid"] == 0 and row["receivable_delta"] == 0 and row["position_adjustment"] == 0
                    for row in audit.table(actions_ref) if row["trade_date"] <= first["trade_date"]),
                "v3 首次委托之前公司行动改变开盘状态")
        policy = json.loads(contract["open_target_policy_json"])
        require(first["ts_code"] in policy["symbol_order"], "v3 实单不在冻结执行池")
        quantity = quantity_contrast_v3(first, core, portfolio["cash"], policy, formation_quote, opening_quote)
        category = "same_open_sized_and_filled"
        require(first["reason"] == "filled" or first["fill_quantity"] != 0,
                "v3 首笔没有实际成交证据")
    else:
        first_order = frozen_requests(decisions, fills, first)
        quantity = quantity_contrast_v2(first, formation_quote, opening_quote)
        category = "preopen_quantity_fixed_then_open_fill"
    quantity["execution_price_at_open_minus_4pct"] = quantity["open_minus_4pct"] * price_factor
    quantity["execution_price_at_open_plus_4pct"] = quantity["open_plus_4pct"] * price_factor

    return {
        "strategy_id": scope_row["candidate_id"],
        "item_id": scope_row.get("item_id"),
        "comparison_id": comparison_id,
        "result_sha256": evidence["result_sha256"],
        "result_ref": result_ref,
        "plan_ref": plan_ref,
        "frozen_source": source,
        "status": evidence.get("delivery_status"),
        "cohort": evidence["cohort"],
        "service": evidence.get("service"),
        "engine": evidence.get("engine"),
        "engine_version": version,
        "classification": category,
        "auction_limit_order_evidence": "not_recorded_in_the_frozen_simulation",
        "legacy_opening_guard": {
            "nonzero_orders": evidence["nonzero_orders"],
            "nonzero_fills": evidence["nonzero_fills"],
            "guard_reason_rejections": rejections,
            "daily_fields_decisive_for_guard": daily_only,
        },
        "order_ledger_refs": {**order_ref_bundle(manifest_ref, manifest, evidence), "manifest": manifest_ref,
                              **({"corporate_actions": actions_ref} if version == V3 else {})},
        "first_order": first,
        "formation_decision": {
            "formation_date": first["formation_date"],
            "decision_ref": decisions_ref,
            "execution_in_window": decision_row["execution_in_window"],
            "portfolio_total_value": portfolio.get("total_value"),
            "model": core.get("decision_model"),
            "order": first_order if version == V2 else None,
            "formed_order_count": len(core["orders"]),
        },
        "quantity_contrast": quantity,
    }


@lru_cache(maxsize=64)
def frozen_lines(audit, digest, markers):
    text = audit.blob({"sha256": digest}).decode("utf-8-sig")
    lines = [{"line": number, "code": line.strip()} for number, line in enumerate(text.splitlines(), 1)
             if any(marker in line for marker in markers)]
    require(all(any(marker in line["code"] for line in lines) for marker in markers),
            f"冻结源码缺少执行语句 {digest}")
    return {"sha256": digest, "lines": lines}


def frozen_route(audit, scope_row, identity, evidence, market, version, trial):
    sources = identity.get("sources", {})
    require(market == identity["execution_session"]["quotes"], "冻结执行会话与行情引用不同")
    route = {}
    if trial:
        request = audit.doc(trial["request_ref"])
        provider = request["trial"]["candidate"]
        config = provider["config"]
        admission_ref = config["admission_ref"]
        admission = audit.doc(admission_ref)
        runtime_ref = admission["runtime_ref"]
        require(runtime_ref["sha256"] == sources["native_runtime"], "冻结试验与普通账运行输入不同")
        require(audit.doc(runtime_ref)["sources"]["quotes"]["sha256"] == market,
                "冻结试验与普通账行情不同")
        require(config["account_code_ref"] in admission["account_code_refs"], "冻结引擎未经原准入")
        engine = config["account_code_ref"]["sha256"]
        route["trial"] = {**trial, "admission_ref": admission_ref, "runtime_ref": runtime_ref}
        route["provider"] = frozen_lines(audit, config["bridge_ref"]["sha256"],
                                         ("load_account_engine(self.config['account_code_ref']", "self.engine.replay("))
    else:
        plan = audit.doc(scope_row["plan_ref"])
        planned = plan.get("role_source_identities", {}).get(scope_row["candidate_role"], {})
        planned = {**plan.get("source_identities", {}), **planned}
        engine = sources.get("original_account") or identity["computation_files"]["markets/trend_account.py"]
        require(planned["quotes"] == market and planned.get("original_account", engine) == engine,
                "计划与候选普通账的冻结执行行情或源码不同")
        require(engine == evidence["opening_source"]["sha256"], "候选普通账的执行源码与初查不同")
    markers = ("price = op*(1+sign*", "volume <= 0", "request = int(order['shares'])")
    if version == V3:
        provider = sources["legacy_period_provider"]
        require(planned["legacy_period_provider"] == provider, "旧计划未绑定同开盘定量入口")
        route["provider"] = frozen_lines(audit, provider, ("open_target_policy=policy", "self.engine.replay("))
        markers += ("open_nav=cash+open_due+", "target=math.floor(weight*open_nav/op/100)")
    else:
        markers += ("queue[i+delay]",)
    return {**route, "execution": frozen_lines(audit, engine, markers), "market_ref": {"sha256": market}}


def main():
    scope_path = HERE / "scope.json"
    timing_path = HERE / "timing.json"
    scope_raw = scope_path.read_bytes()
    timing_raw = timing_path.read_bytes()
    scope = json.loads(scope_raw)
    timing = json.loads(timing_raw)
    require(timing["scope_sha256"] == sha256(scope_raw).hexdigest(), "scope 与 timing 摘要不一致")
    require(scope["lane"] == "trend_following", "审计范围不是趋势线")
    by_comparison = {row["comparison_id"]: row for row in scope["comparisons"]}
    audit = Audit()
    selected = []
    no_orders = []
    all_contracts = Counter()
    for strategy in timing["rows"]:
        for evidence in strategy["evidence"]:
            version = evidence.get("execution_contract", {}).get("engine_version")
            if version not in CONTRACTS:
                continue
            all_contracts[version] += 1
            scope_row = by_comparison[evidence["comparison_id"]]
            require(scope_row["candidate_id"] == strategy["strategy_id"], "范围与初查的策略身份不符")
            if version == V3 and evidence.get("order_rows") == 0:
                manifest, _ = bind_account(audit, scope_row, evidence)
                fills_ref = evidence["orders_ref"]
                require(fills_ref["sha256"] == manifest["tables"]["fills"]["sha256"]
                        and not audit.table(fills_ref), "零委托格的候选普通 fills 非空或摘要不同")
                no_orders.append({"strategy_id": strategy["strategy_id"], "item_id": scope_row["item_id"],
                                  "comparison_id": scope_row["comparison_id"], "cohort": scope_row["cohort"],
                                  "result_sha256": evidence["result_sha256"], "fills_ref": fills_ref})
                continue
            is_legacy_trial = not scope_row.get("plan_ref") and evidence.get("engine") == "TrendAccount"
            if evidence.get("hard_opening") or is_legacy_trial:
                selected.append((scope_row, evidence))

    def review(pair):
        scope_row, evidence = pair
        try:
            return review_comparison(audit, scope_row, evidence)
        except (KeyError, OSError, RuntimeError, ValueError, AssertionError) as exc:
            return {
                "strategy_id": scope_row["candidate_id"],
                "comparison_id": evidence["comparison_id"],
                "result_sha256": evidence.get("result_sha256"),
                "reason": f"{type(exc).__name__}: {exc}",
            }

    rows, failures = [], []
    with ThreadPoolExecutor(max_workers=6) as pool:
        for index, reviewed in enumerate(pool.map(review, selected), 1):
            (failures if "reason" in reviewed else rows).append(reviewed)
            if index % 200 == 0:
                print(f"{index}/{len(selected)}: {len(rows)} passed, {len(failures)} unresolved", flush=True)

    counts = Counter(row["engine_version"] for row in rows)
    coverage = {}
    for version in sorted(CONTRACTS):
        contract_rows = [row for row in rows if row["engine_version"] == version]
        guards = [row["legacy_opening_guard"] for row in contract_rows]
        coverage[version] = {
            "verified_comparisons": counts[version],
            "unique_strategies": len({row["strategy_id"] for row in contract_rows}),
            "guard_reason_rejections": sum(row["guard_reason_rejections"] for row in guards),
            "daily_fields_decisive_for_guard": sum(row["daily_fields_decisive_for_guard"] for row in guards),
        }
    result = {
        "schema": "legacy-open-review-v1",
        "source": {
            "scope_ref": {"path": "trend_following/scope.json", "sha256": sha256(scope_raw).hexdigest(),
                          "bytes": len(scope_raw)},
            "timing_ref": {"path": "trend_following/timing.json", "sha256": sha256(timing_raw).hexdigest(),
                           "bytes": len(timing_raw)},
            "source_revision": scope["source_revision"],
        },
        "boundary": {
            "method": "逐格核对当前结果、冻结计划和源码、候选普通账户与行情。覆盖 timing 的旧开盘证据格，并检查历史单试验 TrendAccount。",
            "no_new_accounts": True,
            "no_production_state_changes": True,
            "open_shock": "执行日冻结行情开盘价乘 0.96 和 1.04。模拟价格只测定量敏感性，不推断实际成交、成交深度或收益。",
            "v3": "选首次有成交的委托批次，核形成时只冻目标权重，且空仓初始现金及适用公司行动在该批委托前不变。用冻结原式复算请求数量，负对照固定使用形成日收盘价。",
            "v2": "核对所有普通委托与早一交易日形成的固定数量，包括未成交委托。开盘扰动只用于定价对照，可能影响资金、限价审核和实际成交数量。",
            "auction": "冻结模拟按行情开盘加减滑点撮合。市价涨跌停保护与成交价字段不能提供竞价委托限价、报单时间、排队或成交回报。",
            "daily_bar_guard": "对实际委托逐笔冻结原行情复算。单独移除全日成交量及最高价等于最低价条件，保留估值占位与开盘偏离前收≥9.5%条件。计数只表示这个单项改动能否清除当笔旧保护，未检验估值占位的生成时钟。",
            "out_of_scope": "不推断信号 PIT、选池、历史首发版本或收益方向。其它已审历史归因及非目标执行合同由原审计覆盖。",
        },
        "coverage": {
            "contract_occurrences_in_timing": dict(all_contracts),
            "verified_comparisons": len(rows),
            "failed_comparisons": len(failures),
            "verified_by_contract": coverage,
            "outside_selected_scope_by_contract": {
                version: all_contracts[version] - counts[version] - (len(no_orders) if version == V3 else 0)
                for version in sorted(CONTRACTS)
            },
        },
        "v3_empty_candidate_accounts": no_orders,
        "failures": failures,
        "comparisons": sorted(rows, key=lambda row: row["comparison_id"]),
    }
    output = HERE.parent / "legacy_open_review.json"
    output.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["coverage"], ensure_ascii=False, sort_keys=True))
    print(output, sha256(output.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
