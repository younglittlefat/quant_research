"""Bind explicit parent first-account approval; run exactly next frozen item."""
from common import *
from quant_research.adapters.storage import file_hash,read_json,write_json
from quant_research.continuity.session import reference,stage_session
import study,argparse
p=argparse.ArgumentParser();p.add_argument('--approval-receipt',required=True);p.add_argument('--item',choices=['FIRE78-02','FIRE78-03','FIRE78-04','FIRE78-05'],required=True);x=p.parse_args()
l=ledger();src=Path(x.approval_receipt);sha=file_hash(src);raw=l.store.resolve(sha);assert file_hash(raw)==sha
dest=REPORT/'receipts/parent-first-economic-check.json'
if dest.exists():assert file_hash(dest)==sha
else:dest.write_bytes(raw.read_bytes())
assert read_json(dest)['status']=='passed'
ap=REPORT/'first-economic-approval.json'
if not ap.exists():write_json(ap,{'approved_before_remaining_returns':True,'parent_ref':reference(dest),'scope':'Complete remaining four frozen mechanisms serially; all existing accounts reviewed; final parent human gate before closeout'})
first=REPORT/'receipts/first-comparison-stage.json'
end=REPORT/'receipts/first-comparison-stage-ended.json'
if not end.exists():write_json(end,stage_session(l,span_id=read_json(first)['span_id']))
wait=REPORT/'receipts/parent-first-wait-stage.json';waitend=REPORT/'receipts/parent-first-wait-stage-ended.json'
if wait.exists()and not waitend.exists():write_json(waitend,stage_session(l,span_id=read_json(wait)['span_id']))
span=stage_session(l,phase=x.item+'_comparison_and_review');write_json(REPORT/'receipts'/(x.item+'-stage.json'),span)
study.execute(x.item)
