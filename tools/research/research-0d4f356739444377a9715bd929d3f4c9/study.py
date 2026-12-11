"""FIRE49: preregistered cash productivity and financing comparisons."""
from pathlib import Path
import argparse
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference, session_scope, record_validation, load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign
ROOT=Path(__file__).resolve().parents[3]
RUN='research-0d4f356739444377a9715bd929d3f4c9'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS={
 'cash_working':('营运资本占用的经营现金生产率','历史改进','CFO/(receivables+inventory), denominator>1m CNY; parent -(receivables+inventory-payables)/assets; .75 equities'),
 'recurring_margin':('经常利润下限的营业利润率','历史改进','min(operating_profit,profit_dedt)/positive_revenue, negative values allowed; parent operating_profit/revenue; no cash gate; .75 equities'),
 'financing_gap':('短期融资缺口负担','独立探索','-(notes_payable+max(capex-CFO,0))/assets, missing notes not zero; parent -debt_to_assets; .75 equities'),
 'residual_payout':('分红参与后的再投资剩余现金收益率','灵活','payout*(CFO-capex)/(circ_mv*10000), payout is 3y paid participation not dividend yield; parent CFO/market cap; .75 equities'),
 'physical_cash':('实物经营资产的经营现金生产率','独立探索','CFO/(fixed_assets+construction_in_progress), denominator>1m CNY; parent CFO/assets; .75 equities'),
}
PARENTS={'cash_working':'working_parent','recurring_margin':'operating_margin',
         'financing_gap':'simple_debt','residual_payout':'cash_distribution_parent',
         'physical_cash':'cash_on_assets'}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
 ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
 ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
 ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
 ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
 ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
 ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
 return [Experiment(item_id=f'FIRE49-{i:02}',lane='bank_fire_cashflow',round_number=49,mechanism=v[0],
  hypothesis=v[0]+'在冻结控制下检验收益风险或提款改善；历史疑问/失败边界详收益前plan。',
  falsifier='对真实Base/直接父与必要控制无稳健风险收益及提款改善则关闭当前实现；不把仓位差当纯alpha。',
  formula=v[2],formula_key='bank_fire_cashflow:fire49:'+k+':v1',sources=('native annual feature_frame and formation price-risk features','raw market and actual corporate actions'),
  timing='formation60 close known, T+1/T+2; available_at<=formation; 0<=annual age<=550 before every cross sectional rank',
  universe='admitted PIT mainboard top70% float cap; payout participation>0; source-valid pool; two government ETFs only',
  comparison='969 sessions,1m empty start; native11+parent5+true daily Base5; cost delay withdrawal fixed',
  historical_delta=v[1]+'; FIRE47/48 originals and FIRE46/legacy F40 read; mechanism change, strong parent and unresolved novelty coverage in frozen plan',
  holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,(k,v) in enumerate(MODELS.items(),1)]

def features(a):
 f=a.feature_frame().copy();age=(f.formation_date-f.end_date).dt.days
 valid=age.between(0,550)&f.available_at.le(f.formation_date)
 assets=f.total_assets.where(f.total_assets.gt(0));revenue=f.revenue.combine_first(f.total_revenue)
 payable=f.acct_payable.combine_first(f.accounts_pay)
 working=f.accounts_receiv+f.inventories
 physical=f.fix_assets+f.cip
 cfo=f.n_cashflow_act;capex=f.c_pay_acq_const_fiolta
 values={'cash_working':cfo/working.where(working.gt(1e6)),
  'working_parent':-(working-payable)/assets,
  'recurring_margin':pd.concat([f.operate_profit,f.profit_dedt],axis=1).min(axis=1,skipna=False)/revenue.where(revenue.gt(0)),
  'operating_margin':f.operate_profit/revenue.where(revenue.gt(0)),
  'financing_gap':-(f.notes_payable+(capex-cfo).clip(lower=0))/assets,
  'simple_debt':-f.debt_to_assets,
  'residual_payout':f.payout*(cfo-capex)/(f.circ_mv*1e4).where(f.circ_mv.gt(0)),
  'cash_distribution_parent':cfo/(f.circ_mv*1e4).where(f.circ_mv.gt(0)),
  'physical_cash':cfo/physical.where(physical.gt(1e6)),
  'cash_on_assets':cfo/assets}
 for k,v in values.items():f[k]=v.where(valid).replace([np.inf,-np.inf],np.nan)
 assert all(f.loc[~valid,k].isna().all() for k in values)
 return f

def adapter():
 a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f=features(a);cache={};proof={}
 def pack(t,r):
  t=t.sort_values(['formation_date','ts_code']).reset_index(drop=True);r=r.copy();r['economic_policy']='formation60'
  return t,{'receipt':r,'decisions':pd.DatetimeIndex(r.formation_date),'mode':'formation60',
   'implementation':{'version':2,'signal_start':'2022-01-04','required_instruments':['511010.SH','511260.SH'],'participation':{'511010.SH':'holding','511260.SH':'holding'}}}
 def targets(key,direction):
  if (key,direction) in cache:return cache[key,direction]
  factor=key;actual=direction
  if direction==2:
   factor=PARENTS[key];actual=1
  t,r=stocks.targets(f,a.lane,factor,direction=actual,end=a.end)
  ans=pack(t,r);cache[key,direction]=ans;return ans
 a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
 a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2};a.source_frame=f;a.input_checks=proof
 a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'models':MODELS,
  'scope':'million formation60, native11+parent5+deployed Base5; exposed historical mechanism study; no OOS claim'}
 return a

