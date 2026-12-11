"""FIRE44: fixed-budget improvements and independent price mechanisms."""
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
RUN='research-8041167d364c420ba638b72fd19bf45e'
OUT=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
SNAPSHOTS=Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
PRIOR=Path('D:/bt_shared_data/quant_research/round6-fire-archive-readback/artifacts-67bf5dba2dfd05a4')
MODELS={
 'bank_inverse_risk':('Base银行袖套风险均衡','已有改进','daily active Base bank names, same total bank target; weights proportional 1/actual 126-session total-return volatility; equal-name control; exact Base parent'),
 'bank_gold_relative_trend':('Base银行黄金相对趋势','已有改进','daily Base bank/gold target total fixed; bank and gold base weights multiplied exp(+/-0.5*tanh((TR126_bank_equal-TR126_gold)/0.10)), normalized to same risk sleeve; Base control and parent'),
 'broad_momentum':('跨行业中期动量','独立探索','formation60; residualized adjusted P[t-20]/P[t-120]-1; top10 max2 per industry at7.5%, bonds17.5/7.5%; same-industry risk-neighbor control'),
 'broad_value':('跨行业账面价值折价','独立探索','formation60; residualized positive book/price=1/PB; top10 max2 per industry at7.5%, bonds17.5/7.5%; same-industry risk-neighbor control'),
 'bank_paid_yield':('Base银行实付分红再配置','灵活','daily active Base bank names; same total bank target, weights proportional sum(previous730calendar days paid cash/share divided by2)/current raw close; equal-name control; exact Base parent'),
}
JOBS=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False),('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True),('parent','parent',1.,1,False),('parent_cost','parent',2.,1,False),('parent_delay','parent',1.,2,False),('parent_withdrawal','parent',1.,1,True),('parent_withdrawal_cost','parent',2.,1,True)]
def ledger():return MySQLResearchLedger('bank_fire_cashflow',workspace=ROOT)
def designs():
 return [Experiment(item_id=f'FIRE44-{i:02}',lane='bank_fire_cashflow',round_number=44,mechanism=v[0],hypothesis=v[0]+'的风险分配或价格信息能否在真实交易和提款后改善Base或必要控制，机制和失效条件见收益前plan.md。',falsifier='相对真实Base与机制控制收益风险不改善则拒绝当前实现；原PIT/统计/未来确认不通过均不可替代。',formula=v[2],formula_key='bank_fire_cashflow:fire44:'+k+':v1',sources=('frozen native raw market and paid corporate events','frozen actual formation price features'),timing='daily bank overlays use only contemporaneous close and previously effective/paid events; broad formation features available at close; T+1; current vintage historical only',universe='actual Base active bank names/gold/bonds, or admitted PIT mainboard positive trailing payout eligibility; no forecast dividends',comparison='same969sessions,million cash start; original11 roles plus parent5 and actual Base5; exposure differences disclosed',historical_delta='variant; '+v[1]+'; distinct from FIRE43 conservative risk budgets; related known price/risk/yield families, incomplete archival history prevents novelty claim',holding_sessions=60,minimum_effect=.01,max_volatility_increment=0.,max_drawdown_increment=0.) for i,(k,v) in enumerate(MODELS.items(),1)]
def adapter():
 a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.))
 bt,bd=a.base_targets()
 base=bt[bt.formation_date.between(a.market.prior_session(pd.Timestamp(a.start)),pd.Timestamp(a.end))].copy()
 close=pd.DataFrame(a.market.arrays['close'],index=a.market.calendar,columns=a.market.codes)
 ret=close.pct_change(fill_method=None)
 for ev in a.market.actions:
  day=pd.Timestamp(ev['ex_date']);c=ev['ts_code']
  if day in close.index and c in close:
   prev=close[c].shift().loc[day]
   if pd.notna(prev) and prev>0:ret.loc[day,c]=(close.loc[day,c]*(1+ev['share_ratio'])+ev['cash_per_share'])/prev-1
 raw=a.context.snapshot('stocks').table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date)
 raw['available_at']=raw.formation_date;raw['source_ann_date']=raw.formation_date
 raw['broad_momentum']=raw.momentum;raw['broad_value']=raw.value
 cache={};checks={}
 paid_events={c:[e for e in a.market.actions if e['ts_code']==c] for c in base.ts_code.unique() if c in a.market.stocks}
 def pack(rows,mode):
  t=pd.DataFrame(rows).sort_values(['formation_date','ts_code']).reset_index(drop=True)
  receipt=t.groupby('formation_date',as_index=False).agg(source_qualified=('ts_code','size'),formation_gross=('target_weight','sum'));receipt['economic_policy']=mode
  return t,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':mode}
 def targets(key,direction):
  if (key,direction) in cache:return cache[key,direction]
  if key.startswith('broad_'):
   t,r=stocks.targets(raw,a.lane,key,direction=0 if direction==2 else direction,end=a.end);r['economic_policy']='formation60';ans=(t,{'receipt':r,'decisions':pd.DatetimeIndex(r.formation_date),'mode':'formation60'})
   checks[key]={'actual_formation_dates':len(r),'qualified_min':int(r.source_qualified.min()),'feature_nonmissing_selected':bool(t.loc[t.industry.ne('government_fund'),'feature'].notna().all()),'feature_definition':'P[t-20]/P[t-120]-1' if key=='broad_momentum' else '1/PB where PB>0','unit':'dimensionless ratio; 17 actual allocation decisions, not independent releases/power'}
  elif direction==2 or (key=='bank_gold_relative_trend' and direction==0):ans=(bt.copy(),dict(bd))
  else:
   rows=[];observations=[]
   for day,g in base.groupby('formation_date',sort=True):
    weights=g.set_index('ts_code').target_weight.copy();banks=[c for c in weights.index if c in a.market.stocks and weights[c]>0];bw=weights.reindex(banks);total=float(bw.sum());assert len(banks)>0 and total>0
    rr=ret.loc[:day,banks+['518880.SH']].tail(126);assert len(rr)==126 and rr.notna().all().all(),(day,'missing126')
    if key=='bank_inverse_risk':
     sig=rr[banks].std()*np.sqrt(252);assert sig.gt(0).all();score=1/sig if direction==1 else sig if direction==-1 else sig*0+1
     weights.loc[banks]=total*score/score.sum();feature=float(sig.mean())
    elif key=='bank_gold_relative_trend':
     tr=(1+rr).prod()-1;delta=float(tr[banks].mean()-tr['518880.SH']);tilt=direction*.5*np.tanh(delta/.10);gold=float(weights['518880.SH']);risk=total+gold
     newbank=risk*total*np.exp(tilt)/(total*np.exp(tilt)+gold*np.exp(-tilt));weights.loc[banks]=bw*(newbank/total);weights['518880.SH']=risk-newbank;feature=delta
    else:
     paid={c:sum(ev['cash_per_share'] for ev in paid_events[c] if day-pd.Timedelta(days=730)<pd.Timestamp(ev['pay_session'])<=day) for c in banks}
     y=pd.Series(paid)/2/close.loc[day,banks];assert y.gt(0).all() and y.notna().all(),(day,'yield');assert not any(ev['share_ratio']!=0 for c in banks for ev in paid_events[c] if day-pd.Timedelta(days=730)<pd.Timestamp(ev['pay_session'])<=day)
     score=y if direction==1 else 1/y if direction==-1 else y*0+1;weights.loc[banks]=total*score/score.sum();feature=float(y.mean())
    assert abs(float(weights.sum())-float(g.target_weight.sum()))<1e-10
    observations.append({'date':str(day.date()),'bank_names':len(banks),'lookback_rows':len(rr),'missing':int(rr.isna().sum().sum()),'feature':feature})
    rows.extend({'formation_date':day,'ts_code':c,'target_weight':float(w),'available_at':day,'feature':feature} for c,w in weights.items())
   ans=pack(rows,'deployed_daily_carry');checks[key]={'observations':observations,'unit':'actual dated market-close inputs, not independent events; source126 total returns known at close; cash yield only already paid'}
  cache[key,direction]=ans;return ans
 a.targets=targets;a.keys=list(MODELS);a.specs=designs();a.account_jobs=JOBS;a.target_directions={'candidate':1,'control':0,'reverse':-1,'parent':2};a.input_checks=checks
 a.research_policy={'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'correction_ref':reference(REPORT/'input-correction.md'),'models':MODELS,'scope':'unchanged million and withdrawal reserve; full Base carry; no forecast or PIT promotion'}
 return a
def prepare():
 l=ledger();prepare_session(l,resume=True,run_id=RUN,round_scope='FIRE44:2 actual-Base budget improvements+2 independent broad price mechanisms+1 paid-dividend flexible candidate;>=5 full same-cohort comparisons/all reviewed;1872 inherited,0 recompute; first review before later accounts; no outcome tuning.')
 body,_,_=load_session(l);assert body['round_number']==44
 write_json(REPORT/'receipts/task-start.json',{'run_id':RUN,'round_number':44,'round_key':body['round_key'],'reference_inheritance':body['reference_inheritance'],'preflight':l._preflight(l.status()['state'])})
 a=adapter();proof={}
 for e,k in zip(a.specs,a.keys):
  pairs={r:a.targets(k,d) for r,d in a.target_directions.items()};checks={r:a.preflight(*v) for r,v in pairs.items()};tab={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in pairs.items()}
  # Base parent carries older dates; compare only actual candidate decision dates.
  diff=tab['candidate'].sub(tab['control'].reindex(tab['candidate'].index).ffill(),fill_value=0).abs().sum(axis=1);n=int(diff.gt(1e-8).sum());assert n>=12
  proof[e.item_id]={'checks':checks,'target_interventions':n,'unit':'actual allocation formation dates with candidate/control weight difference; not independent source releases or power','returns_observed':False}
 RunStore(OUT).freeze('availability.json',{'sources':a.sources,'checks':a.input_checks,'sessions':len(a.evaluation_sessions),'start':a.start,'end':a.end,'returns_observed':False})
 RunStore(OUT).freeze('target-preflight.json',proof)
 hist=[reference(p) for p in sorted(OUT.glob('history-*.json'))]+[reference(ROOT/p) for p in ['reports/research-92f234c3451648efa72bbf0583fe06df/candidates/FIRE43-03/review.md','reports/round7-fire/candidates/I13C4_bank_sleeve_residual_trend_budget/matrix.md','reports/second-pass-v1/items/F40-01.md','reports/research-92f234c3451648efa72bbf0583fe06df/receipts/source-feature-definition.py']]
 cards={e.item_id:{'classification':'variant','parent_mechanism':MODELS[k][1]+':'+MODELS[k][0],'history_refs':hist,'source_status':'available','coverage':'969 actual cohort sessions; source126 history complete for every Base overlay decision; broad selected features nonmissing and native source definition read; no archival novelty claim','publication_frequency':'daily market closes and past settled actions; broad formation60','effective_events':proof[e.item_id]['target_interventions'],'effective_event_unit':'actual distinct allocation intervention dates; not independent releases, fills or statistical power','vintage_status':'conditional','question':e.hypothesis,'decision':'proceed_historical','reason':'actual inputs/windows validated before return inspection, native accounting and qualified carriers; descriptive historical test only','next_step':'first complete comparison+economic review, then each remaining candidate'} for e,k in zip(a.specs,a.keys)}
 RunStore(OUT).freeze('feasibility.json',cards);RunStore(OUT).freeze('designs.json',{'experiments':[e.to_dict() for e in a.specs],'study_ref':reference(Path(__file__)),'plan_ref':reference(REPORT/'plan.md'),'correction_ref':reference(REPORT/'input-correction.md'),'availability_ref':reference(OUT/'availability.json')});print('all5 frozen; targets preflight passed; no candidate returns',flush=True)
def representative():
 l=ledger();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1_000_000.),start='2019-01-02',end='2019-01-31');t,d=a.base_targets();refroot=PRIOR/'study-representative-v3/reference';manifest=next((refroot/'accounts').glob('*/manifest.json'));old=read_json(manifest)
 with session_scope(l):
  rec=validate_delivery(lambda:{'adapter':a,'targets':t,'details':d},root=OUT/'representative',reference_root=refroot,reference_account={'account_id':manifest.parent.name,'identity':old['identity']},cost=1.,delay=1,store=l.store,bindings={'source_identities':a.sources,'scope':'native million Base January2019 engineering only','reference_manifest':reference(manifest),'study_ref':reference(Path(__file__))});record_validation(l,rec)
 write_json(REPORT/'receipts/representative.json',rec);print('representative passed',flush=True)
def execute(limit):
 l=ledger();a=adapter()
 with session_scope(l):result=run_campaign(a,OUT/'campaign',feasibility=read_json(OUT/'feasibility.json'),limit=limit)
 print('completed',len(result),flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','representative','execute']);p.add_argument('--limit',type=int);args=p.parse_args()
 if args.action=='execute':execute(args.limit)
 else:globals()[args.action]()
