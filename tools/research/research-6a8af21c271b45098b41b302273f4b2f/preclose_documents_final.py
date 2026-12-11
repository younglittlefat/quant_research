"""Archive the current economic documents/code without claiming overall closeout."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash
from study import ROOT,RUN,OUT,REPORT,ledger
l=ledger();destination=OUT.with_name(RUN+'-preclose-readback');bundles={};backs={}
for name,source in (('reports-after-association',REPORT),('code-after-association',ROOT/'tools/research'/RUN)):
    bundle=l.store.freeze_tree(source);manifest=read_json(l.store.resolve(bundle['sha256']));dst=destination/(name+'-'+bundle['sha256'][:16])
    if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
    assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
    bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])};print(name,'SHA readback passed',flush=True)
proof={'run_id':RUN,'status':'economic_docs_verified_after_native_association_and_ready','bundles':bundles,'readbacks':backs,'scope':'This saved revision only;native item association and actual overall ready passed;closeout still pending.'}
write_json(REPORT/'receipts/preclose-documents-readback-final.json',proof);obj=l.store.stage_object(REPORT/'receipts/preclose-documents-readback-final.json');l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
print('Economic report/code preclose independent readback passed',flush=True)
