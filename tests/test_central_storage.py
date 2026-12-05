"""Failure and real-MySQL tests for shared authority, not strategy performance."""
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import uuid

import pytest
from quant_research.adapters.central import CentralStore, published_memory
from quant_research.adapters.central_learning import CentralLearningJournal
from quant_research.adapters.learning import LearningJournal
from quant_research.adapters.storage import file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import EvidenceError
from quant_research.core.experiment import canonical_hash
from test_continuity import setup_case, direction, trial


def test_latest_session_lookup_fetches_one_versioned_body_after_lane_scoped_selection(tmp_path, monkeypatch):
    """cb0c546bf: the ranking of long session records must never return all bodies."""
    store = CentralStore(prefix='qr_test_lookup_', archive_root=tmp_path)
    lane = 'a_b%!'
    body = {'lane': lane, 'scope': 'research', 'status': 'completed'}
    revision = canonical_hash(body)
    key = lane+'/closed'
    calls = []
    class Cursor:
        def execute(self, sql, args):
            calls.append((sql, args))
        def fetchone(self):
            return (key, revision) if len(calls) == 1 else (json.dumps(body),)
    class Connection:
        @contextmanager
        def cursor(self):
            yield Cursor()
    @contextmanager
    def connection():
        yield Connection()
    monkeypatch.setattr(store, 'connection', connection)
    assert store.latest_completed_session(lane) == (body, revision)
    selection, read = calls
    query, args = selection
    assert query.split(' FROM ')[0] == 'SELECT h.record_key,r.revision'
    assert "h.record_key LIKE %s ESCAPE '!'" in query and query.endswith('LIMIT 1')
    assert args == ('a!_b!%!!/%', '%/%', lane)
    assert read[0].startswith('SELECT body FROM ') and read[1] == (key, revision)


def test_archive_refuses_corruption_and_bad_identity(tmp_path):
    store=CentralStore(archive_root=tmp_path/'archive')
    source=tmp_path/'input';source.write_bytes(b'original')
    item=store.stage_object(source)
    store.object_path(item['sha256']).write_bytes(b'corrupt')
    with pytest.raises(EvidenceError,match='corrupt'):store.stage_object(source)
    with pytest.raises(EvidenceError,match='source hash'):store.stage_object(source,'0'*64)
    with pytest.raises(EvidenceError,match='invalid object'):store.object_path('../escape')


def test_verified_tree_preserves_bundle_bytes_and_registers_unique_objects(tmp_path, monkeypatch):
    from threading import get_ident

    store = CentralStore(archive_root=tmp_path/'archive')
    root = tmp_path/'attempt'
    root.mkdir()
    (root/'duplicate').mkdir()
    (root/'decision').write_bytes(b'same bytes')
    (root/'duplicate'/'decision').write_bytes(b'same bytes')
    (root/'positions').write_bytes(b'other bytes')
    files = {path.relative_to(root).as_posix(): {'sha256': file_hash(path), 'bytes': path.stat().st_size}
             for path in root.rglob('*') if path.is_file()}
    owner = get_ident()
    registered = []

    def register(objects):
        assert get_ident() == owner
        registered.append(list(objects))

    monkeypatch.setattr(store, 'register_objects', register)
    original = store.freeze_tree(root)
    baseline = Path(original['path']).read_bytes()
    measurement = store.measurements['stage_files']
    registered.clear()
    fast = store.freeze_tree(root, expected_files=files, io_workers=4)
    assert fast == original and Path(fast['path']).read_bytes() == baseline
    assert store.measurements['stage_files'] - measurement == 3
    assert len(registered) == 1
    assert {entry['sha256'] for entry in registered[0]} == {
        fast['sha256'], files['decision']['sha256'], files['positions']['sha256'],
    }


