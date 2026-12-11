from bootstrap import ROOT,RUN,OUT,old
from pathlib import Path
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
import json
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
print('native arrays',list(a.market.arrays),flush=True)
q=a.context.snapshot('stocks').table('quotes');print('raw quote cols',list(q.columns),flush=True)
references=[]
for rel in ['reports/research-810cc2b08fa9420cae4ecaa419e3599f/candidates/FIRE50-01/review.md','reports/research-6a8af21c271b45098b41b302273f4b2f/candidates/FIRE69-03/review.md','reports/research-c5ede6d6e26342ce89d883fe4368189f/candidates/FIRE68-04/review.md']:
    p=ROOT/rel;sha=file_hash(p);s=CentralStore();origin=s.object_path(sha)
    assert file_hash(origin)==sha
    restored=OUT/'history-readback'/p.name.replace('.md','-'+p.parent.name+'.md');restored.parent.mkdir(parents=True,exist_ok=True)
    restored.write_bytes(origin.read_bytes());assert file_hash(restored)==sha
    print('NAS verified',rel,sha,flush=True);print(Path(restored).read_text(encoding='utf8'),flush=True);references.append({'path':str(p),'sha256':sha,'readback':str(restored)})
write_json(OUT/'history-originals.json',{'references':references,'native_arrays':list(a.market.arrays),'quote_cols':list(q.columns)})
