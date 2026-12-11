"""Five preregistered, return-blind AER219 selection propositions."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CARRIERS=('159915.SZ','159919.SZ','511260.SH','518880.SH')

def scores(kind, returns, quotes):
    r=returns.loc[:,CARRIERS]
    log_r=np.log1p(r)
    if kind=='anchor':
        wealth=(1+r).cumprod()
        amounts=quotes['raw_amount'].reindex(index=r.index,columns=CARRIERS)
        require(np.isfinite(amounts.to_numpy()).all() and amounts.gt(0).all().all(),'anchor requires positive observed amounts')
        anchors={}
        for c in CARRIERS:
            order=np.argsort(wealth[c].to_numpy(),kind='stable')
            weights=amounts[c].to_numpy()[order]
            pos=int(np.searchsorted(np.cumsum(weights),weights.sum()/2,side='left'))
            anchors[c]=wealth[c].to_numpy()[order[pos]]
        return -np.log(wealth.iloc[-1]/pd.Series(anchors)),-np.log(wealth.iloc[-1]/wealth.median())
    if kind=='loss_concentration':
        losses=r.clip(upper=0).pow(2)
        shares=losses.div(losses.sum())
        return -shares.pow(2).sum(min_count=1),-np.sqrt(losses.mean())
    if kind=='variance_ratio':
        direction=np.sign(log_r.sum())
        variance_ratio=log_r.rolling(5).sum().dropna().var()/(5*log_r.var())-1
        one_lag=pd.Series({c:log_r[c].autocorr(lag=1) for c in CARRIERS})
        return variance_ratio*direction,one_lag*direction
    if kind=='impact_asymmetry':
        amount=quotes['raw_amount'].reindex(index=r.index,columns=CARRIERS)
        require(np.isfinite(amount.to_numpy()).all() and amount.gt(0).all().all(),'impact requires positive observed amounts')
        impact=r.abs()/amount
        up=impact.where(r>0).mean();down=impact.where(r<0).mean()
        return np.log(up/down),-impact.mean()
    if kind=='after_loss_volatility':
        square=r.iloc[1:].pow(2)
        previous=r.shift(1).iloc[1:]
        after_down=square.where(previous<0).mean()
        after_up=square.where(previous>=0).mean()
        return -np.log(after_down/after_up),-r.std()
    raise ValueError('unknown frozen strategy')

def generate(base, returns, observed, quotes, kind):
    outputs={role:base*0. for role in ['information','matched']}
    selected={role:None for role in outputs};records=[]
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float);risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
        seen=observed.reindex(index=risk.index,columns=base.columns)
        universe=('159919.SZ','510300.SH') if kind=='tracker' else CARRIERS
        needed=list(set(base.columns[b>0])|set(universe))
        ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen[needed].notna().all().all() and seen[needed].all().all()
        row={'formation_date':date,'risk_ready':bool(ready),'rebalance':False,'base_fallback':not ready,
             'base_variance':None,'common_variance':None,'source_qualified':int(ready)}
        for role in outputs:
            row.update({role+'_selected':None,role+'_scale':None,role+'_variance':None})
            for c in universe:row[role+'_score_'+c]=None
        if ready and (selected['information'] is None or ordinal%20==0):
            a,c=scores(kind,risk,quotes)
            ready=np.isfinite(a.to_numpy()).all() and np.isfinite(c.to_numpy()).all()
            if ready:
                for role,values in [('information',a),('matched',c)]:
                    selected[role]=max(universe,key=lambda code:(float(values[code]),code))
                    for code in universe:row[role+'_score_'+code]=float(values[code])
                row['rebalance']=True
        if not ready:
            for role in outputs:outputs[role].loc[date]=b;selected[role]=None
            row['base_fallback']=True;records.append(row);continue
        cov=risk.cov().to_numpy();variance=lambda w:max(0.,float(w@cov@w))
        raw={}
        for role in outputs:
            if kind=='tracker':
                w=b.copy();positions=[base.columns.get_loc(c) for c in universe];weight=float(w[positions].sum());w[positions]=0.
                if role=='information':w[base.columns.get_loc(selected[role])]=weight
                else:w[positions]=weight/2
            else:
                w=.5*b;w[base.columns.get_loc(selected[role])]+=.5*float(b.sum())
            raw[role]=w
        ceiling=min(variance(b),*(variance(w) for w in raw.values()))
        row.update(base_variance=variance(b),common_variance=ceiling)
        for role,w in raw.items():
            v=variance(w);scale=min(1.,np.sqrt(ceiling/v)) if v>1e-28 else 0.
            t=w*scale
            require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=b.sum()+1e-10,'frozen long-only/gross contract failed')
            require(variance(t)<=variance(b)+1e-12,'frozen ex-ante risk ceiling failed')
            outputs[role].loc[date]=t
            row.update({role+'_selected':selected[role],role+'_scale':float(scale),role+'_variance':variance(t)})
        records.append(row)
    return outputs,pd.DataFrame(records)

def prepare(request):
    p=aer_actual.prepare(request);config=request['config'];base=p['targets']
    def panel(name):
        f=pd.read_parquet(verify_ref(config[name],request['workspace']));f.trade_date=pd.to_datetime(f.trade_date)
        return f.set_index('trade_date')
    raw=p['adapter'].snapshot.table('etf_quotes');raw=raw[raw.ts_code.isin(CARRIERS)].copy();raw.trade_date=pd.to_datetime(raw.trade_date)
    quotes={name:raw.pivot(index='trade_date',columns='ts_code',values=name) for name in ['raw_open','raw_close','raw_pre_close','raw_amount']}
    targets,receipt=generate(base,panel('risk_returns_ref'),panel('observed_ref'),quotes,config['kind'])
    receipt['role']=config['role'];receipt['kind']=config['kind']
    receipt['information_clock']='Retained formation-close observations only; T+1 first print. Current vintages and daily capacity proxy, not historical first-vintage/opening-depth certification.'
    p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt})
    return p