def test_verified_tree_checks_every_duplicate_path_before_staging(tmp_path, monkeypatch):
    store = CentralStore(archive_root=tmp_path/'archive')
    root = tmp_path/'attempt'
    root.mkdir()
    first, second = root/'first', root/'second'
    first.write_bytes(b'original')
    second.write_bytes(b'original')
    expected = {p.name: {'sha256': file_hash(p), 'bytes': p.stat().st_size} for p in (first, second)}
    second.write_bytes(b'tampered')
    monkeypatch.setattr(store, 'register_objects', lambda _: pytest.fail('unexpected catalog write'))
    with pytest.raises(EvidenceError, match='verified artifact files differ from checkpoint'):
        store.freeze_tree(root, expected_files=expected, io_workers=4)
    assert not store.archive_root.exists() and not (root/'artifact_bundle.json').exists()
    with pytest.raises(EvidenceError, match='invalid artifact archive I/O worker count'):
        store.freeze_tree(root, expected_files=expected, io_workers=5)
    second.write_bytes(b'original')
    item = store.stage_object(first)
    store.object_path(item['sha256']).write_bytes(b'tampered')
    with pytest.raises(EvidenceError, match='archive object is corrupt'):
        store.freeze_tree(root, expected_files=expected, io_workers=4)
    assert not (root/'artifact_bundle.json').exists()


def test_sized_archive_readback_checks_catalog_and_actual_bytes(tmp_path, monkeypatch):
    store = CentralStore(archive_root=tmp_path/'archive')
    source = tmp_path/'test'
    source.write_bytes(b'payload')
    item = store.stage_object(source)
    sha, size = item['sha256'], item['byte_size']
    observed = store.object_path(sha)
    queries = []

    class Cursor:
        def execute(self, query, args):
            queries.append(args)

        def fetchall(self):
            return [(sha, size, item['uri'])]

    @contextmanager
    def catalog():
        from types import SimpleNamespace
        from contextlib import nullcontext

        yield SimpleNamespace(cursor=lambda: nullcontext(Cursor()))

    monkeypatch.setattr(store, 'connection', catalog)
    assert store.resolve_many([sha], expected_sizes={sha: size}, io_workers=4) == {sha: observed}
    assert queries == [(sha,)]
    with pytest.raises(EvidenceError, match='registered archive object size differs'):
        store.resolve_many([sha], expected_sizes={sha: size + 1}, io_workers=4)
    observed.write_bytes(b'badcopy')
    with pytest.raises(EvidenceError, match='archive object missing or changed'):
        store.resolve_many([sha], expected_sizes={sha: size}, io_workers=4)


def test_document_scan_checks_copies_and_preserves_last_reference(tmp_path):
    from quant_research.continuity.documents import _resolved_evidence
    from quant_research.continuity.session import verify_closeout_refs

    refs = []
    for number in range(32):
        path = tmp_path/str(number)
        path.write_bytes(b'identical account bytes')
        refs.append({'path': str(path), 'sha256': file_hash(path)})
    last = {**refs[0], 'bytes': len(b'identical account bytes')}
    result = _resolved_evidence([*refs, last], tmp_path)
    assert list(result.values()) == [last, *refs[1:]]
    with pytest.raises(EvidenceError, match='missing field'):
        _resolved_evidence([refs[0], {'path': str(tmp_path)}], tmp_path)
    verify_closeout_refs(list(result.values()), tmp_path)
    Path(refs[-1]['path']).write_bytes(b'corrupt copy')
    with pytest.raises(EvidenceError, match='local evidence missing or changed'):
        verify_closeout_refs(list(result.values()), tmp_path)
    with pytest.raises(EvidenceError, match='local evidence missing or changed'):
        _resolved_evidence([*refs, last], tmp_path)


def test_offline_memory_is_explicit_and_mysql_failure_is_not_fallback(monkeypatch):
    assert len(published_memory(offline=True)['decisions'])==75
    monkeypatch.delenv('MYSQL_PASSWORD',raising=False)
    with pytest.raises(EvidenceError,match='credentials'):published_memory(offline=False)


def test_sqlite_cannot_become_formal_authority(tmp_path):
    ledger,mandate,_=setup_case(tmp_path/'fixture')
    mandate['purpose']='research'
    provider=mandate['benchmarks']['research_champion']
    provider.update(strategy_id='test',reference_refs=[provider['entrypoint']])
    with pytest.raises(EvidenceError,match='shared MySQL'):ledger.create(mandate)


