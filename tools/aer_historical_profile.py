"""Profile audit of an already completed slow account; no new return replay."""
from pathlib import Path
import cProfile,pstats,time,json
from quant_research.adapters.storage import read_json,write_json,RunStore
from quant_research.core.experiment import canonical_hash
from aer_historical_cohorts_continue import pinned_prepare

ROOT=Path(__file__).resolve().parents[1]
def main():
    p=read_json(ROOT/'artifacts/aer-historical-cohorts-recovery-preparation-v1/protocol.json')
    s=next(r for r in p['specs'] if r['item']=='A196-02'); provider=s['providers']['information']
    run=RunStore(ROOT/'artifacts/aer-historical-cohorts-recovery-v1/run')
    matches=[]
    for path in (run.root/'accounts').glob('*/manifest.json'):
        m=read_json(path); i=m['identity']
        if i['computation_files']['provider']==canonical_hash(provider) and i['cost']==1 and i['delay']==1 and len(i['decision_dates'])==1222: matches.append(path)
    assert len(matches)==1
    tables,m=run.load_account(matches[0].parent.name,required=True)
    prepared=pinned_prepare(provider,{'lane':'adaptive_etf_rotation','window':p['full_window'],
        'execution':p['execution'],'constraints':s['parent_constraints']},ROOT)
    out=ROOT/'artifacts/aer-historical-cohorts-profile-v1'; out.mkdir(exist_ok=False)
    profiler=cProfile.Profile(); start=time.perf_counter(); profiler.enable()
    audit=prepared['adapter'].audit(tables,prepared['targets'],1.)
    profiler.disable(); seconds=time.perf_counter()-start; assert audit['status']=='passed'
    profiler.dump_stats(str(out/'audit.prof'))
    with (out/'audit.txt').open('w',encoding='utf-8') as f: pstats.Stats(profiler,stream=f).sort_stats('cumulative').print_stats(25)
    write_json(out/'audit.json',{'account_id':matches[0].parent.name,'audit_seconds':seconds,
        'rows':{k:len(v) for k,v in tables.items()},'scope':'Audit profiling only; no new account replay or strategy variation.'})
    print(json.dumps({'audit_seconds':seconds,'rows':{k:len(v) for k,v in tables.items()}}),flush=True)

if __name__=='__main__': main()
