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

RUN='research-e1380638514a4835b577481bf542d387'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={
 'volume_corr':('成交方向去重风险配置','Keep round57 positive63 signed-turnover selection, replace inverse-vol scores with inverse-vol divided by positive correlation row sum. Compare the exact round57 volume parent, not just positive252 parent.'),
 'volume_magnitude':('成交幅度信息配置','Select positive63 sum(return*amount)/sum(amount), preserving return magnitude instead of saturating sign. Test price-impact amplitude proxy against signed-turnover parent and unweighted returns; not actual capital flow.'),
 'volatility_relief':('波动缓和后的配置','Select recent21 return volatility below prior nonoverlapping63 volatility. No trend, direction, breakout or volume requirement; pressure relief hypothesis versus neutral and reverse expansion.'),
 'session_absorption':('交易时段分歧承接','Select negative63 correlation between adjusted overnight log return and intraday log return. Full holdings, not intraday trading. Known FSTA mechanism transfer, distinct from round56 positive overnight mean.'),
 'range_location':('区间收盘位置配置','Select positive63 turnover-weighted (2close-high-low)/(high-low), zero range maps to zero; compare unweighted close location and previous signed-turnover selection.')}
SLOTS={'volume_corr':'existing_improvement','volume_magnitude':'existing_improvement','volatility_relief':'independent_exploration','session_absorption':'independent_exploration','range_location':'flexible'}
HISTORY='Central previous_completed_task indexed and original round57 reviews/results restored by SHA; read R5/R8/R56/57 and technical-family/I22 originals. Do not repeat failed redistribute/ERC/laggards/intersection; retain volume only as exposure-confounded clue. Earlier exact overnight draft excluded before registration. FSTA08-05 gap/intraday correlation is known mechanism transfer; I22 event weights differ. Volatility relief has no price breakout. All variants; compression summary and two old mechanism cards missing, no novelty proof. Strong parent_corr and exact volume parent plus removal controls predeclared. Optional macro7 carriers, required_instruments=[] because no individual or class is required by these conditional signals; first new signal2020-08-13.'

def trial_name(model):
 return 'TREND58-'+model.upper().replace('_','-')+('-REPAIR1' if model=='volume_corr' else '')


