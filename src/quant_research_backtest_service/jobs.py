"""Persistent service-owned queue on the existing NAS MySQL connection."""

from contextlib import contextmanager
from datetime import datetime, timezone
import uuid

from quant_research.adapters.central import encoded
from quant_research.core.experiment import canonical_hash
from .protocol import parse_json, require, token


ACTIVE = ('queued', 'replaying', 'verifying', 'sealing')
FAILED = ('replay_failed', 'verification_failed', 'seal_failed')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


class MySQLJobs:
    def __init__(self, store, environment):
        require(token(environment), 'invalid_service_environment')
        self.store = store
        self.environment = environment
        self.job_table = store.prefix + 'backtest_job'
        self.event_table = store.prefix + 'backtest_job_event'
        self.lock = 'qr:backtest:' + canonical_hash([store.prefix, environment])[:48]

    def initialize(self):
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute(f'CREATE TABLE IF NOT EXISTS {self.job_table} ('
                           'environment VARCHAR(128) NOT NULL, run_id CHAR(32) NOT NULL, '
                           'principal VARCHAR(128) NOT NULL, idempotency_key VARCHAR(128) NOT NULL, '
                           'state VARCHAR(24) NOT NULL, event_no INT UNSIGNED NOT NULL, '
                           'created_at VARCHAR(35) NOT NULL, sha256 CHAR(64) NOT NULL, body LONGTEXT NOT NULL, '
                           'PRIMARY KEY (environment,run_id), UNIQUE KEY (environment,principal,idempotency_key), '
                           'KEY (environment,state,created_at,run_id)) ENGINE=InnoDB '
                           'DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin')
            cursor.execute(f'CREATE TABLE IF NOT EXISTS {self.event_table} ('
                           'environment VARCHAR(128) NOT NULL, run_id CHAR(32) NOT NULL, '
                           'event_no INT UNSIGNED NOT NULL, sha256 CHAR(64) NOT NULL, body LONGTEXT NOT NULL, '
                           'PRIMARY KEY (environment,run_id,event_no)) ENGINE=InnoDB '
                           'DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin')

    def _decode(self, row):
        if row is None:
            return None
        run_id, principal, state, sequence, digest, raw = row
        body = parse_json(raw)
        require(canonical_hash(body) == digest and (body['run_id'], body['principal'], body['state'], body['sequence'])
                == (run_id, principal, state, sequence), 'job_record_integrity_error', 503)
        return body

    def _read(self, cursor, predicate, values):
        # Predicates are fixed, private SQL fragments. All request values are parameters.
        cursor.execute(f'SELECT run_id,principal,state,event_no,sha256,body FROM {self.job_table} '
                       'WHERE environment=%s AND ' + predicate, (self.environment, *values))
        return self._decode(cursor.fetchone())

    def _event(self, cursor, job):
        body = {key: job[key] for key in ('sequence', 'state', 'updated_at', 'failure', 'stage_seconds')}
        cursor.execute(f'INSERT INTO {self.event_table} VALUES (%s,%s,%s,%s,%s)',
                       (self.environment, job['run_id'], job['sequence'], canonical_hash(body), encoded(body)))

    def find_submission(self, principal, key):
        with self.store.connection() as con, con.cursor() as cursor:
            return self._read(cursor, 'principal=%s AND idempotency_key=%s', (principal, key))

    def find_submissions(self, principal, keys):
        keys = tuple(keys)
        if not keys:
            return {}
        placeholders = ','.join(['%s'] * len(keys))
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute(f'SELECT idempotency_key,run_id,principal,state,event_no,sha256,body FROM {self.job_table} '
                           f'WHERE environment=%s AND principal=%s AND idempotency_key IN ({placeholders})',
                           (self.environment, principal, *keys))
            return {key: self._decode(fields) for key, *fields in cursor.fetchall()}

    def states(self, principal, run_ids):
        """Lightweight polling only; terminal consumption authenticates the full record."""
        ids = tuple(run_ids)
        if not ids:
            return {}
        placeholders = ','.join(['%s'] * len(ids))
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute(f'SELECT run_id,state FROM {self.job_table} '
                           f'WHERE environment=%s AND principal=%s AND run_id IN ({placeholders})',
                           (self.environment, principal, *ids))
            return dict(cursor.fetchall())

    def submit(self, principal, request, plan_sha256, disclosure):
        recorded_at = now()
        key = request['idempotency_key']
        request_sha = canonical_hash(request)
        run_id = uuid.uuid4().hex
        job = dict(run_id=run_id, principal=principal, trial_id=request['trial_id'],
                   definition_sha256=request['definition_sha256'], request_sha256=request_sha,
                   plan_sha256=plan_sha256, disclosure=disclosure, state='queued', sequence=0,
                   created_at=recorded_at, updated_at=recorded_at, failure=None, stage_seconds=None,
                   attestation=None, exposed_at=None)
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute(f'INSERT INTO {self.job_table} VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) '
                           'ON DUPLICATE KEY UPDATE run_id=run_id',
                           (self.environment, run_id, principal, key, job['state'], job['sequence'],
                            recorded_at, canonical_hash(job), encoded(job)))
            persisted = self._read(cursor, 'principal=%s AND idempotency_key=%s FOR UPDATE', (principal, key))
            require(persisted is not None, 'job_identity_collision', 503)
            require(persisted['request_sha256'] == request_sha, 'idempotency_conflict', 409)
            created = persisted['run_id'] == run_id
            if created:
                self._event(cursor, persisted)
            return persisted, created

    def get(self, run_id):
        with self.store.connection() as con, con.cursor() as cursor:
            return self._read(cursor, 'run_id=%s', (run_id,))

    def _update(self, cursor, job, state, **fields):
        updated = {**job, 'state': state, 'sequence': job['sequence'] + 1, 'updated_at': now(), **fields}
        cursor.execute(f'UPDATE {self.job_table} SET state=%s,event_no=%s,sha256=%s,body=%s '
                       'WHERE environment=%s AND run_id=%s AND event_no=%s',
                       (state, updated['sequence'], canonical_hash(updated), encoded(updated), self.environment,
                        updated['run_id'], job['sequence']))
        require(cursor.rowcount == 1, 'job_state_changed', 409)
        self._event(cursor, updated)
        return updated

    def retry(self, run_id):
        with self.store.connection() as con, con.cursor() as cursor:
            job = self._read(cursor, 'run_id=%s FOR UPDATE', (run_id,))
            require(job is not None, 'run_not_available', 404)
            require(job['state'] in FAILED, 'run_not_failed', 409)
            return self._update(cursor, job, 'queued', failure=None, stage_seconds=None)

    def result_for(self, run_id, principal):
        with self.store.connection() as con, con.cursor() as cursor:
            job = self._read(cursor, 'run_id=%s FOR UPDATE', (run_id,))
            require(job is not None and job['principal'] == principal, 'run_not_available', 404)
            require(job['disclosure'] == 'owner', 'result_restricted', 403)
            require(job['state'] == 'succeeded' and job['attestation'] is not None, 'result_not_ready', 409)
            if job['exposed_at'] is None:
                job = self._update(cursor, job, job['state'], exposed_at=now(), stage_seconds=None)
            return job['attestation']

    @contextmanager
    def worker(self):
        # The named lock is held by the exact same connection that performs
        # worker state transitions. A disconnected old worker cannot commit.
        with self.store.connection() as con, con.cursor() as cursor:
            cursor.execute('SELECT GET_LOCK(%s,0)', (self.lock,))
            acquired = cursor.fetchone()[0]
            require(acquired is not None, 'worker_lock_unavailable', 503)
            if not acquired:
                yield None
                return
            try:
                yield _WorkerTransaction(self, con)
            finally:
                if con.open:
                    cursor.execute('SELECT RELEASE_LOCK(%s)', (self.lock,))


class _WorkerTransaction:
    def __init__(self, jobs, connection):
        self.jobs = jobs
        self.connection = connection

    @contextmanager
    def _transaction(self):
        with self.connection.cursor() as cursor:
            try:
                cursor.execute('SELECT IS_USED_LOCK(%s)=CONNECTION_ID()', (self.jobs.lock,))
                require(cursor.fetchone()[0] == 1, 'worker_lock_lost', 503)
                yield cursor
                self.connection.commit()
            except BaseException:
                if self.connection.open:
                    self.connection.rollback()
                raise

    def next(self):
        with self._transaction() as cursor:
            return self.jobs._read(cursor, "state IN (%s,%s,%s,%s) ORDER BY state='queued',created_at,run_id LIMIT 1", ACTIVE)

    def update(self, job, state, **fields):
        with self._transaction() as cursor:
            return self.jobs._update(cursor, job, state, **fields)
