"""Frozen reported reserve-stock information and a fixed-gold deletion control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

GOLD='518880.SH'
BOND='511260.SH'


def signal(visible):
    require(len(visible)>0,'A205 needs a visible monthly record')
    row=visible.sort_values('month').iloc[-1]
    values=row[['quantity_10000_oz','previous_quantity_10000_oz','quantity_change_10000_oz']].to_numpy(float)
    require(np.isfinite(values).all(),'A205 missing monthly quantity')
    require(abs(values[0]-values[1]-values[2])<1e-9,'A205 adjacent stock difference inconsistent')
    return {'gold_fraction':1. if values[2]>0 else 0.,'quantity_10000_oz':float(values[0]),
        'previous_quantity_10000_oz':float(values[1]),'quantity_change_10000_oz':float(values[2]),
        'latest_observation_month':row.month,'latest_available_at':row.available_at}


def generate(base,returns,observed,quantities):
    require({GOLD,BOND}<=set(base.columns),'A205 predefined carrier absent')
    require(not quantities.month.duplicated().any(),'A205 duplicate observation month')
    roles=['information','fixed_gold'];output={r:base.copy()*0. for r in roles}
    selected=None;records=[]
    for ordinal,date in enumerate(base.index):
        b=base.loc[date].to_numpy(float);cutoff=date+pd.Timedelta(hours=23,minutes=59)
        risk=returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen=observed.reindex(columns=base.columns).loc[:date].tail(63)
        visible=quantities.loc[quantities.available_at<=cutoff].sort_values('month').tail(1)
        row={'formation_date':date,'rebalance':False,'warmup_base_fallback':False}
        values=visible[['quantity_10000_oz','previous_quantity_10000_oz','quantity_change_10000_oz']].to_numpy(float)
        eligible=(len(risk)==63 and np.isfinite(risk.to_numpy()).all()
            and seen.index.equals(risk.index) and not seen.isna().any().any() and bool(seen[[GOLD,BOND]].all().all())
            and len(visible)==1 and np.isfinite(values).all()
            and abs(values[0,0]-values[0,1]-values[0,2])<1e-9
            and visible.available_at.max()>=cutoff-pd.Timedelta(days=62))
        if not eligible:
            for role in roles:output[role].loc[date]=b
            selected=None;row['warmup_base_fallback']=True;records.append(row);continue
        if selected is None or selected['latest_available_at']<cutoff-pd.Timedelta(days=62) or ordinal%20==0:
            selected=signal(visible);row['rebalance']=True
        row.update(selected)
        cov=risk.cov().to_numpy();sigma=lambda w:float(np.sqrt(max(0.,w@cov@w)))
        base_vol=sigma(b);row['base_exante_vol']=base_vol*np.sqrt(252)
        for role in roles:
            p=selected['gold_fraction'] if role=='information' else .5
            raw=.8*b;raw[base.columns.get_loc(GOLD)]+=.2*b.sum()*p
            raw[base.columns.get_loc(BOND)]+=.2*b.sum()*(1.-p)
            vol=sigma(raw);w=raw*(min(1.,base_vol/vol) if vol>1e-14 else 0.)
            require(w.min()>=-1e-12 and w.sum()<=b.sum()+1e-10,'A205 gross/long-only failure')
            require(sigma(w)<=base_vol+1e-12,'A205 risk exceeds Base')
            output[role].loc[date]=w;row[role+'_exante_vol']=sigma(w)*np.sqrt(252)
        records.append(row)
    return output,pd.DataFrame(records)


def prepare(request):
    config=request['config'];prepared=aer_actual.prepare(request)
    def panel(key):
        frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
        frame.trade_date=pd.to_datetime(frame.trade_date);return frame.set_index('trade_date')
    quantities=pd.read_parquet(verify_ref(config['gold_quantity_ref'],request['workspace']))
    quantities.available_at=pd.to_datetime(quantities.available_at)
    targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),quantities)
    role=config['role'];require(role in targets,'unknown A205 role')
    receipt['role']=role;receipt['information_clock']='Retained monthly reserve stocks known by23:59 Asia/Shanghai; next-session first tradable print; not certified first vintage.'
    prepared.update(targets=targets[role],details={'decisions':prepared['sessions'],'receipt':receipt})
    return prepared
