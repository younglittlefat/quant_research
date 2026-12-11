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
from quant_research.continuity.session import reference, session_scope, prepare_session, record_validation
from quant_research.runner import account_identity
from quant_research.core.experiment import canonical_hash

RUN='research-b76c3de5d36341a5af23b060435b9749'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={
 'tail_budget':('尾部损失预算趋势','Use inverse loss magnitude of the worst7 daily returns in63 sessions for relative allocation; zero risk scale excluded, original full covariance cap retained.'),
 'ulcer_budget':('水下风险预算趋势','Use inverse RMS drawdown from within-window running highs over63 prices as the allocation scale; zero scale excluded, original covariance cap retained.'),
 'liquidity_budget':('成交承载倾斜趋势','Multiply inverse63-volatility by square root of median63-session traded amount in CNY before normalization; this is allocation tilt, not opening-capacity proof.'),
 'breadth_budget':('宏观趋势广度预算','Multiply the already risk-capped parent allocation by eligible macro transports divided by7; keep unused budget in cash.'),
 'turnover_band':('目标变动缓冲趋势','At each20-session formation remove ineligible assets from prior target and re-cap risk; adopt the new parent target only if total asset L1 change against safe prior is at least.05; skip unchanged-target orders, mandatory exits/risk reductions remain.')}



def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=deepcopy(ledger.mandate(state))
 before=canonical_hash(m)
 ledger.revise({'mandate':m,'authorization_ref':reference(report/'plan.md'),
   'reason':'User-authorized Round8 real research acceptance: bind this checkout runtime, preserve identical economic mandate/Base/input/capital/qualification.'})
 require(canonical_hash(ledger.mandate(ledger.status()['state']))==before,'economic mandate changed')
 task=prepare_session(ledger,resume=True,round_scope='Five fixed structural risk/allocation/execution variants of the admitted seven-asset trend parent, full1473-session100000CNY cohort, original Base and all controls/normal/cost/delay accounts, every account-bearing attempt reviewed; continue to at least5 complete candidates, no parameter tuning or qualification relaxation.')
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
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=ledger.mandate(state)
 trial_id='TREND-R8-'+model.upper().replace('_','-');direction='trend-r8-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('*')) if p.is_file()]
 histories += [reference(root/'reports/research-e95c0f500c7c4071bcb04c102fc1939e/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application='Substantive inherited portfolio-allocation variant, not a novel independent signal family. Preserve Round5 allocation failures, I20 path statistics, I27 covariance-optimization/I09-support, I29 execution routing, I31 payoff-learning, I36 organizational capital and T42 activity-confirmation failures; no period or threshold scan. Fixed seven macro transports and original risk cap, real deployed Base, own mechanism-removal and exact parent controls distinguish this economic definition; incomplete historical coverage does not prove novelty.'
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
 if model=='phase_ensemble':
  controls['daily_parent']=deepcopy(provider);controls['daily_parent']['config'].update(model='parent',daily_parent=True)
 falsifier='Original fixed Base return/risk/Sharpe/cost/delay, all registered controls, cash, ES, switching or power failure rejects replacement; finish descriptive accounts and review regardless, never tune after observing returns.'
 card={'classification':'variant','history_refs':histories,'history_application':history_application,'mechanism_difference':difference,
  'data_availability':{'status':'available_before_design','refs':[reference(out/'source-before-design.json'),m['data_admission_ref']]},
  'matched_controls':'True deployed Base; original parent7; own mechanism with no-trend; cash. All normal/cost/delay paths at100000CNY, empty start, same full cohort.',
  'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
  'active_risk_assumptions':'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.',
  'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
  'falsifier':falsifier,'stop_condition':'Finish this fixed comparison and its review; continue the round until at least5 different candidates and100% review, never stop the round at one failure.'}
 reopening={'parent_mechanism':'trend-crossasset-absolute-risk','reason':difference,'evidence_refs':[reference(report/'plan.md'),reference(out/'source-before-design.json')]}
 mechanism='Macro crossasset absolute trend: '+difference
 ledger.direction({'direction_id':direction,'mechanism':mechanism,'difference':difference,
  'scope':{'assets':SYMBOLS,'holding_sessions':1 if model=='phase_ensemble' else 20,'max_gross':.75,'tushare_points':8000},
  'data_status':'available','first_falsifier':falsifier,'priority_reason':name+' tests a separate economic allocation cause with already admitted inputs and fixed controls.',
  'memory_query':{'tail_budget':'expected shortfall','ulcer_budget':'drawdown duration','liquidity_budget':'liquidity','breadth_budget':'breadth','turnover_band':'turnover'}[model],
  'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':state['last_round']+1,'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Shared positive252 gate,63-session risk history,.75*min(normalized allocation,.25), then4.5% full covariance risk cap; breadth scales AFTER this cap and turnover compares the total L1 against risk-capped safe prior; precise implementation frozen in provider.py and plan.md.',
  'formula_key':'trend:r8:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
  'timing':'Observed T-close23:59 Asia/Shanghai, T+1 raw-open, double-slip and T+2; current-revision historical, not certified first vintage.',
  'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,
  'holding_sessions':1 if model=='phase_ensemble' else 20,'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
 p={'trial_id':trial_id,'direction_id':direction,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
  'expected':e['hypothesis'],'falsifier':falsifier,'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
  'memory_application':history_application,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
  'data_refs':[m['data_admission_ref'],reference(out/'source-before-design.json'),reference(report/'plan.md'),provider['entrypoint']]}
 ledger.preflight()
 target=out/'candidates'/model/'plan.json';write_json(target,p);ledger.plan(p)
 write_json(out/'candidates'/model/'registered.json',{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})
 print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns':True,'roles':2+len(controls),'paths':3}))


def execute(workspace,model):
 root,out,report,ledger=context(workspace);trial_id='TREND-R8-'+model.upper().replace('_','-')
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='round8-trend-independent')
  write_json(out/'candidates'/model/'execution-receipt.json',{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
