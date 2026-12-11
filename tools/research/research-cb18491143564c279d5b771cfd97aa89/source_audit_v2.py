from sources_v2 import *
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import write_json,file_hash
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same,balance=load(a)
rows=[]
for day in a.evaluation_sessions[::60]:
    row={'formation':str(day.date())}
    for k in KEYS:
        p,features,state=eligible(f,day,ev,a,cash,same,balance,k)
        capacity=int(p.groupby('industry').size().clip(upper=2).sum())
        assert len(p)>=40 and capacity>=10,(day,k,len(p),capacity)
        row[k]={'common_pool':len(p),'industry_capacity2':capacity,**state}
        if k==KEYS[2] and not state['warmup']:row[k]['negative_margin_sessions_min']=int(features['margin_negative'].sum(0).min())
    rows.append(row);print(row,flush=True)
write_json(OUT/'source-audit-v2.json',{'run_id':RUN,'rows':rows,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'source_identities':a.sources,'units':{'financial':'CNY; exact upstream fin/p_cash immutable annual source','amount':'native quotes amount thousandCNY times1000, CNY','margin':'raw rzye CNY; normalized adjacent ratios only, no amount rescaling','prices':'unadjusted native open/close; both current/prior suspensions and exaction returns excluded','lots':'100share; legal source prefilter close*100<=43000,10stocks nominal50000each; native14slots preserved'},'timing':'Each annual current/prior input visible at maxann/fann+nextsession; 550day annual expiry. Margin uses previous native session at formation close because T source published T+1 morning; first-vintage certifiedPIT not established. 120 actual sessions,90valid60adjacent and15pressure/negativegapdays as applicable; sources not event/power counts.','source_rules_ref':{'path':str(Path(__file__).with_name('sources_v2.py')),'sha256':file_hash(Path(__file__).with_name('sources_v2.py'))},'required_keys':list(KEYS)})
print('Source common pools and exact input windows passed; no ranking/targets/returns',flush=True)
