"""Frozen demand-conditioned supplier-delivery study and raw-delivery control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

DOMESTIC=('159915.SZ','510050.SH','510300.SH','510500.SH','510880.SH',
          '512000.SH','512100.SH','512880.SH','515000.SH')
GOLD='518880.SH'


def delivery_signal(vintage):
    frame=vintage.sort_values('observation_month')
    require(len(frame)==13 and frame.observation_month.nunique()==13,'A200 needs13 distinct vintage rows')
    period=pd.Period(frame.release_month.iloc[0],'M')
    expected=[str(x) for x in pd.period_range(period-12,period,freq='M')]
    require(frame.observation_month.tolist()==expected,'A200 vintage month sequence mismatch')
    require(frame.release_month.nunique()==1 and frame.available_at.nunique()==1,'A200 mixed release vintages')
    x=frame.new_orders.to_numpy(float)-50.
    y=50.-frame.supplier_delivery.to_numpy(float)
    require(np.isfinite(x).all() and np.isfinite(y).all(),'A200 missing PMI field')
    design=np.column_stack([np.ones(12),x[:-1]])
    if np.ptp(x[:-1])<=1e-12:
        predicted=float(y[:-1].mean());rank=1
    else:
        beta,_,rank,_=np.linalg.lstsq(design,y[:-1],rcond=None)
        predicted=float(np.array([1.,x[-1]])@beta)
    residual=float(y[-1]-predicted)
    return {'information':residual>1e-12,'raw_delivery':float(y[-1])>1e-12,
            'release_month':str(period),'predicted_delay':predicted,'actual_delay':float(y[-1]),
            'conditional_delay':residual,'training_rows':12,'regression_rank':int(rank),
            'release_available_at':frame.available_at.iloc[0]}


def generate(base,returns,observed,vintages):
    require(set(DOMESTIC+(GOLD,))<=set(base.columns),'A200 predefined carrier absent')
    roles=['information','raw_delivery'];outputs={r:base.copy()*0. for r in roles};records=[]
    tables={str(month):f.copy() for month,f in vintages.groupby('release_month')}
    signal_by_month={};selected=None
    release_dates=vintages[['release_month','available_at']].drop_duplicates().sort_values('available_at')
    require(not release_dates.release_month.duplicated().any(),'A200 release has ambiguous availability')
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float)
        risk=returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen=observed.reindex(columns=base.columns).loc[:date].tail(63)
        row={'formation_date':date,'rebalance':False,'warmup_base_fallback':False}
        eligible=(len(risk)==63 and np.isfinite(risk.to_numpy()).all() and
                  seen.index.equals(risk.index) and not seen.isna().any().any() and bool(seen[GOLD].all()))
        available=release_dates[release_dates.available_at<=date+pd.Timedelta(hours=23,minutes=59)]
        if not eligible or available.empty:
            for role in roles:outputs[role].loc[date]=b
            selected=None;row['warmup_base_fallback']=True;records.append(row);continue
        if selected is None or ordinal%20==0:
            month=str(available.iloc[-1].release_month)
            if month not in signal_by_month:signal_by_month[month]=delivery_signal(tables[month])
            selected=signal_by_month[month];row['rebalance']=True
        row.update(selected)
        cov=risk.cov().to_numpy()
        sigma=lambda w:float(np.sqrt(max(0.,w@cov@w)))
        raw={}
        for role in roles:
            w=b.copy()
            if selected[role]:
                transfer=0.
                for code in DOMESTIC:
                    j=base.columns.get_loc(code);amount=w[j]*.5;w[j]-=amount;transfer+=amount
                w[base.columns.get_loc(GOLD)]+=transfer
            raw[role]=w
        cap=min([sigma(b)]+[sigma(raw[r]) for r in roles])
        row['base_exante_vol']=sigma(b)*np.sqrt(252);row['common_exante_vol']=cap*np.sqrt(252)
        for role in roles:
            vol=sigma(raw[role]);w=raw[role]*(min(1.,cap/vol) if vol>1e-14 else 0.)
            require(w.min()>=-1e-12 and w.sum()<=b.sum()+1e-10,'A200 gross/long-only violation')
            require(sigma(w)<=sigma(b)+1e-12,'A200 risk exceeds Base')
            outputs[role].loc[date]=w;row[role+'_exante_vol']=sigma(w)*np.sqrt(252)
        records.append(row)
    return outputs,pd.DataFrame(records)


def prepare(request):
    config=request['config'];p=aer_actual.prepare(request)
    def panel(key):
        f=pd.read_parquet(verify_ref(config[key],request['workspace']))
        f.trade_date=pd.to_datetime(f.trade_date)
        return f.set_index('trade_date')
    vintages=pd.read_parquet(verify_ref(config['pmi_vintages_ref'],request['workspace']))
    vintages.available_at=pd.to_datetime(vintages.available_at)
    outputs,receipt=generate(p['targets'],panel('risk_returns_ref'),panel('observed_ref'),vintages)
    role=config['role'];require(role in outputs,'unknown A200 role')
    receipt['role']=role;receipt['information_clock']='Latest original release available by23:59 Asia/Shanghai; next-session first print.'
    p.update(targets=outputs[role],details={'decisions':p['sessions'],'receipt':receipt})
    return p
