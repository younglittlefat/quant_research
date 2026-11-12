"""Sequential, fresh-process ABBA controller with process-tree RSS sampling."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
from datetime import datetime, timezone


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--workspace-a',type=Path,required=True);p.add_argument('--workspace-b',type=Path,required=True)
    p.add_argument('--prefix',default='');p.add_argument('--fixture-b',default='fixture-B-01')
    p.add_argument('--mode',choices=['collect','components'],required=True);p.add_argument('--blocks',type=int,default=3);a=p.parse_args()
    base=os.environ.copy();base.update(PYTHONDONTWRITEBYTECODE='1',PYTHONHASHSEED='20261020',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1')
    for component in (['collect'] if a.mode=='collect' else ['source','market']):
        for block in range(a.blocks):
            for order,arm in enumerate('ABBA'):
                label=f'{a.prefix}{component}-{block+1}-{order+1}-{arm}'
                out=a.root/(label+'.json');assert not out.exists()
                workspace=a.workspace_a if arm=='A' else a.workspace_b
                env={**base,'PYTHONPATH':str(workspace/'src')}
                if component=='collect':
                    cmd=[os.sys.executable,'-B',str(a.root/'collection_readonly.py'),'--workspace',str(workspace),'--fixture',str(a.root/('fixture-A-01' if arm=='A' else a.fixture_b)),'--output',str(out)]
                else:
                    cmd=[os.sys.executable,'-B',str(a.root/'collection_performance.py'),'--workspace',str(workspace),'--root',str(a.root),'--component',component,'--output',str(out)]
                    if arm=='B':cmd+=['--reuse']
                started_at=datetime.now(timezone.utc).isoformat();start=time.perf_counter();peak=0;samples=0
                with (a.root/(label+'.stdout.log')).open('w',encoding='utf-8') as stdout,(a.root/(label+'.stderr.log')).open('w',encoding='utf-8') as stderr:
                    child=subprocess.run(cmd,cwd=workspace,env=env,stdout=stdout,stderr=stderr,creationflags=subprocess.CREATE_NO_WINDOW)
                if out.exists():
                    measured=json.loads(out.read_bytes())
                    peak=max(measured['process_tree']['peak_process_tree_rss_bytes'],measured['memory']['peak_working_set'])
                    samples=measured['process_tree']['memory_samples']
                observation={'started_at':started_at,'finished_at':datetime.now(timezone.utc).isoformat(),'label':label,'command':cmd,'exit_code':child.returncode,'launch_wall_seconds':time.perf_counter()-start,'sampled_process_tree_peak_rss':peak,'sampling_seconds':.2,'samples':samples,'rss_limit_bytes':4<<30}
                (a.root/(label+'.launch.json')).write_text(json.dumps(observation,indent=2),encoding='utf-8')
                print(json.dumps(observation),flush=True)
                if child.returncode or peak>4<<30:raise RuntimeError('AB stopped at '+label)

if __name__=='__main__':main()
