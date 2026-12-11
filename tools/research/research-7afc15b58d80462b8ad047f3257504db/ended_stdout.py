"""Register already-ended archive/seal stdout, no current output recursion."""
from common import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,load_session
from datetime import datetime,timezone
l=ledger();body,_,_=load_session(l);assert body['status']=='completed';base=ROOT/'artifacts/research-sessions'/(RUN+'-delivery-stdout');paths=[base/'archive-ended.txt',base/'stable-seal-ended.txt'];assert all(p.exists() and p.stat().st_size for p in paths)
objs=[l.store.stage_object(p) for p in paths];l.store.register_objects(objs);resolved=[{'ref':reference(p),'resolved_path':str(l.store.resolve(o['sha256'])),'registered_object':o} for p,o in zip(paths,objs)];assert all(file_hash(l.store.resolve(o['sha256']))==o['sha256'] for o in objs)
proof={'run_id':RUN,'observed_at_utc':datetime.now(timezone.utc).isoformat(),'stable_seal_ref':reference(REPORT/'receipts/stable-completion-archive.json'),'completed_stdout':resolved,'method':'Original archive and stable-seal processes finished with exit0 before this invocation. Their complete stdout/stderr registered/resolved independently, no active-file seal claim. This final receipt standalone, no new stage/task/account.'}
rev=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/ended-stdout',proof);assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/ended-stdout')==(proof,rev);proof['mysql_revision']=rev;p=REPORT/'receipts/ended-stdout.json';write_json(p,proof);o=l.store.stage_object(p);l.store.register_objects([o]);assert file_hash(l.store.resolve(o['sha256']))==o['sha256'];print('Ended archive/seal stdout receipt registered/resolved',flush=True)
