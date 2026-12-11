"""Read-only verification and economic review of the completed R107 A accounts."""

import argparse
from collections import Counter
from datetime import datetime
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
for import_root in (REPOSITORY_ROOT, REPOSITORY_ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash
from quant_research.core.lookahead_diagnostics import c2_concentration
from quant_research.continuity.account_summary import account_pnl
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_blind_oracle.evaluator import verified_table
from quant_research_blind_oracle.ledger import Ledger


CAMPAIGN = "r107a-aer17-selection"
FINALISTS = (
    "bcba1b176e164684980551c3244393ba",
    "5d77fb6aaf1845fd882c8fbb0c498f6e",
    "705d1293f1b74c509011942af5df2493",
)
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
STARTS = {
    "V1": "2018-01-02",
    "V2": "2018-01-02",
    "V3-Early": "2015-01-05",
    "V3-Recent": "2025-01-02",
}
ENDS = {
    "V1": "2024-12-31",
    "V2": "2024-12-31",
    "V3-Early": "2017-12-29",
    "V3-Recent": "2026-12-07",
}
FORMATION_ROLES = {
    "V1": {"candidate", "base", "neighbor"},
    "V2": {"candidate"},
    "V3-Early": {"candidate", "base"},
    "V3-Recent": {"candidate", "base"},
}
LABELS = {
    "b4220241027f4db48c5c4dfb32f05788": "P00",
    "b55d61d4b5824f5897a2ff0a56cbe896": "N01",
    "c0d1d30dec4e4b77ad7739899209b2b6": "N02",
    "2e0aff03f50a4a438b233cfb8e5d32cd": "N03",
    "39f396aa54ea437794c99f5d36ece0b8": "N04",
    "042750f3f2534a458112e64db9236171": "N05",
    "f1f7c69dfc674cabbd4f05e6b7ea63ce": "N06",
    "9b62018547e44e2e9cc183c2f86ee26b": "N07",
    "705d1293f1b74c509011942af5df2493": "N08",
    "63535157ec684e18ad95c300145b9d90": "N09r",
    "33463dbba54244ce925b446a6284aaa1": "N10",
    "f7bb61809e4c424093e22c577dd0623b": "N11",
    "85cfff5502ce4521b6587457f3345817": "N12",
    "6add63a1360041a9bd935330c599ce4b": "N13",
    "b76158adcdea4fd0b9eaf09723313a84": "N14",
    "bcba1b176e164684980551c3244393ba": "N15",
    "5d77fb6aaf1845fd882c8fbb0c498f6e": "N16",
}
LEDGERS = (
    "corporate_action_ledger",
    "daily_equity",
    "dividend_entitlements",
    "holding_ledger",
    "order_ledger",
)
SAFE_LINE = "safe = X['drawdown_60_rank'] - X['volatility_rank'] + rolling_mean(s,20)"
SWITCH_LINE = (
    "result = where(X['volatility_percentile'] > 0.65,safe,"
    "where(X['breadth_percentile'] < 0.35,safe,off))"
)
EXPECTED_CONSTRUCTION = {
    "mode": "long_only",
    "rebalance_step": 10,
    "top_k": 2,
    "volatility_target": 0.95,
    "weight_cap": 0.5,
}


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      default=lambda item: item.item() if isinstance(item, np.generic) else str(item),
                      allow_nan=False).encode("utf-8") + b"\n"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(value))


def ref(path):
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def resolved_bytes(store, reference):
    path = store.resolve(reference["sha256"])
    raw = path.read_bytes()
    if len(raw) != reference["bytes"] or sha256(raw).hexdigest() != reference["sha256"]:
        raise ValueError(f"Frozen object differs: {reference['sha256']}")
    return raw


def read_parquet_ref(store, reference):
    return pd.read_parquet(BytesIO(resolved_bytes(store, reference)))


def read_book(book, start):
    daily = book["daily_equity"].set_index("trade_date").sort_index()
    prior = daily.nav_cny.shift(fill_value=50000.0)
    np.testing.assert_allclose(daily.daily_return, daily.nav_cny / prior - 1.0, atol=1e-12, rtol=0)
    if str(daily.index[0].date()) != start:
        raise ValueError(f"Account does not start at its frozen date: {start}")
    if tuple(daily.iloc[0][["cash_cny", "position_count", "receivable_cny"]]) != (50000.0, 0, 0.0):
        raise ValueError("Account did not start with CNY 50,000 cash and no holdings or receivables")

    holdings = book["holding_ledger"]
    orders = book["order_ledger"]
    actions = book["corporate_action_ledger"]

    def daily_total(rows, field):
        return rows.groupby("trade_date")[field].sum().reindex(daily.index, fill_value=0.0)

    filled = orders.loc[orders.filled_shares.ne(0)].copy()
    filled["signed_notional"] = filled.filled_shares * filled.execution_price
    traded = daily_total(filled, "signed_notional")
    fees = daily_total(orders, "commission_cny")
    marked = daily_total(holdings, "market_value_cny")
    ex = daily_total(actions.loc[actions.phase.eq("ex_receivable")], "entitlement_cny")
    paid_rows = actions.loc[actions.phase.isin(("pay_close", "pay_close_non_session"))].copy()
    if not paid_rows.empty:
        paid_rows["trade_date"] = paid_rows.posting_session
    paid = daily_total(paid_rows, "entitlement_cny")
    cash_error = (daily.cash_cny.diff().fillna(daily.cash_cny.iloc[0] - 50000.0)
                  + traded + fees - paid).abs().max()
    receivable_error = (daily.receivable_cny.diff().fillna(daily.receivable_cny.iloc[0]) - ex + paid).abs().max()
    nav_error = (daily.nav_cny - marked - daily.cash_cny - daily.receivable_cny).abs().max()
    if max(cash_error, receivable_error, nav_error) > 1e-6:
        raise ValueError(f"Account ledger does not balance: {cash_error}, {receivable_error}, {nav_error}")
    np.testing.assert_allclose(daily.commission_cny, fees, atol=1e-6, rtol=0)

    pnl = account_pnl(book)
    pnl["trade_date"] = pd.to_datetime(pnl["trade_date"])
    stats = metrics(daily.daily_return)
    stats.update(
        start=str(daily.index[0].date()),
        end=str(daily.index[-1].date()),
        final_nav_cny=float(daily.nav_cny.iloc[-1]),
        total_return_cny=float(daily.nav_cny.iloc[-1] - 50000.0),
        mean_gross=float((marked / daily.nav_cny).mean()),
        cash_fraction=float((daily.cash_cny / daily.nav_cny).mean()),
        fees_cny=float(fees.sum()),
        filled_orders=int(len(filled)),
        filled_order_dates=int(filled.trade_date.nunique()),
        gross_traded_notional_cny=float(filled.signed_notional.abs().sum()),
        avg_filled_notional_cny=float(filled.signed_notional.abs().mean()) if len(filled) else 0.0,
        formation_dates=int(orders.signal_date.nunique()),
        first_fill=str(filled.trade_date.min().date()) if len(filled) else None,
        max_cash_error_cny=float(cash_error),
        max_receivable_error_cny=float(receivable_error),
        max_nav_error_cny=float(nav_error),
        asset_pnl_cny=pnl.groupby("ts_code").pnl_contribution_cny.sum().to_dict(),
        year_pnl_cny=pnl.groupby(pnl.trade_date.dt.year).pnl_contribution_cny.sum().to_dict(),
        C2=c2_concentration(pnl_table=pnl),
    )
    return daily, holdings, orders, pnl, stats