@pytest.fixture
def mysql_store(tmp_path):
    if os.environ.get('QR_MYSQL_TESTS')!='1':pytest.skip('explicit live MySQL acceptance only')
    prefix='qr_test_'+uuid.uuid4().hex[:12]+'_'
    store=CentralStore(prefix=prefix,archive_root=tmp_path/'objects')
    store.initialize();store.put('memory','published',published_memory(offline=True))
    yield store
    with store.connection() as con,con.cursor() as c:
        for name in ['event','stream','source','object','head','record']:
            c.execute(f'DROP TABLE {prefix}{name}')


def test_mysql_idempotent_records_and_exact_restore(mysql_store):
    store=mysql_store
    body={'message':'frozen','nested':[1,2]}
    digest=store.put('test','r',body)
    assert store.put('test','r',body)==digest
    with pytest.raises(EvidenceError,match='head changed'):store.put('test','r',{'new':1},expected='0'*64)
    assert store.get('test','r')==(body,digest)
    with pytest.raises(EvidenceError,match='different central'):store.seed('test','r',{'rewrite':True})
    snapshot=store.export()
    prefix=store.prefix+'restore_';restore=CentralStore(prefix=prefix,archive_root=store.archive_root)
    restore.initialize()
    try:
        corrupt=deepcopy(snapshot);corrupt['tables']['head']=[]
        with pytest.raises(EvidenceError,match='snapshot hash'):restore.restore(corrupt)
        partial=deepcopy(snapshot);del partial['tables']['head']
        partial['sha256']=canonical_hash({k:v for k,v in partial.items() if k!='sha256'})
        with pytest.raises(EvidenceError,match='all six tables'):restore.restore(partial)
        restore.restore(snapshot)
        assert restore.export()['tables']==snapshot['tables']
        with pytest.raises(EvidenceError,match='must be empty'):restore.restore(snapshot)
    finally:
        with restore.connection() as con,con.cursor() as c:
            for name in ['event','stream','source','object','head','record']:c.execute(f'DROP TABLE {prefix}{name}')


def test_mysql_scoped_reads_fingerprint_every_body_and_observe_other_writer(mysql_store, tmp_path, monkeypatch):
    import hashlib
    from quant_research.continuity.ledger import reuse_verified_ledger_reads, _diff
    a=MySQLResearchLedger('trend_following',workspace=tmp_path,store=mysql_store,fixture_id='read-scope')
    b=MySQLResearchLedger('trend_following',workspace=tmp_path,store=mysql_store,fixture_id='read-scope')
    first={'lane':'trend_following','text':'中文 🌱','values':[1.0,-0.0,2**90]}
    event={'sequence':1,'previous':None,'changes':_diff(None,first)}
    raw=json.dumps(event,ensure_ascii=False);digest=canonical_hash(event)
    with mysql_store.stream(a.stream_key) as cursor:
        mysql_store.append_event(cursor,a.stream_key,1,raw,digest)
        assert mysql_store.stream_row_signatures(cursor,a.stream_key)==((1,digest,hashlib.sha256(raw.encode('utf-8')).hexdigest()),)
    calls=[];full=mysql_store.stream_rows
    monkeypatch.setattr(mysql_store,'stream_rows',lambda c,key:(calls.append(key),full(c,key))[1])
    with reuse_verified_ledger_reads():
        state=a.status()['state'];state['values'].append('caller mutation')
        assert b.status()['state']==first and len(calls)==1
        second={**first,'values':['new event']}
        event2={'sequence':2,'previous':digest,'changes':_diff(first,second)}
        with mysql_store.stream(a.stream_key) as cursor:
            mysql_store.append_event(cursor,a.stream_key,2,json.dumps(event2),canonical_hash(event2))
        assert a.status()['state']==second and len(calls)==2
        assert b.status()['state']==second and len(calls)==2
        # Change an older raw body while retaining both its digest and latest
        # event/head: a head-only optimization would wrongly return cached data.
        event['changes'][0]['value']['text']='tampered'
        with mysql_store.stream(a.stream_key) as cursor:
            cursor.execute(f'UPDATE {mysql_store.prefix}event SET body=%s WHERE stream_key=%s AND seq=1',
                           (json.dumps(event),a.stream_key))
        with pytest.raises(EvidenceError,match='ledger chain changed'):a.status()
        assert len(calls)==3


