"""Real fixture accounts prove reference completion cannot be replaced by N=5."""
from copy import deepcopy
from pathlib import Path

import pandas as pd
import pytest

from quant_research.adapters.storage import read_json, write_json, json_value, file_hash
from quant_research.adapters.research_efficiency import summarize
from quant_research.continuity import session, reference_delivery
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import EvidenceError
from test_round_delivery import native_round, run_candidate


def make_matrix(ledger):
    body, _, _ = session.load_session(ledger)
    spec = body['comparisons'][0]
    folder = ledger.workspace/'references'
    write_json(folder/'definition.json', {'economic_definition': 'Original fixture instrument, used as extra reference only.'})
    report = folder/'review.md'
    report.write_text('# Reference account review\nFixture original daily returns and risks, with zero production claims.', encoding='utf-8')
    plan = {'schema':'reference_matrix_v1', 'lane':body['lane'], 'initial_cash':spec['initial_cash'],
        'strategies':[{'strategy_id':'original', 'role':'historical_reference', 'definition_ref':session.reference(folder/'definition.json')}],
        'cohorts':[], 'scenarios':{}, 'required_tables':[], 'cells':[]}
    reviews = {}; cells = []
    for scenario in ('normal', 'cost'):
        account = spec['accounts']['candidate:'+scenario]
        manifest_path = Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json'
        manifest = read_json(manifest_path)
        daily = pd.read_parquet(manifest_path.parent/manifest['tables']['daily_equity']['file'])
        if not plan['cohorts']:
            plan['cohorts'] = [{'cohort_id':'whole', 'sessions':[str(d.date()) for d in pd.to_datetime(daily.trade_date)]}]
            plan['required_tables'] = list(manifest['tables'])
        identity = account['identity']
        plan['scenarios'][scenario] = {k:identity[k] for k in ('cost','delay','withdrawal')}
        plan['cells'].append({'cell_id':scenario,'strategy_id':'original','cohort_id':'whole',
                            'scenario':scenario,'account_id':account['account_id']})
        manifest_ref = session.reference(manifest_path)
        reviews[scenario] = {'account_id':account['account_id'],'manifest_sha256':manifest_ref['sha256'],
            'metrics':json_value(metrics(daily.daily_return)), 'analysis':{k:'Fixture financial explanation: '+k for k in ANALYSIS_FIELDS},
            'report_ref':session.reference(report),'evidence_refs':[spec['plan_ref']] if spec.get('plan_ref') else [manifest_ref]}
        cells.append({'cell_id':scenario,'status':'completed','manifest_ref':manifest_ref,'review_key':scenario})
    write_json(folder/'plan.json', plan)
    write_json(folder/'reviews.json', {'cells':reviews})
    for row in cells:
        row['review_ref'] = session.reference(folder/'reviews.json')
    result = {'schema':'reference_matrix_result_v1','plan_sha256':file_hash(folder/'plan.json'),'cells':cells}
    snapshot = ledger.status()
    snapshot['state']['versions'][snapshot['state']['active_version']]['mandate']['reference_matrix_ref'] = session.reference(folder/'plan.json')
    ledger.status = lambda: snapshot
    return folder, plan, result


def register(ledger, folder, result, name):
    path = folder/(name+'.json'); write_json(path,result)
    session.record_delivery(ledger,item_id='reference-matrix:'+name,classification='inherited',
                            status='completed',result_ref=session.reference(path))
    return session.reference(path)


