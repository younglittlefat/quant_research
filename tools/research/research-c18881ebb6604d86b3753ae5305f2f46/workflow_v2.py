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

RUN='research-c18881ebb6604d86b3753ae5305f2f46'
SYMBOLS=['510300.SH','159920.SZ','513520.SH','518880.SH','159980.SZ','159981.SZ','159985.SZ']
WINDOW={'start':'2020-08-13','end':'2026-09-08'}
MODELS={'coloss_budget': ('共同下跌风险预算的低相关配置', 'Keep the exact R60 below-median absolute-correlation selection, divide inverse63-vol scores by 1 plus mean joint-negative-day probability against the other six carriers. Test downside co-loss risk allocation versus exact R60 low_correlation parent.'), 'path_jackknife': ('剔除最大单日上涨的路径选择', 'Recompute R60 signed path efficiency after removing its single largest positive daily return from both numerator and absolute denominator; above-median selection. Test whether persistent gains survive one-day upside concentration, versus exact R60 path_efficiency parent.'), 'liquidity_recovery': ('价格冲击代理缓和配置', 'Select recent21 mean(abs(return)/amount_CNY) below prior nonoverlapping63 mean; no return-direction requirement. Test price-change-per-turnover recovery versus reverse and simple absolute-return relief.'), 'gap_risk': ('低隔夜跳空占比配置', 'Select below-median63 sum(gap_log_return squared)/(sum(gap squared)+sum(intraday squared)); it is squared-component share, not total variance contribution. Full holding account tests discontinuous repricing risk, not intraday-only trading.'), 'close_vwap': ('收盘相对成交均价的持续承接', 'Select positive63 mean(log(raw_close/(amount_CNY/volume_shares))); test late-session price acceptance versus transaction-weighted daily price proxy, not range location or signed turnover. Full-day inputs known only after close.')}
SLOTS={'coloss_budget': 'existing_improvement', 'path_jackknife': 'existing_improvement', 'liquidity_recovery': 'independent_exploration', 'gap_risk': 'independent_exploration', 'close_vwap': 'flexible'}
HISTORY='Read R60 all original reviews by SHA and low-correlation pool correction, Round5/8/56/57/58/59 plans and failures, exact central drawdown/volume/overnight/liquidity/tail/jump/vwap searches, original I20/I22/I29 cards. R60 low_correlation/path_efficiency beat strong parent in return but risk rose; coloss allocation and one-day robustness are new substantive economic changes, not confirmation. Historical coverage incomplete and two old missing cards remain unknown. All classified variant, two improvements/two independent/flexible. R60 failed downside/redundancy tweaks and breadth>=4 are not repeated.'

def trial_name(model):
 return 'TREND61-'+model.upper().replace('_','-')+('-REPAIR1' if model=='coloss_budget' else '')


def context(workspace):
 root=Path(workspace).resolve();out=root/'artifacts/research-sessions'/RUN;report=root/'reports'/RUN
 return root,out,report,MySQLResearchLedger('trend_following',workspace=root)


