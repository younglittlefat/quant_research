"""A204: one-day pre-announced-auction bond reduction and a weekday control."""
import json
import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes import aer_actual

BOND='511260.SH'


def generate(base,returns,observed,queries):
    require(BOND in base.columns,'A204 required bond carrier absent')
    require(not queries.index.duplicated().any() and base.index.isin(queries.index).all(),'A204 source query dates incomplete')
    roles=['information','fixed_weekday'];output={r:base.copy()*0. for r in roles};records=[]
    bond_index=base.columns.get_loc(BOND)
    for date in base.index:
        b=base.loc[date].to_numpy(float);q=queries.loc[date]
        risk=returns.reindex(columns=base.columns).loc[:date].tail(63)
        seen=observed.reindex(columns=base.columns).loc[:date].tail(63)
        row={'formation_date':date,'source_known':bool(q['known']),'source_reason':q['reason'],
            'announced_auction_date':q['event_date'],'warmup_base_fallback':False,
            'information_reduction':False,'fixed_weekday_reduction':False}
        eligible=(bool(q['known']) and len(risk)==63 and np.isfinite(risk.to_numpy()).all()
            and seen.index.equals(risk.index) and not seen[BOND].isna().any() and bool(seen[BOND].all()))
        if not eligible:
            for role in roles:output[role].loc[date]=b
            row['warmup_base_fallback']=True;records.append(row);continue
        require(isinstance(q['event_ids'],list),'A204 known schedule must have a concrete event list')
        auction_date=pd.Timestamp(q['event_date']);require(auction_date>date,'A204 future planned date not after formation')
        flags={'information':bool(q['event_ids']),'fixed_weekday':auction_date.weekday() in [2,4]}
        row['announced_event_count']=len(q['event_ids']);row['base_bond_weight']=b[bond_index]
        cov=risk.cov().to_numpy();sigma=lambda w:float(np.sqrt(max(0.,w@cov@w)))
        base_sigma=sigma(b);row['base_exante_vol']=base_sigma*np.sqrt(252)
        for role in roles:
            raw=b.copy()
            if flags[role]:raw[bond_index]*=.5
            vol=sigma(raw);scale=min(1.,base_sigma/vol) if vol>1e-14 else 1.
            w=raw*scale
            require(w.min()>=-1e-12 and w.sum()<=b.sum()+1e-10,'A204 gross or long-only failure')
            require(sigma(w)<=base_sigma+1e-12,'A204 exante risk exceeds Base')
            output[role].loc[date]=w
            row[role+'_reduction']=flags[role];row[role+'_risk_scale']=scale
            row[role+'_exante_vol']=sigma(w)*np.sqrt(252);row[role+'_bond_weight']=w[bond_index]
        records.append(row)
    return output,pd.DataFrame(records)


def prepare(request):
    config=request['config'];prepared=aer_actual.prepare(request)
    def panel(key):
        f=pd.read_parquet(verify_ref(config[key],request['workspace']))
        f.trade_date=pd.to_datetime(f.trade_date);return f.set_index('trade_date')
    path=verify_ref(config['auction_queries_ref'],request['workspace'])
    queries=pd.DataFrame(json.loads(path.read_text(encoding='utf-8')))
    queries.formation_date=pd.to_datetime(queries.formation_date);queries=queries.set_index('formation_date')
    targets,receipt=generate(prepared['targets'],panel('risk_returns_ref'),panel('observed_ref'),queries)
    role=config['role'];require(role in targets,'Unknown A204 role')
    receipt['role']=role;receipt['information_clock']='Published initial ordinary-coupon schedule visible by15:00; formed afterclose, next-session first tradable print.'
    prepared.update(targets=targets[role],details={'decisions':prepared['sessions'],'receipt':receipt})
    return prepared
