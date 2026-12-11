"""Use shared trend contracts, representatives, plans and isolated execution."""
from pathlib import Path
from copy import deepcopy
import argparse
import json
import pandas as pd

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref, require
from quant_research.continuity.execution import prepare, run_trial
from quant_research.continuity.representative import validate_delivery
from quant_research.continuity.session import reference, session_scope, prepare_session, record_validation, load_session
from quant_research.runner import account_identity
from quant_research.core.experiment import canonical_hash

RUN='research-6c320a7c9b2b4f03bdc3d98910b94809'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={
 'downside_overlap':('下跌共振折扣趋势','Replace positive63 correlation redundancy by cosine overlap of negative63 return vectors; self1 and zero-norm cross0, retain positive252 trend and original covariance cap.'),
 'between_risk':('形成日之间只降风险','Use original correlation-discount parent every20 sessions; between formations only reduce prior targets using current63 covariance risk cap4.5pct, never restore before ordinary formation.'),
 'overnight_drift':('隔夜信息延续配置','Without252 trend, select positive sum63 log(adjusted_open/previous_adjusted_close), inverse63-vol allocation every20 sessions; whole account holds both overnight and intraday.'),
 'intraday_reversal':('周度日内抛压反转','Without252 trend, select negative sum5 log(raw_close/raw_open), inverse63-vol allocation every5 sessions; fixed weekly liquidity-reversal hypothesis, no tuning.'),
 'signal_blend':('慢趋势与隔夜信息各半','Equal blend of fixed correlation-discount slow trend and overnight-drift targets, full covariance recap, one actual account; not an independent new mechanism.')}
SLOTS={'downside_overlap':'existing_improvement','between_risk':'existing_improvement','overnight_drift':'independent_exploration','intraday_reversal':'independent_exploration','signal_blend':'flexible'}




def trial_name(model):
 return 'TREND56-'+model.upper().replace('_','-')+('-REPAIR1' if model=='downside_overlap' else '')

def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=deepcopy(ledger.mandate(state))
 before=canonical_hash(m)
 ledger.revise({'mandate':m,'authorization_ref':reference(report/'plan.md'),
   'reason':'User-authorized Round9 real research acceptance: bind this checkout runtime, preserve identical economic mandate/Base/input/capital/qualification.'})
 require(canonical_hash(ledger.mandate(ledger.status()['state']))==before,'economic mandate changed')
 task=prepare_session(ledger,resume=True,round_scope='Default2 evidenced improvements plus2 independent explorations plus1 flexible strategy; frozen plan.md defines distinct questions.1473 sessions100000CNY, true Base and minimal necessary controls/three paths, at least5 complete candidates/all backtested reviewed. Independent exploration is separate from252-trend parent, not a claim of globally new family; historical coverage gaps retained.')
 write_json(out/'runtime-binding.json',{'economic_mandate_unchanged':True,'mandate_sha256':before,'active_version':ledger.status()['state']['active_version'],'task_run':task['run_id']})
 print(json.dumps({'run':RUN,'economic_mandate_unchanged':True,'version':ledger.status()['state']['active_version']}))


def representative(workspace):
 root,out,report,ledger=context(workspace);m=ledger.mandate(ledger.status()['state'])
 req={'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':WINDOW}
 with session_scope(ledger):
  prepared=prepare(m['benchmarks']['deployed'],req,root);a,t,d=(prepared[k] for k in ('adapter','targets','details'))
  tables={k:pd.read_parquet(verify_ref(v,root)) for k,v in m['benchmarks']['deployed']['config']['base_accounts']['normal'].items()}
  ident=account_identity(a,t,d,cost=1.,delay=1,withdrawal=False);aid=canonical_hash(ident);refroot=out/'representative-reference'
  if not (refroot/'accounts'/aid/'manifest.json').exists():RunStore(refroot).save_account(aid,tables,ident,a.audit(tables,t,1.))
  receipt=validate_delivery(lambda:prepared,root=out/'representative',reference_root=refroot,
   reference_account={'account_id':aid,'identity':ident},cost=1.,delay=1,store=ledger.store,
   bindings={'base_provider':m['benchmarks']['deployed'],'input_refs':[m['data_admission_ref']],
     'initial_cash':100000.,'boundary':'Existing admitted full-cohort original stateful deployed Base; no candidate selected by results.'})
  record_validation(ledger,receipt);write_json(out/'representative-ref.json',receipt)
 print(json.dumps(receipt))


