"""Register a linked post-exposure participation repair for AER243-04."""
from copy import deepcopy
from pathlib import Path
import json

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-d3d9395c5cd140eb8cfba68941b49a0e"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
CODE = ROOT / "tools/research" / RUN
OLD = "AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT"
NEW = OLD + "-REPAIR1"
ref = session.reference
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
state = ledger.status()["state"]
old_trial = state["trials"][OLD]
assert state["mode"] == "paused" and state["lease"] is None
assert old_trial["status"] == "blocked" and old_trial["outcome"]["status"] == "infrastructure_failure"
assert not old_trial["reflection"]["pending"]
old_code = CODE / "provider.py"
new_code = CODE / "provider_shock_matched_holding.py"
source = old_code.read_text(encoding="utf-8")
before = """    'equity_shock_duration': {
        'information': {FIVE: 'new_trade', TEN: 'new_trade'},
        'matched': {FIVE: 'new_trade', TEN: 'new_trade'}},"""
after = """    'equity_shock_duration': {
        'information': {FIVE: 'new_trade', TEN: 'new_trade'},
        'matched': {FIVE: 'new_trade', TEN: 'holding'}},"""
assert source.count(before) == 1
assert not new_code.exists()
new_code.write_text(source.replace(before, after), encoding="utf-8")
assert new_code.read_text(encoding="utf-8").replace(after, before) == source

folder = ART / "candidates/AER243-04-R1"
report = REPORT / "candidates/AER243-04-R1"
out = folder / "evaluation"
assert not folder.exists() and not report.exists()
folder.mkdir(parents=True)
report.mkdir(parents=True)
out.mkdir()
plan_text = (
    "# AER243-04-R1 关联实施声明修订\n\n"
    "原 AER243-04 已有七本609日账户：Base和动态候选各三情景完整，固定各半对照普通路径亦已生成，"
    "但固定十年债新规则段持有545日、0次新买，原provider误写new_trade而被实施校验阻断。"
    "原 trial、计划、provider、七份账户和六字段部分失败复盘均保留。\n\n"
    "本关联修订只把 matched 固定两债各半中的十年债511260从new_trade改成holding，"
    "五年仍为new_trade；information动态候选五年与十年两个new_trade完全不变。"
    "两角色的股票20日受损状态、债券70/30或固定50/50经济目标、全44列63日Base风险封顶、"
    "609日/5万元/整手/三情景费用和原资格门均不变。修订在原账户收益暴露后发生，"
    "不算新的独立机制，不可声称收益前冻结，也不能以静态holding证明动态择时。\n\n"
    "修复另目录重新注册原九路径，公共身份相同的原账户应复用；无论新算或复用均按原生身份回执计数。"
    "原失败七路径仍单独归档，修复只有完整九路径和经济复盘才可报告。\n"
)
(report / "plan.md").write_text(plan_text, encoding="utf-8")
providers = deepcopy(read_json(ART / "candidates/AER243-04/providers-final.json"))
original_matched = providers["matched"]["entrypoint"]
providers["matched"]["entrypoint"] = ref(new_code)
assert providers["information"] == read_json(ART / "candidates/AER243-04/providers-final.json")["information"]
assert providers["matched"]["entrypoint"] != original_matched
original_plan = read_json(ART / "candidates/AER243-04/registered-plan.json")
plan = deepcopy(original_plan)
plan["trial_id"] = NEW
plan["repair_of"] = OLD
plan["repair_reason"] = (
    "Original matched fixed-half ten-year held 545 new-rule days but had zero new-rule buys; "
    "only matched ten-year participation changes from new_trade to holding after seven original accounts."
)
plan["repair_refs"] = [
    ref(REPORT / "candidates/AER243-04/review-initial-failure.md"),
    ref(REPORT / "candidates/AER243-04/economic-review-initial-failure.json"),
    ref(REPORT / "candidates/AER243-04/partial-fill-errata.md"),
    ref(REPORT / "candidates/AER243-04/partial-native-summary.json"),
    ref(old_code),
]
plan["candidate"] = providers["information"]
plan["controls"] = {"matched": providers["matched"]}
plan["data_refs"] += [ref(report / "plan.md"), ref(new_code), *plan["repair_refs"]]
plan["diagnostic_code_ref"] = ref(Path(__file__))
assert plan["experiment"] == original_plan["experiment"]
assert plan["required_instruments"] == original_plan["required_instruments"]
write_json(folder / "plan-input.json", plan)
write_json(folder / "providers-final.json", providers)
write_json(ART / "repair-04-record.json", {
    "trial_id": NEW, "repair_of": OLD,
    "old_provider": ref(old_code), "new_provider": ref(new_code),
    "only_code_change": {"from": before, "to": after},
    "candidate_provider_unchanged": True,
    "economic_definition_changed": False,
    "post_original_account_exposure": True,
    "original_accounts_preserved": 7,
    "plan": ref(folder / "plan-input.json"),
})
ledger.decide({
    "mode": "focused", "direction_id": plan["direction_id"],
    "reason": "Linked declaration correction for static matched ten-year holding after reviewed partial native failure.",
    "next_action": "Run corrected native nine-account comparison and economic review; retain old blocked attempt.",
})
ledger.plan(plan)
write_json(folder / "registered-plan.json", plan)
print(json.dumps({"trial_id": NEW, "repair_of": OLD, "original_accounts": 7}, ensure_ascii=False))
