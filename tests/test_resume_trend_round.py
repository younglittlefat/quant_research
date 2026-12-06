"""Faults on the orchestration boundary. Financial equality is checked on frozen service inputs."""
from contextlib import nullcontext
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from ops.backtest_service import resume_trend_round as runner
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.protocol import ServiceError


@pytest.fixture
def queue():
    task = 'research-' + '1' * 32
    plans = {c: dict(task_id=task, execution={'cohort': c}, trial_id='t-' + c,
                     definition_sha256='2' * 64, build_sha256='3' * 64) for c in runner.COHORTS}
    rows = {}

    def submit(build, request):
        assert build == '3' * 64
        cohort = request['trial_id'][2:]
        key = request['idempotency_key']
        assert key == task + '-' + cohort.replace('_', '-') and key not in rows
        job = dict(run_id=f'{len(rows)+1:032x}', state='queued', failure=None, principal='research', disclosure='owner',
                   request_sha256=canonical_hash(request), plan_sha256=canonical_hash(plans[cohort]),
                   trial_id=request['trial_id'], definition_sha256=request['definition_sha256'])
        rows[key] = job
        return job

    jobs = SimpleNamespace(find_submission=lambda principal, key: rows.get(key),
                           find_submissions=lambda principal, keys: {k: rows[k] for k in keys if k in rows})
    return task, plans, rows, jobs, submit


def test_submit_crash_recovers_exact_original_runs_without_local_marker(queue):
    task, plans, rows, jobs, submit = queue

    def disconnect(build, request):
        submit(build, request)
        if len(rows) == 2:
            raise ConnectionError('client disconnected after the server committed')
        return rows[request['idempotency_key']]

    with pytest.raises(ConnectionError):
        runner.service_runs(task, plans, jobs, disconnect)
    partial = runner.service_runs(task, plans, jobs)
    assert [row['state'] for row in partial.values()] == ['queued']*2 + ['unsubmitted']*6
    resumed = runner.service_runs(task, plans, jobs, submit)
    assert len(rows) == len({row['run_id'] for row in resumed.values()}) == 8
    assert list(resumed.values())[:2] == list(partial.values())[:2]
    assert runner.service_runs(task, plans, jobs, submit) == resumed


def test_repair_uses_separate_stable_keys_after_failed_submissions(queue):
    task, plans, rows, jobs, submit = queue
    first = runner.service_runs(task, plans, jobs, submit)
    for row in rows.values():
        row.update(state='replay_failed', failure='invalid_cash_orders_contract')
    repair_sha = 'a' * 64
    def repaired_submit(build, request):
        cohort = request['trial_id'][2:]
        old = rows[task + '-' + cohort.replace('_', '-')]
        key = request['idempotency_key']
        assert key not in rows
        rows[key] = {**old, 'run_id': f'{len(rows) + 1:032x}', 'state': 'queued',
                     'failure': None, 'request_sha256': canonical_hash(request)}
        return rows[key]
    repaired = runner.service_runs(task, plans, jobs, repaired_submit, repair_sha=repair_sha)
    assert repaired == runner.service_runs(task, plans, jobs, repaired_submit, repair_sha=repair_sha)
    assert all(first[k]['run_id'] != repaired[k]['run_id'] for k in repaired)
    assert all(row['state'] == 'replay_failed' for row in runner.service_runs(task, plans, jobs).values())


def test_rust_order_submission_uses_its_bound_financial_cohort(queue):
    task, plans, rows, jobs, submit = queue
    for cohort, plan in plans.items():
        plan.update(runner='historical', execution={
            'schema': 'qr-cash-orders-v1', 'formation_contract': 'trend_round',
            'admission_ref': {'sha256': '8' * 64},
            'source_execution': {'schema': 'trend_round_v1', 'cohort': cohort,
                                 'definition_ref': {'sha256': '9' * 64}},
        })
    assert len(runner.service_runs(task, plans, jobs, submit)) == len(rows) == 8
    plans['continuous']['execution']['source_execution']['cohort'] = 'cash_start_2020'
    with pytest.raises(ServiceError, match='trend_service_plan_differs'):
        runner.service_runs(task, plans, jobs)


