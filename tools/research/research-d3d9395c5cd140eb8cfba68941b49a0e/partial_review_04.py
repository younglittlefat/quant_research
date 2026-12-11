"""Register a six-field partial economic review for the frozen AER243-04 failure."""
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN / "candidates/AER243-04"
FOLDER = ART / "candidates/AER243-04"
CODE = ROOT / "tools/research" / RUN
TID = "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT"
summary = read_json(REPORT / "partial-native-summary.json")
rows = {r["role"]: r for r in summary["rows"]}
assert len(rows) == 7 and summary["trial_status"] == "blocked"
assert all(rows["information:" + v]["participation"]["status"] == "passed" for v in ("normal", "cost", "delay"))
failed = rows["matched:normal"]["participation"]["required_instruments"]
assert failed["511010.SH"]["passed"] and not failed["511260.SH"]["passed"]
assert failed["511260.SH"]["holding_days"] == 545 and failed["511260.SH"]["new_signal_buys"] == 0

analysis = {
    "hypothesis": (
        "事前假设是股市20日受损对应十年国债保险需求，平稳时偏五年；候选70/30与30/70按同一Base总目标切换，"
        "必要控制固定五年/十年各半。原provider及计划在任何账户收益前冻结，本失败不改变经济公式。"
    ),
    "pnl_drivers": (
        "已保存候选普通/成本/T+2及真实Base三情景完整账户；固定各半仅普通一条，且其十年债实施声明失败。"
        "候选普通年化1.029%，Base普通0.624%；固定各半普通账户年化1.986%只能作为异常诊断，"
        "不能被当作合格的三情景必要控制比较，亦不能由候选胜Base普通推断冲击状态的增量。"
    ),
    "risk_and_regimes": (
        "候选普通波动1.702%、回撤-3.149%，Base为6.698%/-12.301%；"
        "候选成本-1.262%年化，T+2为1.709%。低风险主要与债券载体及较高现金有关，"
        "缺必要控制成本/T+2，无法判定状态切换优于固定债组合，也无正式功效结论。"
    ),
    "cost_and_exposure": (
        "候选普通68笔、费用1182.73元、现金均重23.569%；固定各半普通9笔、费用238.49元、"
        "现金26.027%。候选五年与十年普通新规则各实持545日，分别真实新买30次；"
        "失败的固定各半对照两债各实持545日，五年新买1次、十年新买0次。"
        "holding证明持仓，不可补造十年债new_trade。"
    ),
    "controls_and_qualification": (
        "原冻结comparison/trial仅保存7条609日路径：Base三情景、动态候选三情景、失败的固定对照普通路径。"
        "原计划要求固定对照十年债new_trade，但账户为545日持续持有且新规则段无买入；"
        "原生检查按声明正确阻断。必要固定对照成本/T+2未产生，九路径比较、原事件/功效/收益风险门均未完成；"
        "原trial为blocked/infrastructure_failure，不能计作五项完整候选。"
    ),
    "decision": (
        "这是静态对照参与语义错误，不是因收益方向删选：冻结时把不必换仓的固定十年债写成new_trade；"
        "动态候选五年/十年在普通、成本、延迟三情景各有真实新买及持有，必须继续保留其new_trade要求。"
        "只允许另建关联修订版本，把matched十年债改holding，其余provider、经济目标、原计划、"
        "七账户、失败记录和资格门保留；修订发生在账户暴露后，不称新独立假设或收益前冻结。"
        "修复后仍需同cohort九账户、独立强参照与三情景经济复盘。未来独立重开还须首发PIT、"
        "开盘容量、多次可成交状态切换与原事件/功效/收益风险门。"
    ),
}
write_json(REPORT / "analysis-initial-failure.json", analysis)
fmt = lambda x: f"{x * 100:.3f}%"
lines = [
    "# AER243-04 原冻结尝试：部分原生账户经济复盘", "",
    "此复盘绑定原失败 trial 与七条原生路径。修复若完成须另名、另目录；不能改写本次注册计划及原账户。", "",
    "|已有账户|年化收益|累计收益|年化波动|最大回撤|费用CNY|现金均重|成交笔数|",
    "|---|---:|---:|---:|---:|---:|---:|---:|",
]
for r in summary["rows"]:
    m = r["metrics"]
    lines.append(
        f"|{r['role']}|{fmt(m['annual_return'])}|{fmt(m['total_return'])}|"
        f"{fmt(m['annual_volatility'])}|{fmt(m['max_drawdown'])}|"
        f"{r['fees_cny']:.2f}|{fmt(r['mean_cash_weight'])}|{r['filled_orders']}|"
    )
lines += ["", "固定对照普通实施核验：511010 五年债新买1次、持有545日；"
          "511260 十年债新买0次、持有545日。动态候选普通两债各新买30次、各持有545日；"
          "成本两债各新买30次，T+2五年30次/十年36次。原失败不能被候选正常实施掩盖。"]
for label, key in (
    ("假设与历史判断", "hypothesis"), ("盈亏来源", "pnl_drivers"),
    ("风险与阶段", "risk_and_regimes"), ("费用与暴露", "cost_and_exposure"),
    ("控制、参与和资格", "controls_and_qualification"), ("研究决策", "decision"),
):
    lines += ["", label + "：" + analysis[key]]
(REPORT / "review-initial-failure.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
with session.session_scope(ledger) as timer, timer.stage("partial_economic_review"):
    refs = [
        session.reference(REPORT / "partial-native-summary.json"),
        session.reference(FOLDER / "registered-plan.json"),
        session.reference(FOLDER / "providers-final.json"),
        session.reference(FOLDER / "target-probe.json"),
        session.reference(REPORT / "plan.md"),
        session.reference(CODE / "provider.py"),
        *[r["manifest_ref"] for r in summary["rows"]],
    ]
    economic_ref = session.economic_review(
        ledger, trial_id=TID, report_ref=session.reference(REPORT / "review-initial-failure.md"),
        analysis=analysis, evidence_refs=refs, output=REPORT / "economic-review-initial-failure.json",
    )
    session.record_delivery(
        ledger, item_id="AER243-04-initial-failure-review", trial_id=TID,
        classification="new", status="blocked",
        result_ref=session.reference(REPORT / "partial-native-summary.json"),
        economic_review_ref=economic_ref,
    )
    ledger.reflect({
        "trial_id": TID,
        "observed": analysis["controls_and_qualification"],
        "explanation": analysis["decision"],
        "next_action": "Use only a linked implementation-declaration repair for matched 511260 holding; preserve the original failed trial.",
        "memory_application": "AER236-05 fixed ten-year is only a strong old reference; current fixed-half matched account carries 511260 without a new-rule buy.",
        "failure_boundary": "Seven partial paths, no complete matched normal/cost/delay qualification; dynamic candidate declaration remains new_trade.",
        "learning_refs": [
            economic_ref, session.reference(REPORT / "review-initial-failure.md"),
            session.reference(REPORT / "partial-native-summary.json"),
        ],
    })
    progress = session.task_progress(ledger)
    write_json(ART / "progress.json", progress)
print(json.dumps({
    "partial_paths": 7, "N": progress["N"], "M": progress["M"], "R": progress["R"],
}, ensure_ascii=False))
