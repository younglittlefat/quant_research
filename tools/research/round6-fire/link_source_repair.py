"""Explicitly link the preserved zero-account failure to its complete repair."""
from pathlib import Path
import json
from quant_research.adapters.storage import write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session

ROOT=Path(__file__).resolve().parents[3]
old=ROOT/'artifacts/round6-fire/new-research/bank_fire_cashflow/plan.json'
new=ROOT/'artifacts/round6-fire/new-research-v2/bank_fire_cashflow/plan.json'
ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
receipt=session.link_campaign_repair(ledger,old_plan_ref=session.reference(old),new_plan_ref=session.reference(new),
    failure_ref=session.reference(old.parent/'delivery-summary.json'),
    reason='修复37个缺失股票载体；保留原失败及missing-carrier-correction.json；候选经济定义、cohort、100万元及角色不变。')
write_json(ROOT/'reports/round6-fire/receipts/campaign-repair.json',receipt)
progress=session.task_progress(ledger)
write_json(ROOT/'reports/round6-fire/receipts/task-progress-after-repair.json',progress)
print(json.dumps({k:v for k,v in progress.items() if k not in ('rows','items','details')},ensure_ascii=False)[:4000])
