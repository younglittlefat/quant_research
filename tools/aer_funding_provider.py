"""Exact historical funding mechanisms with explicit common-risk controls."""
import numpy as np
import pandas as pd
from quant_research.lanes import aer_actual,aer_correlation,etf
from quant_research.continuity.contracts import require

def designs(snapshot,key):
    require(key in ['funding_duration','funding_liquidity'],'unregistered funding mechanism')
    q=snapshot.table('etf_quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    calendar=pd.DatetimeIndex(sorted(q.trade_date.unique()));codes=sorted(q.ts_code.unique())
    def wide(field):return q.pivot(index='trade_date',columns='ts_code',values=field).reindex(index=calendar,columns=codes)
    total=wide('total_return_index');ret=total.pct_change(fill_method=None);mom=total/total.shift(63)-1
    vol=ret.rolling(63,min_periods=40).std()*np.sqrt(252);adv=wide('adv20_cny');family=q.groupby('ts_code').family.first().reindex(codes)
    sh=snapshot.table('shibor')
    if key=='funding_duration':
        slope=etf.align_available(sh,calendar,'rate_3m')-etf.align_available(sh,calendar,'rate_on')
        feature=pd.DataFrame(np.outer(slope.to_numpy(),family.map({'govt_10y':1.,'govt_5y':.5}).fillna(0).to_numpy()),index=calendar,columns=codes)
    else:
        rate=etf.align_available(sh,calendar,'rate_1w')
        feature=np.log(adv).sub(np.log(adv).mean(axis=1),axis=0).mul(rate.diff(20),axis=0)
    inputs={'calendar':calendar,'codes':codes,'family':family,'features':{key:feature},'eligible':wide('eligible').eq(True)&mom.notna()&adv.gt(1e6),'score':mom/vol.clip(lower=.03)}
    raw={role:etf.targets(inputs,'adaptive_etf_rotation',key,direction=d)[0] for role,d in [('information',1),('no_information',0),('reverse',-1)]}
    return raw,ret,feature

def prepare(request):
    p=aer_actual.prepare(request);base=p['targets'];snapshot=p['adapter'].snapshot
    key=request['config']['mechanism_key'];raw,ret,_=designs(snapshot,key)
    raw={k:v.reindex(index=base.index,columns=base.columns,fill_value=0.) for k,v in raw.items()}
    capped,receipt=aer_correlation.cap_risk(base,raw,aer_correlation.complete_base_risk_returns(snapshot,ret))
    role=request['config']['role'];receipt['role']=role;receipt['mechanism']=key
    p.update(targets=capped[role],details={'decisions':base.index,'receipt':receipt})
    return p
