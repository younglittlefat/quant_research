from sources import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,amount,same,margin=load(a);rows=[]
for key in KEYS:
    for day in a.evaluation_sessions[::60]:
        p,z,state=eligible(f,day,ev,a,amount,same,margin,key)
        cap=int(p.groupby('industry').size().clip(upper=2).sum())
        row={'key':key,'formation':str(day.date()),'common_pool':len(p),'industry_capacity':cap,'max_100share_cost':float((p.close_price*100).max()),**state}
        assert len(p)>=40 and cap>=10,row
        if not state['warmup'] and key!=KEYS[3]:
            row['negative_left_min']=int((z['pairs']&(z['margin_change'][:-1]<0)).sum(0).min()) if key==KEYS[0] else None
            row['negative_peer_left_min']=int((z['pairs']&(z['peer'][:-1]<0)).sum(0).min()) if key==KEYS[2] else None
            row['gap_return_identity_max']=float(np.nanmax(np.abs(np.where(z['valid'],z['gap']+z['intra']-z['return'],np.nan))))
        if key==KEYS[3]:row.update({'payment_events_min':int(p.payment_events.min()),'payment_lag_std_range':[float(p.payment_lag_std.min()),float(p.payment_lag_std.max())],'payment_lag_mean_range':[float(p.payment_lag_mean.min()),float(p.payment_lag_mean.max())]})
        rows.append(row);print(key,day.date(),len(p),cap,flush=True)
write_json(OUT/'source-audit.json',{'run_id':RUN,'rows':rows,'targets_generated':False,'returns_observed':False,'source_identities':a.sources,'report_credit_boundary':'vendor rzye balances, no closure or forced-selling interpretation; original45 anomaly proof preserved in predecessor','payment_boundary':'completed historical cash event dates only; no promise future delay; entire event is already known at formation','unit':'native quote amount thousandsCNY*1000; margin CNY; dimensionless balance ratios; log price returns; paymentlags calendardays','exposure':'2022-2025 previously exposed currentvendor source, not firstvintagePIT or future confirmation'})
