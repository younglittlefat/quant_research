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
from quant_research.runner import frame_identity
from test_round_delivery import native_round, run_candidate


def make_matrix(ledger):
    body, _, _ = session.load_session(ledger)
    spec = body['comparisons'][0]
    folder = ledger.workspace/'references'
    first_account = spec['accounts']['candidate:normal']
    first_manifest = read_json(Path(spec['account_root'])/'accounts'/first_account['account_id']/'manifest.json')
    frozen = pd.read_parquet(Path(spec['account_root'])/'accounts'/first_account['account_id']/first_manifest['tables']['frozen_targets']['file'])
    targets = frozen.set_index('formation_date').rename_axis(None)
    folder.mkdir(parents=True, exist_ok=True)
    targets.to_parquet(folder/'targets.parquet')
    assert frame_identity(targets) == first_account['identity']['targets']
    write_json(folder/'definition.json', {'strategy_id':'original', 'targets_ref':session.reference(folder/'targets.parquet')})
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

    next_task = session.prepare_session(ledger, run_id='next-round', round_scope='Five new candidates required.')
    assert next_task['reference_inheritance']['status'] == 'inherited'
    assert len(next_task['deliveries']) == 1 and not next_task['comparisons']
    following = session.task_progress(ledger)
    assert following['N'] == following['M'] == following['R'] == 0
    assert not following['ready'] and following['reference_matrix_ready']
    assert following['reference_matrix']['completed'] == 2
    assert original_manifests == {p:file_hash(p) for p in tmp_path.rglob('manifest.json')}
    # A completed earlier closeout cannot hide later corruption of real bytes.
    damaged = Path(result['cells'][0]['manifest_ref']['path'])
    damaged.write_text('{}', encoding='utf-8')
    assert not session.task_progress(ledger)['reference_matrix_ready']


def test_reference_inheritance_rejects_changed_basis_or_unfinished_frozen_result(tmp_path):
    ledger, dates = native_round(tmp_path)
    run_candidate(ledger, dates, 0)
    folder, plan, result = make_matrix(ledger)
    result_ref = register(ledger, folder, result, 'complete')
    state = ledger.status()['state']
    body, _, _ = session.load_session(ledger)
    frozen = {'run_id':body['run_id'], 'lane':body['lane'], 'scope':'research',
              'mandate_sha256':body['mandate_sha256'], 'deliveries':body['deliveries'],
              'delivery_progress':{'ready':True, 'reference_matrix':{
                  'required':True, 'ready':True, 'planned':2, 'completed':2, 'reviewed':2,
                  'missing_cells':[], 'errors':[]}}}
    write_json(folder/'frozen.json', frozen)
    receipt = {'run_id':body['run_id'], 'lane':body['lane'], 'task_status':'completed',
               'result_ref':session.reference(folder/'frozen.json')}
    write_json(folder/'closeout.json', receipt)
    previous = {**body, 'status':'completed', 'closeout_ref':session.reference(folder/'closeout.json')}
    inherited, status = reference_delivery.inherit_completed(previous, state, tmp_path)
    assert status['status'] == 'inherited' and inherited['result_ref'] == result_ref
    for key, value in (('reference_matrix_ref', {'sha256':'another-plan'}),
                       ('execution', {'initial_cash':999}), ('benchmarks', {'other':'base'}),
                       ('treasury_reference_policy', {'mode':'changed'})):
        changed = deepcopy(state)
        new = deepcopy(changed['versions'][changed['active_version']])
        new['sha256'] = 'new-mandate'
        new['mandate'][key] = value
        changed['versions'].append(new); changed['active_version'] = len(changed['versions'])-1
        inherited, status = reference_delivery.inherit_completed(previous, changed, tmp_path)
        assert inherited is None and status['status'] == 'unavailable', key
    for mutate in (lambda f:f['delivery_progress']['reference_matrix'].update(reviewed=1),
                   lambda f:f.update(run_id='different-task'),
                   lambda f:f.update(deliveries=[])):
        changed = deepcopy(frozen); mutate(changed)
        write_json(folder/'changed.json', changed)
        changed_receipt = {**receipt, 'result_ref':session.reference(folder/'changed.json')}
        write_json(folder/'changed-closeout.json', changed_receipt)
        altered = {**previous, 'closeout_ref':session.reference(folder/'changed-closeout.json')}
        assert reference_delivery.inherit_completed(altered, state, tmp_path)[0] is None
    # Unchanged declared hash, different bytes: no silent use of old ready=True.
    (folder/'frozen.json').write_text('{}', encoding='utf-8')
    assert reference_delivery.inherit_completed(previous, state, tmp_path)[0] is None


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


