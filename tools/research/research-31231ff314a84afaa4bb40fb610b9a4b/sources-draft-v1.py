from common import *
import numpy as np,pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('common_tail_coskeW','nonminor_mixed_payment','reported_working_cash','deferred_tax_net_stability','inorganic_cash_budget')
FIELD_SETS={
 KEYS[1]:['c_pay_dist_dpcp_int_exp','incl_dvd_profit_paid_sc_ms'],
 KEYS[2]:['im_net_cashflow_oper_act','net_profit','decr_inventories','decr_oper_payable','incr_oper_payable'],
 KEYS[3]:['decr_def_inc_tax_assets','incr_def_inc_tax_liab','n_cashflow_act'],
 KEYS[4]:['n_cashflow_act','n_disp_subs_oth_biz','n_recp_disp_sobu','c_pay_acq_const_fiolta']}
old75=module('source75_for76',ROOT/'tools/research/research-4f336a16ee924bf885421c11ba8b3b7d/sources.py')
def load(a):
 f=pd.read_parquet(OUT/'source-frame-v3.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
 _,_,A,same,C=old75.load(a)
 return f,ev,A,same,C
def eligible(f,day,ev,a,A,same,C,key):
 p=old.prior._base_pool(f,day,ev).copy();p=p[p.close_price*100<=43000.].copy()
 if key==KEYS[0]:
  if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'no complete120sessions allroles sharedpaidyield'}
  p,z,st=old75.prices(p,day,a,ev,A,same,C,old75.KEYS[3])
  # Rebuild peers on this final common source pool; source-only validity fixed point.
  for step in range(20):
   b=old.prior._leave_one_out_median(np.where(z['valid'],z['return'],np.nan));v=z['valid']&np.isfinite(b)
   y=np.where(v,z['return'],np.nan);bb=np.where(v,b,np.nan);yc=y-np.nanmean(y,0);bc=bb-np.nanmean(bb,0);vy=np.nanmean(yc**2,0);vb=np.nanmean(bc**2,0)
   keep=(v.sum(0)>=90)&(vy>0)&(vb>0)
   if keep.all():z.update({'valid':v,'broad':b,'yc':yc,'bc':bc,'vy':vy,'vb':vb});st['commonpool_rebuilds']=step;break
   p=p.iloc[np.flatnonzero(keep)].copy();z={n:x[:,keep] for n,x in z.items()}
  else:raise RuntimeError('source peer fixedpoint failed')
  return p,z,st
 cols=['cash76_'+c for c in FIELD_SETS[key]]
 v=(p[cols].notna().all(axis=1)&p.cash76_comp_type.astype(str).eq('1')&~p.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')&p.prior64_balance_total_assets.gt(0)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(p.end_date-pd.DateOffset(years=1))&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550)&p.cash76_available.le(day)&p.cash76_visible.lt(day))
 if key==KEYS[1]:v&=p.cash76_c_pay_dist_dpcp_int_exp.gt(0)&p.cash76_incl_dvd_profit_paid_sc_ms.ge(0)&p.cash76_incl_dvd_profit_paid_sc_ms.le(p.cash76_c_pay_dist_dpcp_int_exp)
 if key==KEYS[4]:v&=p.cash76_c_pay_acq_const_fiolta.ge(0)
 p=p[v].copy();return p,{}, {'warmup':False,'fields':FIELD_SETS[key],'poolrule':'actual currentcomp_type1 andeachformation excludeactualfinanciallabel;notglobalcontract','source':'own max ann/fann nextsessionavailable exactannualend priornativeassets;firstPITunverified'}
