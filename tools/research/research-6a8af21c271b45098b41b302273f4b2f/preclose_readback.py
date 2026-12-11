"""Archive and independently read back all completed native books before closeout."""
from pathlib import Path
from quant_research.adapters.storage import read_json,write_json,file_hash,RunStore
from study import ROOT,RUN,OUT,REPORT,ledger

l=ledger();dest=OUT.with_name(RUN+'-preclose-readback');bundles={};backs={};rows=[];unique=set();physical=0
for name in ('campaign','campaign-v2'):
    bundle=l.store.freeze_tree(OUT/name);dst=dest/(name+'-'+bundle['sha256'][:16])
    manifest=read_json(l.store.resolve(bundle['sha256']))
    if not dst.exists():l.store.restore_tree(bundle['sha256'],dst)
    assert all(file_hash(dst/k)==v['sha256'] for k,v in manifest['files'].items())
    bundles[name]=bundle;backs[name]={'path':str(dst),'files':len(manifest['files'])}
    cache=RunStore(dst/'_accounts')
    for mp in (dst/'_accounts/accounts').glob('*/manifest.json'):
        m=read_json(mp);cache.load_account(mp.parent.name,m['identity'],required=True);physical+=1;unique.add(mp.parent.name)
    for p in (dst/'bank_fire_cashflow/items').glob('*/result.json'):
        r=read_json(p)
        for role,ref in {**r['accounts'],**r['base_accounts']}.items():
            cache.load_account(ref['account_id'],ref['identity'],required=True);rows.append({'item':p.parent.name,'role':role,'account_id':ref['account_id']})
    print(name,'NAS hash/native readback passed',flush=True)
assert len(rows)==130 and physical==110 and len(unique)==100
proof={'run_id':RUN,'native_role_paths':130,'physical_campaign_manifests':physical,'unique_campaign_accounts':len(unique),'source_scope':'completed native account inventories only;original incomplete zero-account planned items preserved;central ready/closeout independently required','new_accounts':0,'bundles':bundles,'readbacks':backs,'roles':rows}
write_json(REPORT/'receipts/preclose-native-readback.json',proof)
rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/preclose-native-readback',proof)
assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/preclose-native-readback')==(proof,rev)
obj=l.store.stage_object(REPORT/'receipts/preclose-native-readback.json');l.store.register_objects([obj]);assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
print('Preclose130 roles/110 manifests/100 unique NAS independent readback passed',flush=True)
