"""Real readonly component probes of the frozen FIRE65 collect workload.

Run each arm in a fresh process with its own PYTHONPATH; this driver does not
alter source identity, validation functions or the input evidence.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);p.add_argument('--root',type=Path,required=True)
    p.add_argument('--component',choices=['source','market','account'],required=True);p.add_argument('--reuse',action='store_true');p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    from quant_research.adapters import placement, storage
    from quant_research.adapters.market_inputs import load_fire_market
    from quant_research_signal_runtime.release import runtime_paths
    from quant_research.runner import frame_identity
    from quant_research.core.experiment import canonical_hash
    assert Path(storage.__file__).resolve().is_relative_to(a.workspace.resolve()/'src')
    placement_record=placement.apply()
    body=storage.read_json(a.root/'task-frozen.json')
    specs=[s for s in body['comparisons'] if s.get('item_id')=='FIRE65-01']
    assert len(specs)==4
    request=storage.read_json(Path(specs[0]['plan_ref']['path']).parent.parent/'request.json')
    packet=storage.read_json(request['providers']['candidate']['config']['packet_ref']['path'])
    result={'component':a.component,'reuse':a.reuse,'workspace':str(a.workspace),'placement':placement_record,'outputs':[]}
    result['commit']=subprocess.check_output(['git','-C',str(a.workspace),'rev-parse','HEAD']).decode().strip()
    before=time.perf_counter();cpu=time.process_time()
    scope=storage.collection_reuse(components=(a.component,)) if a.reuse else nullcontext({})
    from quant_research_signal_runtime.observation import observe_process
    with observe_process() as observed, scope as caches:
        if a.component=='source':
            for _ in range(25):
                paths=runtime_paths(a.workspace)
                result['outputs'].append(sorted(str(x.relative_to(a.workspace)) for x in paths))
        elif a.component=='market':
            for cohort in packet['cohorts'].values():
                for _ in range(6):
                    snapshot=storage.Snapshot(Path(cohort['snapshot_root'])/'fire')
                    market=load_fire_market(snapshot)
                    result['outputs'].append({'snapshot':snapshot.identity,'arrays':{k:sha256(v.tobytes()).hexdigest() for k,v in market.arrays.items()},'metadata':canonical_hash(storage.json_value({k:getattr(market,k) for k in ('calendar','codes','stocks','actions','action_issues','suspensions','delisted','pauses')}))})
        else:
            from quant_research_signal_runtime.reporting import saved_books
            for spec in specs:
                refs, books = saved_books(spec, a.workspace)
                for role, book in books.items():
                    ref=refs[role]
                    result['outputs'].append({'account_id':ref['account_id'],'ref':ref,'tables':{k:{'values_and_index':frame_identity(v),'dtypes':[str(d) for d in v.dtypes],'index_dtype':str(v.index.dtype),'index_names':list(v.index.names),'shape':v.shape} for k,v in book.items()}})
        result['cache']={k:{'hits':v.hits,'misses':v.misses,'resident_bytes':v.bytes,'limit':v.limit} for k,v in caches.items()}
    result.update(process_tree=observed,wall_seconds=time.perf_counter()-before,cpu_seconds=time.process_time()-cpu,memory=placement.process_memory(os.getpid()))
    storage.write_json(a.output,result)
    print(json.dumps({k:v for k,v in result.items() if k!='outputs'}),flush=True)

if __name__=='__main__':main()
