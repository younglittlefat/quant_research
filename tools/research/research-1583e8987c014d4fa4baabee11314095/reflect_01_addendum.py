"""Append specific economic learning while preserving original central review."""
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN/'candidates/AER235-01'
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
TID='AER235-RANGE_DIVIDEND_SUBSTITUTION-DEVELOPMENT'
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
old=l.status()['state']['trials'][TID]['reflection'];data=read_json(REPORT/'decision-addendum.json')
ref=session.reference(REPORT/'decision-addendum.md')
assert old and not old.get('pending')
explanation=('现金父新规则现金均重68.012%对候选67.538%，红利仅1.059%；候选普通成交156对75、费用1589.83对1066.32元，红利新规则净贡献-1140.61元。'
 '三情景均弱于现金父，故红利承接未解决闲置现金并增加成本；不能由此断言现金或红利的普遍优劣，风险封顶和同期市场仍混淆。')
refs=old.get('learning_refs',[])+[ref,session.reference(REPORT/'decision-addendum.json'),
    session.reference(ART/'parent-target-replay-audit.json')]
l.reflect({**old,'trial_id':TID,'observed':explanation,'explanation':explanation,
 'memory_application':old['memory_application']+' Addendum: '+explanation,
 'next_action':'Preserve failed 01; reopen only with independent prespecified same-formula, actual red fills/cash change, fixed-red and cash-parent/base comparisons plus original gates.',
 'failure_boundary':'This 5万元 capped-lot implementation did not substantially reduce cash; red PnL and extra fees do not identify universal cash-vs-dividend causal return.',
 'learning_refs':refs})
p=session.task_progress(l);write_json(ART/'progress.json',p)
print(json.dumps({k:p[k] for k in ('N','M','R','ready')},ensure_ascii=False))
