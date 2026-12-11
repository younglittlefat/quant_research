from sources_v2 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f=extended(a);f.to_parquet(OUT/'source-frame-v3.parquet',index=False)
ev=pd.read_parquet(OUT/'source-actions-v1.parquet');cash,same=amount(a);q=quarterly(a);q.to_parquet(OUT/'quarter-source.parquet',index=False)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
def size(p):return {'stocks':len(p),'industry_capacity2':int(p.groupby('industry').size().clip(upper=2).sum())}
rows=[]
for day in days:
    p=base(f,day,ev);x,idx,v,r,A,pairs=prices(p,day,a,ev,cash,same);c=credit(p,day);d=rd(p,day);b=quarter(p,day,q)
    row={'formation':str(day.date()),'base':size(p),'amount':size(x),'credit':size(c),'rd':size(d),'quarter':size(b),'window_start':str(a.market.calendar[idx[0]].date()),'quarter_ends':sorted(set(b.quarter_end.dt.strftime('%Y-%m-%d'))),'quarter_age_max':int((day-b.quarter_end).dt.days.max()),'amount_days_min':int(v.sum(axis=0).min()) if len(x) else None,'amount_pairs_min':int(pairs.sum(axis=0).min()) if len(x) else None}
    rows.append(row);print(row,flush=True)
    for z in (c,d,b):assert len(z)>=40 and size(z)['industry_capacity2']>=10
    if day>=pd.Timestamp('2022-07-06'):assert len(x)>=40
write_json(OUT/'source-audit-v2.json',{'run_id':RUN,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'rows':rows,'units':{'money':'CNY annual and quarter amounts; amount source*1000 CNY','shares':'100share native lots,nominal40k*92%=36800 mark cap; realnextopen still checked'},'price_rule':'120 actual sessions90valid60 true adjacent pairs; current/prior suspension or exaction invalidates current return; missingamount notfilled; first2formations insufficientamount source','financial_rule':'explicitcurrent-vintage eachneeded maxann/fann nextsession; sameissuer/fiscalyear priorrecords; annualage550; latestquarterage200, Q1itself andYTD samefiscaladjacentdifference; current andsamequarterprioryear derivationinputscutoff individually; nofill0','source_identities':a.sources,'schema_ref':'source-schema.json','credit_semantics':'Sum of separately reported accounts_receiv, notes_receiv, receiv_financing is a broader accounting-claim proxy; no claim of same cash risk or certified net factoring cash; no nulls filled zero','rd_semantics':'research spending is expense, not directly observed investment cash; next-year operatingprofit response not causal payoff certificate','new_economic_rules_generated':False})
