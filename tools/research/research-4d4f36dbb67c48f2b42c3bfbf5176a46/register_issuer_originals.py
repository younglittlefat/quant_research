from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from datetime import datetime,timezone
l=ledger();idx=read_json(OUT/'company-action-originals/index.json');objects=[]
for row in idx['originals']:
    ref=row['original_ref'];p=Path(ref['path']);assert file_hash(p)==ref['sha256'];obj=l.store.stage_object(p);assert obj['sha256']==ref['sha256'];objects.append(obj)
l.store.register_objects(objects)
receipt=[]
for obj in objects:
    rp=l.store.resolve(obj['sha256']);assert file_hash(rp)==obj['sha256'];receipt.append({'object':obj,'resolved_path':str(rp),'resolved_sha256':file_hash(rp)})
p=REPORT/'receipts/issuer-originals-archive.json';proof={'at_utc':datetime.now(timezone.utc).isoformat(),'four_originals_registered_and_resolved':len(receipt)==4,'index_ref':reference(OUT/'company-action-originals/index.json'),'originals':receipt,'scope':'Explicit NAS objects registration and resolve proof, not stage-only. Body-date correction and issuer rights limits in 04/05 human reviews. No account changes.'};write_json(p,proof)
obj=l.store.stage_object(p);l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
print('4 actual issuer PDF objects explicitly NAS registered/resolved; receipt registered/resolved',flush=True)
