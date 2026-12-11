"""Three contract-admissible FIRE44 hypotheses; no public source mutation."""
import argparse
import pandas as pd
import numpy as np
from quant_research.adapters.storage import RunStore,read_json,write_json
from quant_research.continuity.session import reference,session_scope
from quant_research.core.experiment import Experiment
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.lanes import stocks
from quant_research.runner import run_campaign
from study_v2 import ROOT,RUN,OUT,REPORT,SNAPSHOTS,JOBS,ledger
MODELS={
 'collection_retention_band':('会计篮子排名保留带','已有改进','same collection_cash_support=minrank(-receivables/assets,CFO/marketcap), daily cross-sectional risk residual; on each60session formation retain last selected names still in top20 residual, then fill top-ranked10, industrycap2;75%equity+17.5/7.5 bonds'),
 'collection_price_confirmation':('会计篮子价格确认','已有改进','same collection_cash_support risk residual computed over full eligible current cross-section; choose top10 subject to observed P[t-20]/P[t-120]-1>0,industrycap2;75%equity+17.5/7.5 bonds; no equity budget reduction'),
 'price_style_diversification':('动量价值固定分散','灵活','current cross-section momentum and book/price residual rankings; alternate one name from each ranking until5+5 distinct names with globalindustrycap2;75%equity+17.5/7.5bonds;60session formation; equal-weights; no fitted blend weight')}
def designs():
 return [Experiment(item_id=f'FIRE44-{i:02}',lane='bank_fire_cashflow',round_number=44,mechanism=v[0],hypothesis=v[0]+'可否在不减少75%股票资金预算下改善父策略的换手或价格反转风险，理由和失败条件在补充冻结计划。',falsifier='相对同源父策略/必要控制净收益及风险/压力不改善则不支持当前定义；完整PIT/未来确认仍不足，不替代。',formula=v[2],formula_key='bank_fire_cashflow:fire44:'+k+':v1',sources=('existing frozen annual finance and actual price-formation snapshots','native raw-price cash market and settled actions'),timing='each60sessions at close using only current available cross-section; nextopen T+1, delayT+2; current vendor vintage not first-release certified',universe='contract PIT-mainboard size-top70% eligible source pool and positive historical dividend-year participation;511010/511260 only',comparison='million cash start 969sessions; original11 roles+parent5+realBase5; exact75%equity parent/controls; original failure not reset',historical_delta='variant; '+v[1]+'; existing collection_cash_support parent or independently frozen44-03/04; structural turnover/price-confirmation/style diversification changes, no outcome calibration',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,(k,v) in enumerate(MODELS.items(),6)]
def adapter():
 a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.));f=a.feature_frame().copy();r=f.groupby('formation_date')[['receivables_quality','cash_distribution']].rank(pct=True);f['collection_cash_support']=r.min(axis=1).where(r.notna().all(axis=1))
 raw=a.context.snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date);raw['available_at']=raw.formation_date;raw['source_ann_date']=raw.formation_date;raw['broad_momentum']=raw.momentum;raw['broad_value']=raw.value
 f=f.merge(raw[['formation_date','ts_code','momentum']],on=['formation_date','ts_code'],validate='one_to_one');days=pd.DatetimeIndex(sorted(raw.formation_date.unique()));days=days[(days>='2022-01-04')&(days<=a.end)][::12]
 cache={};proof={}
 def base_selection(frame,key,direction):
  t,r=stocks.targets(frame,a.lane,key,direction=direction,end=a.end);r['economic_policy']='formation60';return t,{'receipt':r,'decisions':pd.DatetimeIndex(r.formation_date),'mode':'formation60'}
 def targets(key,direction):
  if (key,direction) in cache:return cache[key,direction]
  if key!='price_style_diversification' and direction in (0,2):ans=base_selection(f,'collection_cash_support',1)
  elif key=='price_style_diversification' and direction==2:ans=base_selection(raw,'broad_momentum',1)
  else:
   frame=raw if key=='price_style_diversification' else f;rows=[];checks=[];previous=[]
   for day,g in frame[frame.formation_date.isin(days)].groupby('formation_date',sort=True):
    fields=['circ_mv','adv20','beta120','vol120','payout']+(['momentum','value'] if key=='price_style_diversification' else ['collection_cash_support']+(['momentum'] if key=='collection_price_confirmation' else []))
    pool=g[g[fields].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)&g.payout.gt(0)].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy();assert len(pool)>=40
    chosen=[];counts={};used=set()
    def add(row):
     if row.ts_code in used or counts.get(row.industry,0)>=2:return False
     chosen.append(row);used.add(row.ts_code);counts[row.industry]=counts.get(row.industry,0)+1;return True
    if key=='price_style_diversification':
     pool['m_score']=(direction or 1)*stocks.residual_score(pool,pool.momentum);pool['v_score']=(direction or 1)*stocks.residual_score(pool,pool.value)
     ranks=[list(pool.sort_values([col,'ts_code'],ascending=[False,True]).itertuples()) for col in ['m_score','v_score']];offsets=[0,0]
     for j in range(10):
      sleeve=j%2
      while not add(ranks[sleeve][offsets[sleeve]]):offsets[sleeve]+=1
      offsets[sleeve]+=1
     if direction==0:
      x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120},index=pool.index);x=(x-x.mean())/x.std().clip(lower=1e-9);matches=[]
      for row in chosen:
       options=pool[pool.industry.eq(row.industry)&~pool.ts_code.isin(used)];assert len(options)>0;ix=(x.loc[options.index]-x.loc[row.Index]).pow(2).sum(axis=1).sort_values(kind='stable').index[0];m=next(pool.loc[[ix]].itertuples());matches.append(m);used.add(m.ts_code)
      chosen=matches
    else:
     pool['score']=(direction if key=='collection_retention_band' else 1)*stocks.residual_score(pool,pool.collection_cash_support);ranked=pool.sort_values(['score','ts_code'],ascending=[False,True])
     if key=='collection_retention_band':
      top20=set(ranked.head(20).ts_code)
      for row in ranked[ranked.ts_code.isin(previous)&ranked.ts_code.isin(top20)].itertuples():add(row)
     else:ranked=ranked[ranked.momentum.gt(0) if direction==1 else ranked.momentum.le(0)]
     for row in ranked.itertuples():
      if len(chosen)>=10:break
      add(row)
    assert len(chosen)==10,(day,key,len(chosen));previous=[row.ts_code for row in chosen]
    rows.extend({'formation_date':day,'ts_code':row.ts_code,'target_weight':.075,'available_at':day,'feature':float(getattr(row,'score',getattr(row,'m_score',0.))),'industry':row.industry} for row in chosen)
    rows.extend({'formation_date':day,'ts_code':c,'target_weight':w,'available_at':day,'feature':0.,'industry':'government_fund'} for c,w in [('511010.SH',.175),('511260.SH',.075)])
    checks.append({'formation_date':str(day.date()),'source_qualified':len(pool),'selected':len(chosen),'momentum_min':float(min(getattr(row,'momentum',0.) for row in chosen)),'actual_mode':'formation60'})
   t=pd.DataFrame(rows);receipt=t.groupby('formation_date',as_index=False).agg(source_qualified=('ts_code','size'),formation_gross=('target_weight','sum'));receipt['economic_policy']='formation60';ans=(t,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60'});proof[key+':'+str(direction)]=checks
  cache[key,direction]=ans;return ans
 a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2};a.input_checks=proof
 a.research_policy={'study_ref':reference(__import__('pathlib').Path(__file__)),'plan_ref':reference(REPORT/'supplemental-plan.md'),'models':MODELS,'scope':'actual contract60session and allowedassets; old failures preserved; no candidate future/PIT upgrade'}
 return a
