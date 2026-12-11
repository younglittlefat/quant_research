"""Reconcile existing R107 receipts or publish the corrected read-only projection."""

import argparse
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
for import_root in (REPOSITORY_ROOT, REPOSITORY_ROOT / "src"):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))

import numpy as np
import pandas as pd

from ops.backtest_service.admit_research_orders import store_for
from quant_research.core.evaluation import metrics
from quant_research.core.live_selection import nomination_decision, nomination_decision_v2
from quant_research.core.lookahead_diagnostics import (
    c1_trigger_census,
    c3_margin_and_stress,
    c4_placebo_comparison,
    c8_equal_exposure_derisk,
)
from quant_research.continuity.account_summary import account_pnl
from quant_research.adapters.readback import FrozenReadback
from quant_research_blind_oracle.ledger import Ledger
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.admission import archive_approved_bytes


ROOT = REPOSITORY_ROOT
SCRATCH = ROOT / "reports/blind-oracle-r107-20261211/scratch/continuous-accounts"
REPORT = ROOT / "reports/blind-oracle-r107-20261211/validation"
MANIFEST = ROOT / "reports/blind-oracle-live-bases-20261210/manifest.json"
START = "2020-01-02"
END = "2026-12-07"
SESSIONS = 1679
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
SCENARIO_LABELS = {"normal": "普通执行", "cost": "2×成本", "delay": "+1日延迟"}
CAMPAIGNS = {
    "r107a-aer17-selection": (
        "bcba1b176e164684980551c3244393ba",
        "5d77fb6aaf1845fd882c8fbb0c498f6e",
        "705d1293f1b74c509011942af5df2493",
    ),
    "r107b-aer17-entry-exit": (
        "8f54674c7ac140c1a5f5e0584a3894cb",
        "d9b3d57aa4914e23bc4ee73a9e41a6b3",
        "90a47ec7ea674c189a373fe7ce43b8fd",
    ),
    "r107c-allocation-close-only": ("corr-090", "corr-080", "corr-060"),
}
ORIGINAL_CAMPAIGNS = ("r107a-aer17-selection", "r107b-aer17-entry-exit")
PARENTS = {
    "r107a-aer17-selection": "b4220241027f4db48c5c4dfb32f05788",
    "r107b-aer17-entry-exit": "912e52fb4f704865bf32dd9aacb421a0",
    "r107c-allocation-close-only": "2a089478",
}
C_DEFINITION_SHAS = {
    "corr-090": "742992ace12f28d16b5333c51b4d278ff7215fa18126e259af870c68f7121b97",
    "corr-080": "6d7d83a04577e9ab798fc5c622db348b8accb9330add5d51ec5fd71425c5f610",
    "corr-060": "59b1fba6af5e7261f1d17500cfa8411763a56ce2865a4824b56cbe33117bfdb5",
}
ROOT_READBACK_REF = {
    "sha256": "034310d86de9524cd4124792359b05eebe81c7e64fc62cb099a5c582855dbea4",
    "bytes": 122900,
}
C5_LOWER_BOUND = 655
C5_CORRECTION = {
    "shared_baseline": 595,
    "r107_ab_counted_total": 650,
    "r107_c_new_unique_definitions": 5,
    "r107_c_definition_components": [
        "corr-050", "corr-060", "corr-070", "corr-080", "corr-090",
    ],
    "lower_bound": C5_LOWER_BOUND,
    "complete_cumulative_count_claimed": False,
    "additional_activity": [
        {
            "category": "R107 continuous run readback",
            "verified_service_runs": 9,
            "verified_accounts": 84,
            "verified_tables": 984,
            "metric_fields_compared_per_account": 4,
            "evidence_ref": ROOT_READBACK_REF,
            "counted_as_unique_research_definition": False,
        },
        {
            "category": "C target source reconstruction",
            "frozen_source_files": 10,
            "candidate_streams": 3,
            "candidate_parent_base_target_streams": 9,
            "source_rows": 2166,
            "counted_as_unique_research_definition": False,
        },
        {
            "category": "Other continuous or migration history lookup events",
            "event_count": None,
            "status": "not_aggregated_in_available_query_log",
            "counted_in_lower_bound": False,
        },
    ],
}
LIVE_NAMES = {
    "live_aer_top1": "修复后实盘 Top1",
    "live_aer228_gold_bond": "AER228/0.5 金债实盘",
    "aer255_central": "AER255 中央实盘基准",
}
LIVE_MANIFEST_KEYS = {
    "live_aer_top1": "live_aer_top1",
    "live_aer228_gold_bond": "live_aer228_gold_bond",
    "aer255_central": "aer255_live_base",
}
HEALTH_LABELS = {
    "C1": "触发与敏感性",
    "C2": "收益集中度",
    "C3": "噪声与匹配压力",
    "C4": "对照与安慰剂",
    "C5": "多重检验与历史搜索",
    "C6": "机制谱系深度",
    "C7": "前瞻配对与衰减",
    "C8": "风险等价控制",
    "C9": "财富守恒",
    "C10": "来源与角色覆盖",
}


def configure_paths(root, scratch_dir, report_dir):
    global ROOT, SCRATCH, REPORT, MANIFEST
    ROOT = Path(root).resolve()
    SCRATCH = Path(scratch_dir).resolve()
    REPORT = Path(report_dir).resolve()
    MANIFEST = ROOT / "reports/blind-oracle-live-bases-20261210/manifest.json"


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                      allow_nan=False, default=lambda item: item.item() if isinstance(item, np.generic)
                      else str(item)).encode("utf-8") + b"\n"


def write_versioned_json(path, value):
    raw = json_bytes(value)
    if path.exists() and path.read_bytes() != raw:
        raise ValueError(f"Refusing to replace a different versioned artifact: {path}")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return raw