def test_mysql_factored_session_preserves_cas_history_and_archive_recovery(mysql_store, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from quant_research.continuity import session
    from quant_research.adapters.storage import read_json, write_json
    from test_session_account_storage import case
    body = case(tmp_path)
    del body['account_inventory_storage']
    state = {'lane': body['lane'], 'lease': None, 'trials': {}}
    ledger = SimpleNamespace(workspace=tmp_path, store=mysql_store, status=lambda: {'state': state})
    path = tmp_path/'session.json'
    key = body['lane']+'/'+body['run_id']
    old_revision = session._save(ledger, body, path)
    write_json(session._pointer(ledger, body['lane']), {'path': str(path)})
    proof = tmp_path/'storage-plan.json'
    write_json(proof, {'scope': 'isolated MySQL storage fixture; no economic accounts'})
    result = session.factor_account_inventories(ledger, evidence_ref=session.reference(proof))
    raw, revision = mysql_store.get('research_session', key)
    assert revision == result['after_revision'] and revision != old_revision
    assert mysql_store.get('research_session', key, old_revision) == (body, old_revision)
    expanded = {**body, 'account_inventory_storage': session.ACCOUNT_STORAGE}
    assert session.load_session(ledger)[0] == expanded
    assert all(set(v) == {'account_id'} for v in raw['comparisons'][0]['accounts'].values())
    projection = path.read_bytes()
    with pytest.raises(EvidenceError, match='head changed'):
        session._save(ledger, {**expanded, 'status': 'completed'}, path, expected=old_revision)
    assert mysql_store.get('research_session', key) == (raw, revision)
    assert path.read_bytes() == projection
    original = Path(body['comparisons'][0]['workload_ref']['path'])
    original.unlink()
    from quant_research.adapters import central
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    monkeypatch.setattr(central, 'CentralStore', lambda: mysql_store)
    assert session.load_session(ledger)[0] == expanded
    assert read_json(path)['revision'] == revision


def test_mysql_round8_session_lookup_and_batch_archive(mysql_store, tmp_path):
    store = mysql_store
    assert store.latest_completed_session('fixture_lane') is None
    body = {'lane':'fixture_lane','scope':'research','status':'completed',
            'run_id':'closed','started_at':'2026-01-01T00:00:00+00:00'}
    digest = store.put('research_session','fixture_lane/closed',body)
    store.put('research_session','fixture_lane/open',
              {**body,'run_id':'open','status':'active','started_at':'2026-02-01T00:00:00+00:00'})
    store.put('research_session','fixture_lane/engineering',
              {**body,'run_id':'engineering','scope':'engineering_fixture','started_at':'2026-03-01T00:00:00+00:00'})
    assert store.latest_completed_session('fixture_lane') == (body,digest)
    refs = []
    for name, raw in [('a',b'same'),('alias',b'same'),('b',b'other')]:
        path = tmp_path/name; path.write_bytes(raw)
        refs.append({'path':str(path),'sha256':file_hash(path)})
    before = store.measurements['connections']
    result = store.archive_evidence(refs,tmp_path)
    assert result == {'refs':3,'distinct_paths':3,'unique_objects':2,'restored_paths':0}
    assert store.measurements['connections']-before == 2
    for ref in refs:
        assert store.resolve(ref['sha256']).read_bytes() == Path(ref['path']).read_bytes()


def test_mysql_large_object_batch_is_exact_idempotent_and_rolls_back_conflicts(mysql_store):
    store=mysql_store
    objects=[{'sha256':canonical_hash({'fixture_object':i}),'byte_size':i,'uri':'fixture:'+str(i)} for i in range(1003)]
    before=store.measurements['catalog_queries'];store.register_objects(objects)
    assert store.measurements['catalog_queries']-before==6
    store.register_objects(objects)
    with store.connection() as con,con.cursor() as cursor:
        cursor.execute(f'SELECT sha256,byte_size,uri FROM {store.prefix}object')
        assert set(cursor.fetchall())=={(r['sha256'],r['byte_size'],r['uri']) for r in objects}
    new={'sha256':canonical_hash({'new_fixture':True}),'byte_size':2,'uri':'fixture:new'}
    with pytest.raises(EvidenceError,match='object catalog conflict'):
        store.register_objects([new,{**objects[0],'byte_size':-1}])
    with store.connection() as con,con.cursor() as cursor:
        cursor.execute(f'SELECT COUNT(*) FROM {store.prefix}object')
        assert cursor.fetchone()[0]==len(objects)


def test_task_document_search_keeps_failed_versions_and_literal_identifiers(mysql_store):
    store=mysql_store
    def doc(digest, status):
        return {'title':'Scope trial_12','purpose':'Frozen study plan','lane':'adaptive_etf_rotation',
                'run_id':'task-1','path':'reports/task-1/plan.md','sha256':digest,'status':status}
    old={'run_id':'task-1','documents':[doc('a'*64,'historical')]}
    new={'run_id':'task-1','documents':[doc('b'*64,'historical')]}
    old_rev=store.put('operational_review','adaptive_etf_rotation/task-1',old)
    store.put('operational_review','adaptive_etf_rotation/task-1',new)
    store.put('operational_review','adaptive_etf_rotation/unindexed',{'result':'old receipt without document entries'})
    found=store.search_documents(lane='adaptive_etf_rotation',query='trial_12',run_id='task-1')
    assert {r['sha256'] for r in found['matches']}=={'a'*64,'b'*64}
    assert old_rev in {r['record_revision'] for r in found['matches']}
    assert not found['truncated'] and found['scanned_records']==2
    assert store.search_documents(query='trial%12')['matches']==[]
    assert store.search_documents(lane='trend_following')['matches']==[]
    assert store.search_documents(query='trial_12',limit=1)['truncated']
    correction={**doc('c'*64,'historical'),'run_id':'task-correction',
                'related_run_ids':['task-1'],'title':'Gate interpretation correction'}
    store.put('operational_review','adaptive_etf_rotation/task-correction',{'run_id':'task-correction','documents':[correction]})
    linked=store.search_documents(lane='adaptive_etf_rotation',run_id='task-1')
    assert {r['sha256'] for r in linked['matches']}=={'a'*64,'b'*64,'c'*64}
    assert next(r for r in linked['matches'] if r['sha256']=='c'*64)['run_id']=='task-correction'


def test_mysql_closeout_reads_back_documents_and_final_clock(mysql_store, tmp_path):
    from quant_research.continuity import session
    ledger,_,_=setup_case(tmp_path/'local-coordination')
    ledger.store=mysql_store
    task=session.prepare_session(ledger,run_id='closeout-fixture',scope='engineering_fixture')
    report=ledger.workspace/'reports/closeout-fixture/README.md'; report.parent.mkdir(parents=True)
    report.write_text('# Engineering closeout\nNo economic trial.',encoding='utf-8')
    args={'conclusion':'Document and final-clock transport checked.','evidence_refs':[task['history_ref']]}
    first=session.close_session(ledger,**args)
    assert session.close_session(ledger,**args)['already_published']
    found=mysql_store.search_documents(lane=task['lane'],run_id=task['run_id'])
    assert len(found['matches'])==1
    assert mysql_store.resolve(found['matches'][0]['sha256']).read_bytes()==report.read_bytes()
    assert first['final_timing']['overview'][0]['status']=='completed'
    assert mysql_store.get('operational_review',task['lane']+'/'+task['run_id'])[1]==first['publication_revision']


def test_live_context_is_separate_from_frozen_decisions(mysql_store, tmp_path):
    from quant_research.adapters.storage_cli import continuity_context
    store = mysql_store
    assert continuity_context(store, 'adaptive_etf_rotation') is None
    fixture, mandate, _ = setup_case(tmp_path/'context')
    mandate['purpose'] = 'research'
    provider = mandate['benchmarks']['research_champion']
    provider.update(strategy_id='test-reference', reference_refs=[provider['entrypoint']])
    ledger = MySQLResearchLedger('trend_following', workspace=fixture.workspace, store=store)
    ledger.create(mandate)
    ledger.decide({'mode':'waiting_data','reason':'Base signal identity unproven',
        'next_action':'recover source vintages','resume_condition':'exact Base parity'})
    before = ledger.status()
    context = continuity_context(store, 'trend_following')
    assert context['mode'] == 'waiting_data'
    assert context['next_reason'] == 'Base signal identity unproven'
    assert context['ledger_sha256'] == before['sha256']
    assert ledger.status() == before
    assert len(store.get('memory','published')[0]['decisions']) == 75


def test_mysql_shared_workspaces_leases_and_rollback(mysql_store,tmp_path):
    offline,mandate,dates=setup_case(tmp_path/'origin')
    # Formal namespace is global even when callers use unrelated workspaces.
    mandate['purpose']='research'
    provider=mandate['benchmarks']['research_champion']
    provider.update(strategy_id='fixture-reference',reference_refs=[provider['entrypoint']])
    a=MySQLResearchLedger('trend_following',workspace=offline.workspace,store=mysql_store)
    a.create(mandate)
    b=MySQLResearchLedger('trend_following',workspace=tmp_path/'other',store=mysql_store)
    with pytest.raises(EvidenceError,match='already exists'):b.create(mandate)
    assert a.handoff()==b.handoff()
    before=a.status()
    with pytest.raises(RuntimeError):
        with a._transaction() as c:
            a._insert(c,999,'{}','0'*64)
            raise RuntimeError('simulated crash before commit')
    assert a.status()==before
    # Avoid economic interpretation of fixture content; exercise coordination only.
    from quant_research.continuity.session import prepare_session
    task = prepare_session(a,run_id='coordination-fixture',round_scope='Validate one lease acquisition and rollback; no economic inference.')
    a.direction({**direction(),'classification':'inherited','history_refs':[task['history_ref']]})
    a.decide({'mode':'focused','direction_id':'D1','reason':'test','next_action':'plan'})
    proposal=trial(a,dates,kind='diagnostic')
    proposal.update(stage='source_check',diagnostic_question='Coordination fixture only; no economic evaluation')
    a.plan(proposal)
    first=a.claim('T1',owner='first',lease_seconds=120)
    with pytest.raises(EvidenceError):b.claim('T1',owner='second',lease_seconds=120)
    assert b.status()['state']['used']==a.status()['state']['used']
    token=first['token']
    with pytest.raises(EvidenceError):b.heartbeat('invalid-token')
    b.heartbeat(token)


def test_mysql_learning_reuses_validation_and_preserves_events(mysql_store,tmp_path):
    path=tmp_path/'source.json';path.write_text('{"source":1}',encoding='utf-8')
    ref={'path':str(path),'sha256':file_hash(path)}
    original=LearningJournal(tmp_path/'old')
    first=original.append('register',{'claim_id':'P','prediction':'test','falsifier':'no gain','scope':'fixture',
        'dependencies':['frozen'],'criteria':[{'metric':'gain','operator':'>=','threshold':1}], 'evidence_refs':[ref]})
    journal=CentralLearningJournal('fixture',store=mysql_store)
    journal.import_events(original.events())
    journal.import_events(original.events())
    assert journal.events()==[first]
    assert journal.status()[0]['status']=='pending'
    elsewhere=CentralLearningJournal('fixture',store=mysql_store,evidence_root=tmp_path/'different')
    path.rename(tmp_path/'source.retained')
    assert elsewhere.status()==journal.status()
    changed=deepcopy(original.events());changed[0]['payload']['prediction']='rewritten'
    with pytest.raises(EvidenceError):journal.import_events(changed)


def test_mysql_evidence_bundle_restores_without_source(mysql_store,tmp_path):
    source=tmp_path/'source';source.mkdir();(source/'book.csv').write_bytes(b'date,cash\n2026-01-01,100\n')
    ref=mysql_store.freeze_tree(source)
    source.rename(tmp_path/'retained')
    destination=tmp_path/'restored'
    result=mysql_store.restore_tree(ref['sha256'],destination)
    assert result['files']==1 and (destination/'book.csv').read_bytes()==(tmp_path/'retained/book.csv').read_bytes()
    with pytest.raises(EvidenceError,match='must not exist'):mysql_store.restore_tree(ref['sha256'],destination)
    malicious=tmp_path/'malicious.json'
    malicious.write_text(json.dumps({'schema':1,'files':{'book.csv:stream':{'sha256':ref['sha256']}}}),encoding='utf-8')
    obj=mysql_store.stage_object(malicious);mysql_store.register_objects([obj])
    with pytest.raises(EvidenceError,match='unsafe bundle'):mysql_store.restore_tree(obj['sha256'],tmp_path/'unsafe')


def test_mysql_publication_preserves_remote_lanes_and_is_idempotent(mysql_store,tmp_path,monkeypatch):
    from test_lane_publication import fixture_root,module
    from quant_research.adapters import central
    root=fixture_root(tmp_path/'checkout');publisher=module('publish_research')
    original=publisher.build_memory(root,{'release':'old-release','effective_run':'old-release'})
    original['decisions'][0]['remote_revision']='advanced in another checkout'
    original['decision_sources']['remote/index.json']='a'*64
    mysql_store.put('memory','published',original)
    monkeypatch.setenv('QR_STORAGE_BACKEND','mysql')
    monkeypatch.setattr(central,'CentralStore',lambda:mysql_store)
    first=publisher.publish('new','new-release',root=root)
    second=publisher.publish('new','new-release',root=root)
    assert first['central_revision']==second['central_revision']
    body,_=mysql_store.get('memory','published')
    assert next(d for d in body['decisions'] if d['lane']=='old')['remote_revision']=='advanced in another checkout'
    assert body['decision_sources']['remote/index.json']=='a'*64
    assert mysql_store.resolve(body['report_bundles']['new']['sha256']).is_file()


def test_mysql_provider_runs_from_archive_without_source_extension(mysql_store,tmp_path,monkeypatch):
    from quant_research.adapters import central
    from quant_research.continuity.execution import provider_call
    source=tmp_path/'provider.py';source.write_text('def prepare(request):\n    return request["config"]["answer"]\n',encoding='utf-8')
    obj=mysql_store.stage_object(source);mysql_store.register_objects([obj])
    provider={'entrypoint':{'path':'provider.py','sha256':obj['sha256']},'function':'prepare','config':{'answer':42},'dependencies':[]}
    source.rename(tmp_path/'retained.py')
    monkeypatch.setenv('QR_STORAGE_BACKEND','mysql');monkeypatch.setattr(central,'CentralStore',lambda:mysql_store)
    assert provider_call(provider,{},tmp_path/'empty-workspace')==42


def test_mysql_sealed_publication_restores_into_another_workspace(mysql_store,tmp_path,monkeypatch):
    from quant_research.adapters import central
    from quant_research.continuity.execution import compute, request_for, complete_evaluation
    from quant_research.continuity.publication import resume_publication
    from test_continuity import reflection
    first=tmp_path/'first';_,mandate,dates=setup_case(first)
    monkeypatch.setenv('QR_STORAGE_BACKEND','mysql')
    monkeypatch.setattr(central,'CentralStore',lambda:mysql_store)
    ledger=MySQLResearchLedger('trend_following',workspace=first,store=mysql_store,fixture_id='sealed')
    ledger.create(mandate);ledger.direction(direction())
    ledger.decide({'mode':'focused','direction_id':'D1','reason':'fixture','next_action':'plan'})
    ledger.plan(trial(ledger,dates));token=ledger.claim('T1',owner='test')['token']
    root=first/'result';compute(request_for(ledger.status()['state'],'T1',first),root,first)
    original=ledger._change
    def interrupted(operation,*args,**kwargs):
        if operation=='evaluated':raise ConnectionError('fixture publication outage')
        return original(operation,*args,**kwargs)
    monkeypatch.setattr(ledger,'_change',interrupted)
    with pytest.raises(ConnectionError):complete_evaluation(ledger,token,root,
        usage={'seconds':1,'data_calls':0,'storage_bytes':10000},reflection=reflection())
    ledger.fail(token,kind='implementation',reason='publication outage')
    second=tmp_path/'second';second.mkdir()
    restarted=MySQLResearchLedger('trend_following',workspace=second,store=mysql_store,fixture_id='sealed')
    result=resume_publication(restarted,'T1',destination=second/'restored')
    assert result['handoff']['work_counts']['full_evaluations']==1
    state=restarted.status()['state']
    assert state['used']['trials']==1 and state['used']['attempts']==2
    assert state['used']['storage_bytes']>10000
    assert (second/'restored/accounts.json').read_bytes()==(root/'accounts.json').read_bytes()
