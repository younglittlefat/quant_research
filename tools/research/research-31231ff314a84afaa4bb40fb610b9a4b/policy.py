"""FIRE76 provisional policy; target compiler only runs after parent direction freeze."""
from sources import *
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}
CONTROLS={k:(['control','parent'] if k==KEYS[1] else ['control','parent','extra']) for k in KEYS}
def pool(key,f,day,ev,a,A,same,C):
 p,z,st=eligible(f,day,ev,a,A,same,C,key);roles=['candidate',*CONTROLS[key]]
 if st['warmup']:
  for r in roles:p[r+'_raw']=p.paid_yield_1y
 elif key==KEYS[0]:
  y=z['yc'];b=z['bc'];vy=z['vy'];vb=z['vb']
  p['candidate_raw']=np.nanmean(y*b**2,0)/(np.sqrt(vy)*vb)
  p['control_raw']=-np.nanmean(y*b,0)/vb
  p['parent_raw']=-vy
  p['extra_raw']=np.nanmean(y**3,0)/vy**1.5
  p['valid_count']=z['valid'].sum(0);p['coskew']=p.candidate_raw
 elif key==KEYS[1]:
  D=p.cash76_c_pay_dist_dpcp_int_exp;M=p.cash76_incl_dvd_profit_paid_sc_ms;A0=p.prior64_balance_total_assets
  p['candidate_raw']=(D-M)/A0;p['control_raw']=D/A0;p['parent_raw']=-M/A0;p['minority_fraction']=M/D
 elif key==KEYS[2]:
  W=p.cash76_decr_inventories+p.cash76_decr_oper_payable+p.cash76_incr_oper_payable;A0=p.prior64_balance_total_assets
  p['candidate_raw']=(p.cash76_im_net_cashflow_oper_act-W)/A0;p['control_raw']=p.cash76_im_net_cashflow_oper_act/A0;p['parent_raw']=-W/A0;p['extra_raw']=p.cash76_net_profit/A0;p['workingcash_components']=W
 elif key==KEYS[3]:
  D=p.cash76_decr_def_inc_tax_assets;L=p.cash76_incr_def_inc_tax_liab;A0=p.prior64_balance_total_assets
  p['candidate_raw']=-(D+L).abs()/A0;p['control_raw']=-D.abs()/A0;p['parent_raw']=-L.abs()/A0;p['extra_raw']=p.cash76_n_cashflow_act/A0;p['tax_components_net']=D+L;p['tax_components_gross']=D.abs()+L.abs()
 elif key==KEYS[4]:
  F=p.cash76_n_cashflow_act;M=p.cash76_n_disp_subs_oth_biz;A0=p.prior64_balance_total_assets
  p['candidate_raw']=(F-M)/A0;p['control_raw']=F/A0;p['parent_raw']=-M/A0;p['extra_raw']=(F-p.cash76_c_pay_acq_const_fiolta)/A0
 else:raise KeyError(key)
 for r in roles:p[r+'_score']=p[r+'_raw']
 assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
 assert np.isfinite(p[[r+'_raw' for r in roles]].to_numpy(float)).all()
 return p,st
def targets(a,key,direction,f,ev,A,same,C,cache):
 role=ROLES[direction];template,receipt=stocks.targets(f,a.lane,'paid_price_common',direction=1,end=a.end);parts=[];states=[]
 for day,t in template.groupby('formation_date',sort=True):
  day=pd.Timestamp(day)
  if(key,day)not in cache:cache[key,day]=pool(key,f,day,ev,a,A,same,C)
  p,st=cache[key,day];field='candidate_score' if role=='reverse' or st['warmup'] else role+'_score'
  names=old.f64._choose(p,field,reverse=role=='reverse' and not st['warmup']);selected=p.set_index('ts_code').loc[names]
  r=old.f64._stock_rows(p,day,names,t,field)
  if key!=KEYS[0]:
   av=selected[['available_at','cash76_available']].max(axis=1);r.loc[~r.ts_code.isin(BONDS),'available_at']=r.loc[~r.ts_code.isin(BONDS),'ts_code'].map(av)
  parts.append(r)
  cols=['ts_code','industry','industry_name','end_date','available_at']
  if key!=KEYS[0]:cols+=['cash76_ann_date','cash76_f_ann_date','cash76_visible','cash76_available','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible',*['cash76_'+c for c in FIELD_SETS[key]]]
  if key==KEYS[0] and not st['warmup']:cols+=['valid_count','coskew']
  states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),'selected':names,'selected_source':selected.reset_index()[cols].to_dict('records'),'selected_main_scores':selected[field].to_dict(),**st})
 table=pd.concat(parts).sort_values(['formation_date','ts_code']).reset_index(drop=True);start=next(s['formation'] for s in states if not s['warmup'])
 return table,{'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':start,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}},states