@pytest.mark.parametrize('corruption', ['trial_id', 'definition_sha256', 'request_sha256', 'plan_sha256', 'principal', 'run_id'])
def test_existing_job_must_match_before_other_cohorts_can_start(queue, corruption):
    task, plans, rows, jobs, submit = queue
    cohort = runner.COHORTS[-1]
    submit(plans[cohort]['build_sha256'], dict(trial_id=plans[cohort]['trial_id'],
           definition_sha256=plans[cohort]['definition_sha256'], idempotency_key=task+'-'+cohort.replace('_','-')))
    next(iter(rows.values()))[corruption] = 'different'
    with pytest.raises(ServiceError, match='existing_job_differs'):
        runner.service_runs(task, plans, jobs, submit)
    assert len(rows) == 1


def test_failure_is_not_resubmitted_and_stops_missing_work(queue):
    task, plans, rows, jobs, submit = queue
    def fail(build, request):
        job = submit(build, request)
        job.update(state='verification_failed', failure='financial tables differ')
        return job
    first = runner.service_runs(task, plans, jobs, fail)
    assert first['continuous']['failure'] == 'financial tables differ'
    assert runner.service_runs(task, plans, jobs, submit) == first and len(rows) == 1


def test_projection_reuse_validates_before_archiving(tmp_path, monkeypatch):
    publisher = runner.publication
    result = tmp_path/'result.json'
    group = [{'workload': {'result_path': str(result)}, 'account_root': tmp_path/'_accounts'}]
    calls = []
    monkeypatch.setattr(publisher, '_archive_files', lambda *_: calls.append('archive'))
    assert not publisher._collected_suite(group, tmp_path, {}, {}, 'same', None)
    folder = tmp_path/'signed-service'
    folder.mkdir()
    evidence = {k: {'path': str(folder/v)} for k, v in (
        ('verification_ref', 'verification.json'), ('envelope_ref', 'envelope.json'),
        ('artifact_bundle_ref', 'artifact_bundle.json'))}
    expected = {'signed_service': evidence, 'value': 1}
    result.write_text(json.dumps(expected))
    bundle = folder/'artifact_bundle.json'
    bundle.write_text('{}')
    proof = dict(verified_accounts=0, scope='engineering', run_id='same', trial_id='trial', artifact={})
    (folder/'verification.json').write_text(json.dumps(proof))
    manifest = dict(run_id='same', accounts=[], environment='engineering', artifact_ref={})
    plan = dict(accounts=[], trial_id='trial')
    monkeypatch.setattr(publisher, 'verify_ref', lambda ref, _: Path(ref['path']))
    monkeypatch.setattr(publisher, '_review_attestation', lambda *_: (manifest, bundle))
    monkeypatch.setattr(publisher, '_projected_result', lambda *_: expected)
    assert publisher._collected_suite(group, tmp_path, {}, plan, 'same', None)
    result.write_text(json.dumps({**expected, 'value': 2}))
    with pytest.raises(ServiceError, match='projection_differs'):
        publisher._collected_suite(group, tmp_path, {}, plan, 'same', None)
    with pytest.raises(ServiceError, match='run_differs'):
        publisher._collected_suite(group, tmp_path, {}, plan, 'wrong', None)
    (folder/'verification.json').write_text(json.dumps({**proof, 'run_id': 'changed'}))
    with pytest.raises(ServiceError, match='verification_differs'):
        publisher._collected_suite(group, tmp_path, {}, plan, 'same', None)
    assert calls == ['archive']


