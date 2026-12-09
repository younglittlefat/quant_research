"""Shared research authority. SQL and archive I/O stay outside the core."""
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import uuid
import time
import threading

from ..core.experiment import canonical_hash, EvidenceError
from .storage import file_hash


_EVIDENCE_READ = ContextVar('quant_research_evidence_read_operation', default=None)
VERIFIED_TREE_CHANGED = 'verified artifact files differ from checkpoint'


@contextmanager
def read_evidence_operation():
    """Reuse only a lazy read store in this synchronous operation.

    Original resolve calls still query, verify every byte, and commit/rollback
    separately. No objects are cached, and no connection crosses this scope.
    """
    owner = (os.getpid(), threading.get_ident())
    current = _EVIDENCE_READ.get()
    if current is not None:
        check(current['owner'] == owner, 'evidence read scope cannot cross threads or processes')
        yield
        return
    with ExitStack() as stack:
        state = dict(owner=owner, store=None, stack=stack)
        token = _EVIDENCE_READ.set(state)
        try:
            yield
        finally:
            _EVIDENCE_READ.reset(token)


@contextmanager
def ordered_evidence_reads(consume):
    """Deliver one caller's prechecked, ordered references to the original validator."""
    state = _EVIDENCE_READ.get()
    check(state is not None and state['owner'] == (os.getpid(), threading.get_ident())
          and 'ordered_reads' not in state, 'ordered evidence reads require the owning operation')
    state['ordered_reads'] = consume
    try:
        yield
    finally:
        del state['ordered_reads']


def _evidence_read_store():
    state = _EVIDENCE_READ.get()
    if state is None:
        return CentralStore()
    check(state['owner'] == (os.getpid(), threading.get_ident()),
          'evidence read scope cannot cross threads or processes')
    if state['store'] is None:
        store = CentralStore()
        batch = getattr(store, 'batch_connections', None)
        if batch is not None and not getattr(store, 'batch_connections_active', False):
            state['stack'].enter_context(batch())
        state['store'] = store
    return state['store']


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def check(ok, message):
    if not ok:
        raise EvidenceError('central_storage', message)


def artifact_source_paths(root):
    """Enumerate ordinary artifact members without following links or reparse points."""
    paths = {}
    directories = [root]
    while directories:
        with os.scandir(directories.pop()) as entries:
            for entry in entries:
                info = entry.stat(follow_symlinks=False)
                check(not stat.S_ISLNK(info.st_mode)
                      and not getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT,
                      VERIFIED_TREE_CHANGED)
                path = Path(entry.path)
                if stat.S_ISDIR(info.st_mode):
                    directories.append(path)
                elif (stat.S_ISREG(info.st_mode) and '__pycache__' not in path.parts
                      and path.name != 'artifact_bundle.json'):
                    paths[path.relative_to(root).as_posix()] = path
    return paths


def artifact_file_identity(path):
    """Hash and count bytes from the same file descriptor."""
    hash_value = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            hash_value.update(block)
            size += len(block)
    return {'sha256': hash_value.hexdigest(), 'bytes': size}


def _cas_file_stamp(path):
    if os.name == 'nt':
        import ctypes
        import msvcrt

        # Windows stat exposes creation time. FileBasicInfo also returns the
        # change time, which advances even if LastWriteTime is restored.
        with path.open('rb') as stream:
            info = os.fstat(stream.fileno())
            handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
            basic = (ctypes.c_int64 * 5)()
            if not ctypes.windll.kernel32.GetFileInformationByHandleEx(
                handle, 0, ctypes.byref(basic), ctypes.sizeof(basic)
            ):
                raise ctypes.WinError()
            changed = basic[3]
    else:
        info = path.stat()
        changed = info.st_ctime_ns
    return path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, changed


