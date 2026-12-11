"""Preserve post-review AER243-04 historical near-neighbor correction."""
from pathlib import Path
import json
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
OLD = ROOT / "reports/research-d0cdf2d5405b44b0bc19731a2ddba6c7/candidates/AER228-04/plan.md"
sha = file_hash(OLD)
resolved = CentralStore().resolve(sha)
assert file_hash(resolved) == sha
dest = ART / "restored-originals/AER228-04/plan.md"
dest.parent.mkdir(parents=True, exist_ok=True)
if dest.exists():
    assert file_hash(dest) == sha
else:
    shutil.copyfile(resolved, dest)
assert file_hash(dest) == sha
text = (
    "# AER243-04 历史近邻更正（事后发现）\n\n"
    "原AER243-04及关联R1的收益前计划把股票20日受损触发的国债久期分配称独立探索，"
    "历史应用列AER236-05债内趋势和AER240-03债内逆方差，却遗漏AER228-04。"
    "本次在04原失败与R1九账户暴露、复盘后做补充，绝不倒称事前已知或修改原计划。\n\n"
    "AER228-04的原始计划已用159919近20日复利收益<0来在五年511010与十年511260之间"
    "做100/0切换，并以固定十年债为必要控制；当前04用**相同状态**，却将久期份额设为"
    "70/30和30/70、必要控制改为固定各半。因此04是旧股损久期家族的相邻配置/控制变体，"
    "不能仅因混合比例与固定对照不同就称完全独立的经济问题。原04七路径失败及R1九路径"
    "修复仍各自保留原身份和原账户；该更正不改变其收益、费用、资格或科学门。\n\n"
    "R1对固定各半三情景净年化差均负；旧AER228-04与本次不是同一控制且样本暴露，"
    "其旧结论不得充当04的直接父增量估计。今后若重开本家族，须同时比较同状态旧全切、"
    "新混合、固定十年、固定两债各半与真实Base，并以独立首发/成交证据及原门判定。\n"
)
path = REPORT / "candidates/AER243-04/history-correction.md"
assert not path.exists()
path.write_text(text, encoding="utf-8")
write_json(ART / "history-04-correction.json", {
    "post_exposure": True, "old_item": "AER228-04",
    "old_plan_ref": session.reference(dest),
    "current_original_trial": "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT",
    "current_repair_trial": "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT-REPAIR1",
    "same_signal": "159919 20-session compounded return <0",
    "different_action": "old 100/0 tenor switch vs current 70/30; old fixed-ten vs current fixed-half control",
    "interpretation": "Known near-neighbor mechanism family, not fully independent novelty.",
})
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
for tid in (
    "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT",
    "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT-REPAIR1",
):
    prior = ledger.status()["state"]["trials"][tid]["reflection"]
    assert prior and not prior.get("pending")
    ref = session.reference(path)
    assert ref not in prior["learning_refs"]
    correction = (
        "Post-exposure historical correction: AER228-04 already used 159919 trailing-20 loss state "
        "for 100/0 five/ten-year rotation; current 70/30 vs fixed-half is a near-neighbor, not wholly "
        "independent mechanism. Original plan/classification and native evidence remain frozen."
    )
    ledger.reflect({
        **prior,
        "trial_id": tid,
        "observed": prior["observed"] + " " + correction,
        "explanation": prior["explanation"] + " " + correction,
        "memory_application": prior["memory_application"] + " " + correction,
        "failure_boundary": prior["failure_boundary"] + " Historical novelty claim superseded by history-correction.md.",
        "learning_refs": prior["learning_refs"] + [ref, session.reference(dest)],
    })
progress = session.task_progress(ledger)
write_json(ART / "progress.json", progress)
print(json.dumps({"old_plan_sha256": sha, "N": progress["N"], "M": progress["M"], "R": progress["R"]}, ensure_ascii=False))
