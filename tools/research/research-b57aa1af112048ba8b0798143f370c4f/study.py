"""FIRE48: preregistered, source-masked native cash-account comparisons."""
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
RUN='research-b57aa1af112048ba8b0798143f370c4f'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS={
 'working_risk':('净营运资本篮子的波动预算','历史改进','same legal FIRE47-03 names; stock budget min(.75,.10/median selected vol120); control fixed .375, parent .75; remaining bonds70/30'),
 'cash_margin':('经营利润率的现金兑现约束','历史改进','minrank(operate_profit/positive revenue,CFO/operate_profit where profit>1m); parent operating margin; .75 equities'),
 'low_turnover':('低交易拥挤的分红参与股票','独立探索','negative formation-day turnover_rate; native industry/size/ADV/beta/vol residual; .40 equities; nearest control'),
 'low_beta':('低市场敏感度的分红参与股票','独立探索','negative beta120, industry demean rank and size/ADV residual only; .40 equities; control size/ADV nearest, parent negative vol120 same selector'),
 'debt_cash':('再投资后现金的负债覆盖','灵活','(CFO-capex)/(assets*debt_to_assets/100) where debt>1m; parent self_funded_capex; .75 equities'),
}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
 ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
 ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
 ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),
 ('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
 ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),
 ('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
 return [Experiment(item_id=f'FIRE48-{i:02}',lane='bank_fire_cashflow',round_number=48,mechanism=v[0],
  hypothesis=v[0]+'在冻结控制下检验收益风险或提款改善；历史疑问/失败边界详收益前plan。',
  falsifier='对真实Base/直接父与必要控制无稳健风险收益及提款改善则关闭当前实现；不把仓位差当纯alpha。',
  formula=v[2],formula_key='bank_fire_cashflow:fire48:'+k+':v1',sources=('native annual feature_frame and formation price-risk features','raw market and actual corporate actions'),
  timing='formation60 close known, T+1/T+2; available_at<=formation; 0<=annual age<=550 before every cross sectional rank',
  universe='admitted PIT mainboard top70% float cap; payout participation>0; source-valid pool; two government ETFs only',
  comparison='969 sessions,1m empty start; native11+parent5+true daily Base5; cost delay withdrawal fixed',
  historical_delta='known-family variant; '+v[1]+'; exact FIRE47 corrected originals,43/46,legacy BFI38 read; mechanism change and unresolved coverage in frozen plan',
  holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,(k,v) in enumerate(MODELS.items(),1)]

def features(a):
 f=a.feature_frame().copy();age=(f.formation_date-f.end_date).dt.days
 valid=age.between(0,550)&f.available_at.le(f.formation_date)
 assets=f.total_assets.where(f.total_assets.gt(0));revenue=f.revenue.combine_first(f.total_revenue)
 payable=f.acct_payable.combine_first(f.accounts_pay)
 values={'working_risk':-(f.accounts_receiv+f.inventories-payable)/assets,
  'operating_margin':f.operate_profit/revenue.where(revenue.gt(0)),
  'cash_conversion':f.n_cashflow_act/f.operate_profit.where(f.operate_profit.gt(1e6)),
  'low_turnover':-f.turnover_rate,'low_beta':-f.beta120,'low_vol':-f.vol120,
  'debt_cash':(f.n_cashflow_act-f.c_pay_acq_const_fiolta)/(assets*f.debt_to_assets/100).where((assets*f.debt_to_assets/100).gt(1e6)),
  'self_funded_capex':(f.n_cashflow_act-f.c_pay_acq_const_fiolta)/assets}
 for k,v in values.items():f[k]=v.where(valid).replace([np.inf,-np.inf],np.nan)
 ranks=f.groupby('formation_date')[['operating_margin','cash_conversion']].rank(pct=True)
 f['cash_margin']=ranks.min(axis=1).where(ranks.notna().all(axis=1))
 assert all(f.loc[~valid,k].isna().all() for k in [*values,'cash_margin'])
 return f

def special_targets(f,a,key,direction):
 rows=[];receipts=[];days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
 for day,g in f[f.formation_date.isin(days)].groupby('formation_date',sort=True):
  valid=g[[key,'circ_mv','adv20','beta120','vol120','payout']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)
  pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy();assert len(pool)>=40
  y=pool[key].rank(pct=True)-.5;y-=y.groupby(pool.industry).transform('mean')
  x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20)})
  x=x.apply(lambda c:(c-c.mean())/max(c.std(),1e-9));x=x-x.groupby(pool.industry).transform('mean')
  residual=y-pd.Series(x.to_numpy()@np.linalg.lstsq(x.to_numpy(),y.to_numpy(),rcond=None)[0],index=pool.index)
  pool['selection']=(direction or 1)*residual;pool=pool.sort_values(['selection','ts_code'],ascending=[False,True])
  chosen=[];count={}
  for r in pool.itertuples():
   if count.get(r.industry,0)>=2:continue
   chosen.append(r);count[r.industry]=count.get(r.industry,0)+1
   if len(chosen)==10:break
  assert len(chosen)==10
  if direction==0:
   used={r.ts_code for r in chosen};matches=[]
   # Independent controls match size/liquidity; beta is the tested risk exposure.
   z=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20)})
   z=(z-z.mean())/z.std().clip(lower=1e-9)
   for r in chosen:
    avail=pool[pool.industry.eq(r.industry)&~pool.ts_code.isin(used)];assert len(avail)>0
    idx=(z.loc[avail.index]-z.loc[r.Index]).pow(2).sum(axis=1).sort_values(kind='stable').index[0]
    match=next(pool.loc[[idx]].itertuples());matches.append(match);used.add(match.ts_code)
   chosen=matches
  for r in chosen:rows.append({'formation_date':day,'ts_code':r.ts_code,'target_weight':.04,'available_at':r.available_at,'industry':r.industry,'feature':getattr(r,key),'beta120':r.beta120,'circ_mv':r.circ_mv,'adv20':r.adv20})
  rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'industry':'government_fund'} for c,w in [('511010.SH',.42),('511260.SH',.18)])
  receipts.append({'formation_date':day,'source_qualified':len(pool),'selected':10,'residual_std':float(residual.std()),'source_ann_max':pool.source_ann_date.max(),'formation_gross':1.})
 return pd.DataFrame(rows),pd.DataFrame(receipts)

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
   factor={'cash_margin':'operating_margin','debt_cash':'self_funded_capex','low_beta':'low_vol'}.get(key,key)
   actual=0 if key=='low_turnover' else 1
  if key=='low_beta':t,r=special_targets(f,a,factor,actual)
  else:
   t,r=stocks.targets(f,a.lane,factor,direction=1 if key=='working_risk' else actual,end=a.end)
   if key in ['working_risk','low_turnover']:
    records=[]
    for day,g in t.groupby('formation_date',sort=True):
     stock=~g.ts_code.isin(['511010.SH','511260.SH'])
     if key=='working_risk':
      v=f[f.formation_date.eq(day)&f.ts_code.isin(g.loc[stock,'ts_code'])].vol120
      assert len(v)==10 and v.gt(0).all();dynamic=min(.75,.10/float(v.median()))
      budget={1:dynamic,0:.375,2:.75,-1:.75-dynamic}[direction]
     else:budget=.4
     g=g.copy();g.loc[stock,'target_weight']=budget/10
     g.loc[g.ts_code.eq('511010.SH'),'target_weight']=(1-budget)*.7
     g.loc[g.ts_code.eq('511260.SH'),'target_weight']=(1-budget)*.3
     records.extend(g.to_dict('records'))
     proof[key+':'+str(direction)]=proof.get(key+':'+str(direction),[])+[{'formation_date':str(day.date()),'stock_budget':budget}]
    t=pd.DataFrame(records)
  ans=pack(t,r);cache[key,direction]=ans;return ans
 a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS
 a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2};a.source_frame=f;a.input_checks=proof
 a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'models':MODELS,
  'scope':'million formation60, native11+parent5+deployed Base5; exposed historical mechanism study; no OOS claim'}
 return a

def freeze():
 l=ledger();l._preflight(l.status()['state']);b,_,_=load_session(l);assert b['round_number']==48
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
 cols=[*MODELS,'operating_margin','cash_conversion','low_vol','self_funded_capex']
 counts={k:{'nonmissing':int(ff[k].notna().sum()),'invalid_nonmissing':int((ff[k].notna()&~valid).sum())} for k in cols};assert all(x['invalid_nonmissing']==0 for x in counts.values())
 hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(ROOT/'reports/research-86d186bef13247ffa385a733c7843416/qualification-clarification.md'),reference(REPORT/'plan.md')]
 cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],'history_refs':hist,'source_status':'available',
  'coverage':'969 sessions and 17 target decision dates; actual units/window/missing and source expiry verified; not independent releases',
  'publication_frequency':'annual financial after actual release; price features formation-day,60-session decision',
  'effective_events':proof[e.item_id]['target_interventions'],'effective_event_unit':'actual target allocation differences versus frozen necessary control; not filled or independent power',
  'vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'inputs/formula/falsifier/control frozen before returns; history exposed','next_step':'full native comparison then immediate economic review'} for e,k in zip(a.specs,a.keys)}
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
