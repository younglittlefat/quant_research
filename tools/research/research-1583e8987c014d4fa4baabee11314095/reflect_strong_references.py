"""Append simple-carrier opportunity-cost audit to central reflections."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
h=read_json(ART/'historical-strong-references.json')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
refs=[session.reference(ART/'historical-strong-references.json'),session.reference(REPORT/'historical-strong-references.md'),
      *h['source_refs'].values()]
for item,tid,statement in (
 ('AER235-01','AER235-RANGE_DIVIDEND_SUBSTITUTION-DEVELOPMENT',
  '同轮固定全红利强参照下普通/20bps/T+2再落后3.965/5.169/2.697pp；红利替代现金仅降0.474pp现金且额外费用与红利负贡献，不能把旧现金机会成本变成收益优势。'),
 ('AER235-02-R2','AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR2',
  '相对频繁父正差不能忽略固定十年债：同cohort历史原文全十年债2.912/2.437/3.248%年化，本迟滞规则1.778/1.192/2.135%，仍落后1.134/1.245/1.113pp；仅单向一次切换，不能识别双向迟滞增量。')):
 old=l.status()['state']['trials'][tid]['reflection']
 assert old and not old.get('pending')
 l.reflect({**old,'trial_id':tid,'observed':old['observed']+' '+statement,
   'explanation':old['explanation']+' '+statement,
   'memory_application':old['memory_application']+' Strong-reference audit: '+statement,
   'next_action':'Preserve exposed-window result; only independent prespecified same-formula comparison including simple fixed carrier, actual fills and original gates can reopen.',
   'failure_boundary':old['failure_boundary']+' Historical fixed-carrier numbers are descriptive cross-run reference, not a newly registered role in this trial.',
   'learning_refs':old.get('learning_refs',[])+refs})
p=session.task_progress(l);write_json(ART/'progress.json',p)
print(json.dumps({k:p[k] for k in ('N','M','R','ready')},ensure_ascii=False))