def register(workspace, model):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=ledger.mandate(state);task,_,_=load_session(ledger)
 trial_id=trial_name(model);direction='trend56-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('*')) if p.is_file()]
 histories += [reference(root/'reports/research-e95c0f500c7c4071bcb04c102fc1939e/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application='Seven exact central topic queries and original technical-family/I22 cards plus Round5/8 reviews checked. Existing changes use correlation-discount parent6.123pct, not merely weak deployed Base. Independent exploration changes decision mechanism and removes252 gate; it remains variant of known broad price-information family, not globally new. I22 concerns constituent reconstitution event absorption; these ETF own-price definitions have no event label or I09 budget. I05 source contract and two older cards missing; no novelty claim from missing matches. Preserve all earlier failures/exposure and original qualification.'

 bridge=m['benchmarks']['deployed']['entrypoint'];account=m['benchmarks']['deployed']['config']['account_code_ref']
 provider={'entrypoint':reference(root/'tools/research'/RUN/('provider_v3.py' if model=='signal_blend' else 'provider_v2.py')),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'model':model,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 controls={}
 for role,arm in [('no_trend','no_trend'),('cash','cash')]:
  controls[role]=deepcopy(provider);controls[role]['config']['arm']=arm
 controls['parent7']={'entrypoint':reference(Path('D:/git/quant-research/tools/trend_crossasset_momentum.py')),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 oldcorr=state['trials']['TREND-R5-CORRELATION-BUDGET']['candidate']
 if model in ('downside_overlap','between_risk','signal_blend'):
  controls['parent_corr']=deepcopy(oldcorr)
 if model=='intraday_reversal':
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 if model=='signal_blend':
  controls['overnight']=deepcopy(provider);controls['overnight']['config']['model']='overnight_drift'
 falsifier='Original fixed Base return/risk/Sharpe/cost/delay, all registered controls, cash, ES, switching or power failure rejects replacement; finish descriptive accounts and review regardless, never tune after observing returns.'
 card={'classification':'variant','history_refs':histories,'history_application':history_application,'mechanism_difference':difference,
  'data_availability':{'status':'available_before_design','refs':[reference(out/'source-before-design.json'),m['data_admission_ref']]},
  'matched_controls':'True deployed Base and controls '+str(list(controls))+'; parent7 is historical reference, parent_corr direct parent only for existing improvements. Independent controls remove directional selection at same target gross subject to risk cap; see plan.md for exact exposure differences. All3 paths same100000CNY/cohort.',
  'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
  'active_risk_assumptions':'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.',
  'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
  'falsifier':falsifier,'stop_condition':'Finish this fixed comparison and its review; continue the round until at least5 different candidates and100% review, never stop the round at one failure.'}
 reopening={'parent_mechanism':'trend-crossasset-absolute-risk' if SLOTS[model]!='independent_exploration' else 'known-price-information-family-distinct-from252-gate','reason':difference,'evidence_refs':[reference(report/'plan.md'),reference(out/'source-before-design.json')]}
 mechanism=SLOTS[model]+': '+difference
 if direction not in state['directions']:
  ledger.direction({'direction_id':direction,'mechanism':mechanism,'difference':difference,
   'scope':{'assets':SYMBOLS,'holding_sessions':5 if model=='intraday_reversal' else (1 if model=='between_risk' else 20),'max_gross':.75,'tushare_points':8000},
   'data_status':'available','first_falsifier':falsifier,'priority_reason':name+' tests a separate economic allocation cause with already admitted inputs and fixed controls.',
   'memory_query':{'downside_overlap':'correlation','between_risk':'volatility','overnight_drift':'overnight','intraday_reversal':'overnight','signal_blend':'momentum'}[model],
   'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 if state['directions'].get(direction,{}).get('status')!='active' or state['mode']!='focused':
  ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':task['round_number'],'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Exact source timing, rule, ordinary formation and controls frozen in provider.py and plan.md; all long-only actual accounts at100000CNY.',
  'formula_key':'trend:56:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
  'timing':'Observed T-close23:59 Asia/Shanghai, T+1 raw-open, double-slip and T+2; current-revision historical, not certified first vintage.',
  'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,
  'holding_sessions':5 if model=='intraday_reversal' else (1 if model=='between_risk' else 20),'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
 p={'trial_id':trial_id,'round_key':task['round_key'],'direction_id':direction,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
  'expected':e['hypothesis'],'falsifier':falsifier,'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
  'memory_application':history_application,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
  'data_refs':[m['data_admission_ref'],reference(out/'source-before-design.json'),reference(report/'plan.md'),reference(report/'control-preflight-note.md'),provider['entrypoint']]}
 if model=='signal_blend':
  p['data_refs'].append(reference(report/'blend-control-precheck-note.md'))
 if model=='downside_overlap':
  p.update(repair_of='TREND56-DOWNSIDE-OVERLAP',repair_reason='Receipt is DataFrame, use column assignment; no economic/target/account changes.',repair_refs=[reference(report/'provider-repair.md'),reference(out/'first-provider-failure.log')])
 ledger.preflight()
 target=out/'candidates'/model/('plan-repair.json' if model=='downside_overlap' else 'plan.json');write_json(target,p);ledger.plan(p)
 write_json(out/'candidates'/model/('registered-repair.json' if model=='downside_overlap' else 'registered.json'),{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})
 print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns':True,'roles':2+len(controls),'paths':3}))


def execute(workspace,model):
 root,out,report,ledger=context(workspace);trial_id=trial_name(model)
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='round9-trend-independent')
  write_json(out/'candidates'/model/('execution-receipt-repair.json' if model=='downside_overlap' else 'execution-receipt.json'),{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
