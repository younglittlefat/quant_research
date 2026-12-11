"""Persist post-closeout clarification and stable provider handoff evidence."""
from pathlib import Path
from datetime import datetime,timezone
import json
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference,load_session
from study import ROOT,RUN,OUT,REPORT,ledger

l=ledger();body,_,_=load_session(l);assert body['status']=='completed'
paths=[REPORT/'measurement-notes.md',REPORT/'receipts/actual-statistical-measurements.json',
       REPORT/'receipts/first-review-before-second.json',REPORT/'receipts/readme-timing-wording-correction.json',
       Path(__file__)]
refs=[reference(p) for p in paths]
counts=l.store.archive_evidence(refs,ROOT)
restored=Path('D:/bt_shared_data/quant_research/round8-fire-readback/supplement')
restored.mkdir(parents=True,exist_ok=True)
for p,ref in zip(paths,refs):
    source=l.store.resolve(ref['sha256']);dest=restored/(ref['sha256']+'-'+p.name)
    if not dest.exists():dest.write_bytes(source.read_bytes())
    assert file_hash(dest)==ref['sha256']
state=l.status()['state'];m=l.mandate(state);provider=m['benchmarks'][m['target']]
assert str(ROOT).replace('\\','/').lower() not in json.dumps(provider).replace('\\\\','/').lower()
provider_refs=[provider['entrypoint'],*provider.get('dependencies',[]),*provider.get('reference_refs',[])]
for ref in provider_refs:assert file_hash(l.store.resolve(ref['sha256']))==ref['sha256']
proof={'run_id':RUN,'lane':'bank_fire_cashflow','status':'completed_supplement',
    'clarification':'194 is source formation grid,17 is actual target interventions; neither proves independent confirmation or sufficient power. Frozen evidence and clocks are unchanged.',
    'documents':[{'path':str(paths[0].relative_to(ROOT)).replace('\\','/'),'sha256':refs[0]['sha256'],
       'lane':'bank_fire_cashflow','run_id':RUN,'status':'historical','purpose':'Clarify source grid versus actual interventions and original bootstrap results',
       'related_run_ids':[RUN]}],
    'evidence_refs':refs,'readback_directory':str(restored),'evidence_archive':counts,
    'current_mandate_sha256':state['versions'][state['active_version']]['sha256'],
    'provider_refs_cas_verified':provider_refs,'provider_uses_round8_worktree':False,
    'snapshot_root':provider['config']['snapshot_root'],'origin_workspace_retained_as_history':body['origin_workspace'],
    'next_task_rule':'New task on main; completed task is not continued and old clock is never reset.',
    'closeout_ref':body['closeout_ref'],'production_changes':0,'observed_at_utc':datetime.now(timezone.utc).isoformat()}
key='bank_fire_cashflow/'+RUN+'/clarification';rev=l.store.put('operational_review',key,proof)
assert l.store.get('operational_review',key)==(proof,rev)
write_json(REPORT/'receipts/supplement-archive.json',{'mysql_key':key,'mysql_revision':rev,**proof})
obj=l.store.stage_object(REPORT/'receipts/supplement-archive.json');l.store.register_objects([obj]);l.store.resolve(obj['sha256'])
print(json.dumps({'receipt_sha256':obj['sha256'],'mysql_revision':rev,'provider_uses_round8_worktree':False,'readback_directory':str(restored)}),flush=True)
