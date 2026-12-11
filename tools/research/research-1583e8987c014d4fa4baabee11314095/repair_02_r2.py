"""Associate a zero-account directory fix with the same duration definition."""
from copy import deepcopy
from pathlib import Path
import json,sys
ROOT=Path.cwd().resolve();RUN='research-1583e8987c014d4fa4baabee11314095'
ART=ROOT/'artifacts/research-sessions'/RUN;REPORT=ROOT/'reports'/RUN;CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
OLD='AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR1';NEW='AER235-DURATION_COST_HURDLE-DEVELOPMENT-REPAIR2';ref=session.reference
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);s=l.status()['state'];t=s['trials'][OLD]
assert s['mode']=='paused' and s['lease'] is None
assert t['status']=='blocked' and t['outcome']['status']=='infrastructure_failure' and not t['reflection']['pending']
folder=ART/'candidates/AER235-02-R2';report=REPORT/'candidates/AER235-02-R2';out=folder/'evaluation'
folder.mkdir(parents=True,exist_ok=True);report.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
text='''# AER235-02-R2 输出目录零账户修复

REPAIR1 已登记但评估目录缺失，写目标 parquet 前失败，零新增账户、零收益、零公共 comparison。此 R2 只预建并核验 evaluation 目录；候选与控制 provider、参与声明、63日回撤与双边摩擦门槛、Base同cohort、整手、费用和风险门保持与R1完全一致。R1受阻trial及原始AER235-02四账户均保留；R2不是新的研究机制，也不是收益前设计。
'''
(report/'plan.md').write_text(text,encoding='utf-8',newline='\n')
preflight=folder/'directory-preflight.json';write_json(preflight,{'writable':True,'directory':str(out),'existing_files':list(out.iterdir())})
assert read_json(preflight)['writable'] and out.is_dir()
old=read_json(ART/'candidates/AER235-02-R1/registered-plan.json')
plan=deepcopy(old);plan['trial_id']=NEW;plan['repair_of']=OLD
plan['repair_reason']='REPAIR1 failed before any account because evaluation output directory was absent; R2 precreates that directory, with exact same economic providers and participation declaration.'
plan['repair_refs']=[ref(REPORT/'candidates/AER235-02-R1/review-zero-account-failure.md'),
                     ref(CODE/'run_repair_02.py'),ref(preflight)]
plan['data_refs'] += [ref(report/'plan.md'),*plan['repair_refs']]
plan['diagnostic_code_ref']=ref(Path(__file__))
assert plan['candidate']==old['candidate'] and plan['controls']==old['controls']
write_json(folder/'plan-input.json',plan)
write_json(folder/'providers-final.json',read_json(ART/'candidates/AER235-02-R1/providers-final.json'))
write_json(ART/'repair-02-r2-record.json',{'trial_id':NEW,'repair_of':OLD,'zero_new_accounts_in_parent':True,
    'economic_provider_unchanged':True,'plan':ref(folder/'plan-input.json'),'directory_preflight':ref(preflight)})
l.decide({'mode':'focused','direction_id':plan['direction_id'],
 'reason':'Resume same direction for a zero-account output-directory fix; both earlier failures are preserved.',
 'next_action':'Execute same duration candidate and direct parent in all nine roles, then review.'})
l.plan(plan);write_json(folder/'registered-plan.json',plan)
print(json.dumps({'trial_id':NEW,'directory_writable':True,'provider_unchanged':True},ensure_ascii=False))
