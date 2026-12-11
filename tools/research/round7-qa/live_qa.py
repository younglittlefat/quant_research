"""Exercise Round7 completion on real NAS/MySQL with synthetic fixture accounts."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import uuid

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json, file_hash
from quant_research.continuity import session, reference_delivery
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import progress as full_progress
from quant_research.core.experiment import EvidenceError


def main():
    root = Path(__file__).resolve().parents[3]
    art = root/'artifacts/round7-qa'
    sys.path.insert(0,str(root/'tests'))
    from test_continuity import setup_case, direction
    from test_round_delivery import run_candidate
    from test_reference_delivery import make_matrix, register
    import pandas as pd
    name = 'round7-reference-qa-'+uuid.uuid4().hex[:10]
    workspace = art/name
    _, mandate, dates = setup_case(workspace,periods=30)
    prices = pd.read_csv(workspace/'prices.csv',index_col=0)
    for i in range(5):
        prices['ASSET'+str(i)] = prices.ALPHA*(1+pd.Series(range(len(prices)),index=prices.index)*.0001*i)
    prices.to_csv(workspace/'prices.csv')
    store=CentralStore()
    ledger=MySQLResearchLedger('trend_following',workspace=workspace,store=store,fixture_id=name)
    ledger.create(mandate)
    session.prepare_session(ledger,run_id=name,round_scope='Round7 engineering acceptance: five synthetic candidates, then a required two-cell reference matrix.')
    ledger.direction(direction());ledger.decide({'mode':'focused','direction_id':'D1','reason':'fixture protocol proof','next_action':'register'})
    results=[]
    for i in range(5):
        results.append(run_candidate(ledger,dates,i)[0])
        print('fixture candidate',i+1,'completed',flush=True)
    ordinary=session.task_progress(ledger)
    assert ordinary['ready'] and ordinary['N']==ordinary['M']==ordinary['R']==5
    status_method=ledger.status
    folder,plan,result=make_matrix(ledger)
    ledger.status=status_method  # The helper builds artifacts; central revision below is the real authority.
    mandate=deepcopy(ledger.mandate(ledger.status()['state']))
    mandate['reference_matrix_ref']=session.reference(folder/'plan.json')
    authority=root/'docs/research-efficiency-round7-requirements.md'
    ledger.revise({'mandate':mandate,'reason':'Exercise the explicitly required additional delivery matrix in an isolated fixture.',
                   'authorization_ref':session.reference(authority)})
    session.prepare_session(ledger,resume=True,run_id=name)
    before_manifests={str(p.relative_to(workspace)):file_hash(p) for p in workspace.rglob('manifest.json')}
    observations={'ordinary':ordinary}; rejections={}
    partial=deepcopy(result);partial['cells'].pop()
    no_review=deepcopy(result);no_review['cells'][1].pop('review_ref')
    for label,payload in [('missing-cell',partial),('missing-review',no_review),('complete',result)]:
        result_ref=register(ledger,folder,payload,label)
        store.freeze_tree(workspace)
        observed=session.task_progress(ledger);observations[label]=observed
        assert observed['N']==observed['M']==observed['R']==5 and observed['research_ready']
        if label!='complete':
            assert not observed['ready']
            try:
                session.close_session(ledger,evidence_refs=results,conclusion='Fixture only: all explicit deliverables verified.')
            except EvidenceError as exc:
                rejections[label]=str(exc)
                assert 'delivery incomplete' in str(exc)
            else: raise AssertionError('Partial reference matrix closed successfully')
        else:
            assert observed['ready'] and observed['reference_matrix']['completed']==observed['reference_matrix']['reviewed']==2
    state=ledger.status();body,_,_=session.load_session(ledger)
    # Load the exact pre-fix module against current fixture artifacts to preserve
    # direct evidence of both bypasses; it performs read-only checks only.
    old_code=subprocess.check_output(['git','show','7b064ee:src/quant_research/continuity/reference_delivery.py'],cwd=root,text=True)
    namespace={'__name__':'quant_research.continuity.reference_delivery_previous','__package__':'quant_research.continuity'}
    exec(compile(old_code,'reference_delivery_previous.py','exec'),namespace)
    legacy={'cohorts':[{}]*26,'scenarios':['normal','cost2','delay2','withdrawal','withdrawal_cost2','withdrawal_delay2']}
    write_json(folder/'scope-probe.json',legacy)
    probe_state=deepcopy(state['state']);probe_state['versions'][probe_state['active_version']]['mandate']['round6_reference_matrix_ref']=session.reference(folder/'scope-probe.json')
    old_scope,_=namespace['progress'](body,probe_state,workspace)
    assert old_scope['ready'] and old_scope['planned']==2
    targets=pd.read_parquet(folder/'targets.parquet')*.5;targets.to_parquet(folder/'other-targets.parquet')
    write_json(folder/'other-definition.json',{'strategy_id':'original','targets_ref':session.reference(folder/'other-targets.parquet')})
    forged=deepcopy(plan);forged['strategies'][0]['definition_ref']=session.reference(folder/'other-definition.json')
    write_json(folder/'forged-plan.json',forged)
    probe_state=deepcopy(state['state']);probe_state['versions'][probe_state['active_version']]['mandate']['reference_matrix_ref']=session.reference(folder/'forged-plan.json')
    forged_result=deepcopy(result);forged_result['plan_sha256']=file_hash(folder/'forged-plan.json')
    write_json(folder/'forged-result.json',forged_result)
    probe_body=deepcopy(body);probe_body['deliveries'][-1]['result_ref']=session.reference(folder/'forged-result.json')
    old_targets,_=namespace['progress'](probe_body,probe_state,workspace)
    new_targets,_=reference_delivery.progress(probe_body,probe_state,workspace)
    assert old_targets['ready'] and not new_targets['ready']
    probe={'old_scope':old_scope,'old_wrong_targets':old_targets,'new_wrong_targets':new_targets}
    write_json(art/'before-after-probes.json',probe)
    store.freeze_tree(workspace)
    conclusion='Fixture only: all explicit deliverables verified.'
    receipt=session.close_session(ledger,evidence_refs=[*results,result_ref],conclusion=conclusion)
    completed,revision=store.get('research_session','trend_following/'+name)
    frozen_before=read_json(verify_ref(receipt['result_ref'],workspace))
    assert before_manifests=={str(p.relative_to(workspace)):file_hash(p) for p in workspace.rglob('manifest.json')}
    status_before_retirement=ledger.status()
    retired=art/(name+'-retired');fresh=art/(name+'-restored')
    assert workspace.resolve().is_relative_to(art.resolve()) and retired.resolve().is_relative_to(art.resolve())
    assert not retired.exists() and workspace!=art
    workspace.rename(retired);fresh.mkdir()
    restored=MySQLResearchLedger('trend_following',workspace=fresh,store=store,fixture_id=name)
    projection=fresh/'artifacts/research-sessions'/name/'session.json'
    write_json(projection,{'record':completed,'revision':revision})
    write_json(fresh/'artifacts/research-sessions/active-trend_following.json',{'path':str(projection),'run_id':name})
    after=session.task_progress(restored)
    assert after['ready'] and after['N']==after['M']==after['R']==5 and after['reference_matrix']['reviewed']==2
    receipt_again=session.close_session(restored,evidence_refs=[*results,result_ref],conclusion=conclusion)
    assert receipt_again['already_published']
    assert read_json(verify_ref(receipt['result_ref'],fresh))==frozen_before
    assert restored.status()==status_before_retirement and not workspace.exists()
    summary={'fixture_id':name,'stream_key':ledger.stream_key,'code_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip(),
             'flow_identity':session.flow_identity(),'observed_at_utc':datetime.now(timezone.utc).isoformat(),
             'scope':'Real NAS/MySQL engineering fixture with synthetic prices; no lane economic qualification or production change.',
             'observations':observations,'closeout_rejections':rejections,'probes':probe,'after_retirement':after,
             'session_revision':revision,'closeout':receipt,'original_directory':str(workspace),'retired_directory':str(retired),'fresh_directory':str(fresh),
             'checks':{'ordinary_five_complete':True,'missing_cell_rejected':True,'missing_review_rejected':True,'complete_matrix_allowed':True,
                       'candidate_count_stays_five':True,'account_manifests_unchanged':True,'original_directory_absent':True,
                       'nas_accounts_recovered':True,'mysql_session_unchanged':True,'idempotent_closeout':True}}
    write_json(art/'live-qa.json',summary)
    print(json.dumps({'fixture_id':name,'checks':summary['checks'],'result':str(art/'live-qa.json')},ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
