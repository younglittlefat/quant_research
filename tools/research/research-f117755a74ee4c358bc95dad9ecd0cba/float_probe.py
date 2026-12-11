"""Inspect known market-cap fractions at exact 120-session endpoints, no ranking."""
from sources_v2 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f=pd.read_parquet(OUT/'source-frame-v3.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12];rows=[]
for day in days:
    p=base(f,day,ev);lag=a.market.calendar[a.market.day_index[day]-120]
    prev=f[f.formation_date.eq(lag)][['ts_code','formation_date','circ_mv','total_mv']].rename(columns={'formation_date':'float_lag_date','circ_mv':'float_lag_circ','total_mv':'float_lag_total'})
    x=p.merge(prev,on='ts_code',how='inner',validate='one_to_one')
    v=x[['circ_mv','total_mv','float_lag_circ','float_lag_total']].notna().all(axis=1)&x[['circ_mv','total_mv','float_lag_circ','float_lag_total']].gt(0).all(axis=1)
    x=x[v].copy();x['current_fraction']=x.circ_mv/x.total_mv;x['lag_fraction']=x.float_lag_circ/x.float_lag_total
    x=x[x.current_fraction.le(1.)&x.lag_fraction.le(1.)]
    row={'formation':str(day.date()),'exact_lag_session':str(lag.date()),'source_endpoint_rows':len(prev),'common_stocks':len(x),'industry_capacity2':int(x.groupby('industry').size().clip(upper=2).sum()),'fraction_change_nonzero':int((x.current_fraction-x.lag_fraction).abs().gt(1e-8).sum()),'ratio_min':float(x.current_fraction.min()) if len(x) else None,'ratio_max':float(x.current_fraction.max()) if len(x) else None}
    if day>=pd.Timestamp('2022-07-06'):assert len(x)>=40 and row['industry_capacity2']>=10
    rows.append(row);print(row,flush=True)
write_json(OUT/'float-source-audit-v1.json',{'run_id':RUN,'rows':rows,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'unit':'current/prior circ_mv and total_mv originalmarketvalue WANCNY; ratio cancellation; values from same formation row current/prior sharefraction proxy','proxy_limit':'Not stock unlocking announcement, gross newshare issuance, actually realized sell supply, netfunding or causal priceimpact. Source revisions and numeratorclassification can change ratios. Equal positive fraction not zeroed by source check; first2 formations missing lagendpoint warmup needed.'})
