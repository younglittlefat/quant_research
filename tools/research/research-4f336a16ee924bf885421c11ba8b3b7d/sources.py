"""FIRE75 actual source-only shared masks; no target ranking."""
from common import *
import numpy as np,pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('sign_transition_entropy','accounting_consumption_cash','partial_industry_loading','zero_price_change','noncash_reconciliation_residual')
CONSUMPTION=['depr_fa_coga_dpba','amort_intang_assets','lt_amort_deferred_exp']

def load(a):
    f=pd.read_parquet(OUT/'source-frame-v2.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(q,c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    A=mat(q,'amount')*1000.;C=mat(q,'close');same=np.isclose(C,a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(mat(q,'volume'),a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(A)&(A>0)&~same)
    return f,ev,A,same,C

def base(f,day,ev):
    p=old.prior._base_pool(f,day,ev).copy();return p[p.close_price*100<=43000.].copy()

def financial(p,day,key):
    previous=p.end_date-pd.DateOffset(years=1)
    fields=['n_cashflow_act',*CONSUMPTION]
    if key==KEYS[4]:fields+=['im_net_cashflow_oper_act','net_profit','prov_depr_assets']
    cols=['cash75_'+c for c in fields]
    v=(p[cols].notna().all(axis=1)&p.cash75_comp_type.astype(str).eq('1')&~p.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')&p.prior64_balance_total_assets.gt(0)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550)&p.cash75_available.le(day)&p.cash75_visible.lt(day))
    v&=p[['cash75_'+c for c in CONSUMPTION]].ge(0).all(axis=1)
    # All roles in02 also require the capex parent, own source timestamp and fiscal match.
    if key==KEYS[1]:v&=p.fin_c_pay_acq_const_fiolta.notna()&p.fin_c_pay_acq_const_fiolta.ge(0)&p.fin_n_cashflow_act.notna()&p.fin_visible.eq(p.cash75_visible)&p.fin_available.eq(p.cash75_available)
    p=p[v].copy()
    return p,{}, {'warmup':False,'fields':fields,'financial_pool':'actualcomp_type1 and eachformation explicitbank/nonbanklabels excluded, not globalcontract rule','fiscal_join':'exact currentyear andpreviousyearassets; eachsourceownvisible andnextsessionavailable'}

def prices(p,day,a,ev,A,same,C,key):
    cutoff=a.market.calendar[a.market.day_index[day]-1]
    idx,js,v,g,h,r=old.prior._history(a.market,p,cutoff,120,old.prior._exclusions(ev))
    amt=A[np.ix_(idx,js)];c=C[np.ix_(idx,js)];cp=C[np.ix_(idx-1,js)];v&=np.isfinite(amt)&(amt>0)&same[np.ix_(idx,js)]&same[np.ix_(idx-1,js)]&np.isfinite(c)&(c>0)&np.isfinite(cp)&(cp>0)
    # Exact zero is assessed on actual cent-quoted raw pairs, not native float storage rounding.
    r=np.where(v,np.log(c/cp),np.nan)
    keep=v.sum(0)>=90
    if key==KEYS[0]:
        pair=v[:-1]&v[1:]&(r[:-1]!=0)&(r[1:]!=0)
        keep&=pair.sum(0)>=75
        keep&=((r[:-1]>0)&pair).sum(0)>=15
        keep&=((r[:-1]<0)&pair).sum(0)>=15
    if key==KEYS[2]:keep&=p.groupby('industry').ts_code.transform('size').to_numpy()>=6
    p=p.iloc[np.flatnonzero(keep)].copy();z={n:x[:,keep] for n,x in {'valid':v,'return':r,'gap':g,'intra':h,'amount':amt,'close':c}.items()}
    iterations=0
    if key==KEYS[2]:
        while True:
            rr=np.where(z['valid'],z['return'],np.nan);b=old.prior._leave_one_out_median(rr)
            sector=np.full_like(rr,np.nan);counts=np.zeros_like(rr,dtype=int)
            group=p.industry.to_numpy()
            for lab in np.unique(group):
                j=np.flatnonzero(group==lab);sector[:,j]=old.prior._leave_one_out_median(rr[:,j]);counts[:,j]=np.isfinite(rr[:,j]).sum(1)[:,None]-np.isfinite(rr[:,j])
            vv=z['valid']&np.isfinite(sector)&np.isfinite(b)&(counts>=5)
            bb=np.where(vv,b,np.nan);ss=np.where(vv,sector,np.nan)
            bc=bb-np.nanmean(bb,0);sc=ss-np.nanmean(ss,0)
            vb=np.nanmean(bc**2,0);vs=np.nanmean(sc**2,0);cv=np.nanmean(bc*sc,0);det=vb*vs-cv**2
            rho=cv/np.sqrt(vb*vs);condition=(1+np.abs(rho))/(1-np.abs(rho))
            keep2=(vv.sum(0)>=90)&(vb>0)&(vs>0)&(det>0)&(condition<=100)&(p.groupby('industry').ts_code.transform('size').to_numpy()>=6)
            if keep2.all():z.update({'valid':vv,'broad':b,'sector':sector,'sector_peer_counts':counts,'determinant_ratio':det/(vb*vs),'standardized_condition_number':condition});break
            p=p.iloc[np.flatnonzero(keep2)].copy();z={n:x[:,keep2] for n,x in z.items()};iterations+=1
            assert len(p)>=40 and iterations<15,(day,len(p),'sectorfixedpoint')
    if key==KEYS[0]:z['pairs']=z['valid'][:-1]&z['valid'][1:]&(z['return'][:-1]!=0)&(z['return'][1:]!=0)
    return p,z,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(z['valid'].sum(0).min()) if len(p) else 0,'pair_min':int(z['pairs'].sum(0).min()) if 'pairs'in z and len(p) else None,'finalpeerpool_rebuilds':iterations,'price_ratio_source':'native prioractualclose; exaction/suspension days and adjacent suspensions excluded'}

def eligible(f,day,ev,a,A,same,C,key):
    p=base(f,day,ev)
    if key in (KEYS[1],KEYS[4]):return financial(p,day,key)
    if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'no complete120sessions; allroles samepaidyield'}
    return prices(p,day,a,ev,A,same,C,key)
