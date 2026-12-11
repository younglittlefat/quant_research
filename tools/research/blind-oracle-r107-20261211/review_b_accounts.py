"""Read-only verification and economic review of the completed R107 B accounts."""

import argparse
import importlib.util
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
for import_root in (REPOSITORY_ROOT, REPOSITORY_ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

import pandas as pd

from ops.backtest_service.admit_research_orders import store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_blind_oracle.evaluator import verified_table
from quant_research_blind_oracle.ledger import Ledger


CAMPAIGN = "r107b-aer17-entry-exit"
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
FINALISTS = (
    "8f54674c7ac140c1a5f5e0584a3894cb",
    "d9b3d57aa4914e23bc4ee73a9e41a6b3",
    "90a47ec7ea674c189a373fe7ce43b8fd",
)
EXPECTED_COUNTS = {"V1": 13, "V2": 6, "V3": 6}
WINDOWS = {
    "V1": ("2018-01-02", "2024-12-31", 1699),
    "V2": ("2018-01-02", "2024-12-31", 1699),
    "V3-Early": ("2015-01-05", "2017-12-29", 732),
    "V3-Recent": ("2025-01-02", "2026-12-07", 467),
}
FORMATION_ROLES = {
    "V1": {"candidate", "base", "neighbor"},
    "V2": {"candidate"},
    "V3-Early": {"candidate", "base"},
    "V3-Recent": {"candidate", "base"},
}
LEDGERS = (
    "corporate_action_ledger",
    "daily_equity",
    "dividend_entitlements",
    "holding_ledger",
    "order_ledger",
)
_A_REVIEW_HELPERS = None


def load_a_review_helpers():
    global _A_REVIEW_HELPERS
    if _A_REVIEW_HELPERS is not None:
        return _A_REVIEW_HELPERS
    path = Path(__file__).with_name("review_a_accounts.py")
    spec = importlib.util.spec_from_file_location("r107a_review_helpers", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    _A_REVIEW_HELPERS = module
    return _A_REVIEW_HELPERS


def summarize_targets(frame, target_check):
    weights = frame.to_numpy(dtype=float)
    gross = weights.sum(axis=1)
    active = weights > 0.0
    return {
        "sessions": len(frame),
        "formation_events": target_check["target_event_count"],
        "active_target_sessions": int((gross > 0.0).sum()),
        "zero_target_sessions": int((gross == 0.0).sum()),
        "mean_target_gross_weight": float(gross.mean()),
        "max_target_gross_weight": float(gross.max()),
        "mean_target_names": float(active.sum(axis=1).mean()),
        "distinct_daily_target_matrices": int(pd.DataFrame(weights).drop_duplicates().shape[0]),
    }


def compare_target_frames(left, right):
    if not left.index.equals(right.index) or not left.columns.equals(right.columns):
        raise ValueError("Candidate and Base frozen targets do not share an exact matrix shape")
    difference = left.to_numpy(dtype=float) - right.to_numpy(dtype=float)
    daily_abs = abs(difference).sum(axis=1)
    return {
        "sessions": len(left),
        "different_target_dates": int((daily_abs > 0.0).sum()),
        "mean_total_absolute_weight_difference": float(daily_abs.mean()),
    }


def proposal_labels(log):
    rows = {}
    for match in re.finditer(r"### V1-([A-I]): ([^\r\n]+).*?Trial: `([^`]+)`", log, re.S):
        rows[match.group(3)] = {"label": "V1-" + match.group(1), "title": match.group(2)}
    return rows


def verify_lineage(audit, root_contract):
    trials = audit["trials"]
    v1 = [row for row in trials if row["vault"] == "V1"]
    v2 = [row for row in trials if row["vault"] == "V2"]
    if len(v1) != EXPECTED_COUNTS["V1"] or len(v2) != EXPECTED_COUNTS["V2"]:
        raise ValueError("B V1/V2 attempt counts differ from the Root seal")
    done_v1 = [row for row in v1 if row["status"] == "done"]
    failed_v1 = [row for row in v1 if row["status"] != "done"]
    if len(done_v1) != 9 or len(failed_v1) != 4:
        raise ValueError("B V1 success/failure counts differ from the Root record")
    parent_by_definition = {row["definition"]: row for row in done_v1}
    replay_rows = []
    for row in v2:
        parent = parent_by_definition.get(row["definition"])
        if parent is None or parent["spec"] != row["spec"]:
            raise ValueError(f"B V2 is not an exact V1 specification replay: {row['id']}")
        if row["status"] != "done":
            raise ValueError(f"B V2 receipt attempt is not complete: {row['id']}")
        replay_rows.append({
            "v1_trial_id": parent["id"],
            "v2_trial_id": row["id"],
            "definition_sha256": row["definition"],
            "exact_spec_match": True,
            "threshold": row.get("feedback", {}).get("threshold"),
        })
    threshold_counts = {name: sum(row["threshold"] == name for row in replay_rows)
                        for name in ("pass", "fail")}
    expected_pairs = {(row["v1"], row["v2"], row["threshold"])
                      for row in root_contract["replays"]}
    actual_pairs = {(row["v1_trial_id"], row["v2_trial_id"], row["threshold"])
                    for row in replay_rows}
    if actual_pairs != expected_pairs or threshold_counts != {"pass": 4, "fail": 2}:
        raise ValueError("B V2 replay status differs from the Root contract check")
    return {
        "v1_attempts": len(v1),
        "v1_done": len(done_v1),
        "v1_failed": len(failed_v1),
        "v2_attempts": len(v2),
        "v2_exact_replays": replay_rows,
        "v2_threshold_counts": threshold_counts,
        "failed_v1": [
            {"trial_id": row["id"], "definition_sha256": row["definition"],
             "status": row["status"], "error": row.get("error"), "spec": row["spec"]}
            for row in failed_v1
        ],
    }


def build_run_review(client, store, audit, trial_rows, table_cache, event_rows):
    receipt_refs = {row["id"]: row["receipt"].split("/") for row in trial_rows}
    run_ids = {receipt_refs[row["id"]][0] for row in trial_rows}
    if len(run_ids) != 1:
        raise ValueError("Expected aliases in one formed receipt group")
    run_id = next(iter(run_ids))
    job = client.status(run_id)
    if job["state"] != "succeeded":
        raise ValueError(f"Original B service run did not succeed: {run_id}")
    verified = client.verify(run_id, job["trial_id"], job["definition_sha256"],
                             tables=True, include_plan=True)
    artifact_sha = receipt_refs[trial_rows[0]["id"]][1]
    if (verified["run_id"] != run_id or verified["artifact"]["sha256"] != artifact_sha
            or verified["scope"] != "engineering" or verified["build_sha256"] != BUILD
            or verified["formation_authenticated"] is not True
            or verified["verified_accounts"] != len(verified["accounts"])):
        raise ValueError(f"Original B receipt did not verify completely: {run_id}")

    plan = verified["verified_plan"]
    helper = load_a_review_helpers()
    admission = json.loads(helper.resolved_bytes(store, plan["execution"]["admission_ref"]))
    strategy = json.loads(helper.resolved_bytes(store, admission["strategy_ref"]))
    formation, target_frames = helper.read_frozen_targets(store, admission)
    if set(target_frames) != FORMATION_ROLES[trial_rows[0]["vault"]]:
        raise ValueError(f"Original B formation roles differ for {run_id}")
    if admission.get("formation_contract") != "aer_reconstruction":
        raise ValueError(f"Original B formation contract differs for {run_id}")
    account_summaries = {}
    table_records = []
    book_by_account = {}
    targets_checked = []
    for account in verified["accounts"]:
        role, scenario = account["role"], account["scenario"]
        plan_account, = [item for item in plan["execution"]["accounts"]
                         if item["role"] == role and item["scenario"] == scenario]
        targets_checked.append(helper.validate_target_input(
            store, role, scenario, plan_account["input_ref"], target_frames, formation["roles"]))
        book = {}
        for name in LEDGERS:
            match, = [item for item in account["tables"] if item["name"] == name + ".parquet"]
            digest = match["sha256"]
            if digest not in table_cache:
                table_cache[digest] = verified_table(account, name)
            book[name] = table_cache[digest]
        if account["cohort"] != "blind_vault":
            raise ValueError(f"Unexpected B original cohort in {run_id}/{role}/{scenario}")
        start, end, sessions = WINDOWS[trial_rows[0]["vault"]]
        daily, holdings, orders, pnl, stats = helper.read_book(book, start)
        if stats["end"] != end or len(daily) != sessions:
            raise ValueError(f"Original B account window differs for {run_id}/{role}/{scenario}")
        key = role + ":" + scenario
        account_summaries[key] = stats
        book_by_account[key] = (book, daily, helper.account_weights(book, daily),
                                helper.order_events(book))
        table_records.append({
            "role": role,
            "scenario": scenario,
            "cohort": account["cohort"],
            "computation_id": account["computation_id"],
            "tables": [{"name": item["name"], "sha256": item["sha256"], "bytes": item["bytes"]}
                       for item in account["tables"]],
            "summary": stats,
        })
    if not all(row["target_matrix_exact"] and row["target_event_dates_exact"] for row in targets_checked):
        raise ValueError(f"Original B formed targets do not match frozen formation for {run_id}")

    trial_checks = []
    for trial in trial_rows:
        helper.validate_strategy_formation(strategy, trial, target_frames)
        if strategy.get("construction") != trial["spec"]["construction"]:
            raise ValueError(f"B strategy construction differs from trial spec: {trial['id']}")
        if strategy.get("base") != "turnover_rank":
            raise ValueError(f"B inherited ranking base differs: {trial['id']}")
        trial_checks.append({"trial_id": trial["id"], "definition_sha256": trial["definition"],
                             "construction_exact": True, "strategy_grids_match_frozen_targets": True,
                             "formation_roles": sorted(target_frames)})

    base_comparison = None
    if "candidate:normal" in book_by_account and "base:normal" in book_by_account:
        candidate = book_by_account["candidate:normal"]
        base = book_by_account["base:normal"]
        base_comparison = {
            "candidate_minus_base_cagr": account_summaries["candidate:normal"]["annual_return"]
                                          - account_summaries["base:normal"]["annual_return"],
            "candidate_minus_base_total_return": account_summaries["candidate:normal"]["total_return"]
                                                 - account_summaries["base:normal"]["total_return"],
            "candidate_minus_base_drawdown": abs(account_summaries["candidate:normal"]["max_drawdown"])
                                             - abs(account_summaries["base:normal"]["max_drawdown"]),
            "realized_vs_base": helper.overlap(candidate[2], base[2], candidate[3], base[3]),
        }

    return {
        "run_id": run_id,
        "trial_references": [{"trial_id": row["id"], "vault": row["vault"],
                              "definition_sha256": row["definition"], "receipt": row["receipt"]}
                             for row in trial_rows],
        "artifact": verified["artifact"],
        "job_trial_id": job["trial_id"],
        "job_definition_sha256": job["definition_sha256"],
        "build_sha256": verified["build_sha256"],
        "formation_authenticated": verified["formation_authenticated"],
        "verified_accounts": verified["verified_accounts"],
        "verified_tables": sum(len(row["tables"]) for row in verified["accounts"]),
        "strategy_ref": admission["strategy_ref"],
        "formation_ref": admission["formation_ref"],
        "market_ref": admission["market_ref"],
        "accounts": account_summaries,
        "account_refs": table_records,
        "target_checks": targets_checked,
        "trial_checks": trial_checks,
        "campaign_base_comparison": base_comparison,
        "timing": helper.summarize_events(event_rows[run_id]),
        "_books": book_by_account,
        "_target_frames": target_frames,
        "_strategy": strategy,
        "_targets_checked": targets_checked,
    }


def event_history(store, run_ids):
    jobs = MySQLJobs(store, "engineering")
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
                ("engineering", *group),
            )
            for run_id, sequence, digest, raw in cursor.fetchall():
                event = json.loads(raw)
                if event["sequence"] != sequence or canonical_hash(event) != digest:
                    raise ValueError(f"Original B service event failed its digest check: {run_id}/{sequence}")
                result[run_id].append({**event, "event_sha256": digest})
    for run_id, events in result.items():
        if not events or events[0]["state"] != "queued" or events[-1]["state"] != "succeeded":
            raise ValueError(f"Original B successful service event history is incomplete: {run_id}")
    return result


def summarize_run_targets(result):
    frames = result["_target_frames"]
    checks = {(row["role"], row["scenario"]): row for row in result["target_checks"]}
    roles = {}
    for role, frame in frames.items():
        check = checks.get((role, "normal"))
        if check is None:
            raise ValueError(f"Frozen target evidence lacks the normal account input for {role}")
        roles[role] = summarize_targets(frame, check)
    base_comparison = None
    if "candidate" in frames and "base" in frames:
        base_comparison = compare_target_frames(frames["candidate"], frames["base"])
    return {"roles": roles, "candidate_vs_campaign_base": base_comparison,
            "parent_target_comparison": {"status": "unobserved_no_v1_parent_account", "value": None}}


def render_report(review):
    by_trial = {row["trial_id"]: row for row in review["trial_results"]}
    lines = [
        "# R107-B 原始账户与 V3 经济复核",
        "",
        "## 中央状态与范围",
        "",
        ("封存前中央计数 13/6/0 与 Root seal 完全一致。按授权顺序调用原 `closeout_batch` 后，"
         "批次处于 `unsealed`，计数为 13/6/6，局部 C5=620；V1/V2 原试验记录和资格排除摘要逐项保持不变。"),
        "",
        (f"原 campaign 中央记录含 13 个 V1 尝试（9 个成功、4 个 `SIGNAL_ValueError:5` 失败）、"
         "6 个 V2 完整规格重放（4 个阈值 pass、2 个阈值 fail）和一个无账户回执的 V0 语法控制。"
         f"V3 按封存的三个 finalist × Early/Recent 生成 6 个成功账户运行。"
         f"核验了 {review['unique_service_runs']} 个不同 Rust service run；"
         f"其中 {review['successful_trial_receipt_refs']} 个成功 trial 引用复用这些运行，"
         f"合计 {review['unique_verified_accounts']} 个账户角色行、{review['unique_verified_tables']} 张账表引用。"),
        "",
        "所有实际回执用 `verify --tables` 读回；按冻结的 50,000 元空仓、目标矩阵、形成事件、原交易日历复核。现金、应收、持仓市值、NAV、每日收益和佣金逐日守恒；订单、持仓和 P&L 均来自 receipt 账表。技术排除继续保留原试验、成功回执和反馈，不将其记作经济负结果。",
        "",
        "## V1：同窗 campaign Base、形成目标与成交",
        "",
        "下表为 9 个成功 V1 定义的原 V1 账户；Base 为冻结 `broad_liquid_20`。累计收益和净 CAGR 按各自 1,699 日账户计算，成本和延迟列为候选账户压力情景。没有父策略收益回执：V0 仅执行语法检查。",
        "",
        "|试验|定义摘要|普通净 CAGR|累计净收益|最大回撤|2×成本 CAGR|+1日延迟 CAGR|Base 净 CAGR|有目标交易日|实际持仓 Jaccard vs Base|普通现金率|普通成交单|普通费用（元）|",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for trial in sorted((row for row in review["trial_results"] if row["vault"] == "V1" and row["status"] == "done"),
                        key=lambda row: (row.get("label", ""), row["trial_id"])):
        result = by_trial[trial["trial_id"]]
        accounts = result["accounts"]
        candidate = accounts["candidate:normal"]
        base = accounts.get("base:normal")
        cost = accounts.get("candidate:cost")
        delay = accounts.get("candidate:delay")
        base_comp = result.get("campaign_base_comparison")
        target_summary = result["target_summary"]["roles"]["candidate"]
        jaccard = None if base_comp is None else base_comp["realized_vs_base"]["mean_daily_jaccard"]
        cost_cagr = "unobserved" if cost is None else f"{cost['annual_return']:.3%}"
        delay_cagr = "unobserved" if delay is None else f"{delay['annual_return']:.3%}"
        base_cagr = "unobserved" if base is None else f"{base['annual_return']:.3%}"
        jaccard_value = "unobserved" if jaccard is None else f"{jaccard:.3f}"
        target_days = str(target_summary["active_target_sessions"])
        lines.append(
            f"|{trial.get('label', trial['trial_id'])}|{trial.get('title') or 'unobserved'}|"
            f"{candidate['annual_return']:.3%}|"
            f"{candidate['total_return']:.3%}|{candidate['max_drawdown']:.3%}|"
            f"{cost_cagr}|{delay_cagr}|{base_cagr}|{target_days}|{jaccard_value}|"
            f"{candidate['cash_fraction']:.3%}|"
            f"{candidate['filled_orders']}|{candidate['fees_cny']:.0f}|"
        )

    lines.extend([
        "",
        "### Root 点名的三个技术排除",
        "",
        "|Trial|原机制声明|有目标交易日|零目标交易日|目标平均总权重|平均实际持仓|平均现金|成交单|账表结论|",
        "|---|---|---:|---:|---:|---:|---:|---:|---|",
    ])
    for item in review["technical_exclusions"]:
        result = by_trial[item["trial_id"]]
        candidate = result["accounts"]["candidate:normal"]
        target = result["target_summary"]["roles"]["candidate"]
        lines.append(
            f"|{item['trial_id']}|{item['title']}|{target['active_target_sessions']}|"
            f"{target['zero_target_sessions']}|{target['mean_target_gross_weight']:.3%}|"
            f"{candidate['mean_gross']:.3%}|{candidate['cash_fraction']:.3%}|{candidate['filled_orders']}|"
            f"{item['observed_state']}|"
        )

    lines.extend([
        "",
        "V1 实际目标由冻结矩阵和形成回执确认，并与账户输入逐格核对；订单、持仓、现金和收益来自相应 Rust 账表。V0 父规格只有合成语法检查，没有可比较的 V1 目标或收益账户，因此本复核不从 V0 推断经济差额。三项仍按中央资格排除原因处理，不能据此称为有效机制的经济失败。",
        "",
        "其他六个合格 V1 候选的持仓暴露、现金、费用、换手、资产/年度 P&L 和相对 Base 差额都在机器复核中保留。全部 9 个 V1 定义按一组市场状态退出/恢复门控变体阅读；未将同一父 q 上的阈值和条件拼接描述成彼此独立的经济机制。",
        "",
        "## V2 与 V3",
        "",
        "V2 的六项信号代码、构造和假设均与对应 V1 完整规格一致；表中阈值状态沿中央原回执，不重排候选。V2 是同合同重复验证。",
        "",
        "|V1 trial|V2 trial|阈值|V2 净 CAGR|累计净收益|最大回撤|",
        "|---|---|---|---:|---:|---:|",
    ])
    for row in review["lineage"]["v2_exact_replays"]:
        v2 = by_trial[row["v2_trial_id"]]
        account = v2["accounts"].get("candidate:normal")
        lines.append(
            f"|{row['v1_trial_id']}|{row['v2_trial_id']}|{row['threshold']}|"
            f"{'unobserved' if account is None else format(account['annual_return'], '.3%')}|"
            f"{'unobserved' if account is None else format(account['total_return'], '.3%')}|"
            f"{'unobserved' if account is None else format(account['max_drawdown'], '.3%')}|"
        )
    lines.extend([
        "",
        "V3 只包含封存后固定的三名 finalist，每个在 Early 与 Recent 各自空仓起账；窗口均为 contaminated_retest，不拼接。下表含原 Base 对照。",
        "",
        "|Finalist|窗口|候选净 CAGR|累计净收益|最大回撤|Base 净 CAGR|Base 累计净收益|Base 最大回撤|Holm p|",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for row in sorted((item for item in review["trial_results"] if item["vault"].startswith("V3")),
                      key=lambda item: (item["vault"], item.get("finalist", ""))):
        result = by_trial[row["trial_id"]]
        candidate = result["accounts"]["candidate:normal"]
        base = result["accounts"]["base:normal"]
        label = row.get("finalist_label", row.get("finalist", "unobserved"))
        lines.append(
            f"|{label}|{row['vault']}|{candidate['annual_return']:.3%}|{candidate['total_return']:.3%}|"
            f"{candidate['max_drawdown']:.3%}|{base['annual_return']:.3%}|{base['total_return']:.3%}|"
            f"{base['max_drawdown']:.3%}|{row.get('p_holm')}|"
        )

    lines.extend([
        "",
        "## 限制、C5 与 NAS 引用",
        "",
        "原 V1/V2 与 V3 窗口皆已暴露。Root 已登记的三个技术排除属于机制资格处置，不改写成功账户、失败请求或原反馈；V0 没有经济收益回执，因此不声称已完成父策略收益比较。V1 对 Base 的收益差是账户观察，不是 C3 噪声检验或实盘点名资格。",
        "",
        (f"A 局部计数为 18/6/6、C5=625；B V3 后局部计数为 13/6/6、C5=620。"
         f"全 R107 A+B 以共享下界 595 加本轮实际 V1/V2/V3 计数求和，当前累计 C5={review['round_c5_union']}。"),
        "",
        (f"原已完成服务事件累计排队 {review['timing_summary']['queue_seconds_total']:.3f}s，"
         f"创建至完成 {review['timing_summary']['created_to_succeeded_seconds_total']:.3f}s，"
         f"服务报告 worker 阶段 {review['timing_summary']['reported_worker_seconds_total']:.3f}s；"
         f"只读账表复核耗时 {review['review_wall_seconds']:.3f}s。"),
        "",
        "大型中央 audit-export、逐账户表引用和详细计算结果位于 NAS CAS，引用见 `validation/archive-refs.json` 与 `r107b-aer17-entry-exit/closeout-nas-ref.json`。本地保留小型 closeout README/summary、逐账户摘要与回执清单；详细 B 复核 JSON 留在任务 scratch 并有 NAS CAS 引用。",
        "",
    ])
    return "\n".join(lines)


def main(repository_root, campaign_dir, report_root, scratch_dir, before_closeout=None):
    started = time.perf_counter()
    root = repository_root / "reports/blind-oracle-r107-20261211"
    archive_refs = json.loads((root / "validation" / "archive-refs.json").read_bytes())["refs"]
    settings = json.loads((daily_release() / "installation.json").read_bytes())
    if settings["build_sha256"] != BUILD:
        raise ValueError("Active Rust release build differs from the original B receipts")
    store = store_for(settings)
    audit_ref = archive_refs["closeout_audit"]
    audit_raw = store.resolve(audit_ref["sha256"]).read_bytes()
    if len(audit_raw) != audit_ref["bytes"] or sha256(audit_raw).hexdigest() != audit_ref["sha256"]:
        raise ValueError("Archived B closeout audit differs from its NAS reference")
    audit = json.loads(audit_raw)
    central = Ledger(store).audit(CAMPAIGN)
    if central != audit:
        raise ValueError("Archived B closeout audit differs from the current central campaign record")

    root_seal = json.loads((campaign_dir / "root-seal.json").read_bytes())
    root_contract = json.loads((campaign_dir / "root-contract-check.json").read_bytes())
    proposer_log_path = campaign_dir.parent / "r107b-aer17-entry-exit-proposer-log.md"
    proposer_log = proposer_log_path.read_text(encoding="utf-8")
    labels = proposal_labels(proposer_log)
    if (root_seal["phase"] != "sealed" or root_seal["counts"] != {"V1": 13, "V2": 6, "V3": 0}
            or root_seal["finalists"] != list(FINALISTS) or root_seal["v3_submitted"] is not False):
        raise ValueError("B root seal identity differs from its authorized V3 entry state")
    if (audit["campaign"]["phase"] != "unsealed" or audit["campaign"]["counts"] != EXPECTED_COUNTS
            or audit["campaign"]["finalists"] != list(FINALISTS)):
        raise ValueError("B central post-closeout phase, counts, or finalist list differs")
    if len(audit["campaign"]["qualification_exclusions"]) != 3:
        raise ValueError("B central qualification exclusion count differs from the Root record")
    lineage = verify_lineage(audit, root_contract)
    trial_rows = audit["trials"]
    if len([row for row in trial_rows if row["vault"].startswith("V3")]) != 6:
        raise ValueError("B V3 run count differs after closeout")

    scratch_dir.mkdir(parents=True, exist_ok=True)
    report_root.mkdir(parents=True, exist_ok=True)
    parent_trial = next(row for row in trial_rows if row["vault"] == "V0")

    verified_cache = {}
    table_cache = {}
    run_groups = {}
    for row in trial_rows:
        if row["status"] != "done" or not row.get("receipt"):
            continue
        run_id = row["receipt"].split("/")[0]
        run_groups.setdefault(run_id, []).append(row)
        if row["id"] not in labels and row["vault"] == "V1":
            raise ValueError(f"Missing B valid proposal label for {row['id']}")

    run_ids = sorted(run_groups)
    events = event_history(store, run_ids)
    results_by_trial = {}
    receipt_files = []
    unique_account_count = 0
    unique_table_count = 0
    with ServiceClient(daily_release()) as client:
        for run_id, rows in sorted(run_groups.items()):
            result = build_run_review(client, store, audit, rows, table_cache, events)
            unique_account_count += result["verified_accounts"]
            unique_table_count += result["verified_tables"]
            verified_cache[run_id] = result
            print(f"verified B {len(rows)} trial ref(s) {run_id}", flush=True)
            for row in rows:
                target_summary = summarize_run_targets(result)
                trial_view = {
                    "trial_id": row["id"],
                    "vault": row["vault"],
                    "status": row["status"],
                    "finalist": row.get("finalist"),
                    "finalist_label": (labels.get(row.get("finalist"), {}).get("label")
                                       if row.get("finalist") else None),
                    "label": labels.get(row["id"], {}).get("label", row["id"]),
                    "title": labels.get(row["id"], {}).get("title"),
                    "definition_sha256": row["definition"],
                    "receipt": row["receipt"],
                    "feedback": row.get("feedback"),
                    "p_holm": audit["campaign"].get("holm", {}).get(row["id"]),
                    "accounts": result["accounts"],
                    "campaign_base_comparison": result["campaign_base_comparison"],
                    "target_summary": target_summary,
                }
                results_by_trial[row["id"]] = trial_view
                for account in result["account_refs"]:
                    receipt_path = report_root / "receipts" / row["id"] / (account["role"] + "-" + account["scenario"] + ".json")
                    load_a_review_helpers().write_json(receipt_path, {
                        "schema": "r107b-verified-account-reference-v1",
                        "campaign_id": CAMPAIGN,
                        "trial_id": row["id"],
                        "definition_sha256": row["definition"],
                        "vault": row["vault"],
                        "run_id": run_id,
                        "artifact": result["artifact"],
                        "scope": "engineering",
                        "build_sha256": BUILD,
                        "formation_authenticated": True,
                        "account": {key: account[key] for key in ("role", "scenario", "cohort", "computation_id")},
                        "tables": account["tables"],
                        "summary": account["summary"],
                        "shared_trial_receipt_refs": [item["trial_id"] for item in result["trial_references"]],
                    })
                    receipt_files.append({"trial_id": row["id"], "run_id": run_id,
                                          "role": account["role"], "scenario": account["scenario"],
                                          "path": str(receipt_path.relative_to(report_root).as_posix()),
                                          "tables": account["tables"]})

    for row in trial_rows:
        if row["status"] == "done" and row.get("receipt") and row["id"] not in results_by_trial:
            result = verified_cache[row["receipt"].split("/")[0]]
            results_by_trial[row["id"]] = {
                "trial_id": row["id"], "vault": row["vault"], "status": row["status"],
                "finalist": row.get("finalist"), "definition_sha256": row["definition"],
                "receipt": row["receipt"], "feedback": row.get("feedback"), "accounts": result["accounts"],
                "campaign_base_comparison": result["campaign_base_comparison"],
                "target_summary": summarize_run_targets(result),
            }

    trial_results = []
    for row in trial_rows:
        if row["vault"] == "V0":
            trial_results.append({"trial_id": row["id"], "vault": "V0", "status": row["status"],
                                  "definition_sha256": row["definition"], "receipt": None,
                                  "feedback": row.get("feedback"), "accounts": {}})
        elif row["id"] in results_by_trial:
            trial_results.append(results_by_trial[row["id"]])
        else:
            trial_results.append({"trial_id": row["id"], "vault": row["vault"], "status": row["status"],
                                  "definition_sha256": row["definition"], "receipt": row.get("receipt"),
                                  "error": row.get("error"), "spec": row["spec"], "accounts": {}})

    exclusions = audit["campaign"]["qualification_exclusions"]
    exclusion_trials = []
    for trial in trial_rows:
        if trial["definition"] not in exclusions or trial["vault"] != "V1":
            continue
        result = results_by_trial[trial["id"]]
        normal = result["accounts"]["candidate:normal"]
        target = result["target_summary"]["roles"]["candidate"]
        observed_state = (
            "zero target, zero holdings, zero fills"
            if target["active_target_sessions"] == 0 and normal["mean_gross"] == 0.0
            and normal["filled_orders"] == 0
            else "formed target and executed account reconciled; full ledger details retained"
        )
        exclusion_trials.append({"trial_id": trial["id"], "definition_sha256": trial["definition"],
                                 "label": result["label"], "title": result["title"],
                                 "reason": exclusions[trial["definition"]]["reason"],
                                 "observed_state": observed_state,
                                 "target_summary": target,
                                 "candidate_normal": normal})
    if len(exclusion_trials) != 3:
        raise ValueError("The three Root technical exclusions do not all have verified V1 receipts")

    for result in verified_cache.values():
        result.pop("_books", None)
        result.pop("_target_frames", None)
        result.pop("_strategy", None)
        result.pop("_targets_checked", None)

    original_trials_path = before_closeout or scratch_dir / "b-before-closeout.json"
    original_trials = {row["id"]: row for row in json.loads(
        original_trials_path.read_text(encoding="utf-8-sig"))["trials"]}
    after_trials = {row["id"]: row for row in trial_rows}
    if any(after_trials.get(key) != row for key, row in original_trials.items()):
        raise ValueError("A B V1/V2/V0 trial row changed during the authorized V3 closeout")

    a_ref = archive_refs["raw_account_review"]
    a_raw = store.resolve(a_ref["sha256"]).read_bytes()
    if len(a_raw) != a_ref["bytes"] or sha256(a_raw).hexdigest() != a_ref["sha256"]:
        raise ValueError("Archived A account review differs from its NAS reference")
    a_review = json.loads(a_raw)
    a_completed = a_review["results"]
    a_failed = a_review["failed_original_attempts"]
    a_counts = {
        "V1": sum(row["vault"] == "V1" for row in a_completed)
              + sum(row["vault"] == "V1" for row in a_failed),
        "V2": sum(row["vault"] == "V2" for row in a_completed),
        "V3": sum(row["vault"].startswith("V3") for row in a_completed),
    }
    baseline = audit["campaign"]["config"]["c5_baseline"]
    if (a_counts != {"V1": 18, "V2": 6, "V3": 6}
            or a_review["contract"]["campaign_config"]["c5_baseline"] != baseline
            or baseline != 595):
        raise ValueError("R107 shared C5 baseline or A/B cross-batch count evidence differs")
    round_c5_union = baseline + sum(a_counts.values()) + sum(EXPECTED_COUNTS.values())
    timing_rows = [result["timing"] for result in verified_cache.values()]
    review = {
        "schema": "r107b-account-review-v1",
        "campaign_id": CAMPAIGN,
        "scope": "read-only original B receipts plus Root-authorized V3; no V1/V2 query or new V1/V2 trial",
        "source_refs": {
            "closeout_audit": audit_ref,
            "root_seal": load_a_review_helpers().ref(campaign_dir / "root-seal.json"),
            "root_contract_check": load_a_review_helpers().ref(campaign_dir / "root-contract-check.json"),
            "proposer_log": load_a_review_helpers().ref(proposer_log_path),
            "closeout_summary": archive_refs["closeout_summary"],
        },
        "campaign_state": {"phase": audit["campaign"]["phase"], "counts": audit["campaign"]["counts"],
                           "local_c5": audit["campaign"]["config"]["c5_baseline"]
                                       + sum(audit["campaign"]["counts"].values()),
                           "finalists": audit["campaign"]["finalists"],
                           "qualification_exclusions": audit["campaign"]["qualification_exclusions"]},
        "lineage": lineage,
        "proposal_labels": labels,
        "source_account_scope": {
            "original_trial_count": len(original_trials),
            "after_closeout_trial_count": len(trial_rows),
            "original_trial_rows_unchanged": len(original_trials),
            "v0_has_income_receipt": False,
            "v0_spec": parent_trial["spec"],
        },
        "verified_runs": [
            {key: result[key] for key in ("run_id", "trial_references", "artifact", "job_trial_id",
                                          "job_definition_sha256", "build_sha256", "formation_authenticated",
                                          "verified_accounts", "verified_tables", "strategy_ref", "formation_ref",
                                          "market_ref", "accounts", "account_refs", "target_checks",
                                          "campaign_base_comparison", "timing")}
            for result in sorted(verified_cache.values(), key=lambda item: item["run_id"])
        ],
        "trial_results": trial_results,
        "technical_exclusions": exclusion_trials,
        "receipt_files": receipt_files,
        "unique_service_runs": len(verified_cache),
        "successful_trial_receipt_refs": sum(row["status"] == "done" and bool(row.get("receipt"))
                                              for row in trial_rows),
        "unique_verified_accounts": unique_account_count,
        "unique_verified_tables": unique_table_count,
        "timing_summary": {
            "queue_seconds_total": sum(row["queue_seconds"] or 0.0 for row in timing_rows),
            "created_to_succeeded_seconds_total": sum(row["created_to_succeeded_seconds"] or 0.0 for row in timing_rows),
            "reported_worker_seconds_total": sum(row["reported_worker_seconds_sum"] for row in timing_rows),
        },
        "review_wall_seconds": time.perf_counter() - started,
        "round_c5_union": round_c5_union,
        "a_account_review_ref": a_ref,
        "a_counts": a_counts,
    }
    helper = load_a_review_helpers()
    helper.write_json(scratch_dir / "b-account-review.json", review)
    helper.write_json(report_root / "B-account-review-refs.json", {
        "schema": "r107b-account-review-refs-v1",
        "campaign_id": CAMPAIGN,
        "source_refs": review["source_refs"],
        "run_count": review["unique_service_runs"],
        "successful_trial_receipt_refs": review["successful_trial_receipt_refs"],
        "verified_accounts": unique_account_count,
        "verified_tables": unique_table_count,
        "receipt_files": [{key: item[key] for key in ("trial_id", "run_id", "role", "scenario", "path")}
                           for item in receipt_files],
        "timing_summary": review["timing_summary"],
    })
    (report_root / "B-review.md").write_text(render_report(review), encoding="utf-8")
    print(json.dumps({"campaign_id": CAMPAIGN, "verified_runs": review["unique_service_runs"],
                      "successful_trial_receipt_refs": review["successful_trial_receipt_refs"],
                      "verified_accounts": unique_account_count, "verified_tables": unique_table_count,
                      "technical_exclusions": len(exclusion_trials), "round_c5_union": round_c5_union,
                      "review_wall_seconds": review["review_wall_seconds"],
                      "report_root": str(report_root.resolve()),
                      "scratch_review": str((scratch_dir / "b-account-review.json").resolve())}, indent=2))


if __name__ == "__main__":
    repository_root = REPOSITORY_ROOT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repository_root,
                        help="repository root; defaults to the root containing this script")
    parser.add_argument("--campaign-dir", type=Path)
    parser.add_argument("--report-root", type=Path)
    parser.add_argument("--scratch-dir", type=Path)
    parser.add_argument("--before-closeout", type=Path,
                        help="saved pre-closeout ledger snapshot; defaults to the bundled validation log")
    options = parser.parse_args()
    root = options.root.resolve()
    campaign_dir = options.campaign_dir or root / "reports/blind-oracle-r107-20261211/r107b-aer17-entry-exit"
    report_root = options.report_root or root / "reports/blind-oracle-r107-20261211/validation"
    scratch_dir = options.scratch_dir or root / "reports/blind-oracle-r107-20261211/scratch"
    before_closeout = options.before_closeout or root / "reports/blind-oracle-r107-20261211/validation/logs/b-before-closeout.json"
    main(root, campaign_dir.resolve(), report_root.resolve(), scratch_dir.resolve(), before_closeout.resolve())
