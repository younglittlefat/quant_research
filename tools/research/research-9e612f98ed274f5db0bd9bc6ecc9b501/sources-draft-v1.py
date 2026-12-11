"""FIRE78 source masks. This module creates no rankings, targets or accounts."""
from common import *
import numpy as np,pandas as pd
BONDS=('511010.SH','511260.SH')
KEYS=('basket_covariance_selection','limit_up_opening_carry','signed_state_recovery','cash_maturity_buffer_change','central_return_kurtosis')
def load(a):
    f=pd.read_parquet(OUT/'source-frame-v4.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
    q=a.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def mat(c):return q.pivot(index='trade_date',columns='ts_code',values=c).reindex(index=a.market.calendar,columns=a.market.codes).to_numpy(float)
    C=mat('close');O=mat('open');U=mat('up_limit');V=mat('volume')
    same=np.isclose(C,a.market.arrays['close'],rtol=1e-6,atol=1e-6)&np.isclose(O,a.market.arrays['open'],rtol=1e-6,atol=1e-6)&np.isclose(V,a.market.arrays['volume'],rtol=1e-6,atol=1e-5)
    assert not np.any(np.isfinite(C)&(C>0)&~same)
    return f,ev,C,O,U,same
def eligible(f,day,ev,a,C,O,U,same,key):
    p=old.prior._base_pool(f,day,ev).copy();p=p[p.close_price*100<=38000.].copy()
    if key==KEYS[3]:
        cols=['p_balance_money_cap','p_balance_st_borr','p_balance_non_cur_liab_due_1y','prior_p_balance_money_cap','prior_p_balance_st_borr','prior_p_balance_non_cur_liab_due_1y']
        previous=p.end_date-pd.DateOffset(years=1)
        v=p[cols].notna().all(axis=1)&p[cols].ge(0).all(axis=1)&~p.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')
        v&=p.prior64_balance_total_assets.gt(0)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.prior_p_balance_fiscal_end.eq(previous)
        v&=p.p_balance_visible.lt(day)&p.prior_p_balance_visible.lt(day)&p.p_balance_available.le(day)&p.prior_p_balance_available.le(day)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550)
        v&=p[['p_balance_st_borr','p_balance_non_cur_liab_due_1y','prior_p_balance_st_borr','prior_p_balance_non_cur_liab_due_1y']].sum(axis=1).gt(0)
        return p[v].copy(),{}, {'warmup':False,'fields':cols,'scope':'eachsource ownvisible exactcurrentyear/previousyear; financialindustryexcluded; balancesnotcashflows; constrainedcashandactualmaturityunknown'}
    if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'raw120sessionhistoryincomplete; allroles commonpaidyield'}
    cutoff=a.market.calendar[a.market.day_index[day]-1]
    idx,js,v,g,h,r=old.prior._history(a.market,p,cutoff,120,old.prior._exclusions(ev))
    cc=C[np.ix_(idx,js)];cp=C[np.ix_(idx-1,js)];oo=O[np.ix_(idx,js)];uu=U[np.ix_(idx,js)]
    v&=same[np.ix_(idx,js)]&same[np.ix_(idx-1,js)]&np.isfinite(cc)&np.isfinite(cp)&np.isfinite(oo)&(cc>0)&(cp>0)&(oo>0)
    r=np.where(v,np.log(cc/cp),np.nan);g=np.where(v,np.log(oo/cp),np.nan)
    pairs=v[:-1]&v[1:];keep=(v.sum(0)>=90)&(np.nanvar(r,0)>0)
    if key==KEYS[0]:
        keep&=v.all(0)
        bj=[a.market.code_index[c]for c in BONDS];bondclose=a.market.arrays['close'][np.ix_(idx,bj)];priorclose=a.market.arrays['close'][np.ix_(idx-1,bj)]
        assert np.isfinite(bondclose).all() and np.isfinite(priorclose).all() and (bondclose>0).all() and (priorclose>0).all()
        # Actual economic cash on ex date is part of the historical bond return proxy.
        cash=a.market.arrays['cash_per_share'][np.ix_(idx,bj)] if 'cash_per_share'in a.market.arrays else np.zeros_like(bondclose)
        bondreturns=np.log((bondclose+cash)/priorclose)
        bondproxy=.35*bondreturns[:,0]+.15*bondreturns[:,1]
    elif key==KEYS[1]:
        upper=np.isfinite(uu)&(uu>0)&(np.rint(cc*100)==np.rint(uu*100))&v
        events=upper[:-1]&pairs
        keep&=(events.sum(0)>=2)&(pairs.sum(0)>=60)
    elif key==KEYS[2]:
        negative=pairs&(r[:-1]<0);positive=pairs&(r[:-1]>0)
        keep&=(pairs.sum(0)>=60)&(negative.sum(0)>=15)&(positive.sum(0)>=15)
    p=p.iloc[np.flatnonzero(keep)].copy();z={'valid':v[:,keep],'return':r[:,keep],'gap':g[:,keep],'pairs':pairs[:,keep],'idx':idx}
    if key==KEYS[0]:z['bondproxy']=bondproxy
    if key==KEYS[1]:z['events']=events[:,keep];z['upper']=upper[:,keep]
    if key==KEYS[2]:z['negative']=negative[:,keep];z['positive']=positive[:,keep]
    return p,z,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(z['valid'].sum(0).min()) if len(p) else 0,'pair_min':int(z['pairs'].sum(0).min()) if len(p) else 0,'scope':'rawcentquotes actualadjacent sessions exaction andsuspension excluded; no gapscompressed nofuture'}
