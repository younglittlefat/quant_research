"""Frozen A207 weather-area expansion and independent fixed-soymeal control."""
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

SOYMEAL='159985.SZ'
BOND='511260.SH'
FIELD='conus_cumulative_d1'

def signal(visible):
    require(len(visible)>=2,'A207 requires two already visible reports')
    pair=visible.sort_values('available_at').tail(2); prior,current=pair.iloc[0],pair.iloc[1]
    require(pd.Timestamp(current.map_date)-pd.Timestamp(prior.map_date)==pd.Timedelta(days=7),'A207 observation dates not adjacent')
    require(np.isfinite(pair[FIELD].to_numpy(float)).all(),'A207 missing original drought value')
    require(pair[FIELD].between(0,100).all(),'A207 drought percent outside original range')
    change=float(current[FIELD]-prior[FIELD])
    return {'soymeal_fraction':1. if change>0 else 0.,'drought_change_pp':change,
        'drought_current_pct':float(current[FIELD]),'drought_prior_pct':float(prior[FIELD]),
        'source_available_at':current.available_at,'source_release_date':current.release_date,
        'source_map_date':current.map_date,'source_sha256':current.source_sha256,
        'prior_available_at':prior.available_at,'prior_release_date':prior.release_date,
        'prior_map_date':prior.map_date,'prior_source_sha256':prior.source_sha256}

def generate(base,returns,observed,releases):
    require({SOYMEAL,BOND}<=set(base.columns),'A207 predefined carrier absent')
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing,'A207 release clock not unique/ordered')
    require(releases.map_date.is_unique and releases.map_date.is_monotonic_increasing,'A207 observation dates not unique/ordered')
    roles=['information','fixed_soymeal']; outputs={role:base.copy()*0. for role in roles}; records=[]; previous=None
    aligned_returns=returns.reindex(columns=base.columns); aligned_observed=observed.reindex(columns=base.columns)
    for date in base.index:
        b=base.loc[date].to_numpy(float); cutoff=date+pd.Timedelta(hours=23,minutes=59)
        risk=aligned_returns.loc[:date].tail(63); seen=aligned_observed.loc[:date].tail(63)
        visible=releases.loc[releases.available_at<=cutoff].tail(2)
        row={'formation_date':date,'source_changed':False,'warmup_base_fallback':False}
        eligible=(len(risk)==63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
            and not seen.isna().any().any() and bool(seen[[SOYMEAL,BOND]].all().all()) and len(visible)==2
            and np.isfinite(visible[FIELD].to_numpy(float)).all() and visible[FIELD].between(0,100).all()
            and visible.map_date.iloc[-1]-visible.map_date.iloc[0]==pd.Timedelta(days=7)
            and visible.available_at.max()>=cutoff-pd.Timedelta(days=21))
        if not eligible:
            for role in roles: outputs[role].loc[date]=b
            previous=None; row['warmup_base_fallback']=True; records.append(row); continue
        selected=signal(visible); row.update(selected)
        row['source_changed']=previous!=selected['source_sha256']; previous=selected['source_sha256']
        row['source_age_days']=(cutoff-selected['source_available_at']).total_seconds()/86400
        cov=risk.cov().to_numpy(); sigma=lambda w:float(np.sqrt(max(0.,w@cov@w)))
        base_vol=sigma(b); row['base_exante_vol']=base_vol*np.sqrt(252)
        for role in roles:
            p=selected['soymeal_fraction'] if role=='information' else .5
            raw=.8*b; raw[base.columns.get_loc(SOYMEAL)]+=.2*b.sum()*p
            raw[base.columns.get_loc(BOND)]+=.2*b.sum()*(1.-p)
            vol=sigma(raw); weights=raw*(min(1.,base_vol/vol) if vol>1e-14 else 0.)
            require(weights.min()>=-1e-12 and weights.sum()<=b.sum()+1e-10,'A207 gross/long-only failure')
            require(sigma(weights)<=base_vol+1e-12,'A207 exante risk exceeds Base')
            outputs[role].loc[date]=weights; row[role+'_exante_vol']=sigma(weights)*np.sqrt(252)
        records.append(row)
    return outputs,pd.DataFrame(records)

def prepare(request):
    config=request['config']; prepared=aer_actual.prepare(request)
    def panel(key):
        frame=pd.read_parquet(verify_ref(config[key],request['workspace']))
        frame.trade_date=pd.to_datetime(frame.trade_date); return frame.set_index('trade_date')
    releases=pd.read_parquet(verify_ref(config['drought_release_ref'],request['workspace']))
    for field in ['available_at','map_date']: releases[field]=pd.to_datetime(releases[field])
    targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),releases)
    role=config['role']; require(role in targets,'Unknown A207 role')
    receipt['role']=role
    receipt['information_clock']='Two retained Current values under own conditional Released dates by23:59Asia/Shanghai;T+1first print;not certified first vintage.'
    prepared.update(targets=targets[role],details={'decisions':prepared['sessions'],'receipt':receipt})
    return prepared
