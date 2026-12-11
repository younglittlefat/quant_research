"""Return-blind FIRE43 risk budgets and independent allocation, native engine unchanged."""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import reference,session_scope,prepare_session,record_validation,load_session
from quant_research.continuity.representative import validate_delivery
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.core.experiment import Experiment
from quant_research.runner import run_campaign

ROOT=Path(__file__).resolve().parents[3]
RUN='research-92f234c3451648efa72bbf0583fe06df'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS={
 'accounting_risk_budget':('会计候选的股票风险预算','已有改进','stock75 scaled down to 6% conservative sum(weight*vol120) risk proxy; bonds17.5/7.5; cash remainder'),
 'inversevol_diversification':('个股风险分散的会计篮子','已有改进','same10 stocks inverse contemporaneous vol120 allocation25%; individual cap5%; bonds17.5/7.5'),
 'lowvol_income':('低波分红分散组合','独立探索','positive payout eligible pool lowest vol120, top10 industrycap2; stocks25%, bonds45/15%, cash15%'),
 'treasury_relative_strength':('国债相对强弱配置','独立探索','511260=.425+.325*tanh((TR63_511260-TR63_511010)/.02); 511010=.85-w; cash15%'),
 'defensive_blend':('低波股票与国债相对强弱各半','灵活','fixed half lowvol_income and half treasury_relative_strength targets; no outcome tuning'),
}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
 ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),
 ('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),
 ('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]

def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)

def designs():
 return [Experiment(item_id=f'FIRE43-{i:02}',lane='bank_fire_cashflow',round_number=43,mechanism=v[0],
  hypothesis=v[0]+'是否在真实费用、提款与储备规则下改善收益风险；经济理由及失效条件在收益前plan.md。',
  falsifier='相对真实Base及冻结必要控制的收益/风险/提款不改善则不支持当前实现；来源、未来确认和原资格不足不予替代。',
  formula=v[2],formula_key='bank_fire_cashflow:fire43:'+key+':v1',
  sources=('available frozen native raw-price market and corporate actions','PIT formation features and existing annual financial inputs'),
  timing='形成日23:59前已知；已发生除息事件只用于截至当日回看收益；60交易日形成，T+1开盘；current-vintage历史不是首发PIT认证。',
  universe='合同PIT沪深主板、511010和511260；正payout资格只表示过去分红年度持续性，不是收益率。',
  comparison='同969交易日、100万元空仓、原11角色与真实每日Base5场景；另父项5场景复用必要账户；各角色暴露差单列。',
  historical_delta='variant; '+v[1]+'；不是重开F40已关闭精确定义。前两项改Round8首项风险分配，独立两项移除Base和会计双条件，既有久期/低波家族不宣称新颖。',
  holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,(key,v) in enumerate(MODELS.items(),1)]

def adapter():
 a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.))
 f=a.feature_frame().copy();ranks=f.groupby('formation_date')[['receivables_quality','cash_distribution']].rank(pct=True)
 f['collection_cash_support']=ranks.min(axis=1).where(ranks.notna().all(axis=1))
 parent_t,parent_r=stocks.targets(f,a.lane,'collection_cash_support',direction=1,end=a.end)
 days=pd.DatetimeIndex(sorted(parent_r.formation_date.unique()))
 raw=a.context.snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date)
 # Total-return observations use only already effective events, with no future-adjustment factor.
 close=pd.DataFrame(a.market.arrays['close'],index=a.market.calendar,columns=a.market.codes)
 returns=close.pct_change(fill_method=None)
 for event in a.market.actions:
  day=pd.Timestamp(event['ex_date']);code=event['ts_code']
  if day in close.index and code in close.columns:
   prior=close[code].shift(1).loc[day]
   if pd.notna(prior) and prior>0:
    returns.loc[day,code]=(close.loc[day,code]*(1+event['share_ratio'])+event['cash_per_share'])/prior-1
 cache={}
 def pack(rows):
  t=pd.DataFrame(rows).sort_values(['formation_date','ts_code']).reset_index(drop=True)
  receipt=t.groupby('formation_date',as_index=False).agg(source_qualified=('ts_code','size'),formation_gross=('target_weight','sum'))
  receipt['economic_policy']='formation60'
  return t,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60'}
 def lowvol(direction):
  rows=[]
  for day,g in raw[raw.formation_date.isin(days)].groupby('formation_date',sort=True):
   valid=g.payout.gt(0)&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.vol120.gt(0)
   pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
   pool=pool.sort_values(['vol120','ts_code'],ascending=[direction!=-1,True]);chosen=[];industries={}
   for row in pool.itertuples():
    if industries.get(row.industry,0)>=2:continue
    chosen.append(row);industries[row.industry]=industries.get(row.industry,0)+1
    if len(chosen)==10:break
   assert len(chosen)==10
   if direction==0:
    x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120},index=pool.index)
    x=(x-x.mean())/x.std().clip(lower=1e-9);used={row.ts_code for row in chosen};matched=[]
    for row in chosen:
     avail=pool[pool.industry.eq(row.industry)&~pool.ts_code.isin(used)];assert len(avail)>0
     ix=((x.loc[avail.index]-x.loc[row.Index])**2).sum(axis=1).sort_values(kind='stable').index[0]
     match=next(pool.loc[[ix]].itertuples());matched.append(match);used.add(match.ts_code)
    chosen=matched
   rows.extend({'formation_date':day,'ts_code':row.ts_code,'target_weight':.025,'available_at':day,'feature':float(row.vol120)} for row in chosen)
   rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'feature':0.} for c,w in [('511010.SH',.45),('511260.SH',.15)])
  return pack(rows)
 def targets(key,direction):
  ck=(key,direction)
  if ck in cache:return cache[ck]
  if key in ['accounting_risk_budget','inversevol_diversification']:
   if direction==2:
    # Exact former parent target/receipt, preserving its native formation policy.
    receipt=parent_r.copy();receipt['economic_policy']='formation60'
    ans=(parent_t.copy(),{'receipt':receipt,'decisions':days,'mode':'formation60'})
   else:
    rows=[]
    for day,g in parent_t.groupby('formation_date',sort=True):
     sg=g[~g.ts_code.isin(['511010.SH','511260.SH'])].copy();codes=list(sg.ts_code)
     observed=raw[raw.formation_date.eq(day)].set_index('ts_code').vol120.reindex(codes);assert observed.notna().all() and observed.gt(0).all()
     if direction==0:weights=np.full(10,.025)
     elif key=='accounting_risk_budget':
      v=np.full(10,.075);sigma=float(v@observed.to_numpy());scale=min(1.,.06/max(sigma,1e-9))
      weights=v*(scale if direction==1 else 1-scale)
     else:
      risk=np.maximum(observed.to_numpy(),1e-6);w=1/risk if direction==1 else risk
      weights=np.minimum(.25*w/w.sum(),.05)
     rows.extend({'formation_date':day,'ts_code':c,'target_weight':float(w),'available_at':day,'feature':0.} for c,w in zip(codes,weights))
     rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'feature':0.} for c,w in [('511010.SH',.175),('511260.SH',.075)])
    ans=pack(rows)
  elif key=='lowvol_income':ans=lowvol(0 if direction==2 else direction)
  elif key=='treasury_relative_strength':
   rows=[]
   for day in days:
    rr=returns.loc[:day,['511010.SH','511260.SH']].tail(63);assert rr.notna().all().all() and len(rr)==63
    tr=(1+rr).prod()-1;delta=float(tr['511260.SH']-tr['511010.SH']);sign=0 if direction==2 else direction
    long=.425+.325*np.tanh(sign*delta/.02)
    rows.extend({'formation_date':day,'ts_code':c,'target_weight':float(w),'available_at':day,'feature':delta} for c,w in [('511010.SH',.85-long),('511260.SH',long)])
   ans=pack(rows)
  else:
   if direction==2:ans=targets('lowvol_income',1)
   else:
    t1,_=targets('lowvol_income',direction);t2,_=targets('treasury_relative_strength',direction)
    t=pd.concat([t1,t2]);t=t.groupby(['formation_date','ts_code'],as_index=False).agg(target_weight=('target_weight','sum'));t.target_weight*=.5;t['available_at']=t.formation_date;t['feature']=0.
    ans=pack(t.to_dict('records'))
  cache[ck]=ans;return ans
 a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2}
 a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'correction_ref':reference(REPORT/'input-correction.md'),'models':MODELS,'scope':'60-session native policy; unchanged 8% withdrawal reserve, real capacity and deployment Base; no future/PIT upgrade'}
 return a

