"""FIRE77 private frozen economic policy; compilation requires approved study."""
from sources import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',4:'gross',-1:'reverse'}
CONTROLS={k:['control','parent','extra']+(['gross']if k==KEYS[1]else[]) for k in KEYS}
def pool(key,f,day,ev,a,A,same,C):
 p,z,st=eligible(f,day,ev,a,A,same,C,key);roles=['candidate',*CONTROLS[key]]
 if st['warmup']:
  for role in roles:p[role+'_raw']=p.paid_yield_1y
 elif key==KEYS[0]:
  v=z['valid'];y=np.where(v,z['return'],np.nan);b=np.where(v,z['broad'],np.nan)
  qy=np.nanquantile(y,.25,axis=0,method='linear');qb=np.nanquantile(b,.25,axis=0,method='linear')
  p['candidate_raw']=-(v&(y<qy)&(b<qb)).sum(0)/v.sum(0)
  p['control_raw']=-np.nanmean(np.maximum(-y,0)*np.maximum(-b,0),0)
  yc=y-np.nanmean(y,0);bc=b-np.nanmean(b,0)
  p['parent_raw']=-np.nanmean(yc*bc,0)/z['vb'];p['extra_raw']=-z['vy']
  p['valid_count']=v.sum(0);p['own_tail_count']=(v&(y<qy)).sum(0);p['peer_tail_count']=(v&(b<qb)).sum(0)
 elif key==KEYS[1]:
  c=p.cash76_c_recp_return_invest;s=p.cash76_invest_loss;assets=p.prior64_balance_total_assets
  p['candidate_raw']=-(c+s).abs()/assets;p['control_raw']=c/assets;p['parent_raw']=-s/assets
  p['extra_raw']=p.cash76_n_cashflow_act/assets;p['gross_raw']=-(c.abs()+s.abs())/assets
 elif key==KEYS[2]:
  current=p.cash76_loss_fv_chg;previous=p.prior77_cash76_loss_fv_chg;assets=p.prior64_balance_total_assets
  p['candidate_raw']=-(current-previous).abs()/assets;p['control_raw']=-current.abs()/assets
  p['parent_raw']=-p.cash76_invest_loss.abs()/assets;p['extra_raw']=p.cash76_n_cashflow_act/assets
 elif key==KEYS[3]:
  current=p.p_cash_c_paid_for_taxes;previous=p.prior_p_cash_c_paid_for_taxes;assets=p.prior64_balance_total_assets
  p['candidate_raw']=-(current-previous).abs()/assets;p['control_raw']=-current/assets
  p['parent_raw']=-(p.p_cash_n_cashflow_act-p.prior_p_cash_n_cashflow_act).abs()/assets;p['extra_raw']=p.p_cash_n_cashflow_act/assets
 elif key==KEYS[4]:
  x=p[[f'annual{i}'for i in range(3)]].to_numpy(float)
  p['candidate_raw']=x.min(1);p['control_raw']=x.mean(1);p['parent_raw']=p.cash_min;p['extra_raw']=p.paid_yield_1y
  assert np.allclose(p.candidate_raw,p.parent_raw,rtol=1e-12,atol=1e-14)
 else:raise KeyError(key)
 for role in roles:p[role+'_score']=p[role+'_raw']
 assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
 assert np.isfinite(p[[r+'_raw'for r in roles]].to_numpy(float)).all()
 return p,st
def greedy(p,reverse=False):
 selected=[];industries={};total=np.zeros(3);trace=[]
 for step in range(10):
  remain=p[~p.ts_code.isin(selected)].copy();remain=remain[remain.industry.map(industries).fillna(0).lt(2)].copy()
  x=remain[[f'annual{i}'for i in range(3)]].to_numpy(float)
  remain['portfolio_floor']=(x+total).min(1);remain['individual_mean']=x.mean(1)
  r=remain.sort_values(['portfolio_floor','individual_mean','ts_code'],ascending=[reverse,False,True]).iloc[0]
  code_first=remain[remain.portfolio_floor.eq(r.portfolio_floor)].sort_values('ts_code').iloc[0].ts_code
  before=total.copy();total+=r[[f'annual{i}'for i in range(3)]].to_numpy(float)
  selected.append(r.ts_code);industries[r.industry]=industries.get(r.industry,0)+1
  trace.append({'slot':step+1,'code':r.ts_code,'annual_before':before.tolist(),'annual_after':total.tolist(),'primary':float(r.portfolio_floor),'mean_tiebreak':float(r.individual_mean),'equal_primary_remaining':int(remain.portfolio_floor.eq(r.portfolio_floor).sum()),'equal_primary_and_mean':int((remain.portfolio_floor.eq(r.portfolio_floor)&remain.individual_mean.eq(r.individual_mean)).sum()),'code_first_without_mean':code_first,'mean_changed_primary_tie':bool(code_first!=r.ts_code)})
 assert len(selected)==10
 return selected,trace
def targets(a,key,direction,f,ev,A,same,C,cache):
 role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);parts=[];states=[]
 for day,t in template.groupby('formation_date',sort=True):
  day=pd.Timestamp(day)
  if(key,day)not in cache:cache[key,day]=pool(key,f,day,ev,a,A,same,C)
  p,st=cache[key,day];field='candidate_score'if role=='reverse'or st['warmup']else role+'_score';trace=[]
  if key==KEYS[4]and role in ('candidate','reverse'):
   names,trace=greedy(p,reverse=role=='reverse');p=p.copy();p['greedy_feature']=np.nan
   for tr in trace:p.loc[p.ts_code.eq(tr['code']),'greedy_feature']=tr['primary']
   field='greedy_feature'
  else:names=old.f64._choose(p,field,reverse=role=='reverse'and not st['warmup'])
  selected=p.set_index('ts_code').loc[names]
  r=old.f64._stock_rows(p,day,names,t,field,weights={c:.04 for c in names})
  if key in KEYS[1:4]:
   avcols=['available_at','cash76_available']if key!=KEYS[3]else['available_at','p_cash_available','prior_p_cash_available']
   if key==KEYS[2]:avcols+=['prior77_cash76_available']
   av=selected[avcols].max(axis=1);r.loc[~r.ts_code.isin(BONDS),'available_at']=r.loc[~r.ts_code.isin(BONDS),'ts_code'].map(av)
  parts.append(r)
  cols=['ts_code','industry','industry_name','end_date','available_at',*['annual'+str(i)for i in range(3)]]if key==KEYS[4]else['ts_code','industry','industry_name','end_date','available_at']
  if key in KEYS[1:4]:cols+=['prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible']
  if key in FIELD_SETS:cols+=['cash76_visible','cash76_available',*['cash76_'+c for c in FIELD_SETS[key]]]
  if key==KEYS[2]:cols+=['prior77_fiscal_end','prior77_cash76_visible','prior77_cash76_available','prior77_cash76_loss_fv_chg']
  if key==KEYS[3]:cols+=['p_cash_c_paid_for_taxes','prior_p_cash_c_paid_for_taxes','p_cash_visible','prior_p_cash_visible','p_cash_available','prior_p_cash_available','prior_p_cash_fiscal_end']
  if key==KEYS[0]and not st['warmup']:cols+=['valid_count','own_tail_count','peer_tail_count']
  states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),'selected':names,'selected_source':selected.reset_index()[cols].to_dict('records'),'selected_main_scores':selected[field].to_dict(),'greedy_trace':trace,**st})
 table=pd.concat(parts).sort_values(['formation_date','ts_code']).reset_index(drop=True);start=next(s['formation']for s in states if not s['warmup'])
 return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding'for c in BONDS}}},states
