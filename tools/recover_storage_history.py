"""Recover exact registered bytes from Git history; never substitute current text."""
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
import subprocess

from migrate_storage import OLD, REPORT, retarget
from quant_research.adapters.central import CentralStore, encoded, check
from quant_research.adapters.storage import read_json, write_json
from quant_research.core.experiment import canonical_hash


def run(plan_path, migration_path):
    store=CentralStore();plan=read_json(plan_path);migration=read_json(migration_path)
    check(canonical_hash({k:v for k,v in plan.items() if k!='sha256'})==plan['sha256'],'frozen recovery plan changed')
    check(migration['plan_sha256']==plan['sha256'],'migration receipt and recovery plan differ')
    copied=set(migration['objects_by_hash']);wanted=defaultdict(set);entries=[]
    for e in plan['entries']:
        if e['source_system']!='backtesting' or not e.get('path') or not e.get('sha256') or e['sha256'] in copied:continue
        path=Path(e['path']).resolve()
        if path.is_relative_to(OLD.resolve()):
            wanted[path.relative_to(OLD.resolve()).as_posix()].add(e['sha256']);entries.append(e)
    recovered={};provenance=[]
    scratch=plan_path.parent/'git-recovery';scratch.mkdir(exist_ok=True)
    for path,digests in wanted.items():
        history=subprocess.run(['git','log','--all','--format=%H','--max-count=200','--',path],cwd=OLD,capture_output=True,check=True).stdout.decode().splitlines()
        for commit in history:
            output=subprocess.run(['git','show',commit+':'+path],cwd=OLD,capture_output=True)
            if output.returncode:continue
            digest=hashlib.sha256(output.stdout).hexdigest()
            if digest not in digests or digest in recovered:continue
            target=scratch/digest;target.write_bytes(output.stdout)
            obj=store.stage_object(target,digest);store.register_objects([obj]);recovered[digest]=obj
            provenance.append({'path':path,'commit':commit,'sha256':digest,'uri':obj['uri']})
        print(encoded({'path':path,'recovered':len(recovered)}),flush=True)
    changed=retarget(store,entries,recovered)
    receipt={'recovered_objects':len(recovered),'changed_legacy_references':changed,'provenance':provenance,
             'limit':'At most 200 path-specific Git revisions; no reformatting or inferred replacement bytes.'}
    write_json(REPORT/'git-recovery.json',receipt)
    return receipt


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--migration',type=Path,required=True)
    args=p.parse_args();print(encoded(run(args.plan,args.migration)),flush=True)
