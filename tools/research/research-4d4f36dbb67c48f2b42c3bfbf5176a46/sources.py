"""FIRE73 source-common pools and windows; no ranking, targets or returns."""
from common import *
import numpy as np
import pandas as pd
from quant_research.lanes import stocks
BONDS=('511010.SH','511260.SH')
KEYS=('credit_lag_response','cross_session_offset','peer_lag_response','payment_delay_stability','credit_decline_duration')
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
def payment_pool(p,day,ev):
    years={day.year-3,day.year-2,day.year-1};out=[]
    for row in p.itertuples():
        g=ev[ev.ts_code.eq(row.ts_code)&ev.cash_per_share.gt(0)&ev.pay_date.lt(day)&ev.pay_date.dt.year.isin(years)]
        if g.empty or set(g.pay_date.dt.year)!=years:continue
        valid=g.record_date.notna()&g.ex_date.notna()&g.pay_date.notna()&g.record_date.le(g.ex_date)&g.ex_date.le(g.pay_date)
        if not valid.all() or g.event_id.duplicated().any():continue
        lag=(g.pay_date-g.ex_date).dt.days.to_numpy(float)
        if len(lag)<3:continue
        out.append({'ts_code':row.ts_code,'payment_lag_std':float(np.std(lag,ddof=0)),'payment_lag_mean':float(np.mean(lag)),'payment_lag_max':float(np.max(lag)),'payment_events':len(lag),'payment_dates':g[['event_id','record_date','ex_date','pay_date','cash_per_share']].to_dict('records')})
    p=p.merge(pd.DataFrame(out),on='ts_code',how='inner',validate='one_to_one')
    return p,{}, {'warmup':False,'historical_years':sorted(years),'source':'native completed cash actions; calendar-day ex-to-pay lag, not months between dividends'}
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
        p=p.iloc[np.flatnonzero(keep2)].copy();fields={n:x[:,keep2] for n,x in fields.items()};fields['peer']=peer[:,keep2];fields['pairs']=pairs[:,keep2]
    return p,fields,{'warmup':False,'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(cutoff.date()),'window_sessions':120,'valid_min':int(fields['valid'].sum(0).min()) if len(p) else 0,'pairs_min':int(fields['pairs'].sum(0).min()) if len(p) else 0,'previous_session_cutoff':True,'peer_final_source_pool':len(p) if key==KEYS[2] else None}
def eligible(f,day,ev,a,amount,same,margin,key):
    p=base(f,day,ev)
    if key==KEYS[3]:return payment_pool(p,day,ev)
    if day<pd.Timestamp('2022-07-06'):return p,{}, {'warmup':True,'reason':'insufficient actual120sessions; every role shared historical paid_yield_1y'}
    return history(p,day,a,ev,amount,same,margin,key)