def account_weights(book, daily):
    holdings = book["holding_ledger"]
    nav = daily.nav_cny
    frame = holdings.pivot_table(index="trade_date", columns="ts_code", values="market_value_cny",
                                 aggfunc="sum", fill_value=0.0).reindex(daily.index, fill_value=0.0)
    return frame.div(nav, axis=0)


def order_events(book):
    orders = book["order_ledger"]
    filled = orders.loc[orders.filled_shares.ne(0)].copy()
    if filled.empty:
        return pd.DataFrame(columns=["trade_date", "ts_code", "side", "notional"])
    filled["side"] = np.where(filled.filled_shares.gt(0), "buy", "sell")
    filled["notional"] = (filled.filled_shares * filled.execution_price).abs()
    return filled.groupby(["trade_date", "ts_code", "side"], as_index=False).notional.sum()


def overlap(candidate, parent, candidate_orders, parent_orders):
    common_index = candidate.index.intersection(parent.index)
    if not candidate.index.equals(parent.index):
        raise ValueError("Candidate and parent realized holdings use different calendars")
    left = candidate.reindex(index=common_index, columns=sorted(set(candidate.columns) | set(parent.columns)), fill_value=0.0)
    right = parent.reindex(index=common_index, columns=left.columns, fill_value=0.0)
    l_active, r_active = left.gt(0.0), right.gt(0.0)
    union = (l_active | r_active).sum(axis=1).replace(0, np.nan)
    jaccard = (l_active & r_active).sum(axis=1).div(union)
    l_gross, r_gross = left.sum(axis=1), right.sum(axis=1)
    normalized_left = left.div(l_gross.replace(0.0, np.nan), axis=0).fillna(0.0)
    normalized_right = right.div(r_gross.replace(0.0, np.nan), axis=0).fillna(0.0)
    weight_overlap = np.minimum(left.to_numpy(), right.to_numpy()).sum(axis=1)
    normalized_overlap = np.minimum(normalized_left.to_numpy(), normalized_right.to_numpy()).sum(axis=1)
    exact_sets = (l_active.eq(r_active)).all(axis=1)

    left_events = candidate_orders.set_index(["trade_date", "ts_code", "side"]).notional
    right_events = parent_orders.set_index(["trade_date", "ts_code", "side"]).notional
    order_union = left_events.index.union(right_events.index)
    left_notional = left_events.reindex(order_union, fill_value=0.0)
    right_notional = right_events.reindex(order_union, fill_value=0.0)
    shared_notional = np.minimum(left_notional.to_numpy(), right_notional.to_numpy()).sum()
    total_notional = max(float(left_notional.sum()), float(right_notional.sum()))
    left_keys, right_keys = set(left_events.index), set(right_events.index)
    key_union = left_keys | right_keys

    return {
        "sessions": len(common_index),
        "mean_daily_jaccard": float(jaccard.mean()),
        "median_daily_jaccard": float(jaccard.median()),
        "identical_daily_holding_sets_fraction": float(exact_sets.mean()),
        "mean_shared_weight_of_nav": float(np.mean(weight_overlap)),
        "mean_shared_weight_of_invested_assets": float(np.mean(normalized_overlap)),
        "mean_candidate_gross_weight": float(l_gross.mean()),
        "mean_parent_gross_weight": float(r_gross.mean()),
        "candidate_mean_names": float(l_active.sum(axis=1).mean()),
        "parent_mean_names": float(r_active.sum(axis=1).mean()),
        "candidate_filled_trade_keys": len(left_keys),
        "parent_filled_trade_keys": len(right_keys),
        "common_filled_trade_keys": len(left_keys & right_keys),
        "filled_trade_key_jaccard": len(left_keys & right_keys) / len(key_union) if key_union else 1.0,
        "shared_filled_notional_fraction_of_larger_account": shared_notional / total_notional if total_notional else 1.0,
        "candidate_filled_notional_cny": float(left_notional.sum()),
        "parent_filled_notional_cny": float(right_notional.sum()),
    }