def initialize(workspace):
 root,out,report,ledger=context(workspace)
 ledger.preflight()
 task=prepare_session(ledger,resume=True,round_scope='Round61: two R60 substantive improvements (co-loss risk allocation and one-day concentration robustness), two independent mechanisms (illiquidity recovery and overnight component risk), one flexible close-versus-VWAP mechanism; >=5 complete comparisons and all economic reviews, no new OOS or production change.')
 require(task['run_id']==RUN and task['round_number']==61,'task identity mismatch')
 write_json(out/'runtime-binding.json',{'preflight':'passed','economic_mandate_unchanged':True,'active_version':ledger.status()['state']['active_version'],'task_run':task['run_id'],'round_number':task['round_number']})
 print(json.dumps({'run':RUN,'preflight':'passed','round_number':61}))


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
 trial_id=trial_name(model);direction='trend61-'+model.replace('_','-')
 require(trial_id not in state['trials'],'trial already exists; inspect and resume original')
 histories=[reference(p) for p in sorted((out/'history').glob('*')) if p.is_file()]
 histories += [reference(root/'reports/research-e95c0f500c7c4071bcb04c102fc1939e/README.md'),reference(root/'reports/trend-risk-recent-v1/README.md')]
 name,difference=MODELS[model]
 history_application=HISTORY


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
 if model in ('coloss_budget','path_jackknife'):
  parent_id={'coloss_budget':'TREND60-LOW-CORRELATION',
             'path_jackknife':'TREND60-PATH-EFFICIENCY'}[model]
  controls['direct_parent']=deepcopy(state['trials'][parent_id]['candidate'])
 if model=='liquidity_recovery':
  controls['simple']=deepcopy(provider);controls['simple']['config']['arm']='simple'
 if model in ('liquidity_recovery','gap_risk','close_vwap'):
  controls['reverse']=deepcopy(provider);controls['reverse']['config']['arm']='reverse'
 falsifier='Original fixed Base return/risk/Sharpe/cost/delay, all registered controls, cash, ES, switching or power failure rejects replacement; finish descriptive accounts and review regardless, never tune after observing returns.'
 card={'classification':'variant','history_refs':histories,'history_application':history_application,'mechanism_difference':difference,
  'data_availability':{'status':'available_before_design','refs':[reference(out/'source-before-design.json'),m['data_admission_ref']]},
  'matched_controls':'True deployed Base and controls '+str(list(controls))+'; parent7 and parent_corr strong history references; direct_parent is exact R60 parent for two improvements. Independent controls remove selection at same target gross then lawful caps; liquidity simple removes turnover normalization; disclose realized exposure. All3 paths same100000CNY/cohort.',
  'observations':{'window':WINDOW,'sample':'exposed historical, not OOS','sources_before_design':True},
  'active_risk_assumptions':'Original .75 gross, .1875 per-asset target and .045 ex ante covariance risk cap; realized risk and integer-lot checks unchanged.',
  'effect_threshold':m['criteria']['min_annual_return_gap'],'power_method':m['development_power_method'],
  'falsifier':falsifier,'stop_condition':'Finish this fixed comparison and its review; continue the round until at least5 different candidates and100% review, never stop the round at one failure.'}
 reopening={'parent_mechanism':'trend-crossasset-absolute-risk' if SLOTS[model]!='independent_exploration' else 'macro-risk-regime-independent','reason':difference,'evidence_refs':[reference(report/'plan.md'),reference(out/'source-before-design.json')]}
 mechanism=SLOTS[model]+': '+difference
 if direction not in state['directions']:
  ledger.direction({'direction_id':direction,'mechanism':mechanism,'difference':difference,
   'scope':{'assets':SYMBOLS,'holding_sessions':20,'max_gross':.75,'tushare_points':8000},
   'data_status':'available','first_falsifier':falsifier,'priority_reason':name+' tests a separate economic allocation cause with already admitted inputs and fixed controls.',
   'memory_query':{'coloss_budget':'tail','path_jackknife':'jump','liquidity_recovery':'liquidity','gap_risk':'overnight','close_vwap':'vwap'}[model],
   'memory_application':history_application,'classification':'variant','history_refs':histories,'reopening':reopening})
 if state['directions'].get(direction,{}).get('status')!='active' or state['mode']!='focused':
  ledger.decide({'mode':'focused','direction_id':direction,'reason':'Registered new round and verified sources support this fixed substantive allocation variant.','next_action':'Preflight, freeze trial and execute all roles and three paths; review before continuing next mechanism.'})
 e={'item_id':trial_id,'lane':'trend_following','round_number':task['round_number'],'mechanism':mechanism,
  'hypothesis':name+' may improve net whole-account utility over the deployed policy and parent by its stated allocation mechanism.',
  'falsifier':falsifier,'formula':difference+' Exact source timing, rule, ordinary formation and controls frozen in provider.py and plan.md; all long-only actual accounts at100000CNY.',
  'formula_key':'trend:61:'+model+':macro7_100k_v1','sources':['fund_daily','fund_adj','fund_div','etf_limit','fund_basic','trade_cal','archived issuer action proofs'],
  'timing':'Observed T-close23:59 Asia/Shanghai, T+1 raw-open, double-slip and T+2; current-revision historical, not certified first vintage.',
  'universe':','.join(SYMBOLS),'comparison':card['matched_controls'],'historical_delta':difference,
  'holding_sessions':20,'minimum_effect':.01,'max_volatility_increment':0.,'max_drawdown_increment':0.,'evidence_stage':'exploratory'}
 p={'trial_id':trial_id,'round_key':task['round_key'],'direction_id':direction,'kind':'replay','stage':'candidate_evaluation','window':WINDOW,
  'expected':e['hypothesis'],'falsifier':falsifier,'resources':{'seconds':7200.,'data_calls':0,'storage_bytes':536870912},
  'memory_application':history_application,'experiment':e,'candidate':provider,'controls':controls,'selection_card':card,
  'data_refs':[m['data_admission_ref'],reference(out/'source-before-design.json'),reference(report/'plan.md'),reference(out/'source-units-vwap.json'),provider['entrypoint'],reference(root/'tools/trend_review.py')]}
 if model=='coloss_budget':p.update(repair_of='TREND61-COLOSS-BUDGET',repair_reason='Receipt DataFrame metadata scalar assignment only; no economic formula or previous accounts changed.',repair_refs=[reference(out/'provider-failure.json')])
 ledger.preflight()
 target=out/'candidates'/model/('plan-repair1.json' if model=='coloss_budget' else 'plan.json');require(not target.exists(),'preserve prior plan');write_json(target,p);ledger.plan(p)
 write_json(out/'candidates'/model/('registered-repair1.json' if model=='coloss_budget' else 'registered.json'),{k:ledger.status()['state']['trials'][trial_id][k] for k in ['trial_id','plan_hash','version','planned_at']})
 print(json.dumps({'trial_id':trial_id,'registered_before_targets_and_returns':True,'roles':2+len(controls),'paths':3}))


def execute(workspace,model):
 root,out,report,ledger=context(workspace);trial_id=trial_name(model)
 with session_scope(ledger):
  result=run_trial(ledger,trial_id,owner='fresh-trend61')
  write_json(out/'candidates'/model/'execution-receipt.json',{'trial_id':trial_id,
   'outcome':result.get('outcome'),'handoff':ledger.handoff(compact=True)})
 state=ledger.status()['state'];t=state['trials'][trial_id]
 print(json.dumps({'trial_id':trial_id,'status':t['status'],'outcome':t.get('outcome',{}).get('status'),
  'evaluation_ref':t.get('evaluation_ref'),'lease':state['lease']},ensure_ascii=False))


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['initialize','representative','register','execute']);p.add_argument('--workspace',required=True);p.add_argument('--model',choices=list(MODELS))
 a=p.parse_args();globals()[a.action](a.workspace,**({'model':a.model} if a.action in ('register','execute') else {}))
