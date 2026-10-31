"""NAS-only engineering store: production exposes reads, never write delegation.

This catalog is an engineering fixture, not a fallback research authority.
Original CentralStore CAS byte verification and archival loops are retained.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

from quant_research.adapters.central import CentralStore, check
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc
from quant_research.core.experiment import EvidenceError
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.ledger import ResearchLedger


@contextmanager
def fixture_stage_gate_boundary(namespace):
    """Deny a production gate before its constructor can create or lock files.

    Producers still receive explicit fixture paths. This extra capability
    check covers every reference to the original class, not selected aliases;
    all actual register/reserve/observe/recover methods remain unchanged.
    """
    from unittest.mock import patch
    from quant_research.adapters.performance_gate import PerformanceGate
    namespace = fixture_output_root(namespace)
    original = PerformanceGate.__init__
    def bound(instance, root, *args, **kwargs):
        selected = fixture_output_root(root)
        check(selected.is_relative_to(namespace), 'fixture cannot open a foreign or production stage gate')
        original(instance, selected, *args, **kwargs)
    with patch.object(PerformanceGate, '__init__', bound):
        yield


def fixture_output_root(value):
    root = Path(value).resolve()
    namespace = (Path(os.environ['BT_ARCHIVE_ROOT'])/'quant_research/tests/round13').resolve()
    check(resolved_nas_unc(root) is not None and root.is_relative_to(namespace) and root != namespace,
          'independent NAS quant_research/tests/round13 namespace required')
    return root


def fixture_session_loader(original, store):
    """Provide an actual isolated projection input; do not intercept writers."""
    def load(ledger, path=None, **kwargs):
        check(ledger.store is store, 'fixture session store changed')
        check(path is None or Path(path).resolve() == store.projection_path,
              'fixture cannot select a production session projection')
        return original(ledger, path=store.projection_path, **kwargs)
    return load


def readonly_pool_factory(module, gate_type, root, *, output_namespace=None):
    """Validate frozen pool metadata without constructing any dispatch capability.

    All constructor input checks and the original _validate_core still execute.
    The production constructor's mkdir and worker/gate write methods are absent.
    """
    root = fixture_output_root(root)
    namespace = fixture_output_root(output_namespace) if output_namespace is not None else root
    check(root.is_relative_to(namespace), 'fixture pool namespace differs')
    def load(profile_ref, workspace, *, fresh=False, require_nas=True):
        profile_ref = module._strict_ref(profile_ref)
        check(type(fresh) is bool and type(require_nas) is bool, 'invalid pool switches')
        envelope = module._json_ref(profile_ref)
        check(set(envelope) == {'schema', 'execution_ref', 'gate_root', 'groups',
              'output_root', 'parent_writer_authority_ref', 'authorizations'} and
              envelope['schema'] == 'provider_pool_profile_v2', 'unknown pool profile envelope')
        core = module._json_ref(envelope['execution_ref'])
        module._validate_core(core, envelope, require_nas=require_nas)
        check(not (core['purpose'] == 'research' and fresh),
              'research pool requires persistent spawned workers; fresh is fixture-only')
        if require_nas:
            module._nas(envelope['gate_root'], 'performance gate must be NAS UNC')
            module._nas(envelope['output_root'], 'pool outputs must be NAS UNC')
        requested = Path(envelope['output_root']).resolve()
        # Preserve distinct attempt roots and make rebinding idempotent. A
        # constant root merged old/new attempts and the original repair gate
        # correctly rejected that fixture before any production installation.
        selected = requested if requested.is_relative_to(namespace) else (
            root/'pool'/canonical_hash(dict(original_output_root=str(requested).casefold())))
        rebound = {**deepcopy(envelope), 'output_root': str(selected),
                   'gate_root': str(root/'gates')}
        return SimpleNamespace(profile_ref=profile_ref, workspace=Path(workspace).resolve(),
            fresh=fresh, require_nas=require_nas, core=core, envelope=rebound,
            entry_version=envelope['execution_ref']['sha256'],
            gate=gate_type(rebound['gate_root'], require_nas=require_nas))
    return load


def register_fixture_binding_groups(binding, pool):
    """Prepare empty saved-regression groups with their original acceptances.

    Current-state integration copies the actual Gate prefix instead. This
    helper never clears, reconstructs or mutates a production Gate or baseline.
    """
    fixture_output_root(pool.envelope['gate_root'])
    decisions = []
    for group in pool.envelope['groups'].values():
        decisions.append(pool.gate.register(group['lane'], group['comparable_key'],
            pool.entry_version, group['acceptance_ref'], stage='compute',
            max_inflight=pool.core['max_workers'], baseline_ref=group['baseline_ref']))
    group = binding['closure_group']
    decisions.append(pool.gate.register(group['lane'], group['comparable_key'],
        group['entry_version'], group['acceptance_ref'], stage='research_delivery',
        max_inflight=group['max_inflight'], baseline_ref=group['baseline_ref']))
    check(all(row['allowed'] and row['pending_count'] == 0 for row in decisions),
          'fixture binding group is not ready')
    return decisions


def fixture_binding_transport(original_load, namespace):
    """Copy original transport history, with every producer output in NAS tests.

    Existing observations keep their exact original evidence identities after
    byte verification. Only the copied writer locations change; gate keys,
    counters, journals, reservations and all original API checks remain intact.
    """
    namespace = fixture_output_root(namespace)
    copied, originals = set(), {}
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.cell_pipeline import reference
    def load(ref, workspace, *, lane):
        binding, pool, jobs = original_load(ref, workspace, lane=lane)
        envelope = read_json(binding['profile_ref']['path'])
        original_root = Path(envelope['gate_root'])
        destination_root = fixture_output_root(pool.envelope['gate_root'])
        check(destination_root.is_relative_to(namespace), 'fixture pool gate outside output namespace')
        groups = [*envelope['groups'].values(), binding['closure_group']]
        for group in groups:
            name = canonical_hash([group['lane'], group['comparable_key']])
            origin, destination = original_root/name, destination_root/name
            if str(destination) in copied:
                continue
            check(origin.is_dir(), 'original binding Gate history is unavailable')
            check(not destination.exists(), 'fixture binding cannot replace an existing Gate history')
            shutil.copytree(origin, destination)
            for filename in ('state.json','events.jsonl','completed.jsonl'):
                check((origin/filename).read_bytes() == (destination/filename).read_bytes(),
                      'fixture Gate history copy differs')
            copied.add(str(destination))
        result = deepcopy(binding)
        origin = Path(binding['closure_group']['output_root'])
        destination = namespace/'binding-deliveries'/canonical_hash(str(origin).casefold())
        if str(destination) not in copied:
            destination.mkdir(parents=True,exist_ok=False)
            for comparison_id in jobs['comparisons']:
                folder = canonical_hash(comparison_id)
                for name in ('started.json','observation.json','gate-receipt.json'):
                    source = origin/folder/name
                    if source.is_file():
                        target = destination/folder/name
                        target.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copyfile(source,target)
                        check(target.read_bytes() == source.read_bytes(), 'delivery history copy differs')
                        originals[str(target.resolve())] = source
            copied.add(str(destination))
        result['closure_group']['output_root'] = str(destination)
        return result, pool, jobs
    def evidence_identity(path):
        source = originals.get(str(Path(path).resolve()))
        if source is None:
            return reference(path)
        check(Path(path).read_bytes() == source.read_bytes(), 'existing original observation changed')
        return reference(source)
    return load, evidence_identity


class ReadOnlyProduction(CentralStore):
    def object_registered(self, digest):
        # Match the original MySQLResearchLedger._save existence query. File
        # bytes are verified by the original consumers and archive readbacks.
        with self.connection() as connection, connection.cursor() as cursor:
            self.catalog_query(cursor, f'SELECT sha256 FROM {self.prefix}object WHERE sha256=%s', (digest,))
            return cursor.fetchone() is not None

    def _open_connection(self):
        connection = super()._open_connection()
        try:
            with connection.cursor() as cursor:
                cursor.execute('SET SESSION TRANSACTION READ ONLY')
        except BaseException:
            connection.close()
            raise
        return connection

    def _forbidden(self, *args, **kwargs):
        raise AssertionError('Engineering fixture has read-only production access')

    initialize = put = seed = stage_object = register_objects = _forbidden
    archive_evidence = freeze_tree = restore_tree = append_event = stream = _forbidden


def prepare_parquet_runtime():
    """Load Arrow's process registry before fixture module-map snapshots.

    unittest.patch.dict restores sys.modules but cannot undo Arrow's C-level
    extension registry. Loading the ordinary engine before that scope keeps
    both arms on the same original module; no registry entry is removed.
    """
    import sys
    from pandas.io.parquet import get_engine
    get_engine('pyarrow')
    return sys.modules['pandas.core.arrays.arrow.extension_types']


class NASFixtureStore(CentralStore):
    formal_writes_forbidden = True

    def __init__(self, root, body, revision, *, production=None):
        prepare_parquet_runtime()
        root = fixture_output_root(root)
        check(canonical_hash(body) == revision, 'fixture session revision changed')
        root.mkdir(parents=True, exist_ok=True)
        super().__init__(archive_root=root)
        self.fixture_output_root = root
        self._production = production or ReadOnlyProduction()
        self.measurements = self._production.measurements
        self.body = deepcopy(body)
        original_timing = Path(body['timing_path']).resolve()
        if not original_timing.is_relative_to(root):
            destination = root/'fixture-task-clock.jsonl'
            check(not destination.exists(), 'fixture clock destination exists')
            shutil.copyfile(original_timing, destination)
            check(file_hash(original_timing) == file_hash(destination), 'fixture clock copy differs')
            self.body['timing_path'] = str(destination)
        self.body['report_directory'] = str(root/'reports'/body['run_id'])
        # Original session.resume writes these locations too. Bind them before
        # the first checkpoint, so its unchanged-body gate compares two views
        # of the same isolated session, not production versus fixture paths.
        original_history = deepcopy(self.body.get('history_ref'))
        original_runtime = deepcopy(self.body.get('runtime_location'))
        if original_history:
            source_history = Path(original_history['path'])
            check(file_hash(source_history) == original_history['sha256'],
                  'fixture history source differs')
            history = root/'session'/source_history.name
            history.parent.mkdir(parents=True, exist_ok=True)
            check(not history.exists(), 'fixture history destination exists')
            shutil.copyfile(source_history, history)
            check(file_hash(history) == original_history['sha256'],
                  'fixture history copy differs')
            self.body['history_ref'] = {**original_history, 'path': str(history)}
        if original_runtime:
            self.body['runtime_location'] = {
                **original_runtime, 'workspace': str(root/'output-workspace')}
        check(Path(self.body['timing_path']).resolve().is_relative_to(root)
              and Path(self.body['report_directory']).resolve().is_relative_to(root),
              'all mutable fixture task outputs must stay inside its NAS root')
        self.revision = canonical_hash(self.body)
        (root/'fixture-output-paths.json').write_text(json.dumps(dict(
            schema='round13_structural_fixture_output_binding_v1', original_session_revision=revision,
            fixture_session_revision=self.revision, original_timing_path=str(original_timing),
            fixture_timing_path=self.body['timing_path'], fixture_report_root=self.body['report_directory'],
            original_history_ref=original_history, fixture_history_ref=self.body.get('history_ref'),
            original_runtime_location=original_runtime,
            fixture_runtime_location=self.body.get('runtime_location'),
            production_paths_read_only=True), ensure_ascii=False, indent=2), encoding='utf-8')
        self.business_write_barriers = []
        self._objects = {}
        self.projection_path = root/'session/session.json'
        self.projection_path.parent.mkdir(parents=True, exist_ok=True)
        self.projection_path.write_text(json.dumps(dict(record=self.body, revision=self.revision),
            ensure_ascii=False, allow_nan=False), encoding='utf-8')

    def connection(self):
        raise AssertionError('Fixture catalog cannot open a write SQL connection')

    def inventory_read_factory(self):
        """Independent read-only evidence client for immutable workload IO."""
        parent = self._production
        return ReadOnlyProduction(prefix=parent.prefix, connect=parent._connect,
                                  archive_root=parent.archive_root)

    @property
    def batch_connections_active(self):
        return self._production.batch_connections_active

    def _forbidden(self, *args, **kwargs):
        raise AssertionError('Formal Central streams and mutations are unavailable to fixtures')

    initialize = seed = append_event = stream = stream_rows = stream_row_signatures = _forbidden

    @contextmanager
    def batch_connections(self):
        with self._production.batch_connections():
            yield self

    def get(self, kind, key, revision=None):
        if kind == 'research_session' and key == self.body['lane']+'/'+self.body['run_id']:
            check(revision is None or revision == self.revision, 'fixture revision changed')
            return deepcopy(self.body), self.revision
        # History rebuild reads the previous completed session. That original
        # state remains read-only; only this fixture's active task can be put.
        return self._production.get(kind, key, revision=revision)

    @classmethod
    def resume(cls, root, *, production=None):
        """Reopen a stopped isolated store without replacing its projection."""
        prepare_parquet_runtime()
        root = fixture_output_root(root)
        projection = root/'session/session.json'
        saved = json.loads(projection.read_bytes())
        check(canonical_hash(saved['record']) == saved['revision'], 'fixture resume projection changed')
        self = cls.__new__(cls)
        CentralStore.__init__(self, archive_root=root)
        self.fixture_output_root, self.projection_path = root, projection
        self._production = production or ReadOnlyProduction()
        self.measurements = self._production.measurements
        self.body, self.revision = saved['record'], saved['revision']
        check(Path(self.body['timing_path']).resolve().is_relative_to(root)
              and Path(self.body['report_directory']).resolve().is_relative_to(root),
              'unsafe historical fixture output paths: retain read-only; create a structurally isolated fixture')
        self.business_write_barriers, self._objects = [], {}
        catalog = root/'catalog.jsonl'
        if catalog.exists():
            for line in catalog.read_text(encoding='utf-8').splitlines():
                for row in json.loads(line):
                    target = self.object_path(row['sha256'])
                    check(target.is_file() and target.stat().st_size == row['byte_size'] and
                          file_hash(target) == row['sha256'], 'fixture resume CAS bytes changed')
                    previous = self._objects.get(row['sha256'])
                    check(previous is None or previous == row, 'fixture resume catalog conflict')
                    self._objects[row['sha256']] = row
        return self

    def put(self, kind, key, body, *, expected=None):
        check(kind == 'research_session' and expected == self.revision,
              'only the isolated session CAS is available')
        check(key == self.body['lane']+'/'+self.body['run_id'], 'fixture task changed')
        self.business_write_barriers.append(deepcopy(body))
        self.body, self.revision = deepcopy(body), canonical_hash(body)
        return self.revision

    def register_objects(self, objects):
        objects = list(objects)
        for row in objects:
            target = self.object_path(row['sha256'])
            check(target.is_file() and target.stat().st_size == row['byte_size'] and
                  file_hash(target) == row['sha256'], 'fixture CAS object changed')
            previous = self._objects.get(row['sha256'])
            check(previous is None or previous == row, 'fixture catalog conflict')
        for row in objects:
            self._objects[row['sha256']] = deepcopy(row)
        if objects:
            with (self.fixture_output_root/'catalog.jsonl').open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(objects, ensure_ascii=False, allow_nan=False)+'\n')

    def resolve(self, digest):
        if digest not in self._objects:
            return self._production.resolve(digest)
        row, target = self._objects[digest], self.object_path(digest)
        check(target.is_file() and target.stat().st_size == row['byte_size'] and
              file_hash(target) == digest, 'fixture registered object changed')
        return target

    def resolve_many(self, digests):
        digests = list(dict.fromkeys(digests))
        missing = [digest for digest in digests if digest not in self._objects]
        result = self._production.resolve_many(missing) if missing else {}
        result.update((digest, self.resolve(digest)) for digest in digests if digest in self._objects)
        return {digest: result[digest] for digest in digests}

    def object_registered(self, digest):
        return digest in self._objects or self._production.object_registered(digest)


class _FixtureLedgerCursor:
    """Route only the original catalog existence query to read-only evidence.

    Event SQL remains SQLite inside the independent NAS fixture. The original
    MySQLResearchLedger._save still stages and registers missing referenced
    bytes through NASFixtureStore; no production write connection is available.
    """
    def __init__(self, connection, store):
        self.connection, self.store = connection, store
        self.catalog_row = None

    def execute(self, sql, parameters=()):
        if sql == f'SELECT sha256 FROM {self.store.prefix}object WHERE sha256=%s':
            check(len(parameters) == 1, 'fixture catalog query changed')
            digest = parameters[0]
            self.catalog_row = (digest,) if self.store.object_registered(digest) else None
            return self
        check('%s' not in sql, 'fixture cannot execute other MySQL SQL')
        return self.connection.execute(sql, parameters)

    def fetchone(self):
        return self.catalog_row


class NASFixtureLedger(MySQLResearchLedger):
    """Run the original complete ledger write chain against a NAS SQLite copy.

    Seed rows retain their original bytes, sequence and digest. This is only an
    engineering fixture; it cannot open a production transaction or publish a
    production session. Supply the corresponding isolated session loader too.
    """
    def __init__(self, lane, *, workspace, store, seed_rows):
        check(isinstance(store, NASFixtureStore), 'isolated fixture store required')
        check(lane == store.body['lane'], 'fixture lane changed')
        root = fixture_output_root(store.fixture_output_root/'ledger')
        path = root/'events.sqlite'
        check(not path.exists(), 'fixture ledger already exists; never overwrite seed')
        self.store, self.central_lane = store, lane
        self.fixture_id = store.fixture_output_root.name
        self.stream_key = 'fixture:'+self.fixture_id
        # Session preparation eagerly restores its projection under
        # ledger.workspace before load_session. A source-less fixture output
        # directory is already supported by verify_workspace_runtime; keep the
        # executing StageContext in main and every ledger output here.
        self.source_workspace = Path(workspace).resolve()
        output_workspace = store.fixture_output_root/'output-workspace'
        ResearchLedger.__init__(self, path, workspace=output_workspace)
        rows = list(seed_rows)
        check(rows, 'complete original ledger seed required')
        with self._transaction() as connection:
            for sequence, body, digest in rows:
                self._insert(connection, sequence, body, digest)
            state, head, sequence = self._read(connection)
            check(state['lane'] == lane and sequence == len(rows) and head == rows[-1][2],
                  'fixture original ledger seed changed')
        self.original_head, self.original_sequence = head, sequence

    @classmethod
    def resume(cls, *, workspace, store, expected_head, expected_sequence):
        """Reopen only an authenticated existing NAS fixture ledger."""
        check(isinstance(store, NASFixtureStore), 'isolated fixture store required')
        root = fixture_output_root(store.fixture_output_root/'ledger')
        path = root/'events.sqlite'
        check(path.is_file(), 'fixture resume ledger missing')
        self = cls.__new__(cls)
        self.store, self.central_lane = store, store.body['lane']
        self.fixture_id = store.fixture_output_root.name
        self.stream_key = 'fixture:'+self.fixture_id
        self.source_workspace = Path(workspace).resolve()
        ResearchLedger.__init__(self, path, workspace=store.fixture_output_root/'output-workspace')
        with self._transaction() as connection:
            state, head, sequence = self._read(connection)
            check(state['lane'] == self.central_lane and head == expected_head and
                  sequence == expected_sequence, 'fixture resume ledger differs')
        self.original_head, self.original_sequence = head, sequence
        return self

    @contextmanager
    def _transaction(self):
        with ResearchLedger._transaction(self) as connection:
            yield _FixtureLedgerCursor(connection, self.store)

    _rows = ResearchLedger._rows
    _row_signatures = ResearchLedger._row_signatures
    _insert = ResearchLedger._insert


def capture_fixture_ledger(root, *, lane, run_id, workspace):
    """Read a complete real chain and session once into an independent fixture.

    Production uses a SQL READ ONLY connection and SELECTs, including a fresh
    fingerprint of every event at the end. The returned ledger can execute its
    real write APIs only against the NAS copy. Capturing is not chain acceptance.
    """
    root = fixture_output_root(root)
    check(not root.exists(), 'fixture capture destination exists')
    root.mkdir(parents=True)
    production = ReadOnlyProduction()
    key = lane+'/'+run_id
    with production.batch_connections():
        body, revision = production.get('research_session', key)
        check(body['lane'] == lane and body['run_id'] == run_id, 'fixture source session changed')
        with production.connection() as connection, connection.cursor() as cursor:
            rows = list(production.stream_rows(cursor, 'lane:'+lane))
        snapshot = root/'original-seed.json'
        snapshot.write_text(json.dumps(dict(session=body, revision=revision, rows=rows),
            ensure_ascii=False, allow_nan=False), encoding='utf-8')
        saved = json.loads(snapshot.read_bytes())
        check(saved['session'] == body and saved['revision'] == revision and
              saved['rows'] == [list(row) for row in rows], 'fixture seed readback differs')
        isolated = NASFixtureStore(root/'central', body, revision, production=production)
        ledger = NASFixtureLedger(lane, workspace=workspace, store=isolated, seed_rows=rows)
        status = ledger.status()
        with production.connection() as connection, connection.cursor() as cursor:
            signatures = production.stream_row_signatures(cursor, 'lane:'+lane)
        import hashlib
        expected = [(sequence, digest, hashlib.sha256(raw.encode('utf-8')).hexdigest())
                    for sequence, raw, digest in rows]
        check([tuple(row) for row in signatures] == expected, 'production chain changed during capture')
        check(production.get('research_session', key) == (body, revision),
              'production session changed during capture')
    proof = dict(status='passed_complete_seed_and_independent_readback',
        scope='capture only; not acceptance of a production write chain',
        original_head=status['sha256'], original_sequence=status['sequence'],
        full_state_sha256=canonical_hash(status['state']),
        Source_version=status['state']['active_version'], session_revision=revision,
        seed_ref=dict(path=str(snapshot), sha256=file_hash(snapshot), bytes=snapshot.stat().st_size),
        fixture_ledger=str(ledger.path), fixture_projection=str(isolated.projection_path),
        production_SQL_read_only=True, production_writes=0, financial_calls=0,
        complete_write_chain_passed=False)
    (root/'capture-proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    return ledger, isolated, proof