def prepare():
 l=ledger();prepare_session(l,resume=True,run_id=RUN,round_scope='FIRE43, default2 improvements+2 independent explorations+1 fixed blend; at least5 complete same-cohort candidates with all reviewed; 1872 inherited no recomputation. No outcome tuning; first review before later accounts; whole native qualification unchanged.')
 body,_,_=load_session(l);assert body['round_number']==43
 write_json(REPORT/'receipts/task-start-v2.json',{'run_id':RUN,'round_number':43,'round_key':body['round_key'],'reference_inheritance':body['reference_inheritance'],'N_M_R':[0,0,0],'inherited_reference_accounts':1872,'recomputed_reference_accounts':0,'preflight':l._preflight(l.status()['state'])})
 a=adapter();history=[reference(OUT/n) for n in ['history-search.json','history-f40.json','history-duration.json','history-parent.json']]
 history += [reference(ROOT/p) for p in ['reports/research-719e6baea4d447dbbbfcebf603489589/candidates/FIRE-R8-01/review.md','reports/second-pass-v1/items/F40-01.md','reports/second-pass-v1/items/F40-14.md','reports/round7-fire/candidates/I12B4_duration_drawdown_budget_router/screen.md','reports/round7-fire/candidates/I10P5_return_floor_vol_target/screen.md']]
 write_json(OUT/'availability-v2.json',{'sources':a.sources,'start':a.start,'end':a.end,'sessions':len(a.evaluation_sessions),'market_fields':list(a.market.arrays),'available_source_observations':969,'unit':'distinct completed daily market closes in cohort used by risk/relative-strength definitions; not independent statistical events or annual statement releases','returns_not_computed':True})
 cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+': '+MODELS[k][0],'history_refs':history,'source_status':'available','coverage':'969 real sessions; actual prior closes, already effective actions, frozen annual/formation fields; history bounded, no novelty proof','publication_frequency':'daily close observations; formation every60sessions, annual-accounting parent retains its original publication timing','effective_events':969,'effective_event_unit':'actual distinct close publications used by price risk inputs; not independent releases, target interventions or power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'Inputs exist; test concrete allocation and necessary controls on exposed history; no scientific promotion inferred.','next_step':'freeze all5; target-check; first full replay and review; then one candidate at a time'} for e,k in zip(a.specs,a.keys)}
 RunStore(OUT).freeze('feasibility-v2.json',cards);RunStore(OUT).freeze('designs-v2.json',{'experiments':[e.to_dict() for e in a.specs],'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'availability_ref':reference(OUT/'availability-v2.json')})
 print('all five designs frozen; no candidate returns',flush=True)

def target_check():
 a=adapter();proof={}
 for e,k in zip(a.specs,a.keys):
  pairs={r:a.targets(k,d) for r,d in a.target_directions.items()};checks={r:a.preflight(*v) for r,v in pairs.items()};tables={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
  interventions=int(tables['candidate'].sub(tables['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum());assert interventions>=12
  proof[e.item_id]={'source_identities':a.sources,'target_interventions_vs_control':interventions,'unit':'formation dates whose target coordinates differ; not fills or independent power','checks':checks,'gross':{r:{'min':float(t.sum(axis=1).min()),'max':float(t.sum(axis=1).max())} for r,t in tables.items()},'returns_observed':False}
 write_json(OUT/'target-preflight.json',proof);print(json.dumps(proof,ensure_ascii=False),flush=True)

def representative():
 l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31');t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference';manifest=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(manifest)
 with session_scope(l):
  rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,reference_account={'account_id':manifest.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'unchanged native million FIRE Base January2019 engineering only','reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))});record_validation(l,rec)
 write_json(REPORT/'receipts/representative.json',rec);print('representative passed',flush=True)

def execute(limit):
 l=ledger();a=adapter()
 with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility-v3.json'),limit=limit)
 print('completed comparisons',len(result),flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','target_check','representative','execute']);p.add_argument('--limit',type=int);args=p.parse_args()
 if args.action=='execute':execute(args.limit)
 else:globals()[args.action]()

