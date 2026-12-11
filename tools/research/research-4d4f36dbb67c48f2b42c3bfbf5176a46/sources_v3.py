"""FIRE73 source-common pools and windows; no ranking, targets or returns."""
from common import *
import numpy as np
import pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('credit_lag_response','cross_session_offset','peer_lag_response','supplier_cost_cash_gap','credit_decline_duration')
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v1.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(q,c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    amount=mat(q,'amount')*1000.
    same=np.isclose(mat(q,'close'),a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat(q,'volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(amount)&(amount>0)&~same)
    margin=a.context.snapshot('stocks').table('margin').copy();margin.trade_date=pd.to_datetime(margin.trade_date)
    assert not margin.duplicated(['trade_date','ts_code']).any()
    return f,ev,amount,same,mat(margin,'rzye')
def base(f,day,ev):
    p=old.prior._base_pool(f,day,ev).copy()
    return p[p.close_price*100<=27000.].copy()
def financial_pool(p,day):
    cols=['fin_c_paid_goods_s','p_income_oper_cost','prior64_balance_total_assets','acct_payable','accounts_pay']
    payable=p.acct_payable.combine_first(p.accounts_pay)
    previous=p.end_date-pd.DateOffset(years=1)
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p.fin_n_cashflow_act.notna()&np.isfinite(p.fin_n_cashflow_act)&p.fin_c_paid_goods_s.ge(0)&p.p_income_oper_cost.ge(0)&p.prior64_balance_total_assets.gt(0)&payable.notna()&payable.ge(0)&p.fin_available.le(day)&p.p_income_available.le(day)&p.balance_detail_visible.lt(day)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    p=p[v].copy();p['supplier_payable']=payable.loc[p.index]
    return p,{}, {'warmup':False,'financial_fields':['fin_n_cashflow_act','fin_c_paid_goods_s','p_income_oper_cost','supplier_payable','prior64_balance_total_assets'],'fiscal_join':'exact current end_date, previous-year assets; own visible/available dates checked'}
def history(p,day,a,ev,amount,same,margin,key):
    cutoff=a.market.calendar[a.market.day_index[day]-1]
    idx,js,v,g,h,r=old.prior._history(a.market,p,cutoff,120,old.prior._exclusions(ev))
    A=amount[np.ix_(idx,js)];v&=np.isfinite(A)&(A>0)&same[np.ix_(idx,js)]
    b=margin[np.ix_(idx,js)];bp=margin[np.ix_(idx-1,js)]
    if key in (KEYS[0],KEYS[4]):v&=np.isfinite(b)&np.isfinite(bp)&(b>0)&(bp>0)
    pairs=v[:-1]&v[1:];keep=(v.sum(0)>=90)&(pairs.sum(0)>=60)
    delta=np.where(v,b/bp-1,np.nan)
    if key==KEYS[0]:
        keep&=((pairs&(delta[:-1]<0)).sum(0)>=15)&((pairs&(delta[:-1]>=0)).sum(0)>=15)
    if key==KEYS[1]:
        keep&=(np.nanvar(np.where(pairs,h[:-1],np.nan),axis=0)>0)&(np.nanvar(np.where(pairs,g[1:],np.nan),axis=0)>0)
    if key==KEYS[2]:keep&=((pairs&(r[:-1]<0)).sum(0)>=15)&((pairs&(r[:-1]>=0)).sum(0)>=15)
    if key==KEYS[4]:keep&=(v&(delta<0)).sum(0)>=15
    p=p.iloc[np.flatnonzero(keep)].copy()
    fields={n:x[:,keep] for n,x in {'valid':v,'pairs':pairs,'gap':g,'intra':h,'return':r,'amount':A,'margin_change':delta}.items()}
    # Peer series is computed only from the final source-common pool, excluding self.
    if key==KEYS[2]:
        rr=np.where(fields['valid'],fields['return'],np.nan);peer=np.full_like(rr,np.nan)
        for j in range(len(p)):
            other=np.delete(rr,j,axis=1);count=np.isfinite(other).sum(1)
            peer[:,j]=np.where(count>=20,np.nanmedian(other,axis=1),np.nan)
        pairs=fields['pairs']&np.isfinite(peer[:-1])&np.isfinite(peer[1:])
        keep2=(pairs.sum(0)>=60)&((pairs&(peer[:-1]<0)).sum(0)>=15)&((pairs&(peer[:-1]>=0)).sum(0)>=15)
        assert keep2.all(), 'peer final-panel requires recomputation after source-mask removal';p=p.iloc[np.flatnonzero(keep2)].copy();fields={n:x[:,keep2] for n,x in fields.items()};fields['peer']=peer[:,keep2];fields['pairs']=pairs[:,keep2]
    return p,fields,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(fields['valid'].sum(0).min()) if len(p) else 0,'pairs_min':int(fields['pairs'].sum(0).min()) if len(p) else 0,'previous_session_cutoff':True,'peer_final_source_pool':len(p) if key==KEYS[2] else None}
def eligible(f,day,ev,a,amount,same,margin,key):
    p=base(f,day,ev)
    if key==KEYS[3]:return financial_pool(p,day)
    if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'insufficient actual120sessions; every role shared historical paid_yield_1y'}
    return history(p,day,a,ev,amount,same,margin,key)
