"""Local SQL/CAS fixtures for batching; never a fallback research authority."""
import sqlite3

import pytest

from quant_research.adapters.central import CentralStore, encoded
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import EvidenceError, canonical_hash


class Cursor:
    def __init__(self, db): self.cursor = db.cursor()
    def __enter__(self): return self
    def __exit__(self, *args): self.cursor.close()
    def execute(self, sql, values=()):
        return self.cursor.execute(sql.replace('%s', '?').replace('INSERT IGNORE', 'INSERT OR IGNORE'), values)
    def fetchone(self): return self.cursor.fetchone()
    def fetchall(self): return self.cursor.fetchall()


class Connection:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.create_function('JSON_UNQUOTE', 1, lambda value: value)
    def cursor(self): return Cursor(self.db)
    def commit(self): self.db.commit()
    def rollback(self): self.db.rollback()
    def close(self): self.db.close()


@pytest.fixture
def store(tmp_path):
    path = tmp_path/'fixture.sqlite'
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE qr_object (sha256 TEXT PRIMARY KEY, byte_size INTEGER, uri TEXT);
            CREATE TABLE qr_source (source_key TEXT,sha256 TEXT,source_path TEXT,
                PRIMARY KEY(source_key,sha256));
            CREATE TABLE qr_record (kind TEXT,record_key TEXT,revision TEXT,body TEXT,
                PRIMARY KEY(kind,record_key,revision));
            CREATE TABLE qr_head (kind TEXT,record_key TEXT,revision TEXT,PRIMARY KEY(kind,record_key));
        ''')
    return CentralStore(connect=lambda:Connection(path), archive_root=tmp_path/'archive')


def evidence(tmp_path, name, raw):
    path = tmp_path/name
    path.write_bytes(raw)
    return {'path': str(path), 'sha256': file_hash(path)}


@pytest.mark.parametrize('workers', [1, 4])
def test_archive_batches_and_deduplicates_content_after_path_validation(store, tmp_path, workers):
    a = evidence(tmp_path, 'a', b'first')
    alias = evidence(tmp_path, 'alias', b'first')
    b = evidence(tmp_path, 'b', b'second')
    updates = []
    result = store.archive_evidence([a, alias, b, a], tmp_path, progress=lambda *row:updates.append(row),
                                    io_workers=workers)
    assert result == {'refs': 4, 'distinct_paths': 3, 'unique_objects': 2, 'restored_paths': 0}
    assert store.measurements['connections'] == 2
    assert store.measurements['stage_files'] == 2
    assert store.measurements['catalog_queries'] == 3
    assert [phase for phase, _ in updates] == ['verify','verify','stage','stage','register','register','readback','readback']
    assert updates[-1][1]['completed'] == 2
    assert store.archive_evidence([], tmp_path)['unique_objects'] == 0
    assert store.measurements['connections'] == 2


def test_large_object_registration_batches_exact_metadata_and_preserves_source_aliases(store):
    objects=[{'sha256':canonical_hash({'i':i}),'byte_size':i,'uri':'fixture:'+str(i)} for i in range(1003)]
    duplicate={**objects[0],'sources':['original/source','another/source']}
    store.register_objects([*objects,duplicate])
    assert store.measurements['connections']==1 and store.measurements['catalog_queries']==6
    with store.connection() as con,con.cursor() as cursor:
        cursor.execute('SELECT sha256,byte_size,uri FROM qr_object')
        assert set(cursor.fetchall())=={(r['sha256'],r['byte_size'],r['uri']) for r in objects}
        cursor.execute('SELECT sha256,source_path FROM qr_source')
        assert set(cursor.fetchall())=={(objects[0]['sha256'],p) for p in duplicate['sources']}
    store.register_objects(objects)
    assert store.measurements['catalog_queries']==12


@pytest.mark.parametrize('conflict', ['incoming','registered'])
def test_object_batch_conflicts_leave_no_partial_catalog_writes(store,conflict):
    first={'sha256':'a'*64,'byte_size':1,'uri':'fixture:a'}
    extra={'sha256':'b'*64,'byte_size':2,'uri':'fixture:b'}
    changed={**first,'byte_size':99}
    if conflict=='registered':store.register_objects([first]);batch=[extra,changed]
    else:batch=[extra,first,changed]
    with pytest.raises(EvidenceError,match='object catalog conflict'):store.register_objects(batch)
    with store.connection() as con,con.cursor() as cursor:
        cursor.execute('SELECT sha256,byte_size,uri FROM qr_object')
        assert cursor.fetchall()==([(first['sha256'],1,'fixture:a')] if conflict=='registered' else [])


@pytest.mark.parametrize('conflict', ['corrupt_alias', 'conflicting_digest'])
@pytest.mark.parametrize('workers', [1, 4])
def test_archive_rejects_every_local_path_claim_before_dedup(store, tmp_path, conflict, workers):
    a = evidence(tmp_path, 'a', b'valid')
    if conflict == 'corrupt_alias':
        bad = evidence(tmp_path, 'alias', b'wrong')
        bad['sha256'] = a['sha256']
    else:
        bad = {**a, 'sha256': '0'*64}
    with pytest.raises(EvidenceError, match='local evidence missing or changed'):
        store.archive_evidence([a, bad], tmp_path, io_workers=workers)
    assert store.measurements['stage_files'] == 0
    assert store.measurements['connections'] == 0


@pytest.mark.parametrize('workers', [1, 4])
def test_missing_local_refs_use_one_batched_resolve_and_missing_object_fails(store, tmp_path, monkeypatch, workers):
    monkeypatch.delenv('QR_STORAGE_BACKEND', raising=False)
    refs = [evidence(tmp_path, name, name.encode()) for name in ('a','b')]
    store.archive_evidence(refs, tmp_path)
    for name in ('a','b'):
        (tmp_path/name).rename(tmp_path/(name+'.retained'))
    before = store.measurements['connections']
    result = store.archive_evidence(refs, tmp_path, io_workers=workers)
    assert result['restored_paths'] == 2
    assert store.measurements['connections']-before == 3
    with pytest.raises(EvidenceError, match='object is not registered'):
        store.archive_evidence([{'path':'missing','sha256':'0'*64}], tmp_path)
    monkeypatch.setenv('QR_STORAGE_BACKEND', 'offline')
    with pytest.raises(EvidenceError, match='offline evidence is missing'):
        store.archive_evidence(refs, tmp_path)


@pytest.mark.parametrize('changed', ['local', 'archive'])
@pytest.mark.parametrize('workers', [1, 4])
def test_archive_has_no_cross_operation_verification_cache(store, tmp_path, changed, workers):
    ref = evidence(tmp_path, 'a', b'original')
    store.archive_evidence([ref], tmp_path)
    target = tmp_path/'a' if changed == 'local' else store.object_path(ref['sha256'])
    target.write_bytes(b'changed')
    with pytest.raises(EvidenceError, match='changed|corrupt'):
        store.archive_evidence([ref], tmp_path, io_workers=workers)


@pytest.mark.parametrize('workers', [1, 4])
def test_archive_final_readback_detects_corruption_after_registration(store, tmp_path, workers):
    ref = evidence(tmp_path, 'a', b'original')
    def corrupt(phase, counts):
        if phase == 'register' and counts['completed']:
            store.object_path(ref['sha256']).write_bytes(b'corrupt')
    with pytest.raises(EvidenceError, match='archive object missing or changed'):
        store.archive_evidence([ref], tmp_path, progress=corrupt, io_workers=workers)


def test_parallel_archive_rechecks_the_selected_source_for_an_existing_object(store, tmp_path, monkeypatch):
    ref = evidence(tmp_path, 'a', b'original')
    store.archive_evidence([ref], tmp_path)
    monkeypatch.setattr(store, 'register_objects', lambda _: pytest.fail('unexpected catalog write'))

    def mutate(phase, counts):
        if phase == 'verify' and counts['completed'] == counts['total']:
            (tmp_path/'a').write_bytes(b'changed after verification')

    with pytest.raises(EvidenceError, match='source hash differs'):
        store.archive_evidence([ref], tmp_path, progress=mutate, io_workers=4)
    assert store.object_path(ref['sha256']).read_bytes() == b'original'


def test_parallel_archive_interruption_resumes_with_one_owner_catalog_write(store, tmp_path, monkeypatch):
    from threading import Barrier, get_ident

    refs = [evidence(tmp_path, f'path-{idx}', f'content-{idx}'.encode()) for idx in range(4)]
    original_stage = store._stage_known_object
    barrier = Barrier(4, timeout=5)
    threads = set()

    def interrupt(source, digest, measurements):
        threads.add(get_ident())
        barrier.wait()
        if digest == refs[-1]['sha256']:
            raise OSError('interrupted CAS stage')
        return original_stage(source, digest, measurements)

    monkeypatch.setattr(store, '_stage_known_object', interrupt)
    with pytest.raises(OSError, match='interrupted CAS stage'):
        store.archive_evidence(refs, tmp_path, io_workers=4)
    owner = get_ident()
    assert len(threads) == 4 and owner not in threads
    assert store.measurements['connections'] == 0
    assert all(store.object_path(ref['sha256']).is_file() for ref in refs[:-1])
    original_register = store.register_objects
    registrations = []

    def register(objects):
        registrations.append(get_ident())
        return original_register(objects)

    monkeypatch.setattr(store, '_stage_known_object', original_stage)
    monkeypatch.setattr(store, 'register_objects', register)
    assert store.archive_evidence(refs, tmp_path, io_workers=4)['unique_objects'] == len(refs)
    assert registrations == [owner]
    assert [store.resolve(ref['sha256']).read_bytes() for ref in refs] == [
        (tmp_path / f'path-{idx}').read_bytes() for idx in range(len(refs))]


def add_session(store, body, *, head=True, digest=None, key=None):
    digest = digest or canonical_hash(body)
    key = key or body['run_id']
    with store.connection() as con, con.cursor() as cursor:
        cursor.execute('INSERT INTO qr_record VALUES (%s,%s,%s,%s)',
                       ('research_session', key, digest, encoded(body)))
        if head:
            cursor.execute('INSERT OR REPLACE INTO qr_head VALUES (%s,%s,%s)',
                           ('research_session', key, digest))
    return digest


def test_latest_completed_session_uses_heads_lane_and_research_scope(store):
    assert store.latest_completed_session('lane') is None
    base = {'lane':'lane','run_id':'old','scope':'research','status':'completed','started_at':'2026-01-01T00:00:00+00:00'}
    add_session(store, base)
    newest = {**base,'run_id':'newest','started_at':'2026-02-01T00:00:00+00:00'}
    expected = add_session(store, newest, key='lane/newest')
    for run, changes in [('active',{'status':'active'}), ('other',{'lane':'other'}),
                         ('fixture',{'scope':'engineering_fixture'})]:
        add_session(store, {**base,'run_id':run,'started_at':'2026-03-01T00:00:00+00:00',**changes})
    closed_old_head = {**base,'run_id':'changed','started_at':'2026-04-01T00:00:00+00:00'}
    add_session(store, closed_old_head)
    add_session(store, {**closed_old_head,'status':'active'})
    assert store.latest_completed_session('lane') == (newest, expected)


def test_latest_completed_session_rejects_corrupt_body(store):
    body = {'lane':'lane','run_id':'corrupt','scope':'research','status':'completed','started_at':'2026-01-01'}
    add_session(store, body, digest='0'*64)
    with pytest.raises(EvidenceError, match='central record hash mismatch'):
        store.latest_completed_session('lane')