class CentralStore:
    def __init__(self, *, prefix='qr_', connect=None, archive_root=None):
        check(bool(re.fullmatch(r'qr_[a-z0-9_]*', prefix)), 'invalid table namespace')
        self.prefix = prefix
        self._connect = connect
        self._batch_connection = None
        self._batch_owner = None
        self._connection_depth = 0
        self.measurements = {'connections': 0, 'connection_seconds': 0., 'catalog_queries': 0,
                             'catalog_seconds': 0., 'stage_files': 0, 'stage_seconds': 0.,
                             'restore_files': 0, 'restore_copy_seconds': 0.}
        self.archive_root = Path(archive_root or os.environ.get('BT_ARCHIVE_ROOT', ''))
        check(bool(archive_root or os.environ.get('BT_ARCHIVE_ROOT')), 'BT_ARCHIVE_ROOT is required')

    @property
    def batch_connections_active(self):
        if self._batch_owner is not None:
            check(self._batch_owner == (os.getpid(), threading.get_ident()),
                  'connection batch cannot cross threads or processes')
        return self._batch_owner is not None

    @contextmanager
    def batch_connections(self):
        """Reuse a connection, preserving each original method's transaction."""
        check(self._batch_owner is None, 'nested connection batches are forbidden')
        self._batch_owner = (os.getpid(), threading.get_ident())
        try:
            yield self
        finally:
            try:
                if self._batch_connection is not None:
                    self._batch_connection.close()
            finally:
                self._batch_connection = self._batch_owner = None

    def _open_connection(self):
        started = time.perf_counter()
        if self._connect:
            con = self._connect()
        else:
            import pymysql
            check(all(os.environ.get(k) for k in ['MYSQL_HOST','MYSQL_USER','MYSQL_PASSWORD','MYSQL_DATABASE']),
                  'MYSQL_* credentials must be supplied by the existing environment')
            con = pymysql.connect(host=os.environ['MYSQL_HOST'], port=int(os.environ.get('MYSQL_PORT',3306)),
                user=os.environ['MYSQL_USER'], password=os.environ['MYSQL_PASSWORD'],
                database=os.environ['MYSQL_DATABASE'], charset='utf8mb4', autocommit=False,
                connect_timeout=10, read_timeout=90, write_timeout=90)
        self.measurements['connections'] += 1
        self.measurements['connection_seconds'] += time.perf_counter()-started
        return con

    @contextmanager
    def connection(self):
        reusable = self._batch_owner is not None and self._connection_depth == 0
        if self._batch_owner is not None:
            check(self._batch_owner == (os.getpid(), threading.get_ident()),
                  'connection batch cannot cross threads or processes')
        if reusable:
            if self._batch_connection is None:
                self._batch_connection = self._open_connection()
            con = self._batch_connection
        else:
            con = self._open_connection()
        self._connection_depth += 1
        try:
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            self._connection_depth -= 1
            if not reusable:
                con.close()

    def initialize(self):
        statements = {
            'record': 'kind VARCHAR(32) NOT NULL, record_key VARCHAR(191) NOT NULL, revision CHAR(64) NOT NULL, body LONGTEXT NOT NULL, PRIMARY KEY(kind,record_key,revision)',
            'head': 'kind VARCHAR(32) NOT NULL, record_key VARCHAR(191) NOT NULL, revision CHAR(64) NOT NULL, PRIMARY KEY(kind,record_key)',
            'object': 'sha256 CHAR(64) PRIMARY KEY, byte_size BIGINT NOT NULL, uri VARCHAR(255) NOT NULL',
            'source': 'source_key CHAR(64) NOT NULL, sha256 CHAR(64) NOT NULL, source_path TEXT NOT NULL, PRIMARY KEY(source_key,sha256)',
            'stream': 'stream_key VARCHAR(191) PRIMARY KEY',
            'event': 'stream_key VARCHAR(191) NOT NULL, seq BIGINT NOT NULL, body LONGTEXT NOT NULL, sha256 CHAR(64) NOT NULL, PRIMARY KEY(stream_key,seq)',
        }
        with self.connection() as con, con.cursor() as c:
            for name, columns in statements.items():
                c.execute(f'CREATE TABLE IF NOT EXISTS {self.prefix}{name} ({columns}) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin')
        return {'tables': [self.prefix+k for k in statements]}

    def _put(self, c, kind, key, body):
        digest = canonical_hash(body)
        c.execute(f'INSERT IGNORE INTO {self.prefix}record VALUES (%s,%s,%s,%s)', (kind,key,digest,encoded(body)))
        c.execute(f'SELECT body FROM {self.prefix}record WHERE kind=%s AND record_key=%s AND revision=%s', (kind,key,digest))
        check(json.loads(c.fetchone()[0]) == body, 'record identity conflict')
        c.execute(f'INSERT INTO {self.prefix}head VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE revision=VALUES(revision)', (kind,key,digest))
        return digest

    def put(self, kind, key, body, *, expected=None):
        with self.connection() as con, con.cursor() as c:
            if expected is not None:
                c.execute(f'SELECT revision FROM {self.prefix}head WHERE kind=%s AND record_key=%s FOR UPDATE', (kind,key))
                row = c.fetchone()
                check(row is not None and row[0] == expected, 'publication head changed')
            return self._put(c,kind,key,body)

    def seed(self, kind, key, body):
        """An import may be repeated, but may never replace newer shared history."""
        with self.connection() as con, con.cursor() as c:
            c.execute(f'SELECT revision FROM {self.prefix}head WHERE kind=%s AND record_key=%s FOR UPDATE',(kind,key))
            row=c.fetchone()
            check(row is None or row[0]==canonical_hash(body),'import would replace a different central revision')
            return self._put(c,kind,key,body)

    def get(self, kind, key, revision=None):
        with self.connection() as con, con.cursor() as c:
            if revision is None:
                c.execute(f'SELECT revision FROM {self.prefix}head WHERE kind=%s AND record_key=%s', (kind,key))
                row = c.fetchone()
                check(row is not None, 'central record not registered: '+kind+'/'+key)
                revision = row[0]
            c.execute(f'SELECT body FROM {self.prefix}record WHERE kind=%s AND record_key=%s AND revision=%s', (kind,key,revision))
            row = c.fetchone()
        check(row is not None, 'central record version missing')
        body = json.loads(row[0])
        check(canonical_hash(body) == revision, 'central record hash mismatch')
        return body, revision

    def latest_completed_session(self, lane):
        """Discover the latest closed research task without changing its head."""
        prefix = lane.replace('!', '!!').replace('%', '!%').replace('_', '!_') + '/%'
        with self.connection() as con, con.cursor() as cursor:
            # Current session keys are lane/run_id. Unscoped legacy keys still
            # need the JSON lane check. Keep large bodies out of the sort.
            cursor.execute(f'SELECT h.record_key,r.revision FROM {self.prefix}head h '
                f'JOIN {self.prefix}record r ON r.kind=h.kind AND r.record_key=h.record_key '
                "AND r.revision=h.revision WHERE h.kind='research_session' "
                "AND (h.record_key LIKE %s ESCAPE '!' OR h.record_key NOT LIKE %s) "
                "AND JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.lane'))=%s "
                "AND JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.scope'))='research' "
                "AND JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.status'))='completed' "
                "ORDER BY JSON_UNQUOTE(JSON_EXTRACT(r.body,'$.started_at')) DESC,h.record_key DESC LIMIT 1",
                (prefix, '%/%', lane))
            row = cursor.fetchone()
            if row is None:
                return None
            key, revision = row
            cursor.execute(f'SELECT body FROM {self.prefix}record '
                           "WHERE kind='research_session' AND record_key=%s AND revision=%s",
                           (key, revision))
            selected = cursor.fetchone()
        check(selected is not None, 'central record version missing')
        raw, = selected
        body = json.loads(raw)
        check(canonical_hash(body) == revision, 'central record hash mismatch')
        check(body.get('lane') == lane and body.get('scope') == 'research'
              and body.get('status') == 'completed', 'completed session scope differs')
        return body, revision

    def search_documents(self, *, query='', lane=None, run_id=None, limit=10):
        """Bounded lexical discovery over existing closeout records, all revisions."""
        limit = max(1, min(int(limit), 50))
        where = ["kind='operational_review'", "JSON_CONTAINS_PATH(body, 'one', '$.documents')"]
        values = []
        for needle in (query, lane, run_id):
            if needle:
                pattern = '%'+needle.casefold().replace('!', '!!').replace('%', '!%').replace('_', '!_')+'%'
                where.append("(LOWER(body) LIKE %s ESCAPE '!' OR LOWER(record_key) LIKE %s ESCAPE '!')")
                values.extend([pattern, pattern])
        with self.connection() as con, con.cursor() as cursor:
            cursor.execute(f'SELECT record_key,revision,body FROM {self.prefix}record WHERE '
                           +' AND '.join(where)+' ORDER BY record_key,revision LIMIT 501', values)
            rows = cursor.fetchall()
        matches = []; seen = set()
        for key, revision, raw in rows[:500]:
            body = json.loads(raw)
            check(canonical_hash(body) == revision, 'document record hash mismatch')
            for doc in body.get('documents', []):
                if lane and doc.get('lane') not in (None, lane):
                    continue
                if run_id and run_id != (doc.get('run_id') or body.get('run_id')) and run_id not in doc.get('related_run_ids', []):
                    continue
                if query and query.casefold() not in (encoded(doc)+' '+key).casefold():
                    continue
                identity = (key, doc.get('path'), doc.get('sha256'), doc.get('status'))
                if identity in seen:
                    continue
                seen.add(identity)
                matches.append({**doc, 'record_key': key, 'record_revision': revision,
                                'object_readback': 'not_checked_by_search'})
        return {'matches': matches[:limit], 'scanned_records': min(len(rows), 500),
                'truncated': len(rows) > 500 or len(matches) > limit,
                'query': query, 'lane': lane, 'run_id': run_id,
                'coverage': 'Up to 500 matching operational_review revisions with document entries; excludes older unregistered documents and full Markdown text. Recorded status is a snapshot, not current Git authority. Use scoped rg for local docs/reports; resolve SHA for original bytes.'}

    def _loose_object_path(self, digest):
        check(bool(re.fullmatch('[0-9a-f]{64}',digest)), 'invalid object digest')
        return self.archive_root/'quant_research'/'objects'/'sha256'/digest[:2]/digest[2:4]/digest

    def object_path(self, digest):
        loose = self._loose_object_path(digest)
        from .cas_pack import cached_packed_path, resolve_packed_object
        cached = cached_packed_path(self.archive_root, digest)
        if cached is not None:
            return cached
        if loose.is_file():
            return loose
        packed = resolve_packed_object(self.archive_root, digest)
        return packed if packed is not None else loose

    @contextmanager
    def verified_cas_scope(self, *other_stores):
        """Share immutable CAS readbacks only for the lifetime of a projection."""
        stores = (self, *other_stores)
        before = [getattr(store, '_verified_cas', None) for store in stores]
        memo = {}
        try:
            for store in stores:
                store._verified_cas = memo
            yield
        finally:
            for store, prior in zip(stores, before):
                store._verified_cas = prior

    def _cas_identity(self, path):
        cache = getattr(self, '_verified_cas', None)
        if cache is None:
            return artifact_file_identity(path)
        key = _cas_file_stamp(path)
        pending = Future()
        verified = cache.setdefault(key, pending)
        if verified is pending:
            try:
                identity = artifact_file_identity(path)
                check(key == _cas_file_stamp(path), 'archive object changed during verification')
                pending.set_result(identity)
            except BaseException as error:
                pending.set_exception(error)
                cache.pop(key, None)
                raise
        return verified.result()

    def stage_object(self, source, expected=None):
        started = time.perf_counter()
        source = Path(source)
        digest = (self._cas_identity(source)['sha256'] if getattr(self, '_verified_cas', None) is not None
                  else file_hash(source))
        check(expected is None or digest == expected, 'source hash differs from registered evidence')
        item = self._stage_known_object(source, digest, self.measurements, prepare_directory=True)
        self.measurements['stage_files'] += 1
        self.measurements['stage_seconds'] += time.perf_counter()-started
        return item

    def _stage_known_object(self, source, digest, measurements, *, prepare_directory=False):
        uri = f'bt-archive://quant_research/sha256/{digest[:2]}/{digest[2:4]}/{digest}'
        target = self._loose_object_path(digest)
        if not target.is_file():
            from .cas_pack import resolve_packed_object
            packed = resolve_packed_object(self.archive_root, digest)
            if packed is not None:
                return {'sha256': digest, 'byte_size': packed.stat().st_size, 'uri': uri}

        def checked_item():
            identity = self._cas_identity(target)
            check(identity['sha256'] == digest, 'archive object is corrupt')
            return {'sha256': digest, 'byte_size': identity['bytes'], 'uri': uri}

        if prepare_directory:
            target.parent.mkdir(parents=True, exist_ok=True)
            exists = target.exists()
        else:
            try:
                return checked_item()
            except FileNotFoundError:
                target.parent.mkdir(parents=True, exist_ok=True)
            exists = False
        if not exists:
            temporary = target.with_name(target.name+'.'+uuid.uuid4().hex+'.partial')
            shutil.copyfile(source,temporary)
            check(file_hash(temporary) == digest, 'archive copy hash mismatch')
            # CAS objects have one byte identity; a concurrent identical writer is harmless.
            # Keep failed copies, and never mask a rename error with cleanup.
            from .cas_io import replace_staged_object
            replace_staged_object(temporary,target,measurements)
        if not prepare_directory or getattr(self, '_verified_cas', None) is not None:
            return checked_item()
        check(file_hash(target) == digest, 'archive object is corrupt')
        return {'sha256': digest, 'byte_size': target.stat().st_size, 'uri': uri}

    def register_objects(self, objects):
        objects = list(objects)
        identities = {}
        for item in objects:
            identity = (item['byte_size'], item['uri'])
            check(item['sha256'] not in identities or identities[item['sha256']] == identity,
                  'object catalog conflict')
            identities[item['sha256']] = identity
        if not identities:
            return
        with self.connection() as con, con.cursor() as c:
            entries = list(identities.items())
            for offset in range(0, len(entries), 500):
                chunk = entries[offset:offset+500]
                values = tuple(value for digest, identity in chunk for value in (digest, *identity))
                self.catalog_query(c, f'INSERT IGNORE INTO {self.prefix}object VALUES '+
                                   ','.join(['(%s,%s,%s)']*len(chunk)), values)
                self.catalog_query(c, f'SELECT sha256,byte_size,uri FROM {self.prefix}object WHERE sha256 IN ('+
                                   ','.join(['%s']*len(chunk))+')', tuple(digest for digest, _ in chunk))
                observed = {digest:(size,uri) for digest,size,uri in c.fetchall()}
                check(observed == dict(chunk), 'object catalog conflict')
            for item in objects:
                for source in item.get('sources',[]):
                    key = hashlib.sha256(source.encode('utf-8')).hexdigest()
                    c.execute(f'INSERT IGNORE INTO {self.prefix}source VALUES (%s,%s,%s)',(key,item['sha256'],source))

    def archive_evidence(self, refs, workspace, *, progress=None, io_workers=1):
        """Verify all declared paths, then register and read back each SHA once."""
        check(type(io_workers) is int and 1 <= io_workers <= 4, 'invalid artifact archive I/O worker count')
        with ExitStack() as stack:
            pool = (stack.enter_context(ThreadPoolExecutor(max_workers=io_workers, thread_name_prefix='qr-evidence'))
                    if io_workers > 1 else None)
            return self._archive_evidence(list(refs), Path(workspace), progress, io_workers, pool)

    def _archive_evidence(self, refs, workspace, progress, io_workers, pool):
        paths = {}
        counts = {'refs': len(refs), 'distinct_paths': 0, 'unique_objects': 0, 'restored_paths': 0}
        def notify(phase, completed, total):
            if progress:
                progress(phase, {**counts, 'completed': completed, 'total': total})

        def absolute(name):
            return (workspace / name).resolve()

        def verified(key):
            path, digest = key
            if path.is_file():
                check(file_hash(path) == digest, 'local evidence missing or changed')
                return path
            return None

        notify('verify', 0, len(refs))
        if pool is not None:
            names = dict.fromkeys(ref['path'] for ref in refs)
            locations = dict(zip(names, pool.map(absolute, names)))
        # Deduplicate path+SHA, not SHA alone: a corrupt second local copy must fail.
        for index, ref in enumerate(refs, 1):
            path = locations[ref['path']] if pool is not None else absolute(ref['path'])
            digest = ref['sha256']
            self.object_path(digest)
            key = (path, digest)
            if key not in paths:
                paths[key] = None if pool is not None else verified(key)
            if pool is None and index % 500 == 0:
                notify('verify', index, len(refs))
        if pool is not None:
            for index, (key, path) in enumerate(zip(paths, pool.map(verified, paths)), 1):
                paths[key] = path
                if index % 500 == 0:
                    notify('verify', index, len(refs))
        counts['distinct_paths'] = len({key[0] for key in paths})
        missing = [key for key, path in paths.items() if path is None]
        if missing:
            check(os.environ.get('QR_STORAGE_BACKEND') != 'offline', 'offline evidence is missing')
            options = {'io_workers': io_workers} if pool is not None else {}
            resolved = self.resolve_many((digest for _, digest in missing), **options)
            for key in missing:
                paths[key] = resolved[key[1]]
            counts['restored_paths'] = len(missing)
        sources = {}
        for (_, digest), path in paths.items():
            sources.setdefault(digest, path)
        counts['unique_objects'] = len(sources)
        notify('verify', len(refs), len(refs))
        objects = []
        notify('stage', 0, len(sources))
        staged = ((self.stage_object(path, digest) for digest, path in sources.items()) if pool is None
                  else self._stage_verified_objects(pool, sources, recheck_source=True))
        for index, item in enumerate(staged, 1):
            objects.append(item)
            if index % 500 == 0:
                notify('stage', index, len(sources))
        notify('stage', len(sources), len(sources))
        if objects:
            notify('register', 0, len(objects))
            self.register_objects(objects)
            notify('register', len(objects), len(objects))
            notify('readback', 0, len(objects))
            options = ({'expected_sizes': {item['sha256']: item['byte_size'] for item in objects},
                        'io_workers': io_workers} if pool is not None else {})
            self.resolve_many(sources, **options)
            notify('readback', len(objects), len(objects))
        return counts

    def resolve(self, digest):
        with self.connection() as con, con.cursor() as c:
            self.catalog_query(c, f'SELECT byte_size,uri FROM {self.prefix}object WHERE sha256=%s',(digest,))
            row = c.fetchone()
        check(row is not None, 'object is not registered')
        path = self.object_path(digest)
        from .cas_pack import verified_cache_identity
        identity = verified_cache_identity(path, digest)
        check((identity['bytes'] == row[0] if identity else
               path.is_file() and path.stat().st_size == row[0] and file_hash(path) == digest),
              'registered archive object missing or changed')
        return path

    def catalog_query(self, cursor, sql, values):
        started = time.perf_counter()
        try:
            return cursor.execute(sql, values)
        finally:
            self.measurements['catalog_queries'] += 1
            self.measurements['catalog_seconds'] += time.perf_counter()-started

    def resolve_many(self, digests, *, expected_sizes=None, io_workers=None):
        """One catalog connection per bounded bundle; every byte hash still checked."""
        digests = list(dict.fromkeys(digests))
        if expected_sizes is not None:
            check(set(digests) == set(expected_sizes), 'incomplete expected archive object sizes')
            io_workers = 4 if io_workers is None else io_workers
        if io_workers is not None:
            check(type(io_workers) is int and 1 <= io_workers <= 4, 'invalid artifact archive I/O worker count')
        rows = {}
        with self.connection() as con, con.cursor() as cursor:
            for offset in range(0, len(digests), 500):
                part = digests[offset:offset+500]
                self.catalog_query(cursor, f'SELECT sha256,byte_size,uri FROM {self.prefix}object WHERE sha256 IN ('+
                                   ','.join(['%s']*len(part))+')', tuple(part))
                rows.update({r[0]: r[1:] for r in cursor.fetchall()})
        def verify_object(digest):
            check(digest in rows, 'object is not registered')
            path = self.object_path(digest)
            from .cas_pack import verified_cache_identity
            cached = verified_cache_identity(path, digest)
            if expected_sizes is None:
                check((cached['bytes'] == rows[digest][0] if cached else path.is_file() and path.stat().st_size == rows[digest][0] and file_hash(path) == digest),
                      'registered archive object missing or changed')
            else:
                size = expected_sizes[digest]
                check(rows[digest][0] == size, 'registered archive object size differs from attestation')
                try:
                    observed = cached or self._cas_identity(path)
                except (FileNotFoundError, IsADirectoryError):
                    observed = None
                check(observed == {'sha256': digest, 'bytes': size}, 'registered archive object missing or changed')
            return digest, path

        if io_workers is None and len(digests) < 32:
            return dict(map(verify_object, digests))
        # Large readbacks share the same four-worker NAS limit as attestation bundles.
        with ThreadPoolExecutor(max_workers=io_workers or 4, thread_name_prefix='qr-artifact-readback') as pool:
            return dict(pool.map(verify_object, digests))

    def source_versions(self, source):
        key=hashlib.sha256(source.encode('utf-8')).hexdigest()
        with self.connection() as con,con.cursor() as c:
            c.execute(f'SELECT s.sha256,o.uri,o.byte_size FROM {self.prefix}source s JOIN {self.prefix}object o ON o.sha256=s.sha256 WHERE s.source_key=%s AND s.source_path=%s',(key,source))
            rows=c.fetchall()
        return [{'sha256':d,'uri':u,'bytes':n} for d,u,n in rows]

    def freeze_tree(self, root, *, expected_files=None, io_workers=1):
        """Freeze a tree, optionally checking a complete, already audited file inventory."""
        check(type(io_workers) is int and 1 <= io_workers <= 4, 'invalid artifact archive I/O worker count')
        if expected_files is not None:
            return self._freeze_verified_tree(Path(root).resolve(), expected_files, io_workers)
        check(io_workers == 1, 'parallel archive staging requires a verified file inventory')
        root=Path(root).resolve();members={};objects=[]
        for path in sorted(root.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.name!='artifact_bundle.json':
                obj=self.stage_object(path);objects.append(obj)
                members[path.relative_to(root).as_posix()]=obj
        self.register_objects(objects)
        manifest=root/'artifact_bundle.json'
        manifest.write_text(encoded({'schema':1,'files':members}),encoding='utf-8')
        obj=self.stage_object(manifest);self.register_objects([obj])
        return {'path':str(manifest),'sha256':obj['sha256'],'uri':obj['uri']}

    def _freeze_verified_tree(self, root, expected, io_workers):
        paths = artifact_source_paths(root)
        check(paths.keys() == expected.keys(), VERIFIED_TREE_CHANGED)

        def verify(name):
            observed = artifact_file_identity(paths[name])
            check(expected[name] == observed, VERIFIED_TREE_CHANGED)
            return name, observed['sha256']

        with ThreadPoolExecutor(max_workers=io_workers, thread_name_prefix='qr-artifact') as pool:
            logical = dict(pool.map(verify, sorted(paths)))
            unique = {}
            for name, digest in logical.items():
                unique.setdefault(digest, paths[name])
            objects = {item['sha256']: item for item in self._stage_verified_objects(pool, unique)}
        check(all(objects[digest]['byte_size'] == expected[name]['bytes']
                  for name, digest in logical.items()), VERIFIED_TREE_CHANGED)
        manifest = root / 'artifact_bundle.json'
        manifest.write_text(encoded({'schema': 1, 'files': {name: objects[digest] for name, digest in logical.items()}}),
                            encoding='utf-8')
        bundle = self.stage_object(manifest)
        self.register_objects([*objects.values(), bundle])
        return {'path': str(manifest), 'sha256': bundle['sha256'], 'uri': bundle['uri']}

    def _stage_verified_objects(self, pool, sources, *, recheck_source=False):
        # Only the owner writes the catalog. Keep measurements on file workers
        # private during the I/O and merge them even on an interrupted rename.
        measurement_lock = threading.Lock()

        def stage(entry):
            digest, source = entry
            started = time.perf_counter()
            measurements = {}
            try:
                if recheck_source:
                    check(file_hash(source) == digest, 'source hash differs from registered evidence')
                item = self._stage_known_object(source, digest, measurements)
                measurements['stage_files'] = 1
                measurements['stage_seconds'] = time.perf_counter() - started
                return item
            finally:
                with measurement_lock:
                    for key, value in measurements.items():
                        if key == 'cas_sharing_events':
                            self.measurements.setdefault(key, []).extend(value)
                        else:
                            self.measurements[key] = self.measurements.get(key, 0) + value

        return pool.map(stage, sources.items())

    def restore_tree(self, digest, destination):
        destination=Path(destination).resolve()
        check(not destination.exists(),'restore destination must not exist')
        manifest=json.loads(self.resolve(digest).read_text(encoding='utf-8'))
        check(manifest.get('schema')==1 and isinstance(manifest.get('files'),dict),'invalid artifact bundle')
        targets=[]
        for name,item in manifest['files'].items():
            check(isinstance(name,str) and name and '\\' not in name and ':' not in name
                  and not name.startswith('/') and all(part not in ('','.','..') for part in name.split('/')),
                  'unsafe bundle member name')
            target=(destination/name).resolve()
            check(target.is_relative_to(destination) and target!=destination,'bundle path escapes destination')
            targets.append((target,item))
        sources = self.resolve_many(item['sha256'] for _,item in targets)
        for target,item in targets:
            source=sources[item['sha256']];target.parent.mkdir(parents=True,exist_ok=True)
            started = time.perf_counter()
            shutil.copyfile(source,target)
            check(file_hash(target)==item['sha256'],'restored file hash differs')
            self.measurements['restore_files'] += 1
            self.measurements['restore_copy_seconds'] += time.perf_counter()-started
        return {'files':len(targets),'path':str(destination),'manifest_sha256':digest}

    @contextmanager
    def stream(self, key):
        with self.connection() as con, con.cursor() as c:
            # Take an exclusive lock directly. INSERT IGNORE first takes a
            # shared duplicate-key lock; two readers upgrading it can deadlock.
            c.execute(f'INSERT INTO {self.prefix}stream VALUES (%s) '
                      'ON DUPLICATE KEY UPDATE stream_key=VALUES(stream_key)', (key,))
            c.execute(f'SELECT stream_key FROM {self.prefix}stream WHERE stream_key=%s FOR UPDATE',(key,))
            c.fetchone()
            yield c

    def stream_rows(self, c, key):
        from pymysql.cursors import SSCursor
        # Keep the existing connection, transaction and stream lock. Buffering
        # every historical JSON body duplicates the entire reconstructed state.
        with c.connection.cursor(SSCursor) as rows:
            rows.execute(f'SELECT seq,body,sha256 FROM {self.prefix}event WHERE stream_key=%s ORDER BY seq',(key,))
            yield from rows

    def stream_row_signatures(self, c, key):
        """Read every current body fingerprint in the existing stream transaction.

        The stored event digest alone cannot detect a body changed without its
        digest. SHA2 is therefore evaluated against each body on every call;
        this is neither a head-only check nor a separately persisted checksum.
        Cold reads compare these bytes with the full fetched UTF-8 bodies.
        """
        c.execute(f'SELECT seq,sha256,SHA2(CAST(body AS BINARY),256) '
                  f'FROM {self.prefix}event WHERE stream_key=%s ORDER BY seq',(key,))
        return c.fetchall()

    def append_event(self, c, key, seq, body, digest):
        c.execute(f'INSERT INTO {self.prefix}event VALUES (%s,%s,%s,%s)',(key,seq,body,digest))

    def legacy_search(self, *, query='', lane=None, limit=10):
        limit = max(1,min(int(limit),50))
        names = ['summary.json','decision_index.json','artifact_paths/decision_index',
            'strategy_contracts.json','strategy_contracts','artifact_paths/strategy_contracts',
            'research_item_contracts.json','artifact_paths/research_item_contracts',
            'mechanism_cards.json','mechanism_cards.csv','artifact_paths/mechanism_cards',
            'artifact_paths/item_mechanism_cards','artifact_paths/retrospective_mechanism_cards',
            'artifact_paths/contract_specs','artifact_paths/study_contract']
        where = ['d.logical_name IN ('+','.join(['%s']*len(names))+')']
        values = list(names)
        if lane:
            where.append('r.strategy_family=%s'); values.append(lane)
        scope = ' AND '.join(where); scope_values = list(values)
        if query:
            # A mechanism identifier's underscores are literal, not SQL wildcards.
            pattern = '%'+query.lower().replace('!','!!').replace('%','!%').replace('_','!_')+'%'
            where.append('('+' OR '.join("LOWER("+field+") LIKE %s ESCAPE '!'" for field in
                ['r.run_id','r.title','d.content_json','d.content_text'])+')')
            values.extend([pattern]*4)
        select = ('SELECT r.run_id,r.strategy_family,r.title,r.status,r.updated_at,d.logical_name,d.sha256,'
               'd.object_uri,c.normalization_status,c.comparability_cohort_id ')
        joins = (
               'FROM research_artifact_run r JOIN research_artifact_document d ON r.run_id=d.run_id '
               'LEFT JOIN research_result_run_contract c ON c.run_id=r.run_id ')
        order = ' ORDER BY r.updated_at DESC,r.run_id,d.logical_name'
        row_limit = limit*len(names)
        sql = select+joins+'WHERE '+' AND '.join(where)+order+' LIMIT %s'
        values.append(row_limit+1)
        external = []; external_count = 0
        with self.connection() as con, con.cursor() as c:
            c.execute(sql,values)
            rows = c.fetchall()
            c.execute('SELECT COUNT(*),MAX(updated_at) FROM research_artifact_run'+(' WHERE strategy_family=%s' if lane else ''), (lane,) if lane else ())
            count, updated = c.fetchone()
            if query:
                external_scope = scope+' AND d.content_json IS NULL AND d.content_text IS NULL'
                c.execute('SELECT COUNT(*) '+joins+'WHERE '+external_scope,scope_values)
                external_count = c.fetchone()[0]
                c.execute(select+',d.byte_size '+joins+'WHERE '+external_scope+order+' LIMIT %s',
                          [*scope_values,512])
                external = c.fetchall()
        scan = {'eligible_documents':external_count,'selected_documents':len(external),
            'verified_objects':0,'verified_bytes':0,'searched_documents':0,'skipped_documents':[],
            'attempted_object_bytes':0,
            'document_limit':512,'per_object_byte_limit':1024*1024,'total_byte_limit':16*1024*1024,
            'all_selected_documents_searched':False,'eligible_scope_complete':False}
        verified = {}; failures = {}; extra_rows = []
        for row in external:
            digest, size = row[6], row[10]
            if digest not in verified:
                reason = (failures.get(digest) or ('missing_identity' if not digest else
                    'unknown_size' if size is None or size < 0 else
                    'object_byte_limit' if size > scan['per_object_byte_limit'] else
                    'total_byte_limit' if scan['attempted_object_bytes']+size > scan['total_byte_limit'] else None))
                if reason is None:
                    scan['attempted_object_bytes'] += size
                    try:
                        path = self.object_path(digest)
                        check(path.is_file() and path.stat().st_size == size,
                              'legacy document missing or size differs from archive')
                        path = self.resolve(digest)
                        text = path.read_text(encoding='utf-8-sig')
                        if row[5].endswith('.json') or text.lstrip().startswith(('{','[')):
                            text = encoded(json.loads(text))
                    except EvidenceError as exc:
                        reason = exc.reason
                    except (UnicodeError,json.JSONDecodeError):
                        reason = 'unparsed_document'
                if reason:
                    failures[digest] = reason
                    scan['skipped_documents'].append({'run_id':row[0],'logical_name':row[5],
                        'sha256':digest,'reason':reason})
                    continue
                # Evidence gaps remain explicit. Database/network failures propagate;
                # no document is substituted from a local research directory.
                verified[digest] = query.casefold() in text.casefold()
                scan['verified_objects'] += 1; scan['verified_bytes'] += size
            scan['searched_documents'] += 1
            if verified[digest]: extra_rows.append(row[:10])
        scan['all_selected_documents_searched'] = scan['searched_documents'] == len(external)
        scan['eligible_scope_complete'] = bool(query) and external_count == scan['searched_documents']
        matches = {}
        seen = set()
        for run, family, title, status, at, logical, digest, uri, normalization, cohort in [*rows[:row_limit],*extra_rows]:
            if (run,logical) in seen: continue
            seen.add((run,logical))
            entry = matches.setdefault(run,{'run_id':run,'lane':family,'title':title,'status':status,'updated_at':str(at),
                'source':'backtesting_mysql','normalization_status':normalization,'cohort':cohort,
                'comparison_allowed':False,'evidence':[]})
            entry['evidence'].append({'logical_name':logical,'sha256':digest,'uri':uri,'document':f'mysql-artifact://{run}/{logical}'})
        ordered = sorted(matches.values(),key=lambda m:(m['updated_at'],m['run_id']),reverse=True)
        return {'matches':ordered[:limit], 'registered_runs':count,'latest_run_at':str(updated),
                'searched_logical_names':names,'external_scan':scan,
                'results_truncated':len(rows)>row_limit or len(matches)>limit,
                'coverage':'bounded lexical query; unparsed history and absent matches do not establish novelty'}

    def legacy_document(self, run, logical):
        with self.connection() as con, con.cursor() as c:
            c.execute('SELECT content_json,content_text,object_uri,sha256 FROM research_artifact_document WHERE run_id=%s AND logical_name=%s',(run,logical))
            row = c.fetchone()
        check(row is not None, 'legacy document missing')
        body, text, uri, digest = row
        if body is not None or text is not None:
            return {'run_id':run,'logical_name':logical,'body':json.loads(body) if body else text,'sha256':digest,'source':'backtesting_mysql'}
        check(bool(digest), 'legacy external document lacks an identity')
        return {'run_id':run,'logical_name':logical,'path':str(self.resolve(digest)),'sha256':digest,'source':'central_archive'}

    def export(self):
        result = {'schema':1,'created_at':datetime.now(timezone.utc).isoformat(),'tables':{}}
        with self.connection() as con, con.cursor() as c:
            c.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
            for table in ['record','head','object','source','stream','event']:
                c.execute(f'SELECT * FROM {self.prefix}{table}')
                result['tables'][table] = sorted([list(row) for row in c.fetchall()],key=encoded)
        result['sha256'] = canonical_hash(result)
        return result

    def restore(self, snapshot):
        check(snapshot.get('schema')==1 and isinstance(snapshot.get('tables'),dict)
              and set(snapshot['tables'])=={'record','head','object','source','stream','event'},
              'snapshot must contain all six tables at schema 1')
        check(canonical_hash({k:v for k,v in snapshot.items() if k!='sha256'}) == snapshot['sha256'], 'snapshot hash mismatch')
        with self.connection() as con, con.cursor() as c:
            for table,rows in snapshot['tables'].items():
                check(table in ['record','head','object','source','stream','event'], 'unknown snapshot table')
                c.execute(f'SELECT COUNT(*) FROM {self.prefix}{table}')
                check(c.fetchone()[0] == 0, 'restore target must be empty')
                if rows:
                    c.executemany(f'INSERT INTO {self.prefix}{table} VALUES ('+','.join(['%s']*len(rows[0]))+')',rows)


def published_memory(*, offline=None):
    if offline is None:
        offline = os.environ.get('QR_STORAGE_BACKEND') == 'offline'
    if offline:
        from importlib.resources import files
        return json.loads(files('quant_research').joinpath('data/research_memory.json').read_text(encoding='utf-8'))
    body, revision = CentralStore().get('memory','published')
    return {**body,'source':'mysql:qr_record/memory/published','source_sha256':revision}


def resolve_evidence(ref, workspace, *, archive_resolver=None):
    """Verify the original path or resolve its digest through the supplied archive reader."""
    if archive_resolver is None:
        operation = _EVIDENCE_READ.get()
        if operation is not None and 'ordered_reads' in operation:
            check(operation['owner'] == (os.getpid(), threading.get_ident()), 'evidence read scope cannot cross threads or processes')
            return operation['ordered_reads'](ref, workspace)
    local = Path(workspace)/ref['path']
    if local.is_file():
        check(file_hash(local) == ref['sha256'], 'local evidence missing or changed')
        return local.resolve()
    check(os.environ.get('QR_STORAGE_BACKEND') != 'offline','offline evidence is missing')
    resolve = _evidence_read_store().resolve if archive_resolver is None else archive_resolver
    return resolve(ref['sha256'])


def installed_publications(lane, freeze_ts):
    from ..core.visibility import prior_results_visible
    root = Path(os.environ['LOCALAPPDATA']) / 'QuantResearch/BacktestEngineering'
    visible, prefixes = {}, set()
    for pointer in sorted(root.glob('active-release*.txt')):
        release = Path(pointer.read_text(encoding='utf-8-sig').strip())
        settings = json.loads((release / 'installation.json').read_bytes())
        prefix = settings['store_prefix']
        if prefix in prefixes:
            continue
        prefixes.add(prefix)
        jobs = CentralStore(prefix=prefix, archive_root=settings['archive_root'])
        for row in prior_results_visible(jobs, lane=lane, freeze_ts=freeze_ts):
            visible[row['run_id']] = row
    check(prefixes, 'no installed publication stores')
    return sorted(visible.values(), key=lambda row: (row['published_at'], row['run_id']))
