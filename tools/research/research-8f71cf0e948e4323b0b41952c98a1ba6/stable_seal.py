"""Invoke with stdout outside sealedtrees and only after prior writers end."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import load_session,reference
from datetime import datetime,timezone
l=ledger();body,_,_=load_session(l);assert body['status']=='completed';assert read_json(REPORT/'receipts/archive.json')['roles_native_readback']==read_json(REPORT/'receipts/account-inventory.json')['role_paths']
bundles={};backs={};destroot=ROOT/'artifacts/research-sessions'/(RUN+'-final-readback')
for name,src in [('stable_stdout',OUT/'command-logs'),('reports',REPORT),('code',ROOT/'tools/research'/RUN),('efficiency',OUT/'efficiency-final')]:
    b=l.store.freeze_tree(src);m=read_json(l.store.resolve(b['sha256']));dst=destroot/(name+'-'+b['sha256'][:16]);
    if not dst.exists():l.store.restore_tree(b['sha256'],dst)
    assert all(file_hash(dst/p)==r['sha256'] for p,r in m['files'].items());bundles[name]=b;backs[name]={'path':str(dst),'files':len(m['files'])};print(name,len(m['files']),'final SHAreadbackpassed',flush=True)
proof={'run_id':RUN,'status':'completed','observed_at_utc':datetime.now(timezone.utc).isoformat(),'completion_ref':reference(REPORT/'completion.json'),'original_clock_ref':reference(REPORT/'receipts/final-timing.json'),'archive_ref':reference(REPORT/'receipts/archive.json'),'bundles':bundles,'independent_readbacks':backs,'completed_stdout':{'bundle':bundles['stable_stdout'],'readback':backs['stable_stdout'],'writer_state':'All prior session stdout writers ended before snapshot; this seal writer is outside sealedtrees.'},'method':'All prior stdout writers ended; seal stdout is outside sealedtrees. Completion/reports/code/actual clock final bytes restored and SHAchecked; seal receipt itself staged/registered/resolved independently.'}
rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal',proof);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal')==(proof,rev);proof['mysql_revision']=rev
p=REPORT/'receipts/stable-completion-archive.json';write_json(p,proof);o=l.store.stage_object(p);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256'];print('Stable completion seal registered/resolved',flush=True)
