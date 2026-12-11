"""Frozen sixth AER220 proposition: long-only minimum variance, native fills."""
import itertools
import numpy as np
import pandas as pd
from quant_research.continuity.contracts import require,verify_ref
from quant_research.lanes import aer_actual
CARRIERS=('159915.SZ','159919.SZ','511260.SH','518880.SH')

def minimum_variance(cov):
    cov=np.asarray(cov,float);require(np.isfinite(cov).all(),'nonfinite covariance')
    require(np.linalg.eigvalsh(cov).min()>=-1e-12,'non-PSD sample covariance')
    best=None
    for size in range(1,5):
        for support in itertools.combinations(range(4),size):
            sub=cov[np.ix_(support,support)]
            if size==1:w=np.ones(1)
            else:
                if np.linalg.cond(sub)>1e12:continue
                try:z=np.linalg.solve(sub,np.ones(size))
                except np.linalg.LinAlgError:continue
                if not np.isfinite(z).all() or z.sum()<=0:continue
                w=z/z.sum()
                if w.min()<-1e-12:continue
                w=np.maximum(w,0);w/=w.sum()
            target=np.zeros(4);target[list(support)]=w;v=float(target@cov@target)
            key=tuple(CARRIERS[i] for i in support)
            if best is None or v<best[0]-1e-14 or (abs(v-best[0])<=1e-14 and key<best[1]):best=(v,key,target)
    require(best is not None,'no feasible covariance corner')
    return best[2]

def generate(base,returns,observed):
    outputs={k:base*0. for k in ['information','matched']};allocations=None;rows=[]
    positions=[base.columns.get_loc(c) for c in CARRIERS]
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float);r=returns.loc[:date].tail(63).reindex(columns=base.columns)
        seen=observed.reindex(index=r.index,columns=base.columns).fillna(False);needed=list(set(CARRIERS)|set(base.columns[b>0]))
        ready=len(r)==63 and np.isfinite(r.to_numpy()).all() and seen[needed].all().all()
        row={'formation_date':date,'risk_ready':bool(ready),'base_fallback':not ready,'rebalance':False,'source_qualified':int(ready)}
        if not ready:
            for role in outputs:outputs[role].loc[date]=b
            allocations=None;rows.append(row);continue
        if allocations is None or ordinal%20==0:
            sub=r.loc[:,CARRIERS];sd=sub.std();require((sd>0).all(),'zero dispersion')
            inv=1/sd.pow(2);allocations={'information':minimum_variance(sub.cov().to_numpy()),'matched':(inv/inv.sum()).to_numpy()};row['rebalance']=True
        raw={}
        for role,a in allocations.items():
            w=b*0.;w[positions]=b.sum()*a;raw[role]=w
            for code,value in zip(CARRIERS,a):row[role+'_raw_carrier_'+code]=float(value)
        cov=r.cov().to_numpy();variance=lambda w:max(0.,float(w@cov@w));ceiling=min(variance(b),*(variance(w) for w in raw.values()))
        row.update(base_variance=variance(b),common_variance=ceiling)
        for role,w in raw.items():
            v=variance(w);scale=min(1.,np.sqrt(ceiling/v)) if v>1e-28 else 0.;t=w*scale
            require(np.isfinite(t).all() and t.min()>=0 and t.sum()<=b.sum()+1e-10,'illegal gross/short allocation')
            require(variance(t)<=variance(b)+1e-12,'Base risk ceiling violated')
            outputs[role].loc[date]=t;row.update({role+'_variance':variance(t),role+'_scale':float(scale),role+'_gross':float(t.sum())})
        rows.append(row)
    return outputs,pd.DataFrame(rows)

def prepare(request):
    p=aer_actual.prepare(request);config=request['config']
    def panel(name):
        f=pd.read_parquet(verify_ref(config[name],request['workspace']));f.trade_date=pd.to_datetime(f.trade_date);return f.set_index('trade_date')
    targets,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'));receipt['role']=config['role'];receipt['kind']='minimum_variance'
    p.update(targets=targets[config['role']],details={'decisions':p['sessions'],'receipt':receipt});return p
