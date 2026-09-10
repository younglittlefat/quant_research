"""Copy verified cold-run accounts into the opt-in cache; measure publication separately."""
from pathlib import Path
import time
from quant_research.adapters.storage import RunStore,read_json,write_json

ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'artifacts/optimization-v1/after-2'
destination=ROOT/'artifacts/optimization-v1/shared-cache'
if destination.exists():raise RuntimeError('Seed cache must be absent')
measurement=read_json(source/'measurement.json')
old=RunStore(source/'accounts');new=RunStore(destination)
start=time.perf_counter();seen=set()
for ref in measurement['accounts'].values():
    if ref['account_id'] in seen:continue
    new.copy_account_from(old,ref['account_id'],ref['identity']);seen.add(ref['account_id'])
write_json(ROOT/'reports/optimization-v1/cache_seed.json',{'accounts':len(seen),'elapsed_seconds':time.perf_counter()-start,
    'scope':'publication only; no computation hidden in the warm timing; cold computation is after-2'})
print(len(seen),'verified accounts copied',flush=True)
