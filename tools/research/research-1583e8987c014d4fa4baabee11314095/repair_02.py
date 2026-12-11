"""Explicit post-account implementation repair: ten-year initial holding claim only."""
from copy import deepcopy
from pathlib import Path
import json
import sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
OLD='AER235-DURATION_COST_HURDLE-DEVELOPMENT';NEW=OLD+'-REPAIR1';ref=session.reference
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
s=l.status()['state'];old=s['trials'][OLD]
assert s['mode']=='paused' and s['lease'] is None
assert old['status']=='blocked' and old['outcome']['status']=='infrastructure_failure'
assert not old['reflection']['pending']
old_code=CODE/'provider.py';new_code=CODE/'provider_duration_holding.py'
source=old_code.read_text(encoding='utf-8')
a="'information': {BOND5: 'new_trade', BOND10: 'new_trade'},"
b="'information': {BOND5: 'new_trade', BOND10: 'holding'},"
assert source.count(a)==1
if new_code.exists():
    assert new_code.read_text(encoding='utf-8')==source.replace(a,b)
else:
    new_code.write_text(source.replace(a,b),encoding='utf-8',newline='\n')
assert new_code.read_text(encoding='utf-8').replace(b,a)==source
folder=ART/'candidates/AER235-02-R1';report=REPORT/'candidates/AER235-02-R1'
folder.mkdir(parents=True,exist_ok=True);report.mkdir(parents=True,exist_ok=True)
text='''# AER235-02 关联实施声明修订

原试验在四个原生账户已产生后阻断，属已暴露样本后的修订，绝不称收益前冻结或第六个不同机制。原候选持有十年债103个新规则日，却无新规则买入；2022-03-09仅一次由十年债切到五年债，此后未回切。原provider与已注册计划、四个账户及受阻经济复盘保持原样。

新provider只把候选十年债的参与核验由new_trade改为holding，五年债仍须new_trade；旧频繁父和经济分配公式、63日回撤、双边约40bps门槛、44资产Base风险下封顶、609日/5万元/T+1和T+2原生费用、所有资格门均不改。holding仅声明真实正持仓，不能证明双向轮动或未触发的反向切换。修订后仍需对两角色三情景全账作经济复盘，并与旧失败分开留痕；旧比较不被覆盖。
'''
(report/'plan.md').write_text(text,encoding='utf-8',newline='\n')
providers=read_json(ART/'candidates/AER235-02/providers-final.json')
providers['information']['entrypoint']=ref(new_code)
plan=deepcopy(read_json(ART/'candidates/AER235-02/registered-plan.json'))
plan['trial_id']=NEW;plan['repair_of']=OLD
plan['repair_reason']='Original candidate 511260 was initial carried holding: 103 new-rule holding days but zero new-rule buys; only once switched to 511010. Fix implementation participation declaration after four original accounts, not economics or strategy targets.'
plan['repair_refs']=[ref(REPORT/'candidates/AER235-02/review-initial-failure.md'),
                     ref(REPORT/'candidates/AER235-02/economic-review-initial-failure.json'),
                     ref(REPORT/'candidates/AER235-02/partial-order-count-errata.md'),ref(old_code)]
plan['candidate']=providers['information'];plan['controls']={'matched':providers['matched']}
plan['data_refs'] += [ref(report/'plan.md'),ref(new_code),*plan['repair_refs']]
plan['diagnostic_code_ref']=ref(Path(__file__))
write_json(folder/'plan-input.json',plan);write_json(folder/'providers-final.json',providers)
write_json(ART/'repair-02-record.json',{'repair_of':OLD,'trial_id':NEW,'old_provider':ref(old_code),
    'new_provider':ref(new_code),'only_code_change':{'from':a,'to':b},'plan':ref(folder/'plan-input.json'),
    'economic_definition_changed':False,'post_original_account_exposure':True,'original_accounts_preserved':4,
    'switch_direction':'511260 -> 511010 once; no observed reverse switch'})
l.decide({'mode':'focused','direction_id':plan['direction_id'],
          'reason':'Resume this direction for an evidence-linked post-account participation-declaration repair; original blocked trial and four accounts remain.',
          'next_action':'Complete corrected claim using unchanged economic targets in all nine native roles, then separately review both attempts.'})
l.plan(plan)
write_json(folder/'registered-plan.json',plan)
print(json.dumps({'repair':NEW,'old_status':old['status'],'provider_only_change':True,
                  'post_account_exposure':True},ensure_ascii=False))
