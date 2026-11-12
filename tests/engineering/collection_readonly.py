"""Readonly public collect from a frozen engineering task projection.

The original account and result references remain authoritative. This adapter
implements only reading one frozen task and cannot write a central stream.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import time


class FrozenStore:
    def __init__(self, path, archive_root):
        from quant_research.adapters.storage import read_json
        self.body=read_json(path);self.archive_root=archive_root
    def get(self, kind, key):
        assert kind=='research_session' and key==self.body['lane']+'/'+self.body['run_id']
        return deepcopy(self.body),None


def main():
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True);p.add_argument('--fixture',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--components',default='source,market');p.add_argument('--targets-output',type=Path);a=p.parse_args()
    from quant_research.adapters import placement,storage
    from quant_research.continuity.session import verify_workspace_runtime
    from quant_research_signal_runtime.release import verify_release,runtime_paths
    from quant_research_signal_runtime.workflow import collect_batch
    from types import SimpleNamespace
    from contextlib import nullcontext
    placement_record=placement.apply();verify_workspace_runtime(a.workspace)
    verify_release(storage.read_json(a.fixture/'source-release.json'),a.workspace,required_paths=runtime_paths(a.workspace))
    ledger=SimpleNamespace(workspace=a.workspace,central_lane='bank_fire_cashflow',store=FrozenStore(a.fixture/'task.json',a.fixture.parents[3]))
    import sys
    from quant_research.runner import frame_identity
    targets=[]
    def capture(frame,event,value):
        if (event=='return' and frame.f_code.co_name=='prepare'
            and frame.f_code.co_filename.replace('\\','/').endswith('/continuity/execution.py')
            and isinstance(value,dict) and 'targets' in value):
            frame_value=value['targets'];request=frame.f_locals['request']
            row={'role':frame.f_locals.get('role'),'window':request['window'],
                 'targets':frame_identity(frame_value),'columns':list(frame_value.columns),
                 'dtypes':[str(d) for d in frame_value.dtypes],
                 'sessions':storage.json_value(value['sessions'])}
            if 'receipt' in value['details']:row['receipt']=frame_identity(value['details']['receipt'])
            targets.append(row)
    if a.targets_output:sys.setprofile(capture)
    start=time.perf_counter();cpu=time.process_time()
    scope=storage.collection_reuse(components=tuple(filter(None,a.components.split(',')))) if hasattr(storage,'collection_reuse') else nullcontext({})
    from quant_research_signal_runtime.observation import observe_process
    with observe_process() as observed, scope as caches:
        result=collect_batch(ledger,run_id='research-selected-history-fire-20261112',output=a.output.with_suffix('.collection.json'),item_ids=['FIRE65-01'])
        counters={k:{'hits':v.hits,'misses':v.misses,'resident_bytes':v.bytes,'limit':v.limit} for k,v in caches.items()}
    if a.targets_output:
        sys.setprofile(None)
        storage.write_json(a.targets_output,{'rows':targets,'scope':'correctness trace only; excluded from AB timing'})
    observation={'timing_eligible':not bool(a.targets_output),'process_tree':observed,'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,'memory':placement.process_memory(os.getpid()),'placement':placement_record,'result':result,'cache':counters,'components':a.components,'central_writes':0,'account_replays':0,'fixture':str(a.fixture)}
    storage.write_json(a.output,observation);print(json.dumps(observation),flush=True)

if __name__=='__main__':main()
