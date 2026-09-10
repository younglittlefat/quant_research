"""Shared research authority. SQL and archive I/O stay outside the core."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from ..core.experiment import canonical_hash, EvidenceError
from .storage import file_hash


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def check(ok, message):
    if not ok:
        raise EvidenceError('central_storage', message)


class CentralStore:
    def __init__(self, *, prefix='qr_', connect=None, archive_root=None):
        check(bool(re.fullmatch(r'qr_[a-z0-9_]*', prefix)), 'invalid table namespace')
        self.prefix = prefix
        self._connect = connect
        self.archive_root = Path(archive_root or os.environ.get('BT_ARCHIVE_ROOT', ''))
        check(bool(archive_root or os.environ.get('BT_ARCHIVE_ROOT')), 'BT_ARCHIVE_ROOT is required')

    @contextmanager
    def connection(self):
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
        try:
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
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

    def object_path(self, digest):
        check(bool(re.fullmatch('[0-9a-f]{64}',digest)), 'invalid object digest')
        return self.archive_root/'quant_research'/'objects'/'sha256'/digest[:2]/digest[2:4]/digest

    def stage_object(self, source, expected=None):
        source = Path(source)
        digest = file_hash(source)
        check(expected is None or digest == expected, 'source hash differs from registered evidence')
        target = self.object_path(digest)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            temporary = target.with_name(target.name+'.'+uuid.uuid4().hex+'.partial')
            try:
                shutil.copyfile(source,temporary)
                check(file_hash(temporary) == digest, 'archive copy hash mismatch')
                # CAS objects have one byte identity; a concurrent identical writer is harmless.
                os.replace(temporary,target)
            finally:
                temporary.unlink(missing_ok=True)
        check(file_hash(target) == digest, 'archive object is corrupt')
        return {'sha256':digest,'byte_size':target.stat().st_size,
                'uri':f'bt-archive://quant_research/sha256/{digest[:2]}/{digest[2:4]}/{digest}'}

    def register_objects(self, objects):
        with self.connection() as con, con.cursor() as c:
            for item in objects:
                c.execute(f'INSERT IGNORE INTO {self.prefix}object VALUES (%s,%s,%s)', (item['sha256'],item['byte_size'],item['uri']))
                c.execute(f'SELECT byte_size,uri FROM {self.prefix}object WHERE sha256=%s', (item['sha256'],))
                check(c.fetchone() == (item['byte_size'],item['uri']), 'object catalog conflict')
                for source in item.get('sources',[]):
                    key = hashlib.sha256(source.encode('utf-8')).hexdigest()
                    c.execute(f'INSERT IGNORE INTO {self.prefix}source VALUES (%s,%s,%s)',(key,item['sha256'],source))

    def resolve(self, digest):
        with self.connection() as con, con.cursor() as c:
            c.execute(f'SELECT byte_size,uri FROM {self.prefix}object WHERE sha256=%s',(digest,))
            row = c.fetchone()
        check(row is not None, 'object is not registered')
        path = self.object_path(digest)
        check(path.is_file() and path.stat().st_size == row[0] and file_hash(path) == digest, 'registered archive object missing or changed')
        return path

    def source_versions(self, source):
        key=hashlib.sha256(source.encode('utf-8')).hexdigest()
        with self.connection() as con,con.cursor() as c:
            c.execute(f'SELECT s.sha256,o.uri,o.byte_size FROM {self.prefix}source s JOIN {self.prefix}object o ON o.sha256=s.sha256 WHERE s.source_key=%s AND s.source_path=%s',(key,source))
            rows=c.fetchall()
        return [{'sha256':d,'uri':u,'bytes':n} for d,u,n in rows]

    def freeze_tree(self, root):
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
        for target,item in targets:
            source=self.resolve(item['sha256']);target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target)
            check(file_hash(target)==item['sha256'],'restored file hash differs')
        return {'files':len(targets),'path':str(destination),'manifest_sha256':digest}

    @contextmanager
    def stream(self, key):
        with self.connection() as con, con.cursor() as c:
            c.execute(f'INSERT IGNORE INTO {self.prefix}stream VALUES (%s)',(key,))
            c.execute(f'SELECT stream_key FROM {self.prefix}stream WHERE stream_key=%s FOR UPDATE',(key,))
            c.fetchone()
            yield c

    def stream_rows(self, c, key):
        c.execute(f'SELECT seq,body,sha256 FROM {self.prefix}event WHERE stream_key=%s ORDER BY seq',(key,))
        return c.fetchall()

    def append_event(self, c, key, seq, body, digest):
        c.execute(f'INSERT INTO {self.prefix}event VALUES (%s,%s,%s,%s)',(key,seq,body,digest))

    def legacy_search(self, *, query='', lane=None, limit=10):
        limit = max(1,min(int(limit),50))
        where = ['d.logical_name IN (%s,%s,%s)']
        values = ['summary.json','decision_index.json','artifact_paths/decision_index']
        if lane:
            where.append('r.strategy_family=%s'); values.append(lane)
        if query:
            where.append('(r.title LIKE %s OR d.content_json LIKE %s OR d.content_text LIKE %s)')
            values.extend(['%'+query+'%']*3)
        sql = ('SELECT r.run_id,r.strategy_family,r.title,r.status,r.updated_at,d.logical_name,d.sha256,'
               'd.object_uri,c.normalization_status,c.comparability_cohort_id '
               'FROM research_artifact_run r JOIN research_artifact_document d ON r.run_id=d.run_id '
               'LEFT JOIN research_result_run_contract c ON c.run_id=r.run_id WHERE '+ ' AND '.join(where)+
               ' ORDER BY r.updated_at DESC LIMIT %s')
        values.append(limit*3)
        with self.connection() as con, con.cursor() as c:
            c.execute(sql,values)
            rows = c.fetchall()
            c.execute('SELECT COUNT(*),MAX(updated_at) FROM research_artifact_run'+(' WHERE strategy_family=%s' if lane else ''), (lane,) if lane else ())
            count, updated = c.fetchone()
        matches = {}
        for run, family, title, status, at, logical, digest, uri, normalization, cohort in rows:
            entry = matches.setdefault(run,{'run_id':run,'lane':family,'title':title,'status':status,'updated_at':str(at),
                'source':'backtesting_mysql','normalization_status':normalization,'cohort':cohort,
                'comparison_allowed':False,'evidence':[]})
            entry['evidence'].append({'logical_name':logical,'sha256':digest,'uri':uri,'document':f'mysql-artifact://{run}/{logical}'})
        return {'matches':list(matches.values())[:limit], 'registered_runs':count,'latest_run_at':str(updated),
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


def resolve_evidence(ref, workspace):
    local = Path(workspace)/ref['path']
    if local.is_file():
        check(file_hash(local) == ref['sha256'], 'local evidence missing or changed')
        return local.resolve()
    check(os.environ.get('QR_STORAGE_BACKEND') != 'offline','offline evidence is missing')
    return CentralStore().resolve(ref['sha256'])