def test_active_entry_freezes_before_dispatch_and_collects_before_publication(queue, tmp_path, monkeypatch):
    task_id, plans, rows, jobs, submit = queue
    root = tmp_path/task_id/'round'
    root.mkdir(parents=True)
    task = dict(run_id=task_id, status='active', comparisons=[], deliveries=[], mandate_sha256='m')
    state = {'active_version': 0, 'versions':[{'sha256':'m'}]}
    cfg = {'runtime_ref': {'path':str(root/'runtime')}, 'definition_ref':{'path':str(root/'definition')}}
    mandate = {'target':'base','benchmarks':{'base':{'config':cfg}}}
    connection = SimpleNamespace(cursor=lambda: nullcontext(None))
    ledger = SimpleNamespace(workspace=tmp_path, store=SimpleNamespace(connection=lambda: nullcontext(connection)),
                             _read=lambda _: (state,None,None), mandate=lambda _:mandate)
    monkeypatch.setattr(runner, '_signed_service_scope', lambda *_: ({'store_prefix':'qr_test_', 'archive_root':str(root),
                                                                    'environment':'engineering'}, plans, {}, {'candidates':list('12345')}))
    monkeypatch.setattr(runner, 'verify_ref',lambda ref, _: Path(ref['path']))
    monkeypatch.setattr(runner, 'CentralStore',lambda **kw: None)
    monkeypatch.setattr(runner, 'MySQLJobs',lambda *a: jobs)
    monkeypatch.setattr(runner, '_installed',lambda *_: (root,{}))
    monkeypatch.setattr(runner, '_current',lambda *_: task)
    calls = []
    monkeypatch.setattr(runner, 'prepare_session', lambda *a, **kw: calls.append('restore'))
    expected = [{'comparison_id':str(i)} for i in range(40)]
    def freeze(*a, **kw):
        calls.append('freeze')
        task['comparisons'] = [{'kind':'campaign', 'comparison_id': str(i),
                                'account_root':str(root/'native-comparisons'/'co'/'_accounts')}
                               for i in range(40)]
    pub = runner.publication
    monkeypatch.setattr(pub, '_archive_files',lambda *_: None)
    monkeypatch.setattr(pub, 'prepare_freeze',lambda *_: expected)
    monkeypatch.setattr(pub, 'freeze',freeze)
    monkeypatch.setattr(pub, '_publish_frozen_rows',lambda *a, **kw: expected)
    def execute(instance, build, request):
        assert 'freeze' in calls
        job = submit(build,request)
        job['state'] = 'succeeded'
        return job
    monkeypatch.setattr(runner, '_submit',execute)
    monkeypatch.setattr(pub,'collect',lambda *a, **kw: calls.append('collect'))
    monkeypatch.setattr(pub,'publish',lambda *a, **kw: calls.append('publish'))
    monkeypatch.setattr(runner,'close_session',lambda *a, **kw: {'run_id':task_id,'result_ref':'final'})
    args = SimpleNamespace(task_id=task_id, instance='test', apply=False, no_wait=True,
                           review_output=None, analysis=None, closeout=None)
    assert runner._advance(ledger,args,tmp_path,task)['stage'] == 'freeze'
    assert calls == [] and not rows
    args.apply = True
    assert runner._advance(ledger,args,tmp_path,task)['stage'] == 'needs_economic_analysis'
    assert calls == ['restore','freeze','collect'] and len(rows) == 8
    args.analysis = tmp_path/'input.json'
    args.analysis.write_text('{}')
    args.closeout = tmp_path/'closeout.json'
    args.closeout.write_text(json.dumps({'conclusion':'reviewed', 'evidence_refs':[]}))
    assert runner._advance(ledger,args,tmp_path,task)['result_ref'] == 'final'
    assert calls[-2:] == ['collect','publish'] and len(rows) == 8
    assert len(json.loads((root/'service-runs.json').read_text())) == 8
    assert json.loads((root/'collect-retry1-wall.json').read_bytes())['returncode'] == 0


@pytest.mark.parametrize('status, restores', [('completed', True), ('active', False)])
def test_restore_never_displaces_another_active_task(tmp_path, monkeypatch, status, restores):
    previous = {'run_id': 'older', 'status': status}
    ledger = SimpleNamespace(store=SimpleNamespace(get=lambda *_: (previous, canonical_hash(previous))))
    pointer = tmp_path/'pointer.json'
    pointer.write_text(json.dumps({'run_id': 'older', 'path': str(tmp_path/'missing')}))
    monkeypatch.setattr(runner, '_pointer', lambda *_: pointer)
    calls = []
    monkeypatch.setattr(runner, 'prepare_session', lambda ledger, **kw: calls.append(kw))
    if restores:
        runner._restore_pointer(ledger, 'requested')
        assert calls == [{'run_id': 'requested', 'resume': True}]
    else:
        with pytest.raises(ServiceError, match='active_task_differs'):
            runner._restore_pointer(ledger, 'requested')
        assert not calls