def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace)
 ledger.preflight()
 task=prepare_session(ledger,resume=True,round_scope='One round58:2 volume-family improvements,2 independent risk-state/session-relation explorations,1 close-location flexible exploration. Exact formulas/history boundaries/strong controls in plan.md frozen before targets and returns.100000CNY full1473-session exposed cohort. At least5 distinct full comparisons,all backtested reviewed; historical mechanism evidence only,not fresh OOS. No neighboring parameter grids. Finish after complete frozen questions even without replacement.')
 require(task['run_id']==RUN and task['round_number']==58,'task identity mismatch')
 write_json(out/'runtime-binding.json',{'preflight':'passed','economic_mandate_unchanged':True,'active_version':ledger.status()['state']['active_version'],'task_run':task['run_id'],'round_number':task['round_number']})
 print(json.dumps({'run':RUN,'preflight':'passed','round_number':58}))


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
 if model=='range_location':
  req={'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':WINDOW}
  native=prepare(m['benchmarks']['deployed'],req,root);q=native['adapter'].quotes
  q=q[q.ts_code.isin(SYMBOLS)&q.trade_date.ge('2020-04-01')]
  invalid=(q.high.lt(q.low)|q.close.gt(q.high+1e-10)|q.close.lt(q.low-1e-10))
  require(not invalid.any(),'actual raw OHLC cannot support close-location signal')
  write_json(out/'range-ohlc-check.json',{'rows':len(q),'invalid_price_range_rows':int(invalid.sum()),'zero_range_rows':int(q.high.eq(q.low).sum()),'candidate_returns_inspected':False,'scope':'Raw OHLC range integrity before final candidate targets; prior other-candidate outcomes already known.'})
 trial_id=trial_name(model);direction='trend58-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('*')) if p.is_file()]
 histories += [reference(root/'reports/research-e95c0f500c7c4071bcb04c102fc1939e/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application=HISTORY
 if model=='session_absorption':
  histories += [reference(root/'reports/research-da4585f7dd864c5c93b0c113bb91b053/candidates/FSTA08-05/plan.md'),reference(root/'reports/research-da4585f7dd864c5c93b0c113bb91b053/candidates/FSTA08-05/review.md'),reference(report/'history-application-addendum.md')]
  history_application += ' FSTA08-05 failed Base/reverse/random and stress, read before this trial targets/returns. Keep that negative evidence; transfer tests macro-ETF conditional eligibility rather than stock subindustry relative tilt, not a successful family claim. Exact reasoning and chronology in history-application-addendum.md.'


 bridge=m['benchmarks']['deployed']['entrypoint'];account=m['benchmarks']['deployed']['config']['account_code_ref']
 provider={'entrypoint':reference(root/'tools/research'/RUN/'provider_v2.py'),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'model':model,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 controls={}
 for role,arm in [('no_trend','no_trend'),('cash','cash')]:
  controls[role]=deepcopy(provider);controls[role]['config']['arm']=arm
 controls['parent7']={'entrypoint':reference(Path('D:/git/quant-research/tools/trend_crossasset_momentum.py')),'function':'prepare',
  'config':{**deepcopy(m['benchmarks']['deployed']['config']),'mode':'weights','bridge_ref':bridge,'symbols':SYMBOLS,'arm':'trend'},
  'dependencies':[bridge,account],'dependency_modules':{'trend_provider':bridge,'trend_account':account},'dependency_mode':'frozen'}
 controls['parent_corr']=deepcopy(state['trials']['TREND-R5-CORRELATION-BUDGET']['candidate'])
 if model in ('volume_corr','volume_magnitude','range_location'):
  controls['volume_parent']=deepcopy(state['trials']['TREND57-VOLUME-DIRECTION']['candidate'])
 if model in ('volatility_relief','session_absorption'):
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 if model in ('volume_magnitude','range_location'):
  controls['unweighted']=deepcopy(provider);controls['unweighted']['config']['arm']='unweighted'
 falsifier='Original fixed Base return/risk/Sharpe/cost/delay, all registered controls, cash, ES, switching or power failure rejects replacement; finish descriptive accounts and review regardless, never tune after observing returns.'
 card={'classification':'variant','history_refs':histories,'history_application':history_application,'mechanism_difference':difference,
  'data_availability':{'status':'available_before_design','refs':[reference(out/'source-before-design.json'),m['data_admission_ref']]},
  'matched_controls':'True deployed Base and controls '+str(list(controls))+'; parent7 and parent_corr strong history references; volume_parent is direct parent for the two existing improvements. Independent controls remove selection at same target gross then lawful caps; disclose realized exposure. All3 paths same100000CNY/cohort.',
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
   'memory_query':{'volume_corr':'volume','volume_magnitude':'volume','volatility_relief':'compression','session_absorption':'overnight','range_location':'close location'}[model],
   'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 if state['directions'].get(direction,{}).get('status')!='active' or state['mode']!='focused':
  ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':task['round_number'],'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Exact source timing, rule, ordinary formation and controls frozen in provider.py and plan.md; all long-only actual accounts at100000CNY.',
  'formula_key':'trend:58:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
  'timing':'Observed T-close23:59 Asia/Shanghai, T+1 raw-open, double-slip and T+2; current-revision historical, not certified first vintage.',
  'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,
  'holding_sessions':20,'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
 p={'trial_id':trial_id,'round_key':task['round_key'],'direction_id':direction,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
  'expected':e['hypothesis'],'falsifier':falsifier,'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
  'memory_application':history_application,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
  'data_refs':[m['data_admission_ref'],reference(out/'source-before-design.json'),reference(report/'plan.md'),provider['entrypoint']]}
 ledger.preflight()
 if model=='volume_corr':p.update(repair_of='TREND58-VOLUME-CORR',repair_reason='Output receipt DataFrame scalar assignment correction; zero previous accounts and unchanged economic formula.',repair_refs=[reference(out/'provider-failure.json')])
 target=out/'candidates'/model/('plan-repair1.json' if model=='volume_corr' else 'plan.json');write_json(target,p);ledger.plan(p)
 write_json(out/'candidates'/model/('registered-repair1.json' if model=='volume_corr' else 'registered.json'),{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})
 print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns':True,'roles':2+len(controls),'paths':3}))


def execute(workspace,model):
 root,out,report,ledger=context(workspace);trial_id=trial_name(model)
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='fresh-trend58')
  write_json(out/'candidates'/model/('execution-receipt-repair1.json' if model=='volume_corr' else 'execution-receipt.json'),{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