def percent(value):
    return f"{value:.2%}"


def health_checks(flags):
    checks = []
    c1 = flags["C1"]
    checks.append({
        "id": "C1", "label": HEALTH_LABELS["C1"], "status": c1["status"],
        "summary": (f"{c1['formation_days']} 个交易日中记录 {c1['active_formations']} 次活动形成、"
                    f"{c1['state_changes']} 次状态变化；留一事件最差超额收益下降 {percent(c1['worst_drop'])}。"),
        "limitations": "完整事件移除后的全账重放与参数扰动经济账户未观测。",
    })
    c2 = flags["C2"]
    checks.append({
        "id": "C2", "label": HEALTH_LABELS["C2"], "status": c2["status"],
        "summary": (f"最大盈利 ETF 占比 {percent(c2['top_asset_share'])}，最大盈利年份占比 "
                    f"{percent(c2['top_year_share'])}；资产 HHI {c2['hhi']:.4f}。"),
        "limitations": "行业穿透归因未观测；该集中度是历史收益描述，不是未来分散保证。",
    })
    c3 = flags["C3"]
    stress_status = c3.get("stress_status", {})
    stress_text = "；".join(
        f"研究 Base 的{label}配对状态为 {stress_status.get(key, 'unobserved')}"
        for key, label in (("cost_2x", "2×成本"), ("delay_1d", "+1日延迟"))
    )
    checks.append({
        "id": "C3", "label": HEALTH_LABELS["C3"], "status": c3["status"],
        "summary": (f"候选相对研究 Base 的区块重采样超额总收益余量 {c3['unrounded_return_margin']:.2%}，"
                    f"回撤余量 {c3['unrounded_drawdown_margin']:.2%}，余量/标准误 {c3['margin_to_se_ratio']:.3f}；"
                    f"{stress_text}。"),
        "limitations": ("当前实盘仅有普通同窗比较；实盘侧噪声区间和匹配的 2×成本、+1日延迟账户未观测。"
                        "研究 Base 的压力检查结果不代表当前实盘压力通过或倒挂。"),
    })
    c4 = flags["C4"]
    matched = c4.get("matched_controls", [])
    checks.append({
        "id": "C4", "label": HEALTH_LABELS["C4"], "status": c4["status"],
        "summary": (f"达到或匹配候选的控制：{', '.join(matched) if matched else '无'}；"
                    f"安慰剂是否达到或匹配候选状态：{str(c4.get('placebo_beat_or_matched')).lower()}。"),
        "limitations": "基于已执行的父策略或无切换对照；此列表仅列达到或匹配候选者，不代表全部已比较控制。不能替代前瞻复现。",
    })
    c5 = flags["C5"]
    checks.append({
        "id": "C5", "label": HEALTH_LABELS["C5"], "status": c5["status"],
        "summary": (f"可核累计搜索下界为 {c5['historical_search_count']}：共享基线 595，R107 A/B 为 650，"
                    "再计入 C 的 5 个不同定义后为 655；其他连续/迁移查询活动单列，未声称最终完整总数。"),
        "limitations": "全窗 DSR、PBO/CSCV、SPA 未观测；655 是下界，不是完整累计查询数。",
    })
    c6 = flags["C6"]
    checks.append({
        "id": "C6", "label": HEALTH_LABELS["C6"], "status": c6["status"],
        "summary": "未取得可核验的前瞻祖先及条件作用域补丁谱系。",
        "limitations": "机制谱系深度未观测，不能据此确认独立增量或新颖性。",
    })
    c7 = flags["C7"]
    checks.append({
        "id": "C7", "label": HEALTH_LABELS["C7"], "status": c7["status"],
        "summary": f"可用前瞻配对数为 {c7.get('paired_count', 0)}。",
        "limitations": "所有连续账户均为已暴露历史窗口；没有新的前瞻样本外确认。",
    })
    c8 = flags["C8"]
    checks.append({
        "id": "C8", "label": HEALTH_LABELS["C8"], "status": c8["status"],
        "summary": (f"等敞口混合比 {c8['ratio']:.3f}，混合回撤 {percent(c8['mix_max_drawdown'])}，"
                    f"Sharpe {c8['mix_sharpe']:.3f}，累计收益 {percent(c8['mix_total_return'])}；"
                    f"风险等价标记 {str(c8['derisk_equivalent']).lower()}。"),
        "limitations": "该诊断是按现有父/对照收益构造的风险混合检查，不等同于独立交易账户或生产风险验证。",
    })
    c9 = flags["C9"]
    wealth = c9["wealth"]
    checks.append({
        "id": "C9", "label": HEALTH_LABELS["C9"], "status": c9["status"],
        "summary": (f"账表核对最大现金误差 {wealth['cash_error_cny']:.3g} 元、"
                    f"应收误差 {wealth['receivable_error_cny']:.3g} 元、净值误差 {wealth['nav_error_cny']:.3g} 元。"),
        "limitations": "现金守恒与复核窗口有关；不对未覆盖的实盘成交条件作认证。",
    })
    c10 = flags["C10"]
    checks.append({
        "id": "C10", "label": HEALTH_LABELS["C10"], "status": c10["status"],
        "summary": (f"{c10['roles_and_scenarios']} 个角色/情景账户绑定同一冻结行情输入 "
                    f"{c10['common_market_ref']}。"),
        "limitations": "统一输入证明同窗可比性，不证明行情源覆盖、版本修订或实盘可成交性。",
    })
    return checks


