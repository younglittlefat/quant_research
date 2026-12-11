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

RUN='research-10e362904ef7407bb915ae3ddf508944'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={
 'redistribute':('上限余量再分配趋势','Keep positive252 selection and inverse63-vol / positive-correlation-row-sum scores; redistribute clipped capital among uncapped valid assets up to .75 gross and .1875 per asset, then original .045 covariance cap.'),
 'risk_parity':('完整协方差风险预算趋势','Keep positive252 selection; positive equal-risk-contribution convex allocation under full63 covariance before unchanged .75 normalized budget /.1875 individual clipping /.045 covariance cap. Inherited ERC mechanism from I27 on different parent/support, not new family.'),
 'relative_reversal':('风险标准化相对落后者','Without252 gate, select bottom3 by63-session total return divided by63 annual volatility; inverse-vol weights every20 sessions. Relative cross-asset reversal hypothesis, not intraday or stationarity claim.'),
 'volume_direction':('成交方向持续配置','Without252 gate, select positive63-session sum(sign(adjusted daily return)*amount_cny)/sum(amount_cny), inverse-vol weights every20 sessions. Turnover-weighted direction proxy, not net capital flow.'),
 'recovery_intersection':('落后资产成交修复','Fixed intersection of relative-reversal bottom3 and positive volume-direction; inverse-vol weights every20 sessions; test confirmation of beaten-down relative assets, no blend or tuned ratio.')}
SLOTS={'redistribute':'existing_improvement','risk_parity':'existing_improvement','relative_reversal':'independent_exploration','volume_direction':'independent_exploration','recovery_intersection':'flexible'}

def trial_name(model):
 return 'TREND57-'+model.upper().replace('_','-')


def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace)
 ledger.preflight()
 task=prepare_session(ledger,resume=True,round_scope='One round, default2 existing improvements plus2 independent explorations plus1 flexible interaction. Frozen plan.md states economic mechanisms and known historical overlap; at least5 distinct full same-cohort comparisons, all backtested reviewed, no replacement allowed as complete conclusion.100000CNY full1473-session exposed historical cohort with actual Base,strong parent_corr,parent7 and minimal mechanism controls. No repeated window/threshold grid.')
 require(task['run_id']==RUN and task['round_number']==57,'task identity mismatch')
 write_json(out/'runtime-binding.json',{'preflight':'passed','economic_mandate_unchanged':True,'active_version':ledger.status()['state']['active_version'],'task_run':task['run_id'],'round_number':task['round_number']})
 print(json.dumps({'run':RUN,'preflight':'passed','round_number':57}))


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
 trial_id=trial_name(model);direction='trend57-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('*')) if p.is_file()]
 histories += [reference(root/'reports/research-e95c0f500c7c4071bcb04c102fc1939e/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application='Exact central risk/momentum/reversal/volume/covariance/turnover queries plus original technical-family and I27 contracts and R5/R8/R56 reports read. I27 includes equal risk contribution on old I09 support: risk_parity is known mechanism reuse with current macro7 positive252 parent, not new optimization. Relative reversal differs from old intraday5 and known positive cross-sectional strength, but missing legacy original means duplication not fully excluded. Volume signal differs from R8 amount-level allocation and old activity-change confirmation. All variant; independent means separate from Base architecture, not first discovery. Preserve failed historical designs and all qualifications.'


 bridge=m['benchmarks']['deployed']['entrypoint'];account=m['benchmarks']['deployed']['config']['account_code_ref']
 provider={'entrypoint':reference(root/'tools/research'/RUN/'provider.py'),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'model':model,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 controls={}
 for role,arm in [('no_trend','no_trend'),('cash','cash')]:
  controls[role]=deepcopy(provider);controls[role]['config']['arm']=arm
 controls['parent7']={'entrypoint':reference(Path('D:/git/quant-research/tools/trend_crossasset_momentum.py')),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 controls['parent_corr']=deepcopy(state['trials']['TREND-R5-CORRELATION-BUDGET']['candidate'])
 if model=='relative_reversal':
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 if model=='volume_direction':
  controls['equal_direction']=deepcopy(provider);controls['equal_direction']['config']['arm']='equal_direction'
 if model=='recovery_intersection':
  for role in ('relative_reversal','volume_direction'):
   controls[role]=deepcopy(provider);controls[role]['config']['model']=role
 falsifier='Original fixed Base return/risk/Sharpe/cost/delay, all registered controls, cash, ES, switching or power failure rejects replacement; finish descriptive accounts and review regardless, never tune after observing returns.'
 card={'classification':'variant','history_refs':histories,'history_application':history_application,'mechanism_difference':difference,
  'data_availability':{'status':'available_before_design','refs':[reference(out/'source-before-design.json'),m['data_admission_ref']]},
  'matched_controls':'True deployed Base and controls '+str(list(controls))+'; parent7 and parent_corr strong history references, parent_corr direct comparator for existing changes. Independent controls remove selection at same target gross then lawful caps; disclose realized exposure. All3 paths same100000CNY/cohort.',
  'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
  'active_risk_assumptions':'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.',
  'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
  'falsifier':falsifier,'stop_condition':'Finish this fixed comparison and its review; continue the round until at least5 different candidates and100% review, never stop the round at one failure.'}
 reopening={'parent_mechanism':'trend-crossasset-absolute-risk' if SLOTS[model]!='independent_exploration' else 'known-price-information-family-distinct-from252-gate','reason':difference,'evidence_refs':[reference(report/'plan.md'),reference(out/'source-before-design.json')]}
 mechanism=SLOTS[model]+': '+difference
 if direction not in state['directions']:
  ledger.direction({'direction_id':direction,'mechanism':mechanism,'difference':difference,
   'scope':{'assets':SYMBOLS,'holding_sessions':20,'max_gross':.75,'tushare_points':8000},
   'data_status':'available','first_falsifier':falsifier,'priority_reason':name+' tests a separate economic allocation cause with already admitted inputs and fixed controls.',
   'memory_query':{'redistribute':'risk','risk_parity':'covariance','relative_reversal':'reversal','volume_direction':'volume','recovery_intersection':'reversal'}[model],
   'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 if state['directions'].get(direction,{}).get('status')!='active' or state['mode']!='focused':
  ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':task['round_number'],'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Exact source timing, rule, ordinary formation and controls frozen in provider.py and plan.md; all long-only actual accounts at100000CNY.',
  'formula_key':'trend:57:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
  'timing':'Observed T-close23:59 Asia/Shanghai, T+1 raw-open, double-slip and T+2; current-revision historical, not certified first vintage.',
  'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,
  'holding_sessions':20,'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
 p={'trial_id':trial_id,'round_key':task['round_key'],'direction_id':direction,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
  'expected':e['hypothesis'],'falsifier':falsifier,'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
  'memory_application':history_application,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
  'data_refs':[m['data_admission_ref'],reference(out/'source-before-design.json'),reference(report/'plan.md'),provider['entrypoint']]}
 ledger.preflight()
 target=out/'candidates'/model/'plan.json';write_json(target,p);ledger.plan(p)
 write_json(out/'candidates'/model/'registered.json',{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})
 print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns':True,'roles':2+len(controls),'paths':3}))


def execute(workspace,model):
 root,out,report,ledger=context(workspace);trial_id=trial_name(model)
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='fresh-trend57')
  write_json(out/'candidates'/model/'execution-receipt.json',{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
