"""Run with python -S: only an extracted wheel and explicit dependency directory.

This deliberately disables editable-install .pth processing and leaves the old
checkout and current src tree outside Python's import path.
"""
from pathlib import Path
import sys,zipfile,time,json,hashlib,argparse

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--evidence-root',type=Path,default=root)
parser.add_argument('--output',type=Path,default=root/'artifacts/verification/independent_replay.json')
args=parser.parse_args()
evidence_root=args.evidence_root.resolve()
wheel=evidence_root/'dist/quant_research-0.1.0-py3-none-any.whl'
package=root/'artifacts/verification/standalone_package'
package.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(wheel) as z:z.extractall(package)
sys.path.insert(0,str(root/'.venv/Lib/site-packages'))
sys.path.insert(0,str(package))

import pandas as pd
import numpy as np
import quant_research
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.runner import frame_identity

assert Path(quant_research.__file__).is_relative_to(package)
assert not any(Path(x).as_posix().lower().endswith('quant-research/src') or Path(x).as_posix().lower().endswith('git/backtesting') for x in sys.path if x)
context=Context(evidence_root/'artifacts/snapshots-v2');run=evidence_root/'artifacts/runs/initial-v2';cache=RunStore(run/'_accounts')
results=[]
for lane,item in [('adaptive_etf_rotation','A196-01'),('trend_following','T42-01'),('bank_fire_cashflow','F40-01'),('equity_market_neutral','E53-01'),('equity_market_neutral','E53-08')]:
    r=read_json(run/lane/'items'/item/'result.json');ref=r['accounts']['candidate']
    plan=read_json(run/lane/'plan.json')
    for filename,sha in plan['code_files'].items():assert file_hash(package/'quant_research'/filename)==sha
    begin=time.perf_counter();adapter=REGISTRY[lane](lane,context);prepare_seconds=time.perf_counter()-begin
    targets,details=adapter.targets(adapter.keys[int(item.split('-')[-1])-1],1)
    assert frame_identity(targets)==ref['identity']['targets']
    assert adapter.sources==ref['identity']['sources']
    begin=time.perf_counter()
    tables,audit=adapter.replay(targets,details,cost=1.,delay=1,withdrawal=False,account_id=ref['account_id'])
    replay_seconds=time.perf_counter()-begin
    begin=time.perf_counter();old,_=cache.load_account(ref['account_id'],ref['identity']);readback_seconds=time.perf_counter()-begin
    checked=[];max_error=0.
    for name,b in old.items():
        a=tables[name]
        sort=[c for c in ['trade_date','formation_date','formation','ts_code','event_id','phase','acquired'] if c in a]
        if sort:a=a.sort_values(sort,kind='stable').reset_index(drop=True);b=b.sort_values(sort,kind='stable').reset_index(drop=True)
        pd.testing.assert_frame_equal(a,b,check_dtype=True,check_exact=False,atol=1e-8,rtol=1e-12)
        for c in a.select_dtypes(include='number'):
            delta=np.abs(a[c].to_numpy(float)-b[c].to_numpy(float))
            if np.isfinite(delta).any():max_error=max(max_error,float(np.nanmax(delta)))
        checked.append({'table':name,'rows':len(a)})
    results.append({'lane':lane,'item':item,'status':'passed','evidence_root':str(evidence_root),'package_import':str(quant_research.__file__),'wheel_sha256':file_hash(wheel),
                    'source_and_target_identity':'exact','tables':checked,'maximum_numeric_difference':max_error,'tolerance_cny':1e-8,
                    'prepare_seconds':prepare_seconds,'native_replay_and_audit_seconds':replay_seconds,'verified_readback_seconds':readback_seconds,
                    'speedup_on_repeated_account':replay_seconds/readback_seconds,'scope':'same frozen candidate, same machine/environment; no old-system speedup claim'})
    write_json(args.output,results)
    print(item,'independent wheel replay passed','max error',max_error,flush=True)
