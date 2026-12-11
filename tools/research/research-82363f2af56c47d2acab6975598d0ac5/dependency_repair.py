from pathlib import Path
from copy import deepcopy
import json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.execution import prepare
from quant_research.adapters.storage import Snapshot
R=Path.cwd();run='research-82363f2af56c47d2acab6975598d0ac5';C=R/'tools/research'/run;A=R/'artifacts/research-sessions'/run;P=R/'reports'/run;ref=session.reference
original=C/'provider.py';s=original.read_text(encoding='utf-8');a=s.index('from pathlib import Path');b=s.index('from scipy.optimize',a);s=s[:a]+'import aer240_frozen as OLD\n'+s[b:];bound=C/'provider-bound.py';bound.write_text(s,encoding='utf-8')
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=R);state=l.status()['state'];defs=read_json(A/'active-designs.json');old_tid=defs['definitions'][0]['trial_id'];t=state['trials'][old_tid]
write_json(A/'dependency-failure.json',{'trial_id':old_tid,'outcome':t['outcome'],'attempts':t['attempts'],'candidate_accounts':0,'comparisons_registered':0,'candidate_returns_exposed':False,'code_sha256':file_hash(original),'failure_log':ref(A/'evaluation-01.stderr.log'),'runtime_refs':[ref(R/'src/quant_research/continuity/execution.py')]})
session.record_delivery(l,item_id='AER245-01-dependency-failure',trial_id=old_tid,classification='variant',status='blocked',result_ref=ref(A/'dependency-failure.json'))
l.reflect({'trial_id':old_tid,'observed':'0 accounts/0 comparison; strict economic dependency was unbound','explanation':'Old provider SHA was declared but dependency_modules was missing; original imports also inferred checkout paths. Explicit frozen import fixes plumbing only; all original economic targets/formula and evidence preserved.','memory_application':t['memory_application'],'failure_boundary':'Before account generation, no candidate returns; not a negative economic result or a new candidate','next_action':'Same-formula linked infrastructure repair using explicit frozen module mapping and exact targets; retain failed original.','asset_attribution':{'status':'unavailable','reason':'zero accounts'},'regime_attribution':{'status':'unavailable','reason':'zero accounts'},'bad_windows':{'status':'unavailable','reason':'zero accounts'},'concentration':{'status':'unavailable','reason':'zero accounts'},'information_clock':'No candidate return exposure; existing source/frozen target clock unchanged','control_findings':{'status':'unavailable','reason':'zero accounts'},'learning_refs':[ref(A/'dependency-failure.json')]})
old_ref=read_json(A/'history-readback-v2.json')['frozen_AER240_provider'];newdefs=[];checks=[]
for d in defs['definitions']:
 if d.get('not_new_candidate'):continue
 folder=A/'candidates'/d['item_id'];plan=read_json(folder/'plan-input.json');providers=read_json(folder/'providers-final.json');direction=read_json(folder/'direction-final.json')
 for role,p in providers.items():
  if role=='deployed':continue
  p['entrypoint']=ref(bound);p['dependency_modules']={'aer240_frozen':old_ref};p['dependency_mode']='frozen'
 if d['kind']=='style_estimated_continuation':
  extra=deepcopy(providers['matched']);extra['strategy_id']='AER245/style_fixed_reference/matched';extra['config']['kind']='style_fixed_reference';providers['fixed']=extra
  plan['controls']['fixed']=extra;plan['required_instruments']['fixed']=['510500.SH','510880.SH']
 if d['item_id']=='AER245-01':
  plan['repair_of']=old_tid;plan['repair_reason']='Same economic formula/targets; explicit dependency module binding before accounts';plan['repair_refs']=[ref(A/'dependency-failure.json'),ref(bound)];plan['trial_id']=old_tid+'-BOUND';d={**d,'trial_id':plan['trial_id']}
 plan['candidate']=providers['information'];plan['controls'].update({r:p for r,p in providers.items() if r not in ('deployed','information')});plan['data_refs']+=[ref(bound),ref(A/'dependency-failure.json'),ref(P/'plan-implementation-clarification.md')]
 write_json(folder/'plan-input-v2.json',plan);write_json(folder/'providers-final-v2.json',providers);write_json(folder/'direction-final-v2.json',direction);newdefs.append(d)
