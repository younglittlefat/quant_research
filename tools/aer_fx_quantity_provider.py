"""Preregistered FX bank-quantity information and its fixed-geography control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

CHINA='510300.SH'
US='513500.SH'


def signal(visible):
    rows=visible.sort_values('month').tail(3)
    require(len(rows)==3,'A203 needs three monthly publications')
    last=pd.Period(rows.month.iloc[-1],'M')
    require(rows.month.tolist()==[str(p) for p in pd.period_range(last-2,last,freq='M')],'A203 nonadjacent months')
    values=rows[['loan_change','deposit_change']].to_numpy(float)
    require(np.isfinite(values).all(),'A203 missing FX quantity')
    loan,deposit=values.sum(axis=0);net=float(loan-deposit)
    fraction=.5 if abs(net)<=1e-12 else 1. if net<0 else 0.
    return {'loan_flow_sum':float(loan),'deposit_flow_sum':float(deposit),'net_fx_borrowing_change':net,
        'us_fraction':fraction,'source_months':3,'latest_observation_month':str(last),
        'latest_available_at':rows.available_at.max()}


def generate(base,returns,observed,quantities):
    require({CHINA,US}<=set(base.columns),'A203 predefined carrier absent')
    require(not quantities.month.duplicated().any(),'A203 duplicate observation month')
    roles=['information','fixed_geography'];output={r:base.copy()*0. for r in roles}
    selected=None;records=[]
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float);cutoff=date+pd.Timedelta(hours=23,minutes=59)
        risk=returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen=observed.reindex(columns=base.columns).loc[:date].tail(63)
        visible=quantities.loc[quantities.available_at<=cutoff].sort_values('month').tail(3)
        adjacent=False
        if len(visible)==3:
            last=pd.Period(visible.month.iloc[-1],'M')
            adjacent=visible.month.tolist()==[str(p) for p in pd.period_range(last-2,last,freq='M')]
        row={'formation_date':date,'rebalance':False,'warmup_base_fallback':False}
        eligible=(len(risk)==63 and np.isfinite(risk.to_numpy()).all()
            and seen.index.equals(risk.index) and not seen.isna().any().any() and bool(seen[[CHINA,US]].all().all())
            and adjacent and np.isfinite(visible[['loan_change','deposit_change']].to_numpy(float)).all()
            and visible.available_at.max()>=cutoff-pd.Timedelta(days=62))
        if not eligible:
            for role in roles:output[role].loc[date]=b
            selected=None;row['warmup_base_fallback']=True;records.append(row);continue
        if selected is None or selected['latest_available_at']<cutoff-pd.Timedelta(days=62) or ordinal%20==0:
            selected=signal(visible);row['rebalance']=True
        row.update(selected);raw={}
        for role in roles:
            p=selected['us_fraction'] if role=='information' else .5
            w=.8*b;w[base.columns.get_loc(US)]+=.2*b.sum()*p
            w[base.columns.get_loc(CHINA)]+=.2*b.sum()*(1.-p);raw[role]=w
        cov=risk.cov().to_numpy();sigma=lambda w:float(np.sqrt(max(0.,w@cov@w)))
        cap=min([sigma(b)]+[sigma(raw[r]) for r in roles])
        row['base_exante_vol']=sigma(b)*np.sqrt(252);row['common_exante_vol']=cap*np.sqrt(252)
        for role in roles:
            vol=sigma(raw[role]);w=raw[role]*(min(1.,cap/vol) if vol>1e-14 else 0.)
            require(w.min()>=-1e-12 and w.sum()<=b.sum()+1e-10,'A203 gross/long-only failure')
            require(sigma(w)<=sigma(b)+1e-12,'A203 risk exceeds Base')
            output[role].loc[date]=w;row[role+'_exante_vol']=sigma(w)*np.sqrt(252)
        records.append(row)
    return output,pd.DataFrame(records)


def prepare(request):
    config=request['config'];prepared=aer_actual.prepare(request)
    def panel(key):
        frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
        frame.trade_date=pd.to_datetime(frame.trade_date);return frame.set_index('trade_date')
    quantities=pd.read_parquet(verify_ref(config['fx_quantity_ref'],request['workspace']))
    quantities.available_at=pd.to_datetime(quantities.available_at)
    targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),quantities)
    role=config['role'];require(role in targets,'unknown A203 role')
    receipt['role']=role;receipt['information_clock']='Original FX bank quantities known by23:59 Asia/Shanghai; next-session first tradable print.'
    prepared.update(targets=targets[role],details={'decisions':prepared['sessions'],'receipt':receipt})
    return prepared