def test_old_scope_and_actual_strategy_targets_cannot_be_relabelled(tmp_path):
    ledger, dates = native_round(tmp_path)
    run_candidate(ledger,dates,0)
    folder, plan, result = make_matrix(ledger)
    register(ledger,folder,result,'complete')
    body,_,_ = session.load_session(ledger)
    state = ledger.status()['state']
    legacy = {'cohorts':[{'cohort_id':f'old-{i}', 'start':dates['start'], 'end':dates['end'], 'initial_cash':plan['initial_cash']} for i in range(26)],
              'scenarios':['normal','cost2','delay2','withdrawal','withdrawal_cost2','withdrawal_delay2']}
    write_json(folder/'legacy.json', legacy)
    write_json(folder/'calendar.json', {'calendar':plan['cohorts'][0]['sessions']})
    plan['calendar_ref'] = session.reference(folder/'calendar.json')
    write_json(folder/'source.json', {'entries':{'market.json':{'sha256':plan['calendar_ref']['sha256']}}})
    plan['calendar_source_ref'] = session.reference(folder/'source.json')
    write_json(folder/'plan.json',plan)
    result['plan_sha256'] = session.reference(folder/'plan.json')['sha256']
    write_json(folder/'complete.json',result)
    body['deliveries'][-1]['result_ref'] = session.reference(folder/'complete.json')
    state['versions'][state['active_version']]['mandate']['reference_matrix_ref'] = session.reference(folder/'plan.json')
    scoped = deepcopy(state)
    scoped['versions'][scoped['active_version']]['mandate']['round6_reference_matrix_ref'] = session.reference(folder/'legacy.json')
    observed,_ = reference_delivery.progress(body,scoped,tmp_path)
    assert not observed['ready'] and observed['planned'] == 1872, observed

    targets = pd.read_parquet(folder/'targets.parquet')*.5
    targets.to_parquet(folder/'other-targets.parquet')
    definition = {'strategy_id':'original','targets_ref':session.reference(folder/'other-targets.parquet')}
    write_json(folder/'other-definition.json',definition)
    changed = deepcopy(plan); changed['strategies'][0]['definition_ref'] = session.reference(folder/'other-definition.json')
    write_json(folder/'relabeled-plan.json',changed)
    scoped = deepcopy(state)
    plan_ref=session.reference(folder/'relabeled-plan.json')
    scoped['versions'][scoped['active_version']]['mandate']['reference_matrix_ref']=plan_ref
    changed_result=deepcopy(result); changed_result['plan_sha256']=plan_ref['sha256']
    write_json(folder/'relabeled-result.json',changed_result)
    test_body=deepcopy(body);test_body['deliveries'][-1]['result_ref']=session.reference(folder/'relabeled-result.json')
    observed,_=reference_delivery.progress(test_body,scoped,tmp_path)
    assert not observed['ready'] and 'targets differ' in observed['errors'][0]['reason'], observed


def test_legacy_scope_keeps_calendar_roles_and_scenario_semantics():
    calendar = pd.bdate_range('2024-01-01',periods=40)
    cohorts = [{'cohort_id':str(i),'start':'2024-01-06','end':'2024-02-04','initial_cash':1000000} for i in range(26)]
    original_scenarios = ['normal','cost2','delay2','withdrawal','withdrawal_cost2','withdrawal_delay2']
    legacy = {'cohorts':cohorts,'scenarios':original_scenarios}
    sessions = [str(d.date()) for d in calendar[(calendar>='2024-01-06') & (calendar<='2024-02-04')]]
    plan = {'initial_cash':1000000,'cohorts':[{'cohort_id':str(i),'sessions':sessions.copy()} for i in range(26)],
        'strategies':[{'role':role} for role in ['deployed_base','treasury_reference']+['historical_reference']*10],
        'scenarios':{name:{'cost':cost,'delay':delay,'withdrawal':withdrawal} for name,cost,delay,withdrawal in
            [('normal',1,1,False),('cost',2,1,False),('delay',1,2,False),('withdrawal',1,1,True),('withdrawal_cost',2,1,True),('withdrawal_delay',1,2,True)]}}
    reference_delivery._legacy_scope(plan,legacy,calendar)
    for mutate in (lambda p:p['cohorts'].pop(), lambda p:p['strategies'].pop(),
                   lambda p:p['scenarios']['cost'].update(cost=1),lambda p:p['cohorts'][0]['sessions'].pop(),
                   lambda p:p.update(initial_cash=50000)):
        changed=deepcopy(plan); mutate(changed)
        with pytest.raises(EvidenceError):
            reference_delivery._legacy_scope(changed,legacy,calendar)


def test_reference_review_allows_roundoff_but_rejects_material_changes(tmp_path):
    ledger, dates = native_round(tmp_path)
    run_candidate(ledger, dates, 0)
    folder, _, result = make_matrix(ledger)
    original = read_json(folder/'reviews.json')
    manifests = {Path(row['manifest_ref']['path']): row['manifest_ref']['sha256'] for row in result['cells']}
    for name, delta, ready in (('roundoff', 2.220446049250313e-16, True), ('changed', 1e-8, False)):
        reviews = deepcopy(original)
        reviews['cells']['normal']['metrics']['annual_return'] += delta
        assert reviews['cells']['normal']['metrics']['annual_return'] != original['cells']['normal']['metrics']['annual_return']
        path = folder/(name+'-reviews.json')
        write_json(path, reviews)
        update = deepcopy(result)
        for row in update['cells']:
            row['review_ref'] = session.reference(path)
        register(ledger, folder, update, name)
        observed = session.task_progress(ledger)['reference_matrix']
        assert observed['ready'] is ready
        assert observed['reviewed'] == (2 if ready else 1)
    assert {p: file_hash(p) for p in manifests} == manifests


@pytest.mark.parametrize('change', [
    {'sessions': 1213}, {'sessions': 1212.0}, {'sessions': True},
    {'annual_return': None}, {'annual_return': float('inf')},
    {'annual_return': float('nan')}, {'annual_return': '0.13307003271560314'},
    {'sharpe': 0.0}, {'extra': 0.0},
])
def test_reference_roundoff_does_not_relax_metric_structure(change):
    actual = {'annual_return': 0.13307003271560292, 'sessions': 1212, 'sharpe': None}
    assert not reference_delivery._same_review_metrics(actual, {**actual, **change})


def test_reference_review_accepts_observed_annualization_roundoff():
    actual = {'annual_return': 0.13307003271560292, 'sessions': 1212, 'sharpe': None}
    frozen = {**actual, 'annual_return': 0.13307003271560314}
    assert actual != frozen
    assert reference_delivery._same_review_metrics(actual, frozen)
