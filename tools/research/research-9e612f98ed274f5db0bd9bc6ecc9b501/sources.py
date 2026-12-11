"""FIRE78 source masks v2. No rankings, targets or backtest accounts."""
from common import *
import numpy as np,pandas as pd
BONDS=('511010.SH','511260.SH')
KEYS=('basket_covariance_selection','limit_up_opening_carry','own_state_variance_asymmetry','goodwill_balance_intensity','central_return_kurtosis')

def load(a):
    f=pd.read_parquet(OUT/'source-frame-v5.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    C=mat('close');O=mat('open');U=mat('up_limit');V=mat('volume')
    same=np.isclose(C,a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(O,a.market.arrays['open'],rtol=1e-6,atol=1e-6)&np.isclose(V,a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(C)&(C>0)&~same)
    assert not np.any(np.isfinite(U)&(U>0)&~np.isclose(U,a.market.arrays['up_limit'],rtol=1e-6,atol=1e-6))
    return f,ev,C,O,U,same

def gross_history(a,codes,idx,ev,cutoff):
    """Gross ex-date rights proxy; eventless=zero only within admitted action ledger."""
    js=[a.market.code_index[c]for c in codes]
    cc=a.market.arrays['close'][np.ix_(idx,js)];cp=a.market.arrays['close'][np.ix_(idx-1,js)]
    factors=cc/cp;valid=np.isfinite(factors)&(cc>0)&(cp>0);used=[];excluded=[]
    window=ev[ev.ts_code.isin(codes)&ev.ex_date.ge(a.market.calendar[idx[0]])&ev.ex_date.le(cutoff)]
    for j,code in enumerate(codes):
        z=window[window.ts_code.eq(code)]
        known=(z.record_date.notna()&z.record_date.le(z.ex_date)&z.pay_date.notna()&z.pay_date.ge(z.ex_date)&z.pay_date.le(cutoff)&z.cash_per_share.notna()&z.cash_per_share.ge(0)&z.share_ratio.notna()&z.share_ratio.gt(-1)&(z.share_ratio.eq(0)|(z.share_available_date.notna()&z.share_available_date.le(cutoff))))
        if not known.all()or z.ex_date.duplicated().any()or not z.ex_date.isin(a.market.calendar[idx]).all():
            valid[:,j]=False;excluded.append(code);continue
        for e in z.itertuples():
            i=int(np.searchsorted(idx,a.market.day_index[e.ex_date]))
            factors[i,j]=((1+float(e.share_ratio))*cc[i,j]+float(e.cash_per_share))/cp[i,j]
            used.append({'ts_code':code,'ex_date':str(e.ex_date.date()),'cash_per_share':float(e.cash_per_share),'share_ratio':float(e.share_ratio),'pay_date':str(e.pay_date.date())})
    valid&=np.isfinite(factors)&(factors>0)
    return np.where(valid,np.log(factors),np.nan),valid,{'gross_ex_events':used,'gross_source_excluded_codes':excluded,'gross_proxy_limit':'grossentitlement ex-date notnettax/reinvestment/actualconstantweight; capturedledger notcertifiedfirstPIT'}

def eligible(f,day,ev,a,C,O,U,same,key):
    p=old.prior._base_pool(f,day,ev).copy();p=p[p.close_price*100<=38000.].copy()
    if key==KEYS[3]:
        cols=['balance78_goodwill','balance78_intan_assets','balance78_total_assets','cash76_n_cashflow_act','prior64_balance_total_assets']
        v=p[cols].notna().all(axis=1)&p.balance78_goodwill.gt(0)&p.balance78_intan_assets.ge(0)&p.balance78_total_assets.gt(0)&p.prior64_balance_total_assets.gt(0)
        v&=~p.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')&p.balance78_comp_type.eq(1)&p.cash76_comp_type.astype(str).eq('1')
        v&=p.balance78_visible.lt(day)&p.balance78_available.le(day)&p.cash76_visible.lt(day)&p.cash76_available.le(day)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(p.end_date-pd.DateOffset(years=1))&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550)
        return p[v].copy(),{}, {'warmup':False,'fields':cols,'scope':'actualpositivegoodwill currentcapturedannualindustrial balances; unknownandexplicitzeroexcludeddistinctly; ownvisibility andsamecurrentfiscalend; latestvendor revisions notfirstPIT'}
    if day<pd.Timestamp('2022-07-06')or(key==KEYS[0]and day<pd.Timestamp('2022-09-29')):
        return p,{}, {'warmup':True,'reason':'first2formations raw120sessionhistoryincomplete;01first3 because120complete needspriorrawclose; allroles commonpaidyield'}
    cutoff=a.market.calendar[a.market.day_index[day]-1]
    idx,js,v,_,_,_=old.prior._history(a.market,p,cutoff,120,set()if key==KEYS[0]else old.prior._exclusions(ev))
    cc=C[np.ix_(idx,js)];cp=C[np.ix_(idx-1,js)];oo=O[np.ix_(idx,js)];uu=U[np.ix_(idx,js)]
    v&=same[np.ix_(idx,js)]&same[np.ix_(idx-1,js)]&np.isfinite(cc)&np.isfinite(cp)&np.isfinite(oo)&(cc>0)&(cp>0)&(oo>0)
    r=np.where(v,np.log(cc/cp),np.nan);g=np.where(v,np.log(oo/cp),np.nan);meta={}
    if key==KEYS[0]:
        r,gv,meta=gross_history(a,list(p.ts_code),idx,ev,cutoff);v&=gv;r=np.where(v,r,np.nan)
    counts=v.sum(0);mean=np.divide(np.nansum(r,0),counts,out=np.zeros(len(p)),where=counts>0)
    var=np.divide(np.nansum((r-mean)**2,0),counts,out=np.zeros(len(p)),where=counts>0)
    pairs=v[:-1]&v[1:];keep=(counts>=90)&(var>0)
    if key==KEYS[0]:
        keep&=v.all(0)
        b,bvalid,bmeta=gross_history(a,list(BONDS),idx,ev,cutoff)
        assert bvalid.all(),(day,bmeta)
        bondproxy=.35*b[:,0]+.15*b[:,1];meta['bond_gross_ex_events']=bmeta['gross_ex_events']
    elif key==KEYS[1]:
        upper=np.isfinite(uu)&(uu>0)&(np.rint(cc*100)==np.rint(uu*100))&v
        events=upper[:-1]&pairs;keep&=(events.sum(0)>=2)&(pairs.sum(0)>=60)
    elif key==KEYS[2]:
        negative=pairs&(r[:-1]<0);positive=pairs&(r[:-1]>0)
        keep&=(pairs.sum(0)>=60)&(negative.sum(0)>=15)&(positive.sum(0)>=15)
    p=p.iloc[np.flatnonzero(keep)].copy();z={'valid':v[:,keep],'return':r[:,keep],'gap':g[:,keep],'pairs':pairs[:,keep],'idx':idx,'variance':var[keep]}
    if key==KEYS[0]:z['bondproxy']=bondproxy;z['bondreturns']=b
    if key==KEYS[1]:z['events']=events[:,keep];z['upper']=upper[:,keep]
    if key==KEYS[2]:z['negative']=negative[:,keep];z['positive']=positive[:,keep]
    return p,z,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(z['valid'].sum(0).min())if len(p)else 0,'pair_min':int(z['pairs'].sum(0).min())if len(p)else 0,'scope':'actualcentquotes previoussessioncutoff;01grossactualrights complete120;otherpricekeys exaction/suspension excluded;adjacentpairmask no compression',**meta}