def prepare():
 a=adapter();l=ledger();m=l.mandate(l.status()['state']);assert m['constraints']['holding_sessions']==[60,60];proof={}
 for e,k in zip(a.specs,a.keys):
  pairs={r:a.targets(k,d) for r,d in a.target_directions.items()};checks={r:a.preflight(*v) for r,v in pairs.items()};wide={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()};n=int(wide['candidate'].sub(wide['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum());assert n>=12
  for r,(t,d) in pairs.items():assert d['mode']=='formation60' and not t.ts_code.eq('518880.SH').any() and len(d['decisions'])==17
  proof[e.item_id]={'target_interventions':n,'unit':'actual60-session formation dates with target differences; not independent power','checks':checks,'contract_assets_checked':True,'contract_frequency_checked':True,'returns_observed':False}
 hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(ROOT/'reports/research-719e6baea4d447dbbbfcebf603489589/candidates/FIRE-R8-01/review.md'),reference(REPORT/'candidates/FIRE44-01/partial-review.md')]
 cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],'history_refs':hist,'source_status':'available','coverage':'969sessions,17actual60day formations; allowed assets and selected feature missingness checked; old illegal01 exposed and reviewed','publication_frequency':'existing annual financial information and daily close prices;60day allocation','effective_events':proof[e.item_id]['target_interventions'],'effective_event_unit':'actual allocation intervention dates vs necessary control; not independent source or statistical samples','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'read actual contract; all selected data and controls available; preserve current-vintage qualification limitations','next_step':'each full comparison reviewed before next'} for e,k in zip(a.specs,a.keys)}
 RunStore(OUT).freeze('supplemental-feasibility.json',cards);RunStore(OUT).freeze('supplemental-preflight.json',proof);RunStore(OUT).freeze('supplemental-availability.json',a.input_checks);RunStore(OUT).freeze('supplemental-designs.json',{'experiments':[e.to_dict() for e in a.specs],'code_ref':reference(__import__('pathlib').Path(__file__)),'plan_ref':reference(REPORT/'supplemental-plan.md')});print('3supplemental frozen,0returns',flush=True)
def execute(limit):
 l=ledger();a=adapter()
 with session_scope(l):r=run_campaign(a,OUT/'campaign-supplemental',feasibility=read_json(OUT/'supplemental-feasibility.json'),limit=limit)
 print('completed supplemental',len(r),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','execute']);p.add_argument('--limit',type=int);a=p.parse_args();execute(a.limit) if a.action=='execute' else prepare()