def test_poll_rereads_authenticated_records_only_on_terminal_hint(queue, monkeypatch):
    task, plans, rows, jobs, submit = queue
    original = runner.service_runs(task, plans, jobs, submit)
    polls = []

    def statuses(principal, ids):
        assert principal == 'research' and ids == {r['run_id'] for r in original.values()}
        polls.append(1)
        if len(polls) == 2:
            for row in rows.values():
                row['state'] = 'succeeded'
        return {r['run_id']: r['state'] for r in rows.values()}

    monkeypatch.setattr(runner.time, 'sleep', lambda _: None)
    jobs.states = statuses
    done = runner.wait_for_service(task, plans, jobs, original)
    assert len(polls) == 2 and all(row['state'] == 'succeeded' for row in done.values())
    jobs.states = lambda *_: {}
    with pytest.raises(ServiceError, match='polled_suite_differs'):
        runner.wait_for_service(task, plans, jobs, original)


def test_published_delivery_can_close_without_local_service_install(queue, tmp_path, monkeypatch):
    task_id, plans, _, _, _ = queue
    study = tmp_path/task_id/'round'
    study.mkdir(parents=True)
    folder = study/'native-comparisons'
    task = {'run_id':task_id, 'status':'active', 'mandate_sha256':'m',
            'comparisons':[{'kind':'campaign', 'comparison_id':str(i),
                            'account_root':str(folder/'continuous'/'_accounts')} for i in range(40)],
            'deliveries':[{'comparison_id':str(i), 'status':'completed'} for i in range(40)]}
    state = {'active_version':0, 'versions':[{'sha256':'m'}]}
    cfg = {'runtime_ref':{'path':str(study/'runtime')}, 'definition_ref':{'path':str(study/'definition')}}
    ledger = SimpleNamespace(workspace=tmp_path,
                             store=SimpleNamespace(connection=lambda: nullcontext(
                                 SimpleNamespace(cursor=lambda: nullcontext(None)))),
                             _read=lambda _: (state,None,None),
                             mandate=lambda _: {'target':'base','benchmarks':{'base':{'config':cfg}}})
    monkeypatch.setattr(runner, '_signed_service_scope', lambda *_: (
        {'store_prefix':'qr_test_', 'archive_root':str(study), 'environment':'engineering'},
        plans, {}, {'candidates':list('12345')}))
    monkeypatch.setattr(runner, 'verify_ref', lambda ref, _: Path(ref['path']))
    monkeypatch.setattr(runner, 'CentralStore', lambda **kw: None)
    monkeypatch.setattr(runner, 'MySQLJobs', lambda *a: None)
    monkeypatch.setattr(runner, 'delivered_suites', lambda *a: {'continuous':{'run_id':'signed'}})
    monkeypatch.setattr(runner, '_restore_pointer', lambda *a: None)
    monkeypatch.setattr(runner, '_current', lambda *a: task)
    monkeypatch.setattr(runner, '_installed', lambda *a: pytest.fail('installed release was required'))
    monkeypatch.setattr(runner, 'service_runs', lambda *a: pytest.fail('service queue was required'))
    monkeypatch.setattr(runner, '_closeout', lambda *a: {'run_id':task_id, 'result_ref':'final'})
    closeout = study/'closeout-input.json'
    closeout.write_text('{}')
    args = SimpleNamespace(task_id=task_id, instance=None, apply=True, no_wait=False,
                           review_output=None, analysis=None, closeout=closeout)
    assert runner._advance(ledger, args, tmp_path, task)['result_ref'] == 'final'


