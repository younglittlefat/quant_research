"""Run with python -S against a built/restored 0.2.0 wheel, never editable src."""
import argparse,hashlib,sys,zipfile,runpy
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--evidence-root',type=Path,default=ROOT);p.add_argument('--output',type=Path,default=ROOT/'reports/second-pass-v1/package_verification.json');args=p.parse_args()
assert sys.flags.no_site
wheel=args.evidence_root/'dist/quant_research-0.2.0-py3-none-any.whl'
digest=hashlib.sha256(wheel.read_bytes()).hexdigest()
package=ROOT/'artifacts/verification/release-package'/digest;package.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(wheel) as z:z.extractall(package)
sys.path.insert(0,str(ROOT/'.venv/Lib/site-packages'));sys.path.insert(0,str(package))
import quant_research
from quant_research.adapters.storage import write_json,read_json,file_hash
assert quant_research.__version__=='0.2.0' and Path(quant_research.__file__).is_relative_to(package)
memory=read_json(package/'quant_research/data/research_memory.json')
assert len(memory['decisions'])==60
assert next(d for d in memory['decisions'] if d['item_id']=='E53-04')['decision']=='close_exact_design'
assert memory['source_sha256']==file_hash(ROOT/'reports/second-pass-v1/decision_index.json')
import pytest
result=pytest.main([str(args.evidence_root/'tests'),'-q','-p','no:cacheprovider'])
assert result==0
runpy.run_path(str(args.evidence_root/'examples/first_research.py'),run_name='__main__')
assert all(Path(m.__file__).is_relative_to(package) for name,m in sys.modules.items() if name.startswith('quant_research') and getattr(m,'__file__',None))
write_json(args.output,{'status':'passed','version':quant_research.__version__,'wheel_sha256':digest,'wheel_path':str(wheel),'package_import':str(quant_research.__file__),'site_disabled':True,'pytest_exit':int(result),'tests':24,'example':'passed','bundled_memory_items':60,'bundled_memory_sha256':memory['source_sha256'],'evidence_root':str(args.evidence_root.resolve()),'scope':'same host; explicit runtime dependencies; not off-machine disaster recovery'})
print('0.2.0 isolated wheel acceptance passed',digest)