def corrected_review(review):
    result = deepcopy(review)
    result["schema"] = "r107-abc-continuous-review-v2"
    result["correction"] = {
        "preserves_prior_version": "continuous-review.json",
        "purpose": "C5 下界纠正、逐候选 C1-C10 摘要补全和 Root readback 引用",
        "c5": C5_CORRECTION,
        "root_readback": ROOT_READBACK_REF,
        "account_tables_reread": False,
    }
    for record in result["candidates"].values():
        flags = record["diagnostics"]["flags"]
        c5 = flags["C5"]
        c5.update({
            "historical_search_count": C5_LOWER_BOUND,
            "historical_search_count_lower_bound": C5_LOWER_BOUND,
            "historical_search_count_is_lower_bound": True,
            "additional_query_activity": C5_CORRECTION["additional_activity"],
            "full_window_dsr_pbo_spa": "unobserved",
            "status": "unobserved",
        })
        record["diagnostics"]["history_search_scope"] = C5_CORRECTION
        record["diagnostics"]["flags"] = flags
        record["health_checks"] = health_checks(flags)
    return result


def correct_existing_delivery(store):
    old_review = json.loads((REPORT / "continuous-review.json").read_bytes())
    old_projection = json.loads((REPORT / "website-projection.json").read_bytes())
    review = corrected_review(old_review)
    review_path = REPORT / "continuous-review-v2.json"
    review_raw = write_versioned_json(review_path, review)
    review_ref = archive_approved_bytes(store, review_raw)
    if store.resolve(review_ref["sha256"]).read_bytes() != review_raw:
        raise ValueError("Corrected review CAS readback differs")
    write_json(REPORT / "continuous-review-v2-ref.json", review_ref)

    projection = deepcopy(old_projection)
    projection["correction"] = review["correction"]
    projection["projection_version"] = "r107-abc-continuous-review-v2"
    projection["source_review"] = review_ref
    for finalist in projection["finalists"]:
        record = review["candidates"][finalist["trial_id"]]
        flags = record["diagnostics"]["flags"]
        finalist["diagnostics"] = record["diagnostics"]
        finalist["nomination"]["health_checks"] = health_checks(flags)
        source = finalist["nomination"]["source"]
        source.update({
            "review_sha256": review_ref["sha256"],
            "review_bytes": review_ref["bytes"],
            "root_readback_sha256": ROOT_READBACK_REF["sha256"],
            "root_readback_bytes": ROOT_READBACK_REF["bytes"],
        })
    projection_path = REPORT / "website-projection-v2.json"
    projection_raw = write_versioned_json(projection_path, projection)
    projection_ref = archive_approved_bytes(store, projection_raw)
    if store.resolve(projection_ref["sha256"]).read_bytes() != projection_raw:
        raise ValueError("Corrected projection CAS readback differs")
    write_json(REPORT / "website-projection-v2-ref.json", projection_ref)
    write_json(REPORT / "website-projection-ref.json", projection_ref)

    human_report = render_human_review(projection, review_ref, projection_ref)
    report_path = REPORT / "continuous-review-v2.md"
    if report_path.exists() and report_path.read_text(encoding="utf-8") != human_report:
        raise ValueError(f"Refusing to replace a different versioned report: {report_path}")
    if not report_path.exists():
        report_path.write_text(human_report, encoding="utf-8", newline="\n")
    print(json.dumps({"review": review_ref, "projection": projection_ref,
                      "human_report": ref(report_path), "finalists": len(projection["finalists"]),
                      "account_tables_reread": False}, indent=2))


def metric_line(metrics_value):
    return (f"年化 {percent(metrics_value['annual_return'])}；累计 {percent(metrics_value['total_return'])}；"
            f"最大回撤 {percent(metrics_value['max_drawdown'])}；Sharpe {metrics_value['sharpe']:.3f}；"
            f"期末净值 ¥{metrics_value.get('final_nav_cny', float('nan')):,.2f}。")


