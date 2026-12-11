"""Supplement closed FIRE68 with final code/log/report trees and readbacks."""
from pathlib import Path
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import load_session,reference
from study import ROOT,RUN,OUT,REPORT,ledger

def main():
    l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
    assert read_json(REPORT/'receipts/archive.json')['status']=='completed'
    assert (REPORT/'receipts/post-closeout-supplement.json').exists()
    locations={'code':ROOT/'tools/research'/RUN,
               'logs':OUT/'command-logs',
               'reports':REPORT}
    bundles={};backs={}
    root=ROOT/'artifacts/research-sessions'/(RUN+'-readback')
    for name,src in locations.items():
        bundle=l.store.freeze_tree(src);manifest=read_json(l.store.resolve(bundle['sha256']))
        dest=root/(name+'-final-'+bundle['sha256'][:16])
        if not dest.exists():l.store.restore_tree(bundle['sha256'],dest)
        assert all(file_hash(dest/p)==v['sha256'] for p,v in manifest['files'].items())
        bundles[name]=bundle;backs[name]={'path':str(dest),'files':len(manifest['files'])}
        print(name,len(manifest['files']),'SHA readback passed',flush=True)
    receipt={'run_id':RUN,'scope':'Post-closeout final code, command logs, and reports including README role correction and supplement receipt; no research_session mutation',
             'original_archive_ref':reference(REPORT/'receipts/archive.json'),
             'readme_role_correction_ref':reference(REPORT/'receipts/post-closeout-supplement.json'),
             'bundles':bundles,'readbacks':backs,
             'observed_at_utc':datetime.now(timezone.utc).isoformat()}
    revision=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/final-artifacts',receipt)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/final-artifacts')==(receipt,revision)
    receipt['mysql_revision']=revision
    path=REPORT/'receipts/final-artifacts.json';write_json(path,receipt)
    obj=l.store.stage_object(path);l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
    print('final-artifacts receipt SHA readback passed',flush=True)

if __name__=='__main__':main()