def event_history(store, environment, run_ids):
    jobs = MySQLJobs(store, environment)
    ids = sorted(set(run_ids))
    result = {run_id: [] for run_id in ids}
    if not ids:
        return result
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION READ ONLY")
        cursor.execute("START TRANSACTION WITH CONSISTENT SNAPSHOT")
        for offset in range(0, len(ids), 250):
            group = ids[offset:offset + 250]
            markers = ",".join(["%s"] * len(group))
            cursor.execute(
                f"SELECT run_id,event_no,sha256,body FROM {jobs.event_table} "
                f"WHERE environment=%s AND run_id IN ({markers}) ORDER BY run_id,event_no",
                (environment, *group),
            )
            for run_id, sequence, digest, raw in cursor.fetchall():
                event = json.loads(raw)
                if event["sequence"] != sequence or canonical_hash(event) != digest:
                    raise ValueError(f"Original service event failed its digest check: {run_id}/{sequence}")
                result[run_id].append({**event, "event_sha256": digest})
    for run_id, events in result.items():
        if not events or events[0]["state"] != "queued" or events[-1]["state"] != "succeeded":
            raise ValueError(f"Original successful service event history is incomplete: {run_id}")
    return result


def seconds_between(left, right):
    if left is None or right is None:
        return None
    return (datetime.fromisoformat(right) - datetime.fromisoformat(left)).total_seconds()


def summarize_events(events):
    first_worker = next((event for event in events if event["state"] in ("replaying", "verifying", "sealing", "succeeded")), None)
    stage_rows = []
    previous = None
    for event in events:
        if event.get("stage_seconds") is not None:
            stage_rows.append({"completed_stage": previous, "seconds": event["stage_seconds"],
                               "event_sequence": event["sequence"], "event_sha256": event["event_sha256"]})
        previous = event["state"]
    return {
        "event_count": len(events),
        "event_sha256": [event["event_sha256"] for event in events],
        "queued_at": events[0]["updated_at"],
        "worker_started_at": None if first_worker is None else first_worker["updated_at"],
        "succeeded_at": events[-1]["updated_at"],
        "queue_seconds": seconds_between(events[0]["updated_at"], None if first_worker is None else first_worker["updated_at"]),
        "created_to_succeeded_seconds": seconds_between(events[0]["updated_at"], events[-1]["updated_at"]),
        "reported_worker_stage_seconds": stage_rows,
        "reported_worker_seconds_sum": sum(row["seconds"] for row in stage_rows),
    }


def percent(value):
    return "unobserved" if value is None else f"{value:.3%}"


