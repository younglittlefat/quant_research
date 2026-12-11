"""AER220 frozen allocation experiments; native account execution is unchanged."""
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CARRIERS=('159915.SZ','159919.SZ','511260.SH','518880.SH')
KINDS=('diversify_lowvol','target_ensemble','constant_mix','absolute_trend','class_budget')

def generate(base, returns, observed, quotes, kind):
    require(kind in KINDS,'unknown frozen allocation')
    outputs={role:base*0. for role in ['information','matched']}
    allocations=None; drift=None; records=[]
    positions=[base.columns.get_loc(c) for c in CARRIERS]
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float);gross=float(b.sum())
        risk=returns.loc[:date].tail(63).reindex(columns=base.columns)
        seen=observed.reindex(index=risk.index,columns=base.columns).fillna(False)
        needed=set(CARRIERS)|set(base.columns[b>0])
        if kind=='target_ensemble':needed|=set(base.columns[base.iloc[max(0,ordinal-4):ordinal+1].gt(0).any()])
        ready=len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen[list(needed)].all().all()
        row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'rebalance':False,'source_qualified':int(ready)}
        if not ready:
            for role in outputs:outputs[role].loc[date]=b
            allocations=None;drift=None;records.append(row);continue
        r=risk.loc[:,CARRIERS];sd=r.std();require((sd>0).all(),'zero dispersion cannot define inverse volatility')
        inv=1/sd; inv=inv/inv.sum()
        rebalance=allocations is None or ordinal%20==0
        raw={}
        if kind=='target_ensemble':
            a=base.iloc[ordinal-4:ordinal+1].mean().to_numpy(float)
            c=base.iloc[ordinal-2].to_numpy(float)
            raw={'information':a/a.sum()*gross if a.sum()>0 else b.copy(), 'matched':c/c.sum()*gross if c.sum()>0 else b.copy()}
            row['rebalance']=True
        else:
            if kind=='constant_mix':
                if allocations is None:
                    allocations={'information':np.ones(4)/4,'matched':np.ones(4)/4}
                else:
                    for role in allocations:
                        w=allocations[role]*(1+r.iloc[-1].to_numpy());allocations[role]=w/w.sum()
                if rebalance:allocations['information']=np.ones(4)/4
            elif rebalance:
                if kind=='diversify_lowvol':
                    minimum=min(CARRIERS,key=lambda c:(float(sd[c]),c))
                    selected=np.zeros(4);selected[CARRIERS.index(minimum)]=1.
                    allocations={'information':inv.to_numpy(),'matched':selected}
                elif kind=='absolute_trend':
                    positive=np.log1p(r).sum()>0
                    a=inv*positive;a=a/a.sum() if a.sum()>0 else a
                    allocations={'information':a.to_numpy(),'matched':inv.to_numpy()*(a.sum()>0)}
                else:
                    a=np.ones(4)/3;a[:2]=inv.iloc[:2]/inv.iloc[:2].sum()/3
                    allocations={'information':a,'matched':inv.to_numpy()}
            for role,allocation in allocations.items():
                w=np.zeros(len(b));w[positions]=gross*allocation
                raw[role]=.5*b+.5*w if kind=='diversify_lowvol' else w
                for c,v in zip(CARRIERS,allocation):row[role+'_raw_carrier_'+c]=float(v)
            row['rebalance']=bool(rebalance)
        cov=risk.cov().to_numpy();variance=lambda w:max(0.,float(w@cov@w))
        ceiling=min(variance(b),*(variance(w) for w in raw.values()))
        row.update(base_variance=variance(b),common_variance=ceiling,base_gross=gross)
        for role,w in raw.items():
            v=variance(w);scale=min(1.,np.sqrt(ceiling/v)) if v>1e-28 else 0.
            t=w*scale
            require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=gross+1e-10,'allocation violates actual long-only/gross mandate')
            require(variance(t)<=variance(b)+1e-12,'allocation violates actual63-day Base risk ceiling')
            outputs[role].loc[date]=t
            row.update({role+'_scale':float(scale),role+'_variance':variance(t),role+'_gross':float(t.sum())})
        records.append(row)
    return outputs,pd.DataFrame(records)

def prepare(request):
    p=aer_actual.prepare(request);config=request['config']
    def panel(name):
        f=pd.read_parquet(verify_ref(config[name],request['workspace']));f.trade_date=pd.to_datetime(f.trade_date)
        return f.set_index('trade_date')
    targets,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'),{},config['kind'])
    receipt['role']=config['role'];receipt['kind']=config['kind']
    receipt['information_clock']='Formation-close retained returns/targets only; T+1/T+2 executed by native account, current vintages not certified historical releases.'
    p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt})
    return p