def test_five_reviewed_candidates_need_last_reference_cell_and_review_without_replay(tmp_path):
    ledger, dates = native_round(tmp_path)
    refs = [run_candidate(ledger,dates,i)[0] for i in range(5)]
    assert session.task_progress(ledger)['ready']
    folder, plan, result = make_matrix(ledger)
    original_manifests = {p:file_hash(p) for p in tmp_path.rglob('manifest.json')}
    partial = deepcopy(result); partial['cells'].pop()
    register(ledger,folder,partial,'partial')
    observed = session.task_progress(ledger)
    assert observed['N'] == observed['M'] == observed['R'] == 5
    assert observed['research_ready'] and not observed['ready']
    assert observed['reference_matrix']['missing_cells'] == ['cost']
    with pytest.raises(EvidenceError,match='delivery incomplete'):
        session.close_session(ledger,evidence_refs=refs,conclusion='Complete everything requested.')
    no_review = deepcopy(result); no_review['cells'][1].pop('review_ref')
    register(ledger,folder,no_review,'missing-review')
    assert session.task_progress(ledger)['reference_matrix']['reviewed'] == 1
    final_ref = register(ledger,folder,result,'complete')
    observed = session.task_progress(ledger)
    assert observed['ready'] and observed['reference_matrix_ready']
    assert observed['reference_matrix']['completed'] == observed['reference_matrix']['reviewed'] == 2
    body,path,_ = session.load_session(ledger)
    assert summarize(session.task_logs(body,path))['overview'][0]['delivered_mechanisms'] == 5
    receipt = session.close_session(ledger,evidence_refs=[*refs,final_ref],conclusion='Complete everything requested.')
    assert receipt['task_status'] == 'completed'
    assert original_manifests == {p:file_hash(p) for p in tmp_path.rglob('manifest.json')}


def test_matrix_checks_actual_calendar_identity_reviews_archive_and_legacy_scope(tmp_path):
    ledger, dates = native_round(tmp_path)
    run_candidate(ledger,dates,0)
    folder, plan, result = make_matrix(ledger)
    register(ledger,folder,result,'complete')
    body,_,_ = session.load_session(ledger)
    state = ledger.status()['state']
    good,_ = reference_delivery.progress(body,state,tmp_path)
    assert good['ready']
    for name, mutate in (
        ('missing-plan-cell', lambda p:p['cells'].pop()),
        ('duplicate-account', lambda p:p['cells'][1].update(account_id=p['cells'][0]['account_id'])),
        ('wrong-calendar', lambda p:p['cohorts'][0]['sessions'].pop()),
        ('wrong-capital', lambda p:p.update(initial_cash=p['initial_cash']*2)),
    ):
        changed=deepcopy(plan);mutate(changed)
        write_json(folder/(name+'.json'),changed)
        test_state=deepcopy(state)
        ref=session.reference(folder/(name+'.json'))
        test_state['versions'][test_state['active_version']]['mandate']['reference_matrix_ref']=ref
        changed_result=deepcopy(result);changed_result['plan_sha256']=ref['sha256']
        write_json(folder/(name+'-result.json'),changed_result)
        test_body=deepcopy(body);test_body['deliveries'][-1]['result_ref']=session.reference(folder/(name+'-result.json'))
        observed,_=reference_delivery.progress(test_body,test_state,tmp_path)
        assert not observed['ready'] and observed['errors'], (name,observed)
    reviews=read_json(folder/'reviews.json');reviews['cells']['normal']['metrics']['annual_return']=99
    write_json(folder/'fake-review.json',reviews)
    changed_result=deepcopy(result);changed_result['cells'][0]['review_ref']=session.reference(folder/'fake-review.json')
    write_json(folder/'fake-review-result.json',changed_result)
    test_body=deepcopy(body);test_body['deliveries'][-1]['result_ref']=session.reference(folder/'fake-review-result.json')
    observed,_=reference_delivery.progress(test_body,state,tmp_path)
    assert not observed['ready'] and 'metrics differ' in observed['errors'][0]['reason']
    class MissingArchive:
        def resolve_many(self, digests):
            raise EvidenceError('storage','object is not registered')
    observed,_=reference_delivery.progress(body,state,tmp_path,store=MissingArchive())
    assert not observed['ready'] and 'not registered' in observed['errors'][-1]['reason']
    legacy=deepcopy(state);m=legacy['versions'][legacy['active_version']]['mandate']
    m.pop('reference_matrix_ref');write_json(folder/'legacy.json',{'cohorts':[{}]*26,'scenarios':[0]*6})
    m['round6_reference_matrix_ref']=session.reference(folder/'legacy.json')
    observed,_=reference_delivery.progress(body,legacy,tmp_path)
    assert not observed['ready'] and observed['planned']==1872