def render_human_review(projection, review_ref, projection_ref):
    campaigns = {
        "r107a-aer17-selection": "R107-A 选标的",
        "r107b-aer17-entry-exit": "R107-B 进出场",
        "r107c-allocation-close-only": "R107-C 收盘配置",
    }
    lines = [
        "# R107 A/B/C 连续账户补正版复核",
        "",
        "## 版本与计数说明",
        "",
        "本文件只读复用既有连续账户结果和 Root 回读，不重跑账户或修改冻结输入。旧版 `continuous-review.json` 与 `website-projection.json` 保留原字节；本版新增 C5 计数下界、逐名 C1–C10 说明及 review 来源身份。",
        "",
        f"- 复核 JSON：SHA-256 `{review_ref['sha256']}`，{review_ref['bytes']:,} 字节。",
        f"- 网站投影：SHA-256 `{projection_ref['sha256']}`，{projection_ref['bytes']:,} 字节。",
        f"- Root 最终读回证据：SHA-256 `{ROOT_READBACK_REF['sha256']}`，{ROOT_READBACK_REF['bytes']:,} 字节；Root 报告 9 个原连续运行、84 个账户、984 张表逐个通过 `verify --tables`，候选/父/Base 普通、cost、delay 四项指标与原投影逐项一致。",
        "- C5：R107 A/B 累计下界 650，再加入 C 的五个 V1 候选 corr-050/060/070/080/090，得 655；父策略和研究 Base 不算新候选。连续账户回读和历史/迁移查询活动分项记录，不并入此数；没有据此宣称完整最终累计数。",
        "- 额外已记录活动：连续回读 9 个运行、84 个账户、984 张表；C 来源重建读取冻结源文件 10 个、形成 3 名候选及其父/Base 共 9 条目标流、源窗口 2,166 行。其他连续或迁移历史查询的独立事件数在现有记录中未聚合，仍标未知。",
        "",
        "## 共同账户口径与汇总",
        "",
        "九名候选均为 2020-01-02 至 2026-12-07 的 1,679 个交易日、人民币 50,000 元空仓起账；信号时钟从 2018-01-02 延续。以下年化、累计收益及回撤来自已签账户账表。连续窗口属于已暴露历史复测；读数不构成样本外确认或生产采用认证。",
        "",
        "| 批次 | 候选 | 普通年化 | 普通累计 | 普通回撤 | 2×成本年化 | +1日延迟年化 | 父策略年化 | 研究 Base 年化 | 点名状态 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for finalist in projection["finalists"]:
        nomination = finalist["nomination"]
        candidate = next(row for row in nomination["scenarios"] if row["id"] == "normal")["metrics"]
        cost = next(row for row in nomination["scenarios"] if row["id"] == "cost")["metrics"]
        delay = next(row for row in nomination["scenarios"] if row["id"] == "delay")["metrics"]
        base = next(row for row in nomination["comparisons"] if row["kind"] == "research_base")
        parent = next(row for row in nomination["comparisons"] if row["kind"] == "parent")
        base_normal = next(row for row in base["scenarios"] if row["id"] == "normal")["control"]["metrics"]
        parent_normal = next(row for row in parent["scenarios"] if row["id"] == "normal")["control"]["metrics"]
        lines.append("| {} | `{}` | {} | {} | {} | {} | {} | {} | {} | {} |".format(
            campaigns[finalist["batch_id"]], finalist["trial_id"], percent(candidate["annual_return"]),
            percent(candidate["total_return"]), percent(candidate["max_drawdown"]),
            percent(cost["annual_return"]), percent(delay["annual_return"]),
            percent(parent_normal["annual_return"]), percent(base_normal["annual_return"]),
            nomination["status"],
        ))
    lines.extend(["", "## 九名候选逐项复核", ""])
    for finalist in projection["finalists"]:
        batch, trial_id = finalist["batch_id"], finalist["trial_id"]
        nomination = finalist["nomination"]
        lines.extend([f"### {campaigns[batch]}：`{trial_id}`", ""])
        lines.append(f"- 定义摘要：`{finalist['definition_sha256']}`；点名状态：**{nomination['status']}**。")
        lines.append(f"- 普通候选：{metric_line(next(s for s in nomination['scenarios'] if s['id'] == 'normal')['metrics'])}")
        lines.append(f"- 2×成本候选：{metric_line(next(s for s in nomination['scenarios'] if s['id'] == 'cost')['metrics'])}")
        lines.append(f"- +1日延迟候选：{metric_line(next(s for s in nomination['scenarios'] if s['id'] == 'delay')['metrics'])}")
        for comparison_kind in ("parent", "research_base"):
            comparison = next(c for c in nomination["comparisons"] if c["kind"] == comparison_kind)
            control = next(s for s in comparison["scenarios"] if s["id"] == "normal")["control"]["metrics"]
            lines.append(f"- {'精确父策略' if comparison_kind == 'parent' else '研究 Base'}：{metric_line(control)}")
        live_rows = [c for c in nomination["comparisons"] if c["kind"] == "live"]
        lines.append("- 同窗实盘普通比较：")
        for comparison in live_rows:
            scenario = next(s for s in comparison["scenarios"] if s["id"] == "normal")
            if comparison["sessions"] and scenario.get("control"):
                live_metrics = scenario["control"]["metrics"]
                candidate_metrics = scenario["candidate"]["metrics"]
                lines.append(
                    f"  - `{comparison['id']}`，{comparison['start']} 至 {comparison['end']}，"
                    f"{comparison['sessions']} 日：候选年化 {percent(candidate_metrics['annual_return'])}、"
                    f"回撤 {percent(candidate_metrics['max_drawdown'])}；实盘年化 "
                    f"{percent(live_metrics['annual_return'])}、回撤 {percent(live_metrics['max_drawdown'])}；"
                    f"规则结果 `{comparison.get('summary', '')}`。"
                )
            else:
                lines.append(f"  - `{comparison['id']}`：当前记录没有可读的匹配实盘曲线。")
        lines.append("  实盘对照只含普通执行；实盘侧噪声区间及匹配成本/延迟账户未观测。")
        identity = finalist.get("source_identity") or {}
        if identity:
            lines.append(
                f"- O2 身份与配置：候选 `{identity['o2_candidate_id']}`，O2 定义 "
                f"`{identity['o2_definition_sha256']}`；父定义 `{identity['parent_definition_sha256']}`；"
                f"Base `{identity['base_policy']}`；建仓参数 `{json.dumps(identity['construction'], ensure_ascii=False, sort_keys=True)}`。"
            )
            lines.append(
                f"  冻结候选/父/Base 目标 SHA 分别为 `{identity['locked_v1_candidate_target_sha256']}`、"
                f"`{identity['locked_v1_parent_target_sha256']}`、`{identity['locked_v1_base_target_sha256']}`；"
                f"信号起点 {identity['signal_origin']}；窗口 {identity['account_window'][0]} 至 {identity['account_window'][1]}；"
                f"V1 前缀目标逐项精确匹配：{identity['v1_target_prefix_exact']}。"
            )
        lines.extend(["", "| 体检 | 状态 | 本候选实际读数 | 限制 |", "|---|---|---|---|"])
        for check in nomination["health_checks"]:
            summary = check["summary"].replace("|", "\\|").replace("\n", " ")
            limitations = check["limitations"].replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {check['id']} {check['label']} | {check['status']} | {summary} | {limitations} |")
        lines.extend(["", "主要限制：该复测属于已暴露历史连续账户；实盘共同区间短于完整账户窗，且成本与延迟实盘配对未观测；开盘可成交性和行情版本/修订认证不由当前回执给出。", ""])
    lines.extend([
        "## C5 的额外连续与迁移活动记录",
        "",
        "| 活动 | 已记录数量 | 是否并入 655 下界 | 说明 |",
        "|---|---:|---|---|",
        "| Root 连续运行最终只读读回 | 9 runs；84 accounts；984 tables；每账户 4 项指标对照 | 否 | 逐个 `verify --tables` 及与原投影逐项一致，证据 SHA/bytes 见本报告首段。 |",
        "| C 来源与目标重建 | 10 个冻结源文件；3 候选；9 条候选/父/Base 流；2,166 行 | 定义数 +5 已计入；文件/行数不计 | 只复用 O2 冻结合同和已形成账户输入。 |",
        "| 其他历史、连续和迁移查询事件 | 未聚合 | 否 | 现有交付记录没有完整查询事件计数；故 655 只称可核下界，不宣称最终完整累计数。 |",
        "",
    ])
    return "\n".join(lines)


def load_helper():
    path = Path(__file__).with_name("review_a_accounts.py")
    spec = importlib.util.spec_from_file_location("r107_review_a_helpers", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HELPER = load_helper()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(value))


def ref(path):
    raw = path.read_bytes()
    return {"path": str(path.resolve()), "sha256": sha256(raw).hexdigest(), "bytes": len(raw)}


def checked_parquet(table, readback=None):
    if readback is not None:
        return readback.local_table(table).to_pandas(use_threads=False)
    raw = Path(table["path"]).read_bytes()
    if len(raw) != table["bytes"] or sha256(raw).hexdigest() != table["sha256"]:
        raise ValueError(f"Archived table differs: {table['sha256']}")
    return pd.read_parquet(BytesIO(raw))


def normalize_dates(frame):
    frame = frame.copy()
    for column in ("trade_date", "signal_date", "posting_session", "ex_date", "payment_date"):
        if column in frame:
            frame[column] = pd.to_datetime(frame[column])
    return frame


def read_account(receipt, account, readback=None):
    tables = {Path(item["name"]).stem: checked_parquet(item, readback) for item in account["tables"]}
    tables = {name: normalize_dates(frame) for name, frame in tables.items()}
    if set(("daily_equity", "holding_ledger", "order_ledger", "corporate_action_ledger",
            "dividend_entitlements")) - set(tables):
        raise ValueError(f"Account is missing an economic ledger: {account['role']}/{account['scenario']}")
    daily = tables["daily_equity"].sort_values("trade_date")
    if str(daily.trade_date.iloc[0].date()) != START or str(daily.trade_date.iloc[-1].date()) != END:
        raise ValueError(f"Account window differs: {receipt['trial_id']}/{account['role']}/{account['scenario']}")
    if len(daily) != SESSIONS:
        raise ValueError(f"Account session count differs: {receipt['trial_id']}/{account['role']}/{account['scenario']}")
    _, _, _, _, summary = HELPER.read_book(tables, START)
    return tables, summary


def receipt_record(folder, readback=None):
    if readback is None:
        readback = FrozenReadback(lambda ref: ref['path'])
    receipt = json.loads((folder / "verified.json").read_bytes())
    if receipt["build_sha256"] != BUILD or receipt["scope"] != "engineering" or not receipt["formation_authenticated"]:
        raise ValueError(f"Unqualified continuous receipt: {folder}")
    if receipt["verified_accounts"] != len(receipt["accounts"]):
        raise ValueError(f"Incomplete account matrix: {folder}")
    accounts = {}
    refs = []
    for account in receipt["accounts"]:
        tables, summary = read_account(receipt, account, readback)
        key = account["role"], account["scenario"]
        accounts[key] = {"tables": tables, "summary": summary, "account": account}
        refs.append({"role": account["role"], "scenario": account["scenario"], "cohort": account["cohort"],
                     "computation_id": account["computation_id"], "run_id": receipt["run_id"],
                     "artifact_sha256": receipt["artifact"]["sha256"], "artifact_bytes": receipt["artifact"]["bytes"],
                     "scope": receipt["scope"], "formation_authenticated": receipt["formation_authenticated"],
                     "tables": [{key: item[key] for key in ("name", "sha256", "bytes")} for item in account["tables"]]})
    expected = 10 if any(role == "no_switch" for role, _ in accounts) else 9
    if len(accounts) != expected:
        raise ValueError(f"Unexpected account matrix size in {folder}: {len(accounts)}")
    return receipt, accounts, refs


def account_metrics(accounts, role, scenario):
    return accounts[role, scenario]["summary"]


def daily_returns(accounts, role, scenario):
    frame = accounts[role, scenario]["tables"]["daily_equity"].sort_values("trade_date")
    return pd.Series(frame.daily_return.to_numpy(dtype=float), index=pd.DatetimeIndex(frame.trade_date), name=role)


def c1_for(accounts, baseline_role):
    candidate = daily_returns(accounts, "candidate", "normal")
    placebo = daily_returns(accounts, baseline_role, "normal")
    receipt = accounts["candidate", "normal"]["tables"]["candidate-formation_receipt"]
    formation = receipt.loc[receipt.risk_ready, "formation_date"]
    effective = candidate.index.get_indexer(pd.DatetimeIndex(formation)) + 1
    valid = effective < len(candidate)
    triggers = pd.Series(False, index=candidate.index)
    triggers.iloc[effective[valid]] = True
    result = c1_trigger_census(candidate, placebo, triggers=triggers)
    result.update(status=result["status"], active_formations=int(triggers.sum()), formation_days=len(receipt),
                  state_changes=int(triggers.ne(triggers.shift()).sum() - 1), clauses={"formation": result["status"]},
                  jitter_economic_results="unobserved", full_book_event_replay="unobserved")
    return result


def c9_for(accounts):
    summary = account_metrics(accounts, "candidate", "normal")
    return {"status": "observed", "wealth": {"cash_error_cny": summary["max_cash_error_cny"],
            "receivable_error_cny": summary["max_receivable_error_cny"], "nav_error_cny": summary["max_nav_error_cny"]},
            "fire_schedule_checked": False}


def diagnostics(accounts, historical_search_count):
    candidate = daily_returns(accounts, "candidate", "normal")
    base = daily_returns(accounts, "base", "normal")
    cost_pair = {"candidate": account_metrics(accounts, "candidate", "cost"),
                 "control": account_metrics(accounts, "base", "cost")}
    delay_pair = {"candidate": account_metrics(accounts, "candidate", "delay"),
                  "control": account_metrics(accounts, "base", "delay")}
    c3 = c3_margin_and_stress(candidate, base, cost_2x=cost_pair, delay_1d=delay_pair)
    placebo_role = "no_switch" if ("no_switch", "normal") in accounts else "parent"
    placebo = daily_returns(accounts, placebo_role, "normal")
    c4 = c4_placebo_comparison(metrics(candidate), {placebo_role: metrics(placebo)})
    c8 = c8_equal_exposure_derisk(placebo, candidate,
                                  account_metrics(accounts, "candidate", "normal")["mean_gross"],
                                  account_metrics(accounts, placebo_role, "normal")["mean_gross"])
    flags = {
        "C1": c1_for(accounts, placebo_role),
        "C2": {**account_metrics(accounts, "candidate", "normal")["C2"], "status": "observed"},
        "C3": c3,
        "C4": c4,
        "C5": {"status": "unobserved", "historical_search_count": historical_search_count,
               "full_window_dsr_pbo_spa": "unobserved"},
        "C6": {"status": "unobserved", "patch_depth": None},
        "C7": {"status": "unobserved", "paired_count": 0},
        "C8": c8,
        "C9": c9_for(accounts),
        "C10": {"status": "observed", "common_market_ref": "continuous-r107-market", "roles_and_scenarios": len(accounts)},
    }
    return {"start": START, "end": END, "sessions": SESSIONS, "full_window": True, "flags": flags}


def source_metrics(path):
    frame = pd.read_parquet(path)
    frame["trade_date"] = pd.to_datetime(frame["trade_date"])
    frame = frame.sort_values("trade_date")
    returns = pd.Series(frame.daily_return.to_numpy(dtype=float), index=frame.trade_date)
    return metrics(returns), returns


def live_sources():
    manifest = json.loads(MANIFEST.read_bytes())
    archive_root = Path(__import__("os").environ["BT_ARCHIVE_ROOT"])
    result = {}
    for key, label in LIVE_NAMES.items():
        entry = manifest["accounts"][LIVE_MANIFEST_KEYS[key]][0]
        path = archive_root / entry["path"]
        if not path.is_file():
            result[key] = {"status": "unavailable", "label": label,
                           "reason": "registered daily-equity object is not readable from the archive"}
            continue
        values, returns = source_metrics(path)
        result[key] = {"status": "observed", "label": label, "entry": entry, "metrics": values,
                       "returns": returns}
    return result


def comparison(label, kind, candidate_metrics, control_metrics, candidate_role, control_role,
               source=None, c3=None, start=START, end=END, sessions=SESSIONS):
    scenarios = []
    for scenario in ("normal", "cost", "delay"):
        candidate = candidate_metrics.get(scenario)
        control = control_metrics.get(scenario)
        row = {"id": scenario, "label": SCENARIO_LABELS[scenario],
               "status": "observed" if candidate is not None and control is not None else "unobserved",
               "candidate": {"metrics": candidate, "account_role": candidate_role} if candidate is not None else None,
               "control": {"metrics": control, "account_role": control_role} if control is not None else None}
        scenarios.append(row)
    return {"id": label, "label": label, "kind": kind, "start": start, "end": end,
            "sessions": sessions, "full_window": end == END and sessions == SESSIONS,
            "qualified": None, "summary": "已观测共同区间比较。" if kind != "live" else "当前实盘参考共同区间比较。",
            "scenarios": scenarios, "c3": c3 or {}, "source": source}


def build_projection(store, review, review_ref, live):
    finalists = []
    for batch, trial_ids in CAMPAIGNS.items():
        parent_id = PARENTS[batch]
        for trial_id in trial_ids:
            record = review["candidates"][trial_id]
            receipt = record["receipt"]
            accounts = record["accounts"]
            candidate_by_scenario = {scenario: account_metrics(accounts, "candidate", scenario) for scenario in ("normal", "cost", "delay")}
            base_by_scenario = {scenario: account_metrics(accounts, "base", scenario) for scenario in ("normal", "cost", "delay")}
            parent_by_scenario = {scenario: account_metrics(accounts, "parent", scenario) for scenario in ("normal", "cost", "delay")}
            diagnostics_row = record["diagnostics"]
            research_c3 = diagnostics_row["flags"]["C3"]
            research_decision = nomination_decision_v2(candidate_by_scenario["normal"], base_by_scenario["normal"],
                                                       noise_margin=research_c3["bootstrap_se"],
                                                       stress_checks=research_c3["stress_checks"],
                                                       formation_authenticated=True, diagnostics_2020=diagnostics_row)
            comparisons = [comparison("research_base", "research_base", candidate_by_scenario, base_by_scenario,
                                      "candidate", "base", c3=research_c3),
                           comparison("parent", "parent", candidate_by_scenario, parent_by_scenario,
                                      "candidate", "parent", c3={})]
            account_ref_map = {(row["role"], row["scenario"]): row for row in record["account_refs"]}
            for comp in comparisons:
                for scenario in comp["scenarios"]:
                    for side_name in ("candidate", "control"):
                        side = scenario.get(side_name)
                        if not side:
                            continue
                        account_ref = account_ref_map.get((side["account_role"], scenario["id"]))
                        if account_ref:
                            side["receipt"] = {"run_id": account_ref["run_id"],
                                                "artifact_sha256": account_ref["artifact_sha256"]}
            comparisons[0]["qualified"] = research_decision["qualified"]
            comparisons[0]["reason_codes"] = research_decision["reasons"]
            comparisons[0]["summary"] = ";".join(research_decision["reasons"]) or "通过研究 Base 共同区间比较。"
            parent_match = nomination_decision(candidate_by_scenario["normal"], parent_by_scenario["normal"])
            comparisons[1]["qualified"] = parent_match
            comparisons[1]["summary"] = "通过普通执行父策略比较。" if parent_match else "未通过普通执行父策略比较。"
            for key, source in live.items():
                if source["status"] != "observed":
                    comparisons.append({"id": key, "label": source["label"], "kind": "live", "start": START,
                                        "end": None, "sessions": 0, "full_window": False, "qualified": False,
                                        "summary": source["reason"], "scenarios": [{"id": scenario,
                                        "label": SCENARIO_LABELS[scenario], "status": "unobserved", "candidate": None,
                                        "control": None} for scenario in SCENARIO_LABELS], "c3": {}, "source": source})
                    continue
                common_end = min(pd.Timestamp(END), source["returns"].index[-1])
                common = daily_returns(accounts, "candidate", "normal")
                common = common.loc[common.index <= common_end]
                incumbent = source["returns"].loc[source["returns"].index <= common_end]
                common_index = common.index.intersection(incumbent.index)
                common = common.loc[common_index]
                incumbent = incumbent.loc[common_index]
                left = metrics(common)
                right = metrics(incumbent)
                diagnostics_live = dict(diagnostics_row, end=str(common_index[-1].date()), sessions=len(common_index),
                                        full_window=False)
                decision = nomination_decision_v2(left, right, formation_authenticated=True,
                                                  diagnostics_2020=diagnostics_live)
                comparisons.append(comparison(key, "live", {"normal": left}, {"normal": right},
                                              "candidate", "live", source={k: v for k, v in source["entry"].items()
                                              if k not in ("returns",)}, start=str(common_index[0].date()),
                                              end=str(common_index[-1].date()), sessions=len(common_index)))
                comparisons[-1]["qualified"] = decision["qualified"]
                comparisons[-1]["reason_codes"] = decision["reasons"]
                comparisons[-1]["summary"] = ";".join(decision["reasons"]) or "通过共同区间性能比较。"
            live_current = next((item for item in comparisons if item["id"] == "aer255_central"), None)
            live_reasons = [] if live_current is None else live_current.get("reason_codes", [])
            nomination_qualified = research_decision["qualified"] and live_current is not None and live_current["qualified"] is True
            nomination_reasons = list(dict.fromkeys(research_decision["reasons"] + live_reasons))
            account_refs = record["account_refs"]
            nomination = {
                "status": "ineligible" if not nomination_qualified else "observed",
                "qualified": nomination_qualified,
                "title": "2020 起连续账户点名复核",
                "summary": ";".join(nomination_reasons) or "研究 Base 与当前实盘共同区间比较通过；不代表生产切换。",
                "start": START, "end": END, "sessions": SESSIONS, "initial_cash": 50000,
                "exposure_class": "contaminated_retest", "source": {
                    "run_id": receipt["run_id"], "artifact_sha256": receipt["artifact"]["sha256"],
                    "environment": receipt["scope"], "formation_authenticated": receipt["formation_authenticated"],
                    "review_sha256": review_ref["sha256"], "review_bytes": review_ref["bytes"]},
                "scenarios": [{"id": scenario, "label": SCENARIO_LABELS[scenario],
                               "candidate": {"account_role": "candidate", "receipt": {"run_id": receipt["run_id"],
                               "artifact_sha256": receipt["artifact"]["sha256"]}, "metrics": candidate_by_scenario[scenario]},
                               "metrics": candidate_by_scenario[scenario]} for scenario in ("normal", "cost", "delay")],
                "comparisons": comparisons,
                "health_checks": health_checks(diagnostics_row["flags"]),
                "limitations": ["连续窗口为已暴露历史复测；不产生样本外确认。",
                                "实盘参考的共同区间短于目标窗口，缺失或未匹配压力情景保持未观测。",
                                "生产开盘可交易性、市场来源认证和生产采用不由本回测认证。"],
                "account_refs": account_refs,
            }
            finalists.append({"batch_id": batch, "trial_id": trial_id, "definition_sha256": record["definition_sha256"],
                              "nomination": nomination, "diagnostics": diagnostics_row,
                              "account_refs": account_refs, "parent_trial_id": parent_id,
                              "source_identity": record.get("source_identity")})
    return {"schema": "qr-r107-nomination-projection-v1", "campaign_ids": list(CAMPAIGNS),
            "freeze_ref": review["freeze_ref"], "finalists": finalists,
            "source_review": review_ref, "live_manifest": ref(MANIFEST),
            "build_sha256": BUILD}


def main(*, amend_existing=False):
    release = daily_release()
    settings = json.loads((release / "installation.json").read_bytes())
    store = store_for(settings)
    if amend_existing:
        correct_existing_delivery(store)
        return
    review = {"schema": "r107-abc-continuous-review-v2", "freeze_ref": None, "candidates": {}}
    prepared = json.loads((SCRATCH / "prepared.json").read_bytes())
    review["freeze_ref"] = prepared["freeze_ref"]
    audits = {batch: Ledger(store).audit(batch) for batch in ORIGINAL_CAMPAIGNS}
    readback = FrozenReadback(lambda ref: ref['path'])
    for item in prepared["prepared"]:
        folder = Path(item["folder"])
        receipt, accounts, refs = receipt_record(folder, readback)
        parts = item["order_trial"].split("-")
        batch = "r107a-aer17-selection" if parts[0] == "r107a" else "r107b-aer17-entry-exit"
        trial_id = next(tid for tid in CAMPAIGNS[batch] if tid.startswith(parts[1]))
        original_trial = next(row for row in audits[batch]["trials"] if row["id"] == trial_id)
        review["candidates"][trial_id] = {
            "batch_id": batch, "trial_id": trial_id, "definition_sha256": original_trial["definition"],
            "continuous_definition_sha256": receipt["verified_plan"]["definition_sha256"],
            "receipt": receipt, "accounts": accounts, "account_refs": refs,
            "diagnostics": diagnostics(accounts, C5_LOWER_BOUND), "folder": str(folder),
        }
    c_prepared = json.loads((SCRATCH / "c-prepared.json").read_bytes())
    for item in c_prepared["prepared"]:
        folder = Path(item["folder"])
        receipt, accounts, refs = receipt_record(folder, readback)
        strategy = json.loads((folder / "strategy.json").read_bytes())
        source_record = strategy["source_record"]
        parts = item["trial_id"].split("-")
        trial_id = parts[1] + "-" + parts[2]
        if trial_id not in C_DEFINITION_SHAS:
            raise ValueError(f"Unknown R107-C candidate identity: {item['trial_id']}")
        review["candidates"][trial_id] = {
            "batch_id": "r107c-allocation-close-only",
            "trial_id": trial_id,
            "definition_sha256": C_DEFINITION_SHAS[trial_id],
            "continuous_definition_sha256": receipt["verified_plan"]["definition_sha256"],
            "receipt": receipt,
            "accounts": accounts,
            "account_refs": refs,
            "diagnostics": diagnostics(accounts, C5_LOWER_BOUND),
            "folder": str(folder),
            "source_identity": {
                "o2_candidate_id": trial_id,
                "o2_definition_sha256": C_DEFINITION_SHAS[trial_id],
                "parent_definition_sha256": strategy["parent_definition_sha256"],
                "base_policy": strategy["base_policy"],
                "construction": strategy["construction"],
                "signal_origin": strategy["signal_origin"],
                "account_window": strategy["account_window"],
                "locked_v1_candidate_target_sha256": source_record["locked_v1_candidate_target_sha256"],
                "locked_v1_parent_target_sha256": source_record["locked_v1_parent_target_sha256"],
                "locked_v1_base_target_sha256": source_record["locked_v1_base_target_sha256"],
                "target_reconstruction": source_record["target_reconstruction"],
                "source_files": c_prepared["source_files"],
                "handoff_refs": {
                    "o2_handoff": source_record["o2_handoff"],
                    "o2_amendment": source_record["o2_amendment"],
                    "close_only_target_reference": source_record["close_only_target_reference"],
                },
                "v1_target_prefix_exact": True,
            },
        }
    public_review = {"schema": review["schema"], "freeze_ref": review["freeze_ref"],
                     "correction": {"c5": C5_CORRECTION, "root_readback": ROOT_READBACK_REF},
                     "candidates": {
        trial_id: {key: value for key, value in record.items() if key != "accounts"}
        | {"account_summaries": {f"{role}:{scenario}": account["summary"]
                                 for (role, scenario), account in record["accounts"].items()}}
        for trial_id, record in review["candidates"].items()
    }}
    review_path = REPORT / "continuous-review-v2.json"
    review_raw = write_versioned_json(review_path, public_review)
    review_cas = archive_approved_bytes(store, review_raw)
    if store.resolve(review_cas["sha256"]).read_bytes() != review_raw:
        raise ValueError("Continuous review CAS readback differs")
    live = live_sources()
    projection = build_projection(store, review, review_cas, live)
    projection["projection_version"] = "r107-abc-continuous-review-v2"
    projection["correction"] = public_review["correction"]
    projection_path = REPORT / "website-projection-v2.json"
    projection_raw = write_versioned_json(projection_path, projection)
    projection_cas = archive_approved_bytes(store, projection_raw)
    if store.resolve(projection_cas["sha256"]).read_bytes() != projection_raw:
        raise ValueError("Website projection CAS readback differs")
    write_json(REPORT / "continuous-review-v2-ref.json", review_cas)
    write_json(REPORT / "website-projection-v2-ref.json", projection_cas)
    write_json(REPORT / "website-projection-ref.json", projection_cas)
    human_report = render_human_review(projection, review_cas, projection_cas)
    (REPORT / "continuous-review-v2.md").write_text(human_report, encoding="utf-8", newline="\n")
    print(json.dumps({"review": review_cas, "projection": projection_cas, "finalists": len(projection["finalists"]),
                      "live": {key: value["status"] for key, value in live.items()},
                      "ledger_accounts": sum(len(item["account_refs"]) for item in projection["finalists"])}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    repository_root = REPOSITORY_ROOT
    parser.add_argument("--root", type=Path, default=repository_root,
                        help="repository root; defaults to the root containing this script")
    parser.add_argument("--scratch-dir", type=Path,
                        default=repository_root / "reports/blind-oracle-r107-20261211/scratch/continuous-accounts")
    parser.add_argument("--report-dir", type=Path,
                        default=repository_root / "reports/blind-oracle-r107-20261211/validation")
    parser.add_argument("--amend-existing", action="store_true",
                        help="derive corrected v2 files from existing JSON without reading account tables")
    options = parser.parse_args()
    configure_paths(options.root, options.scratch_dir, options.report_dir)
    main(amend_existing=options.amend_existing)
