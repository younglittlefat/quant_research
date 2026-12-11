from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
import argparse
p=argparse.ArgumentParser();p.add_argument('--receipt',required=True);p.add_argument('--human',required=True);x=p.parse_args();l=ledger();src=Path(x.receipt);human=Path(x.human)
r=read_json(src);assert r['run_id']==RUN and r['status']=='passed'and r['NAS_readback']
refs=[]
for origin,dest in [(src,REPORT/'receipts/parent-final-review.json'),(human,REPORT/'parent-final-economic-review.md')]:
 sha=file_hash(origin);raw=l.store.resolve(sha);assert file_hash(raw)==sha;assert not dest.exists();dest.write_bytes(raw.read_bytes());refs.append({'original_ref':reference(origin),'preserved_ref':reference(dest)})
write_json(REPORT/'receipts/parent-final-feedback.json',{'run_id':RUN,'status':'passed','refs':refs,'scope':'Explicit parent final original-book/human acceptance; no parent backtest. GO for actual stage closure/native closeout/readback/original timing/stable seal/commit and stop writing. Exact original human bytes retain source-path context.'})
print('FIRE78 parentfinal SHA received',refs,flush=True)
