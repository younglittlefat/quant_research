"""Use python -S to replay restored FSTA inputs with the release wheel."""
import argparse
import hashlib
from pathlib import Path
import sys
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--evidence-root',type=Path,default=ROOT)
p.add_argument('--dependencies',type=Path,default=ROOT/'.venv/Lib/site-packages')
p.add_argument('--output',type=Path,default=ROOT/'reports/fsta-round02/package_verification.json')
a=p.parse_args()
if not sys.flags.no_site:raise RuntimeError('python -S is required')
wheel=a.evidence_root/'dist/quant_research-0.3.0-py3-none-any.whl'
digest=hashlib.sha256(wheel.read_bytes()).hexdigest()
package=ROOT/'artifacts/verification/fsta-package'/digest
package.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(wheel) as archive:archive.extractall(package)
sys.path.insert(0,str(a.dependencies.resolve()));sys.path.insert(0,str(package.resolve()))
import pandas as pd
import quant_research
from quant_research.adapters.storage import read_json,write_json,RunStore,file_hash
from quant_research.lanes.adapters import Context,REGISTRY
from quant_research.lanes.fsta_definitions import LANE
from quant_research.runner import frame_identity

assert quant_research.__version__=='0.3.0'
assert Path(quant_research.__file__).is_relative_to(package)
memory=read_json(package/'quant_research/data/research_memory.json')
assert len(memory['decisions'])==75
assert memory['source_sha256']==file_hash(a.evidence_root/'reports/latest.json')
for name,d in memory['decision_sources'].items():assert file_hash(a.evidence_root/name)==d
assert any(d['item_id']=='E53-04' and d['decision']=='close_exact_design' for d in memory['decisions'])
run=a.evidence_root/'artifacts/runs/fsta-round02'
plan=read_json(run/LANE/'plan.json')
for name,d in plan['code_files'].items():
    original=run/'runtime-source/quant_research'/name
    assert file_hash(original)==d
    current=package/'quant_research'/name
    if name=='__init__.py':
        assert current.read_text(encoding='utf-8')==original.read_text(encoding='utf-8').replace('__version__ = "0.2.0"','__version__ = "0.3.0"')
    else:assert file_hash(current)==d, name
adapter=REGISTRY[LANE](LANE,Context(a.evidence_root/'artifacts/snapshots-fsta-v4',initial_cash=100000000))
store=RunStore(run/'_accounts');checks=[]
for item,role,direction in [('FSTA02-01','control',0),('FSTA02-06','candidate',1)]:
    result=read_json(run/LANE/'items'/item/'result.json');ref=result['accounts'][role]
    targets,details=adapter.targets(adapter.keys[int(item[-2:])-1],direction)
    assert adapter.sources==ref['identity']['sources']
    assert frame_identity(targets)==ref['identity']['targets']
    start=time.perf_counter()
    tables,audit=adapter.replay(targets,details,cost=1.,delay=1,withdrawal=False,account_id=ref['account_id'])
    seconds=time.perf_counter()-start
    before,_=store.load_account(ref['account_id'],ref['identity'],required=True)
    for name,frame in tables.items():pd.testing.assert_frame_equal(frame,before[name],check_exact=True)
    checks.append({'item':item,'role':role,'tables':{name:len(frame) for name,frame in tables.items()},'all_values_exact':True,'seconds':seconds})
    print(item,role,'independent wheel replay exact',flush=True)
assert all(Path(m.__file__).is_relative_to(package) for n,m in sys.modules.items() if n.startswith('quant_research') and getattr(m,'__file__',None))
write_json(a.output,{'status':'passed','wheel_sha256':digest,'checks':checks,'bundled_decisions':75,'site_disabled':True,
    'source_code':'Every executed Python file archived and hash-checked; wheel differs only by __version__ 0.2.0 to 0.3.0, explicitly verified.',
    'package_import':str(quant_research.__file__),'evidence_root':str(a.evidence_root.resolve()),
    'scope':'Same-host independent extraction and explicit dependencies; not an off-machine or fully packaged runtime drill.'})
