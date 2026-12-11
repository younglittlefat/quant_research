from sources import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,C,O,U,same=load(a);rows=[];parts=[]
for key in KEYS:
    for day in a.evaluation_sessions[::60]:
        p,z,st=eligible(f,day,ev,a,C,O,U,same,key)
        if key==KEYS[1]and not st['warmup']:st['conditional_event_count_minmax']=[int(z['events'].sum(0).min()),int(z['events'].sum(0).max())]if len(p)else[0,0]
        if key==KEYS[2]and not st['warmup']:
            for n in ['negative','positive']:st[n+'_count_minmax']=[int(z[n].sum(0).min()),int(z[n].sum(0).max())]if len(p)else[0,0]
        if key==KEYS[3]:
            base=old.prior._base_pool(f,day,ev)
            st['unfiltered_fields']={c:{'missing':int(base[c].isna().sum()),'zero':int(base[c].eq(0).sum()),'positive':int(base[c].gt(0).sum()),'negative':int(base[c].lt(0).sum())}for c in st['fields']}
        row={'key':key,'formation':str(day.date()),'pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'industry_labels':p.industry_name.value_counts().to_dict(),**st};rows.append(row);parts.append(p.assign(source_key=key))
    rs=[r for r in rows if r['key']==key];print(key,'pool',min(r['pool']for r in rs),max(r['pool']for r in rs),'capacity',min(r['industry_capacity']for r in rs),flush=True)
pd.concat(parts).to_parquet(OUT/'source-common-pool-v3.parquet',index=False)
write_json(OUT/'source-audit-v3.json',{'rows':rows,'source_ref':reference(OUT/'source-frame-v5.parquet'),'action_ref':reference(OUT/'source-actions-v1.parquet'),'goodwill_audit_ref':reference(OUT/'goodwill-source-audit-v1.json'),'sources_ref':reference(Path(__file__).with_name('sources.py')),'targets_generated':False,'rankings_generated':False,'returns_observed':False,'source_calls':0,'sourcecoverage_notfills_power_orindependent_events':True,'v1_corrections':'cashmaturitycandidate withdrawn duplicateF65-03;01 actuallycashactions notmissingarrayfallbackzero;fullallformationpoolreevaluated v1retained'})
print('market array keys',list(a.market.arrays),flush=True)

