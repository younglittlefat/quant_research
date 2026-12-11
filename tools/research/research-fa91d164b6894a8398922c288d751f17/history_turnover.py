from common import *
import pandas as pd,json,shutil
from quant_research.adapters.central import CentralStore
b=pd.read_parquet(ART/'actual-base-targets.parquet');d=b[['510300.SH','510500.SH','512100.SH','510880.SH','515000.SH']].sum(axis=1);print('DOM_BUDGET',int(d.eq(0).sum()),float(d.min()),float(d.max()),d.index[d.eq(0)].astype(str).tolist()[:8])
store=CentralStore();names=['reports/research-6fdba4fd797246c2a72373ec53b48b36/candidates/AER240-02/plan.md']
found=list((ROOT/'reports').glob('*/candidates/AER240-02/plan*.md'));print('240',list(map(str,found)))
if found:
 p=found[0];dst=ART/'history-originals'/p.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(store.resolve(file_hash(p)),dst);assert file_hash(dst)==file_hash(p);write_json(ART/'history-turnover-v3.json',{'original_ref':ref(p),'nas_ref':ref(dst),'previous_ref':ref(ART/'history-readback-v2.json')});print(p.read_text(encoding='utf8'))
