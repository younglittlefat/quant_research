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

RUN='research-e95c0f500c7c4071bcb04c102fc1939e'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={
 'class_budget':('股权/实物资产分组预算趋势','Each of equity3 and gold/commodity4 has half the budget, inverse-volatility within each trend-positive group; absent group remains cash.'),
 'downside_budget':('下行风险预算趋势','Trend-positive allocations proportional to inverse63-session downside RMS; unchanged full covariance risk ceiling.'),
 'correlation_budget':('相关冗余折扣趋势','Trend-positive inverse63-volatility allocation discounted by row-sum of nonnegative63-return correlations including self.'),
 'strength_budget':('趋势强度预算','Positive252-session momentum divided by63-volatility determines relative allocation instead of equal treatment of positive trends.'),
 'phase_ensemble':('交错形成日趋势','Average twenty rolling formation-phase target sleeves; update one daily, initialize with first-day parent target; daily full-covariance risk cap and actual single-account trading.')}


def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace);state=ledger.status()['state'];m=deepcopy(ledger.mandate(state))
 before=canonical_hash(m)
 ledger.revise({'mandate':m,'authorization_ref':reference(report/'plan.md'),
   'reason':'User-authorized Round5 real research acceptance: bind this checkout runtime, preserve identical economic mandate/Base/input/capital/qualification.'})
 require(canonical_hash(ledger.mandate(ledger.status()['state']))==before,'economic mandate changed')
 task=prepare_session(ledger,resume=True,round_scope='Five economically distinct allocation variants of the admitted seven-asset trend parent, full1473-session100000CNY cohort, original Base and all controls/normal/cost/delay accounts, every account-bearing attempt reviewed; continue to at least5 complete candidates, no parameter tuning or qualification relaxation.')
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
 trial_id='TREND-R5-'+model.upper().replace('_','-');direction='trend-r5-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('search-*.json')) if not p.name.endswith('-summary.json')]
 histories += [reference(p) for p in sorted((out/'history').glob('2026*.json')) if not p.name.endswith('-missing.json')]
 histories += [reference(root/'reports/research-86ca5b1d72634cc3b567c7958e6806ef/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application='Substantive inherited portfolio-allocation variant, not a novel independent signal family. Preserve old technical smoke, I27 covariance-optimization/I09-support, I31 payoff-learning, defensive-sleeve and crossasset failures; no period or threshold scan. Fixed seven macro transports and original risk cap, real deployed Base, own mechanism-removal and exact parent controls distinguish this economic definition; incomplete historical coverage does not prove novelty.'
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
  'matched_controls':'True deployed Base; original parent7; own no-trend; cash; daily single-parent for phase ensemble. All normal/cost/delay paths at100000CNY, empty start, same full cohort.',
  'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
  'active_risk_assumptions':'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.',
  'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
  'falsifier':falsifier,'stop_condition':'Finish this fixed comparison and its review; continue the round until at least5 different candidates and100% review, never stop the round at one failure.'}
 reopening={'parent_mechanism':'trend-crossasset-absolute-risk','reason':difference,'evidence_refs':[reference(report/'plan.md'),reference(out/'source-before-design.json')]}
 mechanism='Macro crossasset absolute trend: '+difference
 ledger.direction({'direction_id':direction,'mechanism':mechanism,'difference':difference,
  'scope':{'assets':SYMBOLS,'holding_sessions':1 if model=='phase_ensemble' else 20,'max_gross':.75,'tushare_points':8000},
  'data_status':'available','first_falsifier':falsifier,'priority_reason':name+' tests a separate economic allocation cause with already admitted inputs and fixed controls.',
  'memory_query':'semivariance' if model=='downside_budget' else ('correlation' if model=='correlation_budget' else 'crossasset'),
  'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':state['last_round']+1,'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Shared positive252 gate,63-session risk history,.75*min(normalized allocation,.25), then4.5% full covariance risk cap; precise implementation frozen in provider.py and plan.md.',
  'formula_key':'trend:r5:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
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
 root,out,report,ledger=context(workspace);trial_id='TREND-R5-'+model.upper().replace('_','-')
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='round5-trend-independent')
  write_json(out/'candidates'/model/'execution-receipt.json',{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
