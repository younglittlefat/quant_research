"""Read restored warm evidence with the isolated wheel and no shared cache present."""
import argparse
from pathlib import Path
import sys

p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--package',type=Path,required=True)
p.add_argument('--dependencies',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
if not sys.flags.no_site:raise RuntimeError('python -S required')
sys.path.insert(0,str(a.dependencies.resolve()));sys.path.insert(0,str(a.package.resolve()))
import pandas as pd
import quant_research
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
assert Path(quant_research.__file__).is_relative_to(a.package.resolve())
assert not (a.root/'artifacts/optimization-v1/shared-cache').exists()
warm=RunStore(a.root/'artifacts/optimization-v1/warm/accounts')
old=RunStore(a.root/'artifacts/runs/fsta-round02/_accounts')
measurement=read_json(a.root/'artifacts/optimization-v1/warm/measurement.json')
original=read_json(a.root/'artifacts/runs/fsta-round02/financial_sector_tactical_allocation/items/FSTA02-06/result.json')
count=0
for role,ref in measurement['accounts'].items():
    actual,_=warm.load_account(ref['account_id'],ref['identity'],required=True)
    baseline=original['accounts'][role];expected,_=old.load_account(baseline['account_id'],baseline['identity'],required=True)
    for name,frame in actual.items():
        pd.testing.assert_frame_equal(frame,expected[name],check_exact=True);count+=1
write_json(a.output,{'status':'passed','tables_exact':count,'roles':len(measurement['accounts']),
    'shared_cache_present':False,'wheel_sha256':file_hash(a.root/'dist/quant_research-0.4.0-py3-none-any.whl'),
    'scope':'Actual restored warm-run evidence is independently readable and exact without shared-cache directory'})
print(count,'restored tables exact without shared cache',flush=True)
