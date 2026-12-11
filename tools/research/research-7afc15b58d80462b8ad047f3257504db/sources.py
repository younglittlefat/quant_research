"""FIRE74 all-role actual source pools, without rankings or targets."""
from common import *
import numpy as np,pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('credit_loss_concentration','cash_tax_refund','cash_equivalent_scope','equity_capital_dependence','peer_asymmetric_beta')
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v2.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(q,c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    A=mat(q,'amount')*1000.;same=np.isclose(mat(q,'close'),a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat(q,'volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(A)&(A>0)&~same)
    m=a.context.snapshot('stocks').table('margin').copy();m.trade_date=pd.to_datetime(m.trade_date);assert not m.duplicated(['trade_date','ts_code']).any()
    return f,ev,A,same,mat(m,'rzye')
def base(f,day,ev):
    p=old.prior._base_pool(f,day,ev).copy();return p[p.close_price*100<=43000.].copy()
def financial(p,day,key):
    previous=p.end_date-pd.DateOffset(years=1)
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p.prior64_balance_total_assets.gt(0)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    if key==KEYS[1]:
        v&=p.cash74_n_cashflow_act.notna()&p.cash74_recp_tax_rends.notna()&p.cash74_recp_tax_rends.ge(0)&p.cash74_available.le(day)&p.cash74_visible.lt(day)
    elif key==KEYS[2]:
        v&=p.fin_c_cash_equ_end_period.notna()&p.fin_c_cash_equ_end_period.ge(0)&p.p_balance_money_cap.gt(0)&p.fin_available.le(day)&p.p_balance_available.le(day)&p.fin_visible.lt(day)&p.p_balance_visible.lt(day)
    elif key==KEYS[3]:
        v&=p.fin_n_cashflow_act.notna()&p.fin_c_recp_cap_contrib.notna()&p.fin_c_recp_cap_contrib.ge(0)&p.fin_available.le(day)&p.fin_visible.lt(day)
    else:raise KeyError(key)
    p=p[v].copy();return p,{}, {'warmup':False,'fiscal_join':'exact currentend_date and previous-year asset; eachsource ownvisible/nextsessionavailable','cashcomponent_vintage':'newcapture only tax/CFO; other financials inherited hashedsource'}
def history(p,day,a,ev,A,same,margin,key):
    cutoff=a.market.calendar[a.market.day_index[day]-1];idx,js,v,g,h,r=old.prior._history(a.market,p,cutoff,120,old.prior._exclusions(ev))
    amt=A[np.ix_(idx,js)];v&=np.isfinite(amt)&(amt>0)&same[np.ix_(idx,js)]
    b=margin[np.ix_(idx,js)];bp=margin[np.ix_(idx-1,js)]
    if key==KEYS[0]:v&=np.isfinite(b)&np.isfinite(bp)&(b>0)&(bp>0)
    delta=np.where(v,np.log(b/bp),np.nan)
    keep=v.sum(0)>=90
    if key==KEYS[0]:keep&=((delta<0)&v).sum(0)>=15
    p=p.iloc[np.flatnonzero(keep)].copy();z={n:x[:,keep] for n,x in {'valid':v,'return':r,'gap':g,'intra':h,'amount':amt,'margin_logchange':delta}.items()}
    iterations=0
    if key==KEYS[4]:
        while True:
            rr=np.where(z['valid'],z['return'],np.nan);peer=old.prior._leave_one_out_median(rr)
            valid=z['valid']&np.isfinite(peer)
            positive=valid&(peer>0);negative=valid&(peer<0)
            mp=np.where(positive,peer,np.nan);mn=np.where(negative,peer,np.nan)
            keep2=(valid.sum(0)>=90)&(positive.sum(0)>=15)&(negative.sum(0)>=15)&(np.nanvar(mp,axis=0)>0)&(np.nanvar(mn,axis=0)>0)&(np.nanvar(np.where(valid,peer,np.nan),axis=0)>0)
            if keep2.all():z['peer']=peer;z['valid']=valid;break
            p=p.iloc[np.flatnonzero(keep2)].copy();z={n:x[:,keep2] for n,x in z.items()};iterations+=1
            assert len(p)>=40 and iterations<10
    return p,z,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(z['valid'].sum(0).min()) if len(p) else 0,'pairs_min':int((z['valid'][:-1]&z['valid'][1:]).sum(0).min()) if len(p) else 0,'peer_pool_rebuilds':iterations,'peer_reference_equals_final_common_pool':key==KEYS[4]}
def eligible(f,day,ev,a,A,same,margin,key):
    p=base(f,day,ev)
    if key in KEYS[1:4]:return financial(p,day,key)
    if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'allroles common paidyield warmup; no complete120 native sessions'}
    return history(p,day,a,ev,A,same,margin,key)