def test_complete_closeout_input_is_frozen_and_checked(tmp_path, monkeypatch):
    task_id = 'research-'+'2'*32
    requested = {'conclusion':'done', 'evidence_refs':[{'path':'a','sha256':'b'}],
                 'report_dirs':['reports/'+task_id],
                 'document_metadata':{'docs/example.md':{'status':'current', 'purpose':'contract',
                                                          'retention_reason':'active rule'}}}
    source = tmp_path/'closeout-input.json'
    source.write_text(json.dumps(requested))
    observed = {}
    def close(ledger, **kwargs):
        observed.update(kwargs)
        return {'run_id':task_id, 'result_ref':'final'}
    monkeypatch.setattr(runner, 'close_session', close)
    study = tmp_path/'study'
    study.mkdir()
    ledger = SimpleNamespace(workspace=tmp_path)
    runner._closeout(ledger, study, task_id, source)
    binding = study/'closeout-binding.json'
    assert json.loads(binding.read_text()) == {'schema':'trend_closeout_input_v1',
                                                'task_id':task_id, 'input':requested}
    assert observed['evidence_refs'][-1]['sha256'] == runner.reference(binding)['sha256']
    frozen = {'evidence_refs':observed['evidence_refs']}
    runner._completed_closeout_input(ledger, {'run_id':task_id}, study/'native-comparisons', requested, frozen)
    changed = {**requested, 'document_metadata':{'docs/example.md':{'status':'historical'}}}
    with pytest.raises(ServiceError, match='published_closeout_differs'):
        runner._completed_closeout_input(ledger, {'run_id':task_id}, study/'native-comparisons', changed, frozen)


def test_closeout_retains_failed_request_on_document_registration(tmp_path, monkeypatch):
    study = tmp_path/'study'
    study.mkdir()
    ledger = SimpleNamespace(workspace=tmp_path)
    task = {'run_id': 'research-'+'3'*32}
    source = tmp_path/'input.json'
    original = {'conclusion': 'same result', 'evidence_refs': []}
    source.write_text(json.dumps(original))
    def fail(*args, **kwargs):
        raise ValueError('missing document metadata')
    monkeypatch.setattr(runner, 'close_session', fail)
    with pytest.raises(ValueError, match='missing document'):
        runner._closeout(ledger, study, task['run_id'], source)
    first = (study/'closeout-binding.json').read_bytes()
    supplied = {**original, 'document_metadata': {'docs/goals.md': {'status': 'current'}}}
    source.write_text(json.dumps(supplied))
    observed = {}
    def complete(ledger, **kwargs):
        observed.update(kwargs)
        return task
    monkeypatch.setattr(runner, 'close_session', complete)
    runner._closeout(ledger, study, task['run_id'], source)
    assert (study/'closeout-binding.json').read_bytes() == first
    assert len(list(study.glob('closeout-binding-*.json'))) == 1
    runner._completed_closeout_input(ledger, task, study/'native-comparisons', supplied, observed)
    with pytest.raises(ServiceError, match='published_closeout_differs'):
        runner._completed_closeout_input(ledger, task, study/'native-comparisons', original, observed)
    source.write_text(json.dumps({**supplied, 'conclusion': 'changed'}))
    with pytest.raises(ServiceError, match='frozen_closeout_differs'):
        runner._closeout(ledger, study, task['run_id'], source)


def test_legacy_closeout_checks_document_metadata_and_rejects_new_directories(tmp_path):
    task_id = 'research-'+'3'*32
    ledger = SimpleNamespace(workspace=tmp_path)
    task = {'run_id':task_id}
    requested = {'conclusion':'old', 'evidence_refs':[{'path':'original','sha256':'digest'}],
                 'report_dirs':['reports/'+task_id],
                 'document_metadata':{'docs/example.md':{'status':'current', 'purpose':'contract'}}}
    frozen = {'conclusion':'old', 'evidence_refs':[{'path':'original','sha256':'digest','bytes':10}], 'timing_logs':[],
              'documents':[{'path':'docs/example.md', 'status':'current', 'purpose':'contract'}]}
    runner._completed_closeout_input(ledger, task, tmp_path/'study'/'native-comparisons', requested, frozen)
    with pytest.raises(ServiceError, match='reports_unverifiable'):
        runner._completed_closeout_input(ledger, task, tmp_path/'study'/'native-comparisons',
                                         {**requested, 'report_dirs':['reports/another']}, frozen)
    with pytest.raises(ServiceError, match='document_unverifiable'):
        runner._completed_closeout_input(ledger, task, tmp_path/'study'/'native-comparisons',
                                         {**requested, 'document_metadata':{'docs/example.md':{'status':'proposal'}}}, frozen)


