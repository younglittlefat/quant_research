"""Frozen A196-12 information/risk decomposition against actual daily Base.

No fitted thresholds. Historical 63-session correlation and 20-session sleeve
formation are retained. A common ex-ante risk ceiling separates ranking signal
from scaling; integer execution and realized risks are evaluated independently.
"""
import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require
from quant_research.lanes import aer_actual,etf


def designs(snapshot):
    q=snapshot.table('etf_quotes').copy()
    q.trade_date=pd.to_datetime(q.trade_date)
    calendar=pd.DatetimeIndex(sorted(q.trade_date.unique())); codes=sorted(q.ts_code.unique())
    def wide(field):
        return q.pivot(index='trade_date',columns='ts_code',values=field).reindex(index=calendar,columns=codes)
    total=wide('total_return_index'); returns=total.pct_change(fill_method=None)
    mom=total/total.shift(63)-1
    vol=returns.rolling(63,min_periods=40).std()*np.sqrt(252)
    family=q.groupby('ts_code').family.first().reindex(codes)
    broad=returns.loc[:,family.eq('cn_large300').to_numpy()].mean(axis=1)
    feature=-returns.rolling(63,min_periods=40).corr(broad)
    inputs={'calendar':calendar,'codes':codes,'family':family,'features':{'hedge_diversification':feature},
        'eligible':wide('eligible').eq(True)&mom.notna()&wide('adv20_cny').gt(1e6),
        'score':mom/vol.clip(lower=.03)}
    out={}
    for name,direction in [('information',1),('no_information',0),('reverse',-1)]:
        targets,dates,receipt=etf.targets(inputs,'adaptive_etf_rotation','hedge_diversification',direction=direction)
        out[name]={'targets':targets,'dates':dates,'receipt':receipt}
    return out,returns


def complete_base_risk_returns(snapshot,returns):
    """Base-only carriers use raw close plus dated cash/share actions.

    These eight carriers have no pre-July-2021 warmup in the admitted panel;
    missing risk windows cause a Base fallback, never a covariance fill.
    """
    q=snapshot.table('base_quotes').copy(); q.trade_date=pd.to_datetime(q.trade_date)
    cash=read_json(snapshot.root/'base_cash_events.json')
    shares=read_json(snapshot.root/'base_share_actions.json')
    for code,g in q.groupby('ts_code'):
        if code in returns: continue
        close=g.set_index('trade_date').close.sort_index()
        ratio=pd.Series(1.,index=close.index); div=pd.Series(0.,index=close.index)
        for event in shares:
            day=pd.Timestamp(event['effective_date'])
            if event['ts_code']==code and day in ratio.index: ratio.loc[day]=float(event['ratio'])
        for event in cash:
            day=pd.Timestamp(event['ex_date'])
            if event['ts_code']==code and day in div.index: div.loc[day]+=float(event['cash_per_share'])
        returns[code]=((ratio*close+div)/close.shift(1)-1).reindex(returns.index)
    return returns


def cap_risk(base,raw,returns):
    roles=['information','no_information','reverse']
    codes=list(base.columns)
    result={role:pd.DataFrame(0.,index=base.index,columns=codes) for role in roles}
    raw={role:raw[role].reindex(index=base.index,columns=codes,fill_value=0.) for role in roles}
    returns=returns.reindex(columns=codes)
    receipts=[]
    for day in base.index:
        weights=[base.loc[day].to_numpy()]+[raw[role].loc[day].to_numpy() for role in roles]
        active=np.any(np.vstack(weights)>0,axis=0)
        sample=returns.loc[:day].tail(63).iloc[:,active]
        valid=len(sample)==63 and np.isfinite(sample.to_numpy()).all()
        receipt={'formation_date':day,'risk_rows':len(sample),'risk_fallback_to_base':not valid}
        if not valid:
            for role in roles: result[role].loc[day]=base.loc[day]
            receipt.update(base_exante_vol=None,common_exante_vol=None)
        else:
            covariance=sample.cov().to_numpy()*252
            sigma=[float(np.sqrt(max(0.,w[active]@covariance@w[active]))) for w in weights]
            common=min(sigma)
            receipt.update(base_exante_vol=sigma[0],common_exante_vol=common)
            for i,role in enumerate(roles,1):
                scale=min(1.,common/sigma[i]) if sigma[i]>1e-14 else 1.
                result[role].loc[day]=raw[role].loc[day]*scale
                receipt[role+'_scale']=scale
                require(sigma[i]*scale<=sigma[0]+1e-10,'candidate exceeds frozen Base risk budget')
        receipts.append(receipt)
    return result,pd.DataFrame(receipts)


def prepare(request):
    p=aer_actual.prepare(request)
    base=p['targets']; snapshot=p['adapter'].snapshot
    generated,returns=designs(snapshot)
    raw={role:values['targets'].reindex(index=base.index,columns=base.columns,fill_value=0.) for role,values in generated.items()}
    role=request['config'].get('role','information')
    require(role in raw,'unknown correlation role')
    if request['config'].get('risk_mode','common_cap')=='uncapped_diagnostic':
        targets=raw[role]
        receipt=generated[role]['receipt'].copy()
        receipt=receipt[receipt.formation_date.isin(base.index)]
        decisions=pd.DatetimeIndex(receipt.formation_date)
        receipt['risk_mode']='uncapped historical diagnostic, no upgrade eligibility'
    else:
        returns=complete_base_risk_returns(snapshot,returns)
        capped,receipt=cap_risk(base,raw,returns)
        targets=capped[role]; decisions=base.index
        receipt['risk_mode']='common 63-session exante ceiling no greater than daily Base'
    receipt['role']=role
    # Source identity and engine match the Base exactly, while targets/receipts
    # have their own content identities in the fixed account evaluator.
    p.update(targets=targets,details={'decisions':decisions,'receipt':receipt})
    return p
