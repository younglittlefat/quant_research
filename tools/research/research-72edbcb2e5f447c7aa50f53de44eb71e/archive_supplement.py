"""Archive a post-completion wording scope note without reopening FIRE54."""
from quant_research.adapters.storage import file_hash, write_json
from quant_research.continuity.session import reference, load_session
from study_v2 import REPORT, RUN, ledger

l=ledger();task,_,_=load_session(l)
assert task['status']=='completed'
note=REPORT/'reserve-scope-supplement.md'
obj=l.store.stage_object(note);l.store.register_objects([obj])
assert file_hash(l.store.resolve(obj['sha256']))==obj['sha256']
body={'run_id':RUN,'kind':'post_completion_scope_clarification',
      'note_ref':reference(note),'closeout_ref':task['closeout_ref'],
      'accounts_recomputed':0,'research_task_reopened':False,
      'scope':'withdrawal-only 8% native reserve; 920000 is fixed policy denominator across all scenarios'}
key='bank_fire_cashflow/'+RUN+'/reserve-scope-supplement'
revision=l.store.put('operational_review',key,body)
assert l.store.get('operational_review',key)==(body,revision)
receipt=REPORT/'receipts/reserve-scope-supplement-archive.json'
write_json(receipt,{**body,'mysql_revision':revision,'nas_sha256':obj['sha256']})
recobj=l.store.stage_object(receipt);l.store.register_objects([recobj])
assert file_hash(l.store.resolve(recobj['sha256']))==recobj['sha256']
print({'note_sha256':obj['sha256'],'receipt_sha256':recobj['sha256'],'mysql_revision':revision},flush=True)
