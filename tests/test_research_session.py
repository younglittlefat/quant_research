from pathlib import Path
from types import SimpleNamespace
from contextlib import nullcontext
import json
import sys
import pytest

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, RunStore, read_json, write_json, timing_context
from quant_research.adapters.research_efficiency import summarize, timestamp
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.continuity import session
from quant_research.continuity.execution import provider_call
from test_continuity import setup_case, direction, trial


def test_runtime_preflight_precedes_task_clock(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    def missing():
        raise ValueError('unclassified runtime')
    monkeypatch.setattr(session, 'flow_identity', missing)
    with pytest.raises(ValueError, match='unclassified runtime'):
        session.prepare_session(ledger, run_id='missing-runtime')
    assert not (tmp_path/'artifacts/research-sessions/missing-runtime').exists()


def test_startup_recovery_keeps_original_clock_and_history(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    original = session.git_documents
    def interrupt(workspace):
        raise OSError('interrupted before session publication')
    monkeypatch.setattr(session, 'git_documents', interrupt)
    with pytest.raises(OSError, match='before session publication'):
        session.prepare_session(ledger, run_id='partial-start')
    root = tmp_path/'artifacts/research-sessions/partial-start'
    clock, history = (root/'timing.jsonl').read_bytes(), (root/'history.json').read_bytes()
    monkeypatch.setattr(session, 'git_documents', original)
    task = session.prepare_session(ledger, run_id='partial-start', recover_start=True)
    assert task['started_at'] == json.loads(clock.splitlines()[0])['at']
    assert (root/'timing.jsonl').read_bytes() == clock
    assert (root/'history.json').read_bytes() == history
    with pytest.raises(EvidenceError, match='unfinished task'):
        session.prepare_session(ledger, run_id='partial-start', recover_start=True)


def test_startup_recovery_rejects_changed_history(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    original = session.git_documents
    def interrupt(workspace):
        raise OSError('interrupted before session publication')
    monkeypatch.setattr(session, 'git_documents', interrupt)
    with pytest.raises(OSError):
        session.prepare_session(ledger, run_id='changed-start')
    root = tmp_path/'artifacts/research-sessions/changed-start'
    write_json(root/'history.json', {'invented': 'history'})
    clock = (root/'timing.jsonl').read_bytes()
    monkeypatch.setattr(session, 'git_documents', original)
    with pytest.raises(EvidenceError, match='startup history changed'):
        session.prepare_session(ledger, run_id='changed-start', recover_start=True)
    assert (root/'timing.jsonl').read_bytes() == clock
    assert not (root/'session.json').exists()


def test_history_preparation_can_resume_after_failure_before_write(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    original = session.history_view
    def unavailable(*args):
        raise OSError('source unavailable')
    monkeypatch.setattr(session, 'history_view', unavailable)
    with pytest.raises(OSError):
        session.prepare_session(ledger, run_id='history-retry')
    root = tmp_path/'artifacts/research-sessions/history-retry'
    timing = root/'timing.jsonl'
    original_clock = timing.read_bytes()
    assert not (root/'history.json').exists()
    monkeypatch.setattr(session, 'history_view', original)
    restored = session.prepare_session(ledger, run_id='history-retry', recover_start=True)
    assert timing.read_bytes().startswith(original_clock)
    assert restored['started_at'] == json.loads(original_clock.splitlines()[0])['at']
    assert (root/'history.json').is_file()


def test_wrong_checkout_rejected_before_state_or_task_write(tmp_path):
    (tmp_path/'src/quant_research').mkdir(parents=True)
    ledger = SimpleNamespace(workspace=tmp_path, status=lambda: pytest.fail('must reject before reading or writing state'))
    for action in (lambda: session.prepare_session(ledger),
                   lambda: session.prepare_session(ledger, resume=True),
                   lambda: session.load_session(ledger)):
        with pytest.raises(EvidenceError, match='another checkout'):
            action()
    assert not (tmp_path/'artifacts').exists()


def test_workspace_runtime_accepts_current_source_and_isolated_output(tmp_path):
    root = Path(session.__file__).resolve().parents[3]
    assert session.verify_workspace_runtime(root)['source_root'] == str(root/'src/quant_research')
    assert session.verify_workspace_runtime(tmp_path)['workspace'] == str(tmp_path.resolve())


def test_cli_rejects_editable_import_from_other_checkout(tmp_path):
    import os
    import subprocess
    (tmp_path/'src/quant_research').mkdir(parents=True)
    env = {**os.environ, 'PYTHONPATH': str(Path(session.__file__).resolve().parents[2])}
    result = subprocess.run([sys.executable, '-m', 'quant_research.cli', 'research', 'task',
                             '--lane', 'adaptive_etf_rotation', '--workspace', str(tmp_path)],
                            cwd=tmp_path, env=env, text=True, encoding='utf-8', capture_output=True)
    assert result.returncode != 0
    assert 'another checkout' in result.stdout+result.stderr
    assert not (tmp_path/'artifacts').exists()


def test_session_resume_and_guard_do_not_reenter_ledger_transaction(tmp_path):
    ledger, _, _ = setup_case(tmp_path)
    prepared = session.prepare_session(ledger, run_id='task', round_scope='Review the registered lane and stop after this round.')
    resumed = session.prepare_session(ledger, resume=True)
    assert prepared['started_at'] == resumed['started_at'] and prepared['run_id'] == resumed['run_id']
    state = ledger.status()['state']
    state['versions'][state['active_version']]['mandate']['efficiency_policy'] = {'require_session': True}
    ledger.status = lambda: pytest.fail('guard cannot re-enter a state transaction')
    card = {'classification': 'inherited', 'history_refs': [prepared['history_ref']]}
    assert session.require_session(ledger, state, payload=card)['run_id'] == 'task'
    with pytest.raises(EvidenceError, match='classification'):
        session.require_session(ledger, state, payload={})
    with pytest.raises(EvidenceError, match='representative'):
        session.require_session(ledger, state, batch=True)


def test_automatic_task_links_and_typed_evidence(tmp_path, monkeypatch):
    ledger, _, _ = setup_case(tmp_path)
    task = session.prepare_session(ledger, run_id='linked')
    with session.session_scope(ledger):
        child = ResearchTiming(tmp_path/'worker.jsonl', run_id='worker', lane='trend_following')
        child.start_task()
        with child.stage('work'):
            RunStore(tmp_path/'run').event('account_result', new_accounts=1, reused_accounts=0)
        child.finish_task()
    session.record_evidence(ledger, evidence_kind='targets', evidence_refs=[task['history_ref']])
    body, path, _ = session.load_session(ledger)
    result = summarize(session.task_logs(body, path))
    row = result['overview'][0]
    assert len(result['overview']) == 1 and row['run_id'] == 'linked'
    assert row['new_accounts'] == 1 and row['first_target_evidence_seconds'] is not None
    assert row['first_comparable_evidence_seconds'] is None and row['delivered_mechanisms'] is None
    assert not timing_context().get('root_run_id')


def test_efficiency_checkpoint_blocks_then_accepts_exact_recorded_review(tmp_path):
    ledger, _, _ = setup_case(tmp_path)
    task = session.prepare_session(ledger, run_id='checkpoint', round_scope='Complete the recorded research round.')
    state = ledger.status()['state']
    state['versions'][state['active_version']]['mandate']['efficiency_policy'] = {'require_session': True}
    ids = ['source1', 'source2', 'source3']
    state['trials'] = {name: {'trial_id': name, 'stage': 'source_check', 'status': 'completed',
                            'planned_at': task['started_at']} for name in ids}
    trigger = canonical_hash({'reason': 'three_source_steps_without_economic_trial', 'trials': ids})
    with pytest.raises(EvidenceError, match='recorded review'):
        session.require_session(ledger, state)
    session.record_review(ledger, trigger=trigger, reason='Sources are now available.',
                          gap='The registered economic comparison remains.',
                          alternative='Use the already admitted inputs.')
    assert session.require_session(ledger, state)['run_id'] == task['run_id']


def test_optional_log_failure_preserves_original_research_error(tmp_path, monkeypatch):
    timer = ResearchTiming(tmp_path/'timing', run_id='x', lane='fixture')
    original = Path.open
    def fail_log(path, *a, **kw):
        if path == timer.path or path == timer.path.with_suffix('.writing'): raise PermissionError('fixture')
        return original(path, *a, **kw)
    monkeypatch.setattr(Path, 'open', fail_log)
    with pytest.warns(RuntimeWarning, match='incomplete'):
        with pytest.raises(EvidenceError, match='original audit failure'):
            with timer.stage('account'):
                raise EvidenceError('audit', 'original audit failure')
    assert timer.observation_incomplete
    with pytest.raises(PermissionError): write_json(timer.path, {'mandatory': True})
    assert summarize([timer.path])['incomplete'][0]['reason'] == 'missing_or_unreadable_log'


def test_legacy_timestamps_and_explicit_child_mapping(tmp_path):
    assert timestamp('2026-09-16T00:00:00.1234567Z') == timestamp('2026-09-16T00:00:00.123456Z')
    assert timestamp({}) is None
    path=tmp_path/'legacy.jsonl'
    rows=[{'run_id':'root','lane':'lane','event':'task_started','at':'2026-01-01T00:00:00Z'},
          {'run_id':'root','lane':'lane','event':'task_finished','at':'2026-01-01T00:00:05Z'},
          {'run_id':'child','lane':'lane','event':'phase_started','phase':'reading','at_utc':'2026-01-01T00:00:01.0000000Z'},
          {'run_id':'child','lane':'lane','event':'phase_finished','phase':'reading','at_utc':'2026-01-01T00:00:04.0000000Z','wall_seconds':3}]
    path.write_text('\n'.join(json.dumps(r) for r in rows))
    before=path.read_bytes()
    result=summarize([path], task_links={'child':{'run_id':'root','lane':'lane'}})
    assert result['overview'][0]['covered_seconds'] == 3 and path.read_bytes() == before


def test_partial_observation_does_not_block_finishing_task(tmp_path):
    timer=ResearchTiming(tmp_path/'clock.jsonl',run_id='partial',lane='fixture')
    timer.start_task()
    with timer.path.open('a') as stream: stream.write('{"partial":\n')
    with pytest.warns(RuntimeWarning,match='incomplete'): timer.finish_task()
    result=summarize([timer.path])
    assert result['overview'][0]['task_clock_valid']
    assert result['incomplete'][0]['reason']=='invalid_or_partial_json'


def test_actual_dependency_mismatch_and_frozen_restore(tmp_path, monkeypatch):
    import types
    name='fixture_economic_module'
    old=tmp_path/'old.py'; old.write_text('VALUE=1\n')
    new=tmp_path/'new.py'; new.write_text('VALUE=2\n')
    entry=tmp_path/'provider.py'; entry.write_text('import fixture_economic_module as e\ndef prepare(request): return {"value":e.VALUE}\n')
    loaded=types.ModuleType(name); loaded.__file__=str(new); loaded.VALUE=2
    monkeypatch.setitem(sys.modules,name,loaded)
    provider={'entrypoint':session.reference(entry),'dependencies':[session.reference(old)],'function':'prepare','config':{},
              'dependency_modules':{name:session.reference(old)}}
    with pytest.raises(EvidenceError,match='actual imported dependency'):
        provider_call(provider,{'require_dependency_modules':True},tmp_path)
    provider['dependency_mode']='frozen'
    result=provider_call(provider,{'require_dependency_modules':True},tmp_path)
    assert result['value']==1 and sys.modules[name] is loaded
    assert result['_dependency_receipt']['economic_modules'][0]['sha256']==session.reference(old)['sha256']
    assert 'runner.py' in result['_dependency_receipt']['shared_runtime']


class ArchiveFixture(CentralStore):
    """No SQL substitute for production; bounded CAS behavior for recovery faults."""
    def __init__(self, root):
        super().__init__(archive_root=root)
        self.root=root; self.root.mkdir(); self.frozen=0; self.records={}
        # The real readonly inventory path asks its store for a reader factory.
        # This file-backed fixture has no SQL connection to clone.
        self.measurements={'connections':0}
        self.inventory_read_factory=lambda:self
    def batch_connections(self):
        from contextlib import nullcontext
        return nullcontext(self)
    def stage_object(self,path,expected=None):
        import shutil
        ref=session.reference(path); dest=self.root/ref['sha256']
        assert expected is None or expected == ref['sha256']
        if not dest.exists(): shutil.copyfile(path,dest)
        assert session.reference(dest)['sha256'] == ref['sha256']
        return {'sha256':ref['sha256']}
    def register_objects(self,objects): pass
    def object_path(self,digest): return self.root/digest
    def resolve(self,digest): return self.root/digest
    def resolve_many(self,digests):
        from quant_research.adapters.storage import file_hash
        result = {d:self.resolve(d) for d in digests}
        assert all(file_hash(p)==d for d,p in result.items())
        return result
    def freeze_tree(self,root):
        self.frozen+=1
        rows={p.relative_to(root).as_posix():self.stage_object(p) for p in root.rglob('*') if p.is_file() and p.name!='artifact_bundle.json'}
        path=root/'artifact_bundle.json'; write_json(path,{'schema':1,'files':rows})
        return self.stage_object(path)
    def restore_tree(self,digest,destination):
        import shutil
        for name,ref in read_json(self.resolve(digest))['files'].items():
            target=destination/name; target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(self.resolve(ref['sha256']),target)
    def put(self,kind,key,body,expected=None):
        value=json.loads(json.dumps(body)); self.records[(kind,key)]=(value,canonical_hash(value)); return canonical_hash(value)
    def get(self,kind,key): return self.records[(kind,key)]
    def latest_completed_session(self,lane):
        rows=[v for (kind,_),v in self.records.items() if kind=='research_session'
              and v[0]['lane']==lane and v[0]['scope']=='research' and v[0]['status']=='completed']
        return max(rows,key=lambda v:v[0]['started_at']) if rows else None


def test_closeout_recovery_does_not_repeat_freeze_or_reset_clock(tmp_path, monkeypatch):
    ledger,_,_=setup_case(tmp_path/'lane')
    ledger.store=ArchiveFixture(tmp_path/'archive')
    task=session.prepare_session(ledger,run_id='close',scope='historical_diagnostic')
    evidence=tmp_path/'result.json'; write_json(evidence,{'result':'no promotion'})
    args={'evidence_refs':[session.reference(evidence)],'conclusion':'historical diagnosis'}
    original=session._finish_closeout
    monkeypatch.setattr(session,'_finish_closeout',lambda *a,**k: (_ for _ in ()).throw(RuntimeError('crash after receipt')))
    with pytest.raises(RuntimeError,match='crash'): session.close_session(ledger,**args)
    monkeypatch.setattr(session,'_finish_closeout',original)
    session.close_session(ledger,**args)
    result=session.close_session(ledger,**args)
    assert result['already_published'] and ledger.store.frozen==1
    assert result['task_status']=='completed' and result['final_timing']['overview'][0]['task_clock_valid']
    assert result['final_timing']['overview'][0]['status']=='completed'
    assert ledger.store.get('operational_review',task['lane']+'/close')[0]['final_clock']==result['final_clock']
    body, _, _ = session.load_session(ledger)
    closeout_ref = body['closeout_ref']
    assert session.reference(ledger.store.resolve(closeout_ref['sha256']))['sha256'] == closeout_ref['sha256']
    Path(closeout_ref['path']).unlink()
    original_verify = session.verify_ref
    monkeypatch.setattr(session, 'verify_ref', lambda ref, workspace:
        ledger.store.resolve(ref['sha256']) if ref == closeout_ref else original_verify(ref, workspace))
    assert session.close_session(ledger, **args)['already_published']
    events=[json.loads(line) for line in Path(task['timing_path']).read_text().splitlines()]
    assert sum(e['event']=='task_started' for e in events)==sum(e['event']=='task_finished' for e in events)==1


@pytest.mark.parametrize('lane, mode, workers', [('trend_following', 'signed_service_batch_v1', 4),
                                                ('trend_following', None, None),
                                                ('another_lane', 'signed_service_batch_v1', None)])
def test_first_closeout_opts_into_parallel_archive_only_for_signed_trend(tmp_path, monkeypatch, lane, mode, workers):
    class ArchiveReached(Exception):
        pass

    evidence = tmp_path / 'evidence.json'
    write_json(evidence, {'result': 'fixture'})
    ref = session.reference(evidence)
    body = {'lane': lane, 'run_id': 'fixture', 'scope': 'research', 'round_scope': 'fixture',
            'status': 'active', 'started_at': '2026-12-03', 'deliveries': [{'result_ref': ref}]}

    def archive(refs, workspace, **kwargs):
        assert refs == [ref] and workspace == tmp_path
        assert kwargs.get('io_workers') == workers
        raise ArchiveReached

    ledger = SimpleNamespace(workspace=tmp_path, store=SimpleNamespace(archive_evidence=archive),
                             status=lambda: {'state': {'lease': None, 'trials': {}}},
                             mandate=lambda state: {'efficiency_policy': {'execution_mode': mode}})
    monkeypatch.setattr(session, 'task_logs', lambda *args, **kwargs: ())
    monkeypatch.setattr(session, 'export', lambda *args: None)
    with pytest.raises(ArchiveReached):
        session._prepare_closeout(ledger, body, tmp_path / 'session.json',
                                  SimpleNamespace(stage=lambda name: nullcontext()), [ref], (), 'fixture', (), None)


def test_closeout_collects_reports_and_delivery_evidence_but_requires_round_completion(tmp_path):
    ledger,_,_=setup_case(tmp_path/'lane')
    ledger.store=ArchiveFixture(tmp_path/'archive')
    task=session.prepare_session(ledger,run_id='documents',round_scope='Screen known mechanisms, report all blockers and stop.')
    report=ledger.workspace/'reports/documents/README.md'; report.parent.mkdir(parents=True)
    report.write_text('# No eligible replacement\nData gap retained.',encoding='utf-8')
    evidence=ledger.workspace/'screen.json'; write_json(evidence,{'status':'blocked','reason':'source unavailable'})
    args={'conclusion':'No candidate admitted; account path not triggered.','evidence_refs':[session.reference(evidence)]}
    with pytest.raises(EvidenceError,match='deliveries'): session.close_session(ledger,**args)
    session.record_delivery(ledger,item_id='screen',classification='unknown',status='blocked',result_ref=session.reference(evidence))
    with pytest.raises(EvidenceError,match='research delivery incomplete') as failure:
        session.close_session(ledger,**args)
    assert failure.value.context['N'] == failure.value.context['M'] == failure.value.context['R'] == 0
    assert session.load_session(ledger)[0]['status'] == 'active'
    assert not any(e['event']=='task_finished' for e in ResearchTiming(task['timing_path'],run_id=task['run_id'],lane=task['lane'])._task_events())


def test_delivery_checks_trial_identity_and_closeout_missing_trial(tmp_path):
    ledger,_,dates=setup_case(tmp_path/'lane')
    session.prepare_session(ledger,run_id='trial-delivery',round_scope='One registered trial and its terminal result.')
    t=trial(ledger,dates); ledger.plan(t)
    evidence=ledger.workspace/'trial-result.json'; write_json(evidence,{'trial_id':'T1','parent_mechanism':'wrong'})
    with pytest.raises(EvidenceError,match='trial identity'): session.record_delivery(ledger,item_id='x',classification='inherited',status='completed',result_ref=session.reference(evidence),trial_id='T2')
    snapshot=ledger.status(); snapshot['state']['trials']['T1']['status']='blocked'
    snapshot['state']['trials']['T1']['reflection']={k:'fixture terminal explanation' for k in ('observed','explanation','next_action','memory_application')}
    ledger.status=lambda:snapshot
    with pytest.raises(EvidenceError,match='parent'): session.record_delivery(ledger,item_id='x',classification='inherited',status='blocked',result_ref=session.reference(evidence))
    screen=ledger.workspace/'screen.json'; write_json(screen,{'blocked':True})
    session.record_delivery(ledger,item_id='screen',classification='unknown',status='blocked',result_ref=session.reference(screen))
    with pytest.raises(EvidenceError,match='missing task deliveries'): session.close_session(ledger,conclusion='blocked',evidence_refs=[session.reference(screen)])


def test_changed_docs_are_scoped_and_require_declared_purpose(tmp_path, monkeypatch):
    import os
    import subprocess
    from quant_research.continuity.documents import git_documents, collect_documents
    # NAS fixtures may have the server owner's SID. Trust only this test's
    # newly created repository, for its subprocess lifetime; never global Git.
    index = int(os.environ.get('GIT_CONFIG_COUNT', '0'))
    directory = tmp_path.resolve().as_posix()
    monkeypatch.setenv('GIT_CONFIG_COUNT', str(index + 1))
    monkeypatch.setenv('GIT_CONFIG_KEY_'+str(index), 'safe.directory')
    monkeypatch.setenv('GIT_CONFIG_VALUE_'+str(index),
                       '%(prefix)/'+directory if directory.startswith('//') else directory)
    def git(*args): subprocess.run(['git',*args],cwd=tmp_path,check=True,capture_output=True)
    git('init'); git('config','user.name','Fixture'); git('config','user.email','fixture@example.invalid')
    docs=tmp_path/'docs'; docs.mkdir(); old=docs/'old.md'; old.write_text('# Existing rule\n')
    git('add','.'); git('commit','-m','base')
    body={'run_id':'one','lane':'fixture','document_baseline':git_documents(tmp_path)}
    git('mv','docs/old.md','docs/renamed.md')
    assert set(git_documents(tmp_path,body['document_baseline']['head'])['files'])=={'docs/renamed.md'}
    git('mv','docs/renamed.md','docs/old.md')
    new=docs/'new.md'; new.write_text('# One-off plan\n')
    with pytest.raises(EvidenceError,match='changed docs'): collect_documents(body,tmp_path,[])
    refs,rows=collect_documents(body,tmp_path,[],document_metadata={'docs/new.md':{'purpose':'Frozen path referenced by plan','status':'historical','retention_reason':'Preserve registered path'}})
    assert len(rows)==1 and rows[0]['path']=='docs/new.md' and rows[0]['status']=='historical'
    assert not refs and rows[0]['storage']=='git'
    # A document actually frozen as an input stays in the evidence archive.
    input_ref=session.reference(new)
    refs,rows=collect_documents(body,tmp_path,[input_ref],document_metadata={'docs/new.md':{'purpose':'Frozen research input','status':'historical','retention_reason':'Keep original input'}})
    assert refs==[input_ref] and rows[0]['storage']=='research_evidence'
    report=tmp_path/'reports/one/review.md'; report.parent.mkdir(parents=True)
    report.write_text('# Actual economic review\n')
    refs,rows=collect_documents(body,tmp_path,[],document_metadata={'docs/new.md':{'purpose':'Guideline','status':'current','retention_reason':'Git history'}})
    assert len(refs)==1 and Path(refs[0]['path'])==report
    assert {r['path']:r['storage'] for r in rows}=={'docs/new.md':'git','reports/one/review.md':'research_evidence'}
    with pytest.raises(EvidenceError,match='task folder'): collect_documents(body,tmp_path,[],report_dirs=['docs'])


def test_representative_recovery_validates_tail_without_replay(tmp_path, monkeypatch):
    from quant_research.continuity.execution import request_for, prepare
    from quant_research.continuity.representative import validate_delivery
    from quant_research.runner import account_identity,execute_account
    ledger,_,dates=setup_case(tmp_path/'lane',periods=30)
    t=trial(ledger,dates); ledger.plan(t)
    request=request_for(ledger.status()['state'],'T1',ledger.workspace)
    candidate=prepare(t['candidate'],request,ledger.workspace)
    adapter=candidate['adapter']
    original_replay = adapter.replay
    def replay_with_engine_receipt(*args, **options):
        tables, audit = original_replay(*args, **options)
        return tables, {**audit, 'engine_integrity': {'status': 'passed', 'emitted_by': 'replay'}}
    monkeypatch.setattr(adapter, 'replay', replay_with_engine_receipt)
    # The fixture has no public adapter dependency declaration; bind actual runtime.
    adapter.computation_dependencies=('markets/etf_account.py',)
    identity=account_identity(adapter,candidate['targets'],candidate['details'],cost=1.,delay=1,withdrawal=False)
    old=RunStore(tmp_path/'reference'); _,ref=execute_account(adapter,old,old,canonical_hash(identity),identity,candidate['targets'],candidate['details'],cost=1.,delay=1,withdrawal=False)
    archive=ArchiveFixture(tmp_path/'archive')
    kwargs=dict(root=tmp_path/'validation', reference_root=old.root,reference_account=ref,cost=1.,delay=1,store=archive,bindings={'model':'etf'})
    real=archive.freeze_tree; calls=[]
    def fail_once(root):
        calls.append(1)
        if len(calls)==1: raise OSError('archive unavailable')
        return real(root)
    monkeypatch.setattr(archive,'freeze_tree',fail_once)
    with pytest.raises(OSError,match='archive unavailable'): validate_delivery(lambda:candidate,**kwargs)
    monkeypatch.setattr(adapter,'replay',lambda *a,**k:pytest.fail('completed account must be reused'))
    report = tmp_path/'validation/evidence/report.json'
    original_report = report.read_bytes()
    original_audit = adapter.audit
    monkeypatch.setattr(adapter, 'audit', lambda *a, **kw: {**original_audit(*a, **kw), 'status': 'failed'})
    with pytest.raises(EvidenceError, match='overwrite frozen'):
        validate_delivery(lambda:candidate, **kwargs)
    monkeypatch.setattr(adapter, 'audit', original_audit)
    receipt=validate_delivery(lambda:candidate,**kwargs)
    assert report.read_bytes() == original_report
    assert read_json(report)['account']['audit']['engine_integrity']['emitted_by'] == 'replay'
    assert validate_delivery(lambda:pytest.fail('already validated'),**kwargs)==receipt
    body=read_json(receipt['path']); body['steps'].pop('report'); write_json(receipt['path'],body)
    with pytest.raises(EvidenceError,match='incomplete'): session.validate_representative(session.reference(receipt['path']),tmp_path)


def test_shared_preparation_names_every_consumer(tmp_path):
    from quant_research.lanes.adapters import Context
    context=Context(tmp_path)
    logs=[]
    for lane in ('adaptive_etf_rotation','new_registered_lane'):
        timer=ResearchTiming(tmp_path/(lane+'.jsonl'),run_id='multi',lane=lane); logs.append(timer.path)
        with timer.activate():
            assert context.get('shared',lambda:7)==7
    result=summarize(logs)
    assert len(result['shared_preparation'])==1
    assert result['shared_preparation'][0]['benefiting_lanes']==['adaptive_etf_rotation','new_registered_lane']


@pytest.mark.parametrize('archive_fails', [False, True])
def test_validation_receipt_and_step_originals_archive_before_registration(tmp_path, monkeypatch, archive_fails):
    from quant_research.continuity.execution import request_for, prepare
    from quant_research.continuity.representative import validate_delivery
    from quant_research.runner import account_identity, execute_account
    ledger, _, dates = setup_case(tmp_path/'lane', periods=30)
    ledger.store = ArchiveFixture(tmp_path/'archive')
    task = session.prepare_session(ledger, run_id='validation-archive', scope='engineering_fixture')
    t = trial(ledger, dates); ledger.plan(t)
    prepared = prepare(t['candidate'], request_for(ledger.status()['state'], 'T1', ledger.workspace), ledger.workspace)
    adapter = prepared['adapter']; adapter.computation_dependencies = ('markets/etf_account.py',)
    identity = account_identity(adapter, prepared['targets'], prepared['details'], cost=1., delay=1, withdrawal=False)
    old = RunStore(tmp_path/'reference')
    _, account = execute_account(adapter, old, old, canonical_hash(identity), identity,
        prepared['targets'], prepared['details'], cost=1., delay=1, withdrawal=False)
    root = tmp_path/'validation'
    ref = validate_delivery(lambda:prepared, root=root, reference_root=old.root,
        reference_account=account, cost=1., delay=1, store=ledger.store, bindings={'model':'etf'})
    receipt = read_json(ref['path'])
    refs = [ref, *[item for step in receipt['steps'].values() for item in step['evidence_refs']]]
    originals = {item['sha256']:Path(item['path']).read_bytes() for item in refs}
    before, _, before_revision = session.load_session(ledger)
    local_before = Path(task['session_path']).read_bytes()
    if archive_fails:
        def fail_archive(*args, **kwargs): raise OSError('validation archive unavailable')
        monkeypatch.setattr(ledger.store, 'archive_evidence', fail_archive)
        with pytest.raises(OSError, match='validation archive unavailable'):
            session.record_validation(ledger, ref)
        after, _, after_revision = session.load_session(ledger)
        assert after == before and after_revision == before_revision
        assert Path(task['session_path']).read_bytes() == local_before
        assert after['validation_ref'] is None
    else:
        assert session.record_validation(ledger, ref) == ref
        assert session.load_session(ledger)[0]['validation_ref'] == ref
        root.rename(tmp_path/'retained-validation')
        assert all(not Path(item['path']).exists() for item in refs)
        recovered = tmp_path/'sha-readback'; recovered.mkdir()
        for digest, raw in originals.items():
            source = ledger.store.resolve(digest)
            (recovered/digest).write_bytes(source.read_bytes())
            assert (recovered/digest).read_bytes() == raw
            assert session.reference(recovered/digest)['sha256'] == digest