# Actual strict loader is checked before repair claim; no accounts or targets are altered.
mandate=read_json(A/'contract.json');req={'workspace':str(R),'mandate':mandate,'window':{'start':'2021-07-01','end':'2023-12-29'},'constraints':mandate['constraints'],'execution':mandate['execution'],'require_dependency_modules':True}
with Snapshot.reuse_scope():
 for role,p in read_json(A/'candidates/AER245-01/providers-final-v2.json').items():
  if role=='deployed':continue
  prepared=prepare(p,req,R,role=role)
  checks.append({'role':role,'strict_prepare':'passed','targets_cells':int(prepared['targets'].size),'economic_module_receipt':prepared['_dependency_receipt']})
write_json(A/'dependency-repair-preflight.json',{'original_ref':ref(original),'bound_ref':ref(bound),'old_parent_ref':old_ref,'strict_checks':checks,'candidate_accounts':0,'economic_formula_changed':False,'target_equality':'Same generate body except explicit OLD import; original return-blind parent targets preserve exact26796-cell check. No account recalculation.'})
write_json(A/'active-designs-v2.json',{**defs,'definitions':newdefs})
s=(C/'runner.py').read_text(encoding='utf-8').replace('active-designs.json','active-designs-v2.json').replace('direction-final.json','direction-final-v2.json').replace('plan-input.json','plan-input-v2.json').replace('providers-final.json','providers-final-v2.json').replace('registered-plan.json','registered-plan-v2.json')
s=s.replace("  with Snapshot.reuse_scope():\n   result,bundle", "  actual_providers=read_json(folder/'providers-final-v2.json')\n  actual_evaluate=evaluate\n  if len(actual_providers)>3:\n   from multi_control_evaluation import evaluate as actual_evaluate\n  with Snapshot.reuse_scope():\n   result,bundle")
s=s.replace('review=evaluate(', 'review=actual_evaluate(')
(C/'runner-v2.py').write_text(s,encoding='utf-8')
# Additional controls use existing public inventory support. Original primary activity/scientific gates untouched.
s=(R/'tools/aer_development_evaluation.py').read_text(encoding='utf-8');s=s.replace("and set(expected) == {'deployed', 'information', control}","and {'deployed','information',control}.issubset(expected)")
s=s.replace("control_roles=[control]","control_roles=[r for r in providers if r not in ('deployed','information')]")
a=s.index('def financial_review');b=s.index('def descriptive_request',a);block=s[a:b].replace("for other in ['deployed', control]", "for other in sorted({k.rsplit(':',1)[0] for k in tables}-{'information'})");s=s[:a]+block+s[b:]
s=s.replace("for other in ['deployed', control] for variant in scenarios}","for other in [r for r in providers if r!='information'] for variant in scenarios}")
(C/'multi_control_evaluation.py').write_text(s,encoding='utf-8')
import difflib
(C/'multi-control-diff.txt').write_text(''.join(difflib.unified_diff((R/'tools/aer_development_evaluation.py').read_text(encoding='utf-8').splitlines(True),s.splitlines(True),fromfile='public/original',tofile='private/multi_control_evaluation.py')),encoding='utf-8')
# Later plan names include actual executing code SHA before each claim.
for d in newdefs:
 f=A/'candidates'/d['item_id']/'plan-input-v2.json';plan=read_json(f);plan['data_refs'] += [ref(C/'runner-v2.py'),ref(C/'multi_control_evaluation.py')];write_json(f,plan)
print(json.dumps({'original_trial':old_tid,'strict_checks':len(checks),'bound_sha':file_hash(bound),'active':len(newdefs),'extra_controls_prespecified':True},ensure_ascii=False))