def test_completed_readback_uses_central_refs_when_original_paths_are_absent(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'COHORTS', ('continuous',))
    task_id = 'research-'+'4'*32
    folder = tmp_path/task_id/'round'/'native-comparisons'
    old_result = folder/'continuous'/'item'/'items'/'item'/'result.json'
    old_account = folder/'continuous'/'_accounts'
    spec = {'kind':'campaign', 'comparison_id':'cid', 'item_id':'item',
            'account_root':str(old_account), 'result_path':str(old_result)}
    delivery = {'comparison_id':'cid', 'status':'completed',
                'result_ref':{'path':str(old_result), 'sha256':'result'}}
    task = {'run_id':task_id, 'mandate_sha256':'m', 'comparisons':[spec], 'deliveries':[delivery]}
    state = {'versions':[{'sha256':'m', 'mandate':{'frozen':True}}]}
    connection = SimpleNamespace(cursor=lambda: nullcontext(None))
    ledger = SimpleNamespace(workspace=tmp_path,
                             store=SimpleNamespace(connection=lambda: nullcontext(connection)),
                             _read=lambda _: (state, None, None),
                             status=lambda: pytest.fail('read-only path entered status write stream'))
    plan = {'accounts':[{'role':'candidate_role', 'cohort':'continuous', 'scenario':'normal'}],
            'trial_id':'trial'}
    native = {'account_id':'account-id', 'identity':{'frozen':True}}
    workload = {'native_accounts':{'candidate:normal':native}, 'base_equivalences':{}}
    campaign = {'account_jobs':[('candidate:normal','candidate',1.,1,False)]}
    member = 'accounts/account-id/manifest.json'
    claim = {'role':'candidate_role', 'cohort':'continuous', 'scenario':'normal',
             'computation_id':'account-id', 'evidence':[{'path':member,'sha256':'account','bytes':10}]}
    manifest = {'run_id':'5'*32, 'accounts':[claim], 'evaluation':{'qualification':{}},
                'environment':'engineering', 'artifact_ref':{'sha256':'artifact'}}
    signed = {'verification_ref':{'path':'missing-verification','sha256':'proof'}}
    result = {'status':'completed', 'item_id':'item', 'delivery_comparison_id':'cid',
              'deployment_allowed':False, 'accounts':{'candidate:normal':{
                  **native, 'audit':{'status':'passed'}, 'manifest_sha256':'account',
                  'reused':True, 'cache_origin':'signed_service'}},
              'base_accounts':{}, 'base_equivalences':{}, 'qualification':{}, 'signed_service':signed}
    files = {}
    for key, value in (('result',result), ('proof',{'verified_accounts':1, 'run_id':'5'*32,
                      'trial_id':'trial', 'scope':'engineering', 'artifact':{'sha256':'artifact'}}),
                       ('account',{'identity':native['identity'], 'audit':{'status':'passed'}}),
                       ('bundle',{'files':{member:{'sha256':'account', 'byte_size':10}}})):
        path = tmp_path/(key+'.json')
        path.write_text(json.dumps(value))
        files[key] = path
    assert not old_result.exists() and not (old_account/member).exists()
    monkeypatch.setattr(runner, '_signed_service_scope', lambda *_: ({}, {'continuous':plan}, {},
                                                                    {'candidates':{'item':'candidate_role'}}))
    monkeypatch.setattr(runner, '_signed_service_spec', lambda *_: (
        'continuous', plan, 'candidate_role', campaign, workload))
    monkeypatch.setattr(runner, 'verify_ref', lambda ref, _: files[ref['sha256']])
    monkeypatch.setattr(runner, 'final_result', lambda *a, **kw: None)
    monkeypatch.setattr(runner.publication, '_review_attestation', lambda *a: (manifest, files['bundle']))
    found = runner.delivered_suites(ledger, task, folder)
    assert found['continuous']['run_id'] == '5'*32
    manifest['accounts'][0]['role'] = 'wrong'
    with pytest.raises(ServiceError, match='suite_inventory_differs'):
        runner.delivered_suites(ledger, task, folder)