def render_review(review, refs):
    results = review["results"]
    by_trial = {row["trial_id"]: row for row in results}
    comparisons = {row["trial_id"]: row for row in review["v1_parent_comparisons"]}
    parent = by_trial["b4220241027f4db48c5c4dfb32f05788"]
    parent_stats = parent["accounts"]["candidate:normal"]

    lines = [
        "# R107-A 原始账户经济复核",
        "",
        "## 范围与验证",
        "",
        (f"只读核验了中央批次 `{CAMPAIGN}` 的 29 个成功 Rust 回执、"
         f"{refs['account_count']} 个角色账户和 {refs['table_count']} 张账表；"
         f"原构建为 `{BUILD}`。未生成新账户，也未提交或改变战役状态。"),
        "",
        "所有账户均按冻结的 50,000 元空仓起账、原形成目标、交易日历和实际账表复核。现金、应收、持仓市值、NAV、每日收益和佣金逐日核对；V1/V2 起于 2018-01-02 并止于 2024-12-31，Early 起于 2015-01-05 并止于 2017-12-29，Recent 起于 2025-01-02 并止于 2026-12-07。",
        "",
        "结构核对：V1 17 项（P00 加 16 个新定义）、V2 六项精确完整规格重放、V3 六项；原始 N09 提交失败 `SIGNAL_PermissionError:3` 保留为一次未形成 trial 的失败尝试。",
        "",
        "V1 17 个冻结目标矩阵均互不重复，16 个新定义相对 P00 各有 50–350 个目标日期不同（共 1,699 日）；这证明目标执行有差异，不证明收益增量来自独立机制。16 项按一组选强家族变体解释。",
        "",
        "## V1：P00 同窗比较",
        "",
        (f"P00 净 CAGR {percent(parent_stats['annual_return'])}，累计净收益 {percent(parent_stats['total_return'])}，"
         f"最大回撤 {percent(parent_stats['max_drawdown'])}；平均持仓暴露 {percent(parent_stats['mean_gross'])}，"
         f"平均现金 {percent(parent_stats['cash_fraction'])}。"),
        "",
        "下表均为同一 V1 日历的 verified 账户读回。净 CAGR、压力 CAGR 与回撤仅作已暴露窗口的描述；该窗口没有新增 C3 配对检验，不能把正差称为超过噪声余量。持仓集合 Jaccard 和目标差日数显示实际组合与 P00 的差异。",
        "",
        "|定义|目标差日|普通净 CAGR|累计净收益|最大回撤|2×成本 CAGR|+1日延迟 CAGR|对 P00 CAGR 差|平均持仓|平均现金|费用（元）|成交单|持仓集合 Jaccard|",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for trial_id, comp in sorted(comparisons.items(), key=lambda pair: pair[1]["label"]):
        row = by_trial[trial_id]
        normal = row["accounts"]["candidate:normal"]
        cost = row["accounts"].get("candidate:cost")
        delay = row["accounts"].get("candidate:delay")
        distinct = comp["target_distinctness"]["different_target_days_vs_parent"]
        overlap_row = comp["realized_vs_parent"]
        lines.append(
            f"|{comp['label']}|{distinct}|{percent(normal['annual_return'])}|{percent(normal['total_return'])}|"
            f"{percent(normal['max_drawdown'])}|{percent(None if cost is None else cost['annual_return'])}|"
            f"{percent(None if delay is None else delay['annual_return'])}|"
            f"{percent(comp['candidate_minus_parent_cagr'])}|{percent(normal['mean_gross'])}|"
            f"{percent(normal['cash_fraction'])}|{normal['fees_cny']:.0f}|{normal['filled_orders']}|"
            f"{overlap_row['mean_daily_jaccard']:.3f}|"
        )

    lines.extend([
        "",
        "对 P00 的净 CAGR 为正的八个变体是 N07、N08、N09r、N10、N11、N14、N15、N16；其余八个变体低于 P00。所有策略平均持仓约 98–99%，现金率约 1–2%；因此差异主要来自持仓排序与换仓，不是长期现金占比改变。完整逐标的/逐年贡献、订单交集、误差上界及每个账户账表 SHA/bytes 见同目录机器 JSON 和逐账户回执引用。",
        "",
        "原三名 A 入围者 N15、N16、N08 的 V1 净 CAGR 分别为 21.558%、20.717%、19.834%，均低于冻结的 25% 目标；N15 的最大回撤略深于 P00。入围仅说明原 V2 阈值及排序结果，不构成连续账户或实盘替代结论。",
        "",
        "## V2 与 V3",
        "",
        "V2 六项均与各自 V1 定义和完整规格精确匹配，六项中央反馈均记为 threshold pass。V2 是原合同下重复验证，不是独立样本；账户指标和 V1/V2 对应关系如下。",
        "",
        "|V1 定义|V2 trial|V1 trial|V2 净 CAGR|累计净收益|最大回撤|原反馈|",
        "|---|---|---|---:|---:|---:|---|",
    ])
    v2_by_source = {item["v1_trial_id"]: item for item in review["contract"]["v2_exact_lineage"]}
    for row in sorted((item for item in results if item["vault"] == "V2"), key=lambda item: item["trial_id"]):
        lineage = next(item for item in v2_by_source.values() if item["v2_trial_id"] == row["trial_id"])
        stats = row["accounts"]["candidate:normal"]
        lines.append(
            f"|{by_trial[lineage['v1_trial_id']]['label']}|{row['trial_id']}|{lineage['v1_trial_id']}|"
            f"{percent(stats['annual_return'])}|"
            f"{percent(stats['total_return'])}|{percent(stats['max_drawdown'])}|{lineage['feedback']['threshold']}|"
        )

    lines.extend([
        "",
        "V3 两个窗口均属 contaminated_retest，并与 V1/V2 分开起账。下表列三名入围候选及其原 Base；没有补作双压力，也没有将 Early 与 Recent 拼成一条账户。",
        "",
        "|Finalist|窗口|候选净 CAGR|候选累计净收益|候选最大回撤|Base 净 CAGR|Base 累计净收益|Base 最大回撤|",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in sorted((item for item in results if item["vault"].startswith("V3")),
                      key=lambda item: (item["vault"], item["finalist"])):
        window = "Early" if row["vault"] == "V3-Early" else "Recent"
        candidate = row["accounts"]["candidate:normal"]
        base = row["accounts"]["base:normal"]
        label = by_trial[row["finalist"]]["label"]
        lines.append(
            f"|{label}|{window}|{percent(candidate['annual_return'])}|{percent(candidate['total_return'])}|"
            f"{percent(candidate['max_drawdown'])}|{percent(base['annual_return'])}|"
            f"{percent(base['total_return'])}|{percent(base['max_drawdown'])}|"
        )

    timing = refs["timing_summary"]
    lines.extend([
        "",
        "## 限制与引用",
        "",
        "V1、V2、V3 窗口皆已暴露；没有独立样本外确认。现有 V1 与同批 P00 的配对账户支持描述性经济比较，但不提供连续 2020 点名结论。所有行保留实际执行回执、目标、形成事件、持仓、费用、收益和 Rust 作业事件摘要；原失败记录未删除。",
        "",
        (f"原服务事件累计排队 {timing['queue_seconds_total']:.3f}s，创建至完成 {timing['created_to_succeeded_seconds_total']:.3f}s，"
         f"服务报告 worker 阶段累计 {timing['reported_worker_seconds_total']:.3f}s；只读账表审计耗时 "
         f"{refs['review_wall_seconds']:.3f}s。"),
        "",
        ("机器与来源引用：`account-review-refs.json`、`frozen-specs.json`、`v1-parent-comparisons.json`、"
         "`verified-run-receipts.json`、`original-failures.json`；逐账户回执在 "
         "`receipts/<trial_id>/<role>-<scenario>.json`。详细原账复核 JSON 位于调用时指定的 scratch 目录。"),
        "",
    ])
    return "\n".join(lines)


def validate_contract(audit, proposer_log):
    config = audit["campaign"]["config"]
    if config["adapter"] != "aer_etf" or config["asset_split"] is not False:
        raise ValueError("A campaign source differs from the frozen AER17 selection contract")
    if config["base_policy"] != "broad_liquid_20" or config["construction_version"] != "cash_gate_v1":
        raise ValueError("A campaign Base or construction version differs from the frozen contract")
    if audit["campaign"]["phase"] != "unsealed" or len(audit["campaign"]["finalists"]) != 3:
        raise ValueError("A campaign phase or finalist count differs")
    if tuple(audit["campaign"]["finalists"]) != FINALISTS:
        raise ValueError("A campaign finalist order differs from the recorded order")

    parent = next(row for row in audit["trials"] if row["id"] == "b4220241027f4db48c5c4dfb32f05788")
    parent_code = parent["spec"]["signal_code"]
    if SAFE_LINE not in parent_code or SWITCH_LINE not in parent_code:
        raise ValueError("The inherited parent safe formula or switch differs")
    done = [row for row in audit["trials"] if row["status"] == "done"]
    for row in done:
        spec = row["spec"]
        if spec["construction"] != EXPECTED_CONSTRUCTION:
            raise ValueError(f"Frozen construction differs for trial {row['id']}")
        if SAFE_LINE not in spec["signal_code"] or SWITCH_LINE not in spec["signal_code"]:
            raise ValueError(f"Frozen safe formula or switch differs for trial {row['id']}")

    v1 = {row["definition"]: row for row in audit["trials"] if row["vault"] == "V1" and row["status"] == "done"}
    v2 = [row for row in audit["trials"] if row["vault"] == "V2"]
    if len(v1) != 17 or len(v2) != 6:
        raise ValueError("A campaign's completed V1 or V2 identity count differs")
    if any(row.get("feedback", {}).get("threshold") != "pass" for row in v2):
        raise ValueError("A V2 public threshold status differs from the audited pass record")
    v2_lineage = []
    for row in v2:
        source = v1.get(row["definition"])
        if source is None or row["spec"] != source["spec"]:
            raise ValueError(f"V2 is not an exact full-spec replay: {row['id']}")
        v2_lineage.append({"v1_trial_id": source["id"], "v2_trial_id": row["id"],
                           "definition_sha256": row["definition"], "exact_spec_match": True,
                           "feedback": row["feedback"]})

    blocks = re.search(r"## Complete request / response transcript.*?```json\s*(\{.*?\})\s*```",
                       proposer_log, re.S)
    if not blocks:
        raise ValueError("The original proposal sequence transcript is missing")
    transcript = json.loads(blocks.group(1))
    waves = [entry for entry in transcript["entries"] if entry.get("operation") == "oracle_submit_wave"]
    v1_waves = [entry for entry in waves if entry["request"]["vault"] == "V1"]
    v2_waves = [entry for entry in waves if entry["request"]["vault"] == "V2"]
    failed_labels = [label for wave in v1_waves for label in wave["labels"] if label == "N09"]
    if [label for wave in v1_waves for label in wave["labels"]] != [
            "P00", "N01", "N02", "N03", "N04", "N05", "N06", "N07", "N08", "N09",
            "N09r", "N10", "N11", "N12", "N13", "N14", "N15", "N16"]:
        raise ValueError("The original V1 proposal sequence differs from the transcript")
    if len(failed_labels) != 1 or len(v1_waves) != 4 or len(v2_waves) != 2:
        raise ValueError("The original failed attempt or wave count differs")
    return {
        "campaign_config": config,
        "frozen_construction": EXPECTED_CONSTRUCTION,
        "safe_formula_and_nested_switch_match_parent": True,
        "accepted_v1_definitions": 17,
        "new_v1_definitions": 16,
        "parent_v1_definition": parent["definition"],
        "v2_exact_lineage": v2_lineage,
        "v1_proposal_waves": [entry["labels"] for entry in v1_waves],
        "v2_proposal_waves": [entry["labels"] for entry in v2_waves],
        "rejected_n09_retained_in_proposer_log": True,
    }


def read_frozen_targets(store, admission):
    formation = json.loads(resolved_bytes(store, admission["formation_ref"]))
    target_frames = {}
    for role, evidence in formation["roles"].items():
        target_member = evidence["frozen_targets"]
        frame = read_parquet_ref(store, target_member["ref"])
        frame["formation_date"] = pd.to_datetime(frame["formation_date"])
        target_frames[role] = frame.set_index("formation_date").sort_index()
    return formation, target_frames


def validate_strategy_formation(strategy, trial, target_frames):
    if strategy.get("schema") != "blindbox-scored-construction":
        raise ValueError(f"Original strategy schema differs for trial {trial['id']}")
    if strategy.get("base") != "turnover_rank":
        raise ValueError(f"Original scored base differs for trial {trial['id']}")
    if strategy.get("construction") != trial["spec"]["construction"]:
        raise ValueError(f"Original strategy construction differs from campaign spec for trial {trial['id']}")

    grids = strategy.get("grids", {})
    if not target_frames or not set(target_frames).issubset(grids):
        raise ValueError(f"Original strategy grids do not cover formation roles for trial {trial['id']}")
    for role, frame in target_frames.items():
        grid = grids[role]
        grid_dates = {pd.Timestamp(day): weights for day, weights in grid.items()}
        if not set(grid_dates).issubset(frame.index):
            raise ValueError(f"Original strategy grid has dates outside frozen formation for {trial['id']}/{role}")
        actual = np.zeros(frame.shape, dtype=float)
        current = {}
        for row_index, day in enumerate(frame.index):
            if day in grid_dates:
                current = grid_dates[day]
            actual[row_index] = [current.get(code, 0.0) for code in frame.columns]
        np.testing.assert_array_equal(actual, frame.to_numpy(dtype=float))


def validate_target_input(store, role, scenario, input_ref, target_frames, target_evidence):
    raw = resolved_bytes(store, input_ref)
    formed = json.loads(raw)
    account = formed["account"]
    sessions = pd.DatetimeIndex(pd.to_datetime(account["sessions"]))
    codes = list(account["codes"])
    actual = pd.DataFrame(account["targets"], index=sessions, columns=codes)
    declared = target_frames[role].reindex(index=sessions, columns=codes, fill_value=0.0)
    np.testing.assert_array_equal(actual.to_numpy(), declared.to_numpy())
    formation = target_evidence[role]["formation_receipt"]
    ready = read_parquet_ref(store, formation["ref"])
    ready["formation_date"] = pd.to_datetime(ready["formation_date"])
    expected_events = ready.loc[ready.risk_ready, "formation_date"].dt.strftime("%Y-%m-%d").tolist()
    if account["target_event_dates"] != expected_events:
        raise ValueError(f"Target event dates differ for {role}/{scenario}")
    return {
        "role": role,
        "scenario": scenario,
        "input_sha256": input_ref["sha256"],
        "frozen_target_sha256": target_evidence[role]["frozen_targets"]["ref"]["sha256"],
        "formation_receipt_sha256": formation["ref"]["sha256"],
        "target_matrix_exact": True,
        "target_event_dates_exact": True,
        "target_event_count": len(expected_events),
        "start": str(sessions[0].date()),
        "end": str(sessions[-1].date()),
        "sessions": len(sessions),
        "initial_cash_cny": account["initial_cash"],
        "execution_lag": account["execution_lag"],
        "cost_bps": account["cost_bps"],
        "opening_clock": account["opening_clock"],
    }


def main(campaign_dir, output_dir, scratch_dir, target_distinctness=None):
    started = time.perf_counter()
    audit_path = campaign_dir / "audit-export.json"
    proposer_path = campaign_dir.parent / "r107a-aer17-selection-proposer-log.md"
    target_path = target_distinctness or campaign_dir / "target-distinctness.json"
    if not target_path.is_file():
        raise FileNotFoundError(f"R107-A target distinctness input is missing: {target_path}")
    audit = json.loads(audit_path.read_bytes())
    summary_path = campaign_dir / "summary.json"
    campaign_summary = json.loads(summary_path.read_bytes())
    proposer_log = proposer_path.read_text(encoding="utf-8")
    target_evidence = json.loads(target_path.read_bytes())
    contract = validate_contract(audit, proposer_log)

    release = daily_release()
    settings = json.loads((release / "installation.json").read_bytes())
    if settings["build_sha256"] != BUILD:
        raise ValueError("Active Rust release build differs from A's original run build")
    store = store_for(settings)
    central = Ledger(store).audit(CAMPAIGN)
    if central != audit:
        raise ValueError("Local A campaign audit differs from the central campaign record")
    trials = [row for row in audit["trials"] if row["status"] == "done"]
    failed = [row for row in audit["trials"] if row["status"] != "done"]
    if len(trials) != 29 or len(failed) != 1:
        raise ValueError("A campaign completion/failure count differs from its recorded audit")

    scratch_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    table_cache = {}
    results = {}
    receipts = []
    order_receipts = []
    summary_by_trial = {row["trial_id"]: row for row in campaign_summary["trials"]}
    with ServiceClient(release) as client:
        for trial in sorted(trials, key=lambda row: (row["vault"], row["id"])):
            run_id, artifact_sha = trial["receipt"].split("/")
            summary_row = summary_by_trial.get(trial["id"])
            job = client.status(run_id)
            if job["state"] != "succeeded":
                raise ValueError(f"Original service job identity differs for {trial['id']}")
            if summary_row and (summary_row["run_id"] != run_id
                                or summary_row["artifact"]["sha256"] != artifact_sha
                                or job["definition_sha256"] != summary_row["definition_sha256"]):
                raise ValueError(f"A summary reference differs from its service run for {trial['id']}")
            verified = client.verify(run_id, job["trial_id"], job["definition_sha256"],
                                     tables=True, include_plan=True)
            if (verified["trial_id"] != job["trial_id"]
                    or verified["artifact"]["sha256"] != artifact_sha
                    or verified["scope"] != "engineering"
                    or verified["build_sha256"] != BUILD
                    or verified["formation_authenticated"] is not True
                    or verified["verified_accounts"] != len(verified["accounts"])):
                raise ValueError(f"Original Rust receipt did not verify completely for {trial['id']}")

            plan = verified["verified_plan"]
            admission = json.loads(resolved_bytes(store, plan["execution"]["admission_ref"]))
            strategy = json.loads(resolved_bytes(store, admission["strategy_ref"]))
            if admission.get("formation_contract") != "aer_reconstruction":
                raise ValueError(f"Original formation contract differs for {trial['id']}")
            formation, target_frames = read_frozen_targets(store, admission)
            validate_strategy_formation(strategy, trial, target_frames)
            if set(target_frames) != FORMATION_ROLES[trial["vault"]]:
                raise ValueError(f"Original account roles differ for {trial['id']}")

            book_by_account = {}
            account_summaries = {}
            targets_checked = []
            account_records = []
            for account in verified["accounts"]:
                role, scenario = account["role"], account["scenario"]
                plan_account = next(item for item in plan["execution"]["accounts"]
                                    if item["role"] == role and item["scenario"] == scenario)
                targets_checked.append(validate_target_input(
                    store, role, scenario, plan_account["input_ref"], target_frames, formation["roles"]))
                book = {}
                for name in LEDGERS:
                    match, = [item for item in account["tables"] if item["name"] == name + ".parquet"]
                    digest = match["sha256"]
                    if digest not in table_cache:
                        table_cache[digest] = verified_table(account, name)
                    book[name] = table_cache[digest]
                if account["cohort"] != "blind_vault":
                    raise ValueError(f"Unexpected original A cohort for {trial['id']}")
                expected_start = STARTS[trial["vault"]]
                expected_end = ENDS[trial["vault"]]
                daily, holdings, orders, pnl, summary = read_book(book, expected_start)
                if summary["end"] != expected_end:
                    raise ValueError(f"Original account end date differs for {trial['id']}/{role}/{scenario}")
                if len(daily) != (1699 if trial["vault"] in ("V1", "V2") else 732 if trial["vault"] == "V3-Early" else 467):
                    raise ValueError(f"Original account session count differs for {trial['id']}/{role}/{scenario}")
                key = role + ":" + scenario
                account_summaries[key] = summary
                book_by_account[key] = (book, daily, account_weights(book, daily), order_events(book))
                account_records.append({
                    "role": role,
                    "scenario": scenario,
                    "cohort": account["cohort"],
                    "computation_id": account["computation_id"],
                    "tables": [{"name": item["name"], "sha256": item["sha256"], "bytes": item["bytes"]}
                               for item in account["tables"]],
                    "summary": summary,
                })

            if not all(item["target_matrix_exact"] and item["target_event_dates_exact"] for item in targets_checked):
                raise ValueError(f"At least one formed account target differs for {trial['id']}")
            if trial["vault"] == "V1":
                row = next(item for item in target_evidence["rows"] if item["trial_id"] == trial["id"])
                actual_target = formation["roles"]["candidate"]["frozen_targets"]["ref"]
                if actual_target["sha256"] != row["target_sha256"]:
                    raise ValueError(f"Root exact target fingerprint differs for {trial['id']}")

            results[trial["id"]] = {
                "trial_id": trial["id"],
                "label": LABELS.get(trial["id"], trial["id"]),
                "definition_sha256": trial["definition"],
                "vault": trial["vault"],
                "finalist": trial.get("finalist"),
                "run_id": run_id,
                "artifact_sha256": artifact_sha,
                "artifact_bytes": verified["artifact"]["bytes"],
                "scope": verified["scope"],
                "build_sha256": verified["build_sha256"],
                "formation_authenticated": verified["formation_authenticated"],
                "verified_accounts": verified["verified_accounts"],
                "verified_tables": sum(len(account["tables"]) for account in verified["accounts"]),
                "strategy_ref": admission["strategy_ref"],
                "formation_ref": admission["formation_ref"],
                "market_ref": admission["market_ref"],
                "order_formation_build_sha256": formation["order_formation_build"],
                "target_checks": targets_checked,
                "accounts": account_summaries,
                "_books": book_by_account,
            }
            for account in account_records:
                receipt_path = output_dir / "receipts" / trial["id"] / (account["role"] + "-" + account["scenario"] + ".json")
                write_json(receipt_path, {
                    "schema": "r107a-verified-account-reference-v1",
                    "campaign_id": CAMPAIGN,
                    "trial_id": trial["id"],
                    "label": LABELS.get(trial["id"], trial["id"]),
                    "definition_sha256": trial["definition"],
                    "vault": trial["vault"],
                    "run_id": run_id,
                    "artifact": {"sha256": artifact_sha, "bytes": verified["artifact"]["bytes"]},
                    "scope": verified["scope"],
                    "build_sha256": verified["build_sha256"],
                    "formation_authenticated": verified["formation_authenticated"],
                    "account": {key: account[key] for key in ("role", "scenario", "cohort", "computation_id")},
                    "tables": account["tables"],
                    "summary": account["summary"],
                })
                receipts.append({"path": str(receipt_path.relative_to(output_dir).as_posix()),
                                 "trial_id": trial["id"], "run_id": run_id,
                                 "role": account["role"], "scenario": account["scenario"],
                                 "table_count": len(account["tables"]),
                                 "table_shas": [item["sha256"] for item in account["tables"]]})

            del results[trial["id"]]["_books"]
            # Keep table-backed account objects in memory only for the required parent-overlap comparison.
            results[trial["id"]]["_books"] = book_by_account
            order_receipts.append({"trial_id": trial["id"], "run_id": run_id,
                                   "artifact_sha256": artifact_sha,
                                   "verified_tables": results[trial["id"]]["verified_tables"]})
            print(f"verified {trial['vault']} {trial['id']} {run_id}", flush=True)

    run_ids = [row["run_id"] for row in results.values()]
    events = event_history(store, "engineering", run_ids)
    for trial_id, row in results.items():
        row["timing"] = summarize_events(events[row["run_id"]])

    parent = results["b4220241027f4db48c5c4dfb32f05788"]
    parent_daily = parent["_books"]["candidate:normal"][1]
    parent_weights = parent["_books"]["candidate:normal"][2]
    parent_orders = parent["_books"]["candidate:normal"][3]
    comparisons = []
    for trial_id, row in sorted(results.items(), key=lambda pair: (pair[1]["vault"], pair[1]["label"])):
        if row["vault"] != "V1":
            continue
        candidate = row["_books"]["candidate:normal"]
        if not candidate[1].index.equals(parent_daily.index):
            raise ValueError(f"A V1 candidate and P00 do not have an exact common calendar: {trial_id}")
        pair = {
            "trial_id": trial_id,
            "label": row["label"],
            "candidate": row["accounts"]["candidate:normal"],
            "inherited_parent": parent["accounts"]["candidate:normal"],
            "candidate_minus_parent_cagr": (row["accounts"]["candidate:normal"]["annual_return"]
                                            - parent["accounts"]["candidate:normal"]["annual_return"]),
            "candidate_minus_parent_total_return": (row["accounts"]["candidate:normal"]["total_return"]
                                                    - parent["accounts"]["candidate:normal"]["total_return"]),
            "base": row["accounts"].get("base:normal"),
            "neighbor": row["accounts"].get("neighbor:normal"),
            "cost": row["accounts"].get("candidate:cost"),
            "delay": row["accounts"].get("candidate:delay"),
            "target_distinctness": next(item for item in target_evidence["rows"] if item["trial_id"] == trial_id),
            "realized_vs_parent": overlap(candidate[2], parent_weights, candidate[3], parent_orders),
        }
        comparisons.append(pair)

    for row in results.values():
        row.pop("_books")

    frozen_specs = {
        "schema": "r107a-frozen-specs-v1",
        "campaign_id": CAMPAIGN,
        "source_audit": ref(audit_path),
        "source_proposer_log": ref(proposer_path),
        "construction": EXPECTED_CONSTRUCTION,
        "safe_formula": SAFE_LINE,
        "nested_switch": SWITCH_LINE,
        "trials": [
            {key: row[key] for key in ("id", "definition", "vault", "view", "status", "finalist", "spec") if key in row}
            for row in sorted(audit["trials"], key=lambda row: (row["vault"], row["id"]))
        ],
    }
    n09_match = re.search(r"### N09\s+.*?```json\s*(\{.*?\})\s*```", proposer_log, re.S)
    if not n09_match:
        raise ValueError("The rejected N09 payload is missing from the original proposer log")
    frozen_specs["rejected_attempts"] = [{"label": "N09", "status": "rejected",
                                          "error": "SIGNAL_PermissionError:3",
                                          "trial_id": None,
                                          "spec": json.loads(n09_match.group(1))}]

    source_refs = {
        "audit_export": ref(audit_path),
        "summary": ref(summary_path),
        "proposer_log": ref(proposer_path),
        "freeze": ref(Path("reports/blind-oracle-r107-20261211/freeze/r107a-aer17-selection.json")),
        "freeze_manifest": ref(Path("reports/blind-oracle-r107-20261211/freeze/manifest.json")),
        "target_distinctness": ref(target_path),
    }
    refs = {
        "schema": "r107a-account-review-refs-v1",
        "campaign_id": CAMPAIGN,
        "source_refs": source_refs,
        "run_count": len(results),
        "account_count": sum(row["verified_accounts"] for row in results.values()),
        "table_count": sum(row["verified_tables"] for row in results.values()),
        "receipt_files": receipts,
        "receipt_run_refs": [
            {key: row[key] for key in ("trial_id", "label", "vault", "definition_sha256", "run_id",
                                       "artifact_sha256", "artifact_bytes", "build_sha256", "verified_accounts",
                                       "verified_tables", "formation_authenticated", "strategy_ref", "formation_ref",
                                       "market_ref", "timing")}
            for row in sorted(results.values(), key=lambda item: (item["vault"], item["trial_id"]))
        ],
        "timing_summary": {
            "queue_seconds_total": sum(row["timing"]["queue_seconds"] or 0.0 for row in results.values()),
            "created_to_succeeded_seconds_total": sum(row["timing"]["created_to_succeeded_seconds"] or 0.0
                                                       for row in results.values()),
            "reported_worker_seconds_total": sum(row["timing"]["reported_worker_seconds_sum"]
                                                  for row in results.values()),
            "first_queued_at": min(row["timing"]["queued_at"] for row in results.values()),
            "last_succeeded_at": max(row["timing"]["succeeded_at"] for row in results.values()),
        },
        "review_wall_seconds": time.perf_counter() - started,
    }
    review = {
        "schema": "r107a-account-review-v1",
        "campaign_id": CAMPAIGN,
        "scope": "read-only original Rust receipts; no new account calculation or campaign submission",
        "contract": contract,
        "target_distinctness": target_evidence,
        "failed_original_attempts": [
            {"trial_id": row["id"], "vault": row["vault"], "status": row["status"], "error": row.get("error"),
             "definition_sha256": row["definition"], "spec": row["spec"]}
            for row in failed
        ],
        "results": sorted(results.values(), key=lambda item: (item["vault"], item["trial_id"])),
        "v1_parent_comparisons": comparisons,
    }
    # The raw account review stays in the D: scratch tree. Worktree JSON contains concise refs and comparisons.
    write_json(scratch_dir / "account-review.json", review)
    write_json(output_dir / "frozen-specs.json", frozen_specs)
    write_json(output_dir / "account-review-refs.json", refs)
    write_json(output_dir / "v1-parent-comparisons.json", {
        "schema": "r107a-v1-parent-comparisons-v1",
        "campaign_id": CAMPAIGN,
        "parent_trial_id": "b4220241027f4db48c5c4dfb32f05788",
        "comparison_count": len(comparisons),
        "comparisons": comparisons,
    })
    write_json(output_dir / "verified-run-receipts.json", {
        "schema": "r107a-verified-run-receipts-v1",
        "campaign_id": CAMPAIGN,
        "runs": order_receipts,
        "receipt_files": receipts,
    })
    write_json(output_dir / "original-failures.json", {
        "schema": "r107a-original-failures-v1",
        "campaign_id": CAMPAIGN,
        "failed_trials": frozen_specs["rejected_attempts"],
        "central_failed_record": review["failed_original_attempts"],
    })
    (output_dir / "A-review.md").write_text(render_review(review, refs), encoding="utf-8")
    print(json.dumps({
        "campaign_id": CAMPAIGN,
        "verified_runs": refs["run_count"],
        "verified_accounts": refs["account_count"],
        "verified_tables": refs["table_count"],
        "parent_comparisons": len(comparisons),
        "review_wall_seconds": refs["review_wall_seconds"],
        "output_dir": str(output_dir.resolve()),
        "scratch_account_review": str((scratch_dir / "account-review.json").resolve()),
    }, indent=2))


if __name__ == "__main__":
    repository_root = REPOSITORY_ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repository_root,
                        help="repository root; defaults to the root containing this script")
    parser.add_argument("--campaign-dir", type=Path)
    parser.add_argument("--target-distinctness", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--scratch-dir", type=Path)
    options = parser.parse_args()
    root = options.root.resolve()
    campaign_dir = options.campaign_dir or root / "reports/blind-oracle-r107-20261211/r107a-aer17-selection"
    output_dir = options.output_dir or root / "reports/blind-oracle-r107-20261211/validation"
    scratch_dir = options.scratch_dir or root / "reports/blind-oracle-r107-20261211/scratch"
    target = options.target_distinctness or root / "reports/blind-oracle-r107-20261211/validation/small-inputs/target-distinctness.json"
    main(campaign_dir.resolve(), output_dir.resolve(), scratch_dir.resolve(), target.resolve())
