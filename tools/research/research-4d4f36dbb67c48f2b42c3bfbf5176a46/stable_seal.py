"""Seal stable stdout/final clock after prior tool processes ended."""
from pathlib import Path
from datetime import datetime,timezone
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import load_session,reference
from study import ledger,OUT,REPORT,ROOT,RUN

def main():
    l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
    assert read_json(REPORT/'receipts/archive.json')['roles_native_readback']==155
    # Invoke this script without writing its own output inside stdout/.
    bundles={};readbacks={};destroot=ROOT/'artifacts/research-sessions'/(RUN+'-final-readback')
    for name,src in [('stable_stdout',OUT/'stdout'),('reports',REPORT),('code',ROOT/'tools/research'/RUN),('efficiency',OUT/'efficiency-final')]:
        b=l.store.freeze_tree(src);m=read_json(l.store.resolve(b['sha256']));dest=destroot/(name+'-'+b['sha256'][:16])
        if not dest.exists():l.store.restore_tree(b['sha256'],dest)
        assert all(file_hash(dest/p)==r['sha256'] for p,r in m['files'].items())
        bundles[name]=b;readbacks[name]={'path':str(dest),'files':len(m['files'])}
    proof={'run_id':RUN,'status':'completed','observed_at_utc':datetime.now(timezone.utc).isoformat(),
      'original_clock_ref':reference(REPORT/'receipts/final-timing.json'),'archive_ref':reference(REPORT/'receipts/archive.json'),
      'bundles':bundles,'independent_readbacks':readbacks,'method':'All prior stdout writer processes ended before this invocation; this seal script output is outside those trees. Report/code/clock final bytes hashed and restored independently.'}
    r=l.store.put('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal',proof)
    assert l.store.get('operational_review','bank_fire_cashflow/'+RUN+'/stable-completion-seal')==(proof,r)
    proof['mysql_revision']=r;write_json(REPORT/'receipts/stable-completion-archive.json',proof)
    obj=l.store.stage_object(REPORT/'receipts/stable-completion-archive.json');l.store.register_objects([obj])
    assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
    print('Stable stdout/final original clock NAS seal and independent SHA readback passed',flush=True)

if __name__=='__main__':main()
