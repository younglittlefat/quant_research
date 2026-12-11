"""Register post-closeout process correction without rewriting frozen closeout."""
from pathlib import Path
from quant_research.adapters.storage import file_hash, write_json
from study import ROOT, RUN, REPORT, ledger

p=REPORT/'process-review.md'
obj=ledger().store.stage_object(p)
store=ledger().store
store.register_objects([obj])
readback=store.resolve(obj['sha256'])
assert file_hash(p)==obj['sha256']==file_hash(readback)
write_json(REPORT/'receipts/process-review-archive.json',
           {'run_id':RUN,'original_path':str(p),'sha256':obj['sha256'],
            'nas_readback_path':str(readback),'nas_sha256_verified':True,
            'sequence':'appended after immutable successful closeout; included in final report tree bundle'})
print(obj['sha256'])
