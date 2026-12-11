"""Register the post-closeout README role correction and independent readback."""
from pathlib import Path
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,load_session
from quant_research.continuity.contracts import verify_ref
from study import ROOT,RUN,OUT,REPORT,ledger

def main():
    l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
    old=REPORT/'README.md';copy=REPORT/'README.before-addendum-v2.md'
    add=REPORT/'README.addendum-v2.md';close=REPORT/'receipts/closeout.json'
    archive=REPORT/'receipts/archive.json';log=ROOT/'artifacts/fire68-session/finalize-archive-v1.log'
    assert file_hash(old)==file_hash(copy)
    assert file_hash(verify_ref(body['closeout_ref'],ROOT))==file_hash(close)
    old_archive=read_json(archive)
    report_readback=Path(old_archive['readbacks']['reports']['path'])
    assert file_hash(report_readback/'README.md')==file_hash(old)
    assert file_hash(report_readback/'README.before-addendum-v2.md')==file_hash(copy)
    assert file_hash(report_readback/'README.addendum-v2.md')==file_hash(add)
    objects=[l.store.stage_object(p) for p in (old,copy,add,log)]
    l.store.register_objects(objects)
    for o in objects: assert file_hash(l.store.resolve(o['sha256']))==o['sha256']
    bundle=l.store.freeze_tree(REPORT)
    manifest=read_json(l.store.resolve(bundle['sha256']))
    dest=ROOT/'artifacts/research-sessions'/(RUN+'-readback')/('reports-supplement-'+bundle['sha256'][:16])
    if not dest.exists(): l.store.restore_tree(bundle['sha256'],dest)
    assert all(file_hash(dest/p)==v['sha256'] for p,v in manifest['files'].items())
    receipt={'run_id':RUN,'scope':'Post-closeout README Base-role correction; original README and account/closeout evidence unchanged',
        'original_readme_ref':reference(old),'byte_preserved_original_ref':reference(copy),
        'addendum_ref':reference(add),'closeout_ref':body['closeout_ref'],
        'initial_archive_ref':reference(archive),'initial_reports_bundle':old_archive['bundles']['reports'],
        'archive_command_log_object':objects[-1],
        'post_closeout_objects':objects[:3],
        'reports_supplement_bundle':bundle,
        'reports_supplement_readback':{'path':str(dest),'files':len(manifest['files'])},
        'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/post-closeout-readme-correction',receipt)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/post-closeout-readme-correction')==(receipt,revision)
    receipt['mysql_revision']=revision
    path=REPORT/'receipts/post-closeout-supplement.json';write_json(path,receipt)
    o=l.store.stage_object(path);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256']
    print({'reports_readback_files':len(manifest['files']),'supplement_receipt_sha':o['sha256']},flush=True)

if __name__=='__main__':main()
