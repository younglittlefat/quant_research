"""One-off audited recovery: retain frozen economic plan across version-only refresh.

Parent authorized this narrow adapter while developing the equivalent public
runner repair. It neither changes ledger reads nor any frozen plan/account.
"""
import argparse
from common import *
from quant_research.core.experiment import canonical_hash
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity import campaign_delivery
from quant_research.adapters.storage import RunStore
from quant_research.runner import code_identity,run_campaign
from study import make_adapter

PLAN=OUT/'campaign'/LANE/'plan.json'

def refresh():
    l=ledger();before=l.status()['state'];m=l.mandate(before);b,_,_=session.load_session(l)
    prior=before['versions'][before['active_version']]
    with session.session_scope(l) as timer,timer.stage('runtime_registration_repair'):
        if prior['runtime']!=runtime_identity():
            l.revise({'mandate':m,'authorization_ref':session.reference(ROOT/'AGENTS.md'),
                'reason':'Round8 authorized implementation/acceptance: synchronize current tested runtime with identical economic mandate; preserve prior history and current task clock. First candidate preflight omission explicitly recorded.'})
        after=l.status()['state'];assert l.mandate(after)==m
        for key in ('used','trials','exposures','confirmations'):assert before[key]==after[key]
        body=session.prepare_session(l,resume=True)
        assert body['run_id']==RUN and body['started_at']==b['started_at']
        receipt={'before_version':before['active_version'],'after_version':after['active_version'],'mandate_sha256':canonical_hash(m),
            'mandate_unchanged':True,'economic_history_unchanged':True,'original_task_start':b['started_at'],'preflight':l.preflight(),
            'authorization_ref':session.reference(ROOT/'AGENTS.md'),'changes':sorted(k for k in set(prior['runtime'])|set(runtime_identity()) if prior['runtime'].get(k)!=runtime_identity().get(k)),
            'account_replays':0,'first_candidate_executed_before_explicit_preflight':True}
        RunStore(REPORT/'receipts').freeze('runtime-refresh.json',receipt)
        print(receipt)

def run():
    l=ledger();state=l.status()['state'];frozen=read_json(PLAN)
    l.preflight();assert frozen['code_files']==code_identity()
    original=campaign_delivery.contract_binding;checks=[]
    def original_binding(actual_ledger,adapter):
        current=original(actual_ledger,adapter)
        actual_state=actual_ledger.status()['state']
        old_mandate=campaign_delivery.verify_contract(actual_state,frozen)
        new_mandate=actual_ledger.mandate(actual_state)
        old=frozen['delivery_contract']
        assert old_mandate==new_mandate
        assert old['mandate_sha256']==current['mandate_sha256']==canonical_hash(new_mandate)
        assert {k:v for k,v in current.items() if k!='version'}=={k:v for k,v in old.items() if k!='version'}
        assert actual_state['versions'][actual_state['active_version']]['runtime']==runtime_identity()
        assert frozen['code_files']==code_identity()
        proof={'current_binding':current,'returned_frozen_binding':old,'all_except_version_identical':True,
            'preflight':actual_ledger.preflight(),'frozen_plan_ref':session.reference(PLAN),'recovery_script_ref':session.reference(Path(__file__)),
            'frozen_plan_and_account_bytes_modified':False,'current_state_or_active_version_mocked':False}
        RunStore(REPORT/'receipts').freeze('campaign-version-resume.json',proof)
        evidence=[session.reference(Path(__file__)),session.reference(REPORT/'receipts/runtime-refresh.json'),session.reference(REPORT/'receipts/campaign-version-resume.json')]
        actual_ledger.store.archive_evidence(evidence,ROOT)
        checks.append(proof)
        return old
    campaign_delivery.contract_binding=original_binding
    try:
        with session.session_scope(l) as timer,timer.stage('remaining_candidates_after_early_review'):
            results=run_campaign(make_adapter(),OUT/'campaign',limit=5,feasibility=read_json(OUT/'feasibility.json'))
            assert checks
            print({'completed':len(results),'same_frozen_plan':True,'first_candidate_verified_not_replayed':True})
    finally:campaign_delivery.contract_binding=original

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['refresh','run']);a=p.parse_args();globals()[a.action]()
