"""Seal both post-outcome static reference inventories before their first account."""
from pathlib import Path
import json
import shutil
import sys
ROOT=Path.cwd().resolve()
RUN='research-f639779ade4b4ff2b87f42f33ff0b9b3'
ART=ROOT/'artifacts/research-sessions'/RUN
REPORT=ROOT/'reports'/RUN
CODE=ROOT/'tools/research'/RUN
sys.path.insert(0,str(ROOT/'tools'))
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot,RunStore,read_json,write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.continuity.execution import prepare,variants,account_request,request_for
from quant_research.continuity.implementation import prepare_check
from quant_research.core.experiment import canonical_hash
from quant_research.runner import frame_identity

ref=session.reference
freeze=ART/'strong-controls'/'freeze'
assert not freeze.exists()
freeze.mkdir(parents=True)
ledger=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT)
state=ledger.status()['state']
source=read_json(ART/'source-check.json')
quote=read_json(ART/'quote-source.json')
rows={}
with Snapshot.reuse_scope():
    for i,code in ((1,'511010.SH'),(2,'518880.SH')):
        item='AER236-%02d'%i
        original=ART/'candidates'/item
        original_plan=read_json(original/'plan-input.json')
        request=request_for(state,original_plan['trial_id'],ROOT)
        providers=read_json(ART/'strong-controls'/item/'providers.json')
        static=prepare(providers['matched'],request,ROOT,role='matched')
        base=prepare(providers['deployed'],request,ROOT,role='deployed')
        assert len(static['sessions'])==len(base['sessions'])==609
        assert static['sessions'].equals(base['sessions'])
        assert static['adapter'].sources==base['adapter'].sources
        static['details']['_implementation_check']=prepare_check(
            static['adapter'],static['targets'],static['details'],static['sessions'],request['constraints'])
        old_store=RunStore(original/'evaluation'/'run')
        old_refs=read_json(original/'evaluation'/'accounts.json')
        accounts={}
        for variant,(cost,delay) in variants(request['execution']).items():
            identity=account_request(request,providers['matched'],static,cost,delay)
            account_id=canonical_hash(identity)
            assert not (ART/'strong-controls'/item/'native-evaluation'/'run'/'accounts'/account_id/'manifest.json').exists()
            accounts['matched:'+variant]={'account_id':account_id,'identity':identity,
                'status':'planned_new_static'}
            for role in ('information','deployed'):
                key=role+':'+variant
                old_id=old_refs[key]['account_id']
                manifest=old_store.root/'accounts'/old_id/'manifest.json'
                assert ref(manifest)['sha256']==old_refs[key]['manifest_sha256']
                original_identity=read_json(manifest)['identity']
                old_store.load_account(old_id,original_identity,required=True)
                accounts[key]={'account_id':old_id,'manifest_ref':ref(manifest),
                               'status':'existing_original_native_account'}
        rows[item]={'original_trial':original_plan['trial_id'],
            'static_code':code,'post_outcome':True,
            'registered_comparison':False,'N_M_R_credit':False,
            'window':original_plan['window'],'initial_cash':50000,
            'execution':request['execution'],
            'formula':'Static '+code+' at actual Base gross; same complete 44-asset trailing 63-day covariance ceiling, down-only; Base fallback until risk ready.',
            'accounts':accounts,'static_targets_sha256':frame_identity(static['targets']),
            'static_receipt_sha256':frame_identity(static['details']['receipt']),
            'provider_ref':ref(CODE/'strong_control_provider.py'),
            'execution_code_ref':ref(CODE/'strong_control_accounts.py'),
            'plan_ref':ref(REPORT/'strong-controls'/item/'plan.md'),
            'original_plan_ref':ref(original/'plan-input.json'),
            'original_review_ref':ref(REPORT/'candidates'/item/'review.md'),
            'source_refs':[source['returns'],source['observed'],quote['quote_ref'],
                           ref(ART/'source-check.json'),ref(ART/'selected-sources.json'),
                           ref(ART/'carrier-identity.json'),ref(ART/'base-gross-readiness.json')]}
        shutil.copy2(REPORT/'strong-controls'/item/'plan.md',freeze/(item+'-plan.md'))
for filename in ('strong_control_provider.py','strong_control_accounts.py'):
    shutil.copy2(CODE/filename,freeze/filename)
write_json(freeze/'inventory.json',{'schema':1,'items':rows,
    'scope':'Supplementary post-outcome fixed references only; 2 x complete 9-role scenario inventories, 6 new static and 12 reused original account manifests. No new candidate or qualification credit.'})
bundle=CentralStore().freeze_tree(freeze)
write_json(ART/'strong-controls'/'freeze-bundle-ref.json',bundle)
print(json.dumps({'items':list(rows),'planned_new_static_accounts':6,
                  'original_manifest_refs':12,'bundle':bundle},ensure_ascii=False))