def freeze():
 l=ledger();l._preflight(l.status()['state']);b,_,_=load_session(l);assert b['round_number']==49
 RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in designs()],'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'source_probe':reference(OUT/'source-probe.json'),'returns_observed':False})
 print('formula frozen, targets/returns not observed',flush=True)

def prepare():
 l=ledger();a=adapter();m=read_json(OUT/'mandate.json');proof={};f=a.source_frame
 from quant_research.continuity.implementation import prepare_check
 for e,k in zip(a.specs,a.keys):
  pairs={role:a.targets(k,d) for role,d in a.target_directions.items()}
  checks={role:a.preflight(*v) for role,v in pairs.items()}
  impl={role:prepare_check(a,*v,a.evaluation_sessions,m['constraints']) for role,v in pairs.items()}
  wide={role:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for role,(t,_) in pairs.items()}
  n=int(wide['candidate'].sub(wide['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum());assert n>0
  ages={}
  for role,(t,_) in pairs.items():
   s=t[~t.ts_code.isin(['511010.SH','511260.SH'])][['formation_date','ts_code']].merge(f[['formation_date','ts_code','end_date','available_at']],on=['formation_date','ts_code'],validate='one_to_one')
   age=(s.formation_date-s.end_date).dt.days;assert len(s)==170 and age.between(0,550).all() and s.available_at.le(s.formation_date).all()
   ages[role]={'stock_targets':len(s),'max_age_days':int(age.max()),'stale_or_missing':0,'future':0}
  proof[e.item_id]={'preflight':checks,'implementation':impl,'target_interventions':n,'target_source_age':ages,'returns_observed':False}
  print(e.item_id,'all role target checks passed',n,flush=True)
 days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12];ff=f[f.formation_date.isin(days)];age=(ff.formation_date-ff.end_date).dt.days;valid=age.between(0,550)&ff.available_at.le(ff.formation_date)
 cols=[*MODELS,*PARENTS.values()]
 counts={k:{'nonmissing':int(ff[k].notna().sum()),'invalid_nonmissing':int((ff[k].notna()&~valid).sum())} for k in cols};assert all(x['invalid_nonmissing']==0 for x in counts.values())
 hist=[reference(p) for p in sorted(REPORT.glob('search-*.json'))]+[reference(ROOT/'reports/research-86d186bef13247ffa385a733c7843416/qualification-clarification.md'),reference(ROOT/'reports/research-b57aa1af112048ba8b0798143f370c4f/plan.md'),reference(REPORT/'plan.md')]
 cards={e.item_id:{'classification':'variant' if i in (1,2,4) else 'new','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],'history_refs':hist,'source_status':'available',
  'coverage':'969 sessions and 17 target decision dates; actual units/window/missing and source expiry verified; not independent releases',
  'publication_frequency':'annual financial after actual release; price features formation-day,60-session decision',
  'effective_events':proof[e.item_id]['target_interventions'],'effective_event_unit':'actual target allocation differences versus frozen necessary control; not filled or independent power',
  'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'inputs/formula/falsifier/control frozen before returns; history exposed','next_step':'full native comparison then immediate economic review'} for i,(e,k) in enumerate(zip(a.specs,a.keys),1)}
 RunStore(OUT).freeze('availability.json',{'sources':a.sources,'whole_pool':counts,'all_rows':len(ff),'annual_valid':int(valid.sum()),'policy_checks':a.input_checks,'source_probe_ref':reference(OUT/'source-probe.json'),'returns_observed':False})
 RunStore(OUT).freeze('target-preflight.json',proof);RunStore(OUT).freeze('feasibility.json',cards)
 print('all source/target/feasibility frozen, zero returns',flush=True)

def representative():
 l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6),start='2019-01-02',end='2019-01-31');t,d=a.base_targets()
 refroot=PRIOR/'study-representative-v3/reference';mp=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(mp)
 with session_scope(l):
  rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,reference_account={'account_id':mp.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'million Base January2019 engineering only','reference_manifest':reference(mp),'study_ref':reference(Path(__file__))})
  record_validation(l,rec)
 write_json(REPORT/'receipts/representative.json',rec);print('representative passed',flush=True)

def execute(limit):
 l=ledger();a=adapter()
 with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
 print('completed',len(result),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','prepare','representative','execute']);p.add_argument('--limit',type=int);args=p.parse_args()
 execute(args.limit) if args.action=='execute' else globals()[args.action]()
