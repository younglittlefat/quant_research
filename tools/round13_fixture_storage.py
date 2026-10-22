"""NAS-only engineering store: production exposes reads, never write delegation.

This catalog is an engineering fixture, not a fallback research authority.
Original CentralStore CAS byte verification and archival loops are retained.
"""
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace

from quant_research.adapters.central import CentralStore, check
from quant_research.adapters.storage import file_hash
from quant_research.core.experiment import canonical_hash
from quant_research.core.nas_paths import resolved_nas_unc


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


def readonly_pool_factory(module, gate_type, root):
    """Validate frozen pool metadata without constructing any dispatch capability.

    All constructor input checks and the original _validate_core still execute.
    The production constructor's mkdir and worker/gate write methods are absent.
    """
    root = fixture_output_root(root)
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
        rebound = {**deepcopy(envelope), 'output_root': str(root/'pool'),
                   'gate_root': str(root/'gates')}
        return SimpleNamespace(profile_ref=profile_ref, workspace=Path(workspace).resolve(),
            fresh=fresh, require_nas=require_nas, core=core, envelope=rebound,
            entry_version=envelope['execution_ref']['sha256'],
            gate=gate_type(rebound['gate_root'], require_nas=require_nas))
    return load


class ReadOnlyProduction(CentralStore):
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


class NASFixtureStore(CentralStore):
    formal_writes_forbidden = True

    def __init__(self, root, body, revision, *, production=None):
        root = fixture_output_root(root)
        check(canonical_hash(body) == revision, 'fixture session revision changed')
        super().__init__(archive_root=root)
        self.fixture_output_root = root
        self._production = production or ReadOnlyProduction()
        self.measurements = self._production.measurements
        self.body, self.revision = deepcopy(body), revision
        self.business_write_barriers = []
        self._objects = {}
        self.projection_path = root/'session/session.json'
        self.projection_path.parent.mkdir(parents=True)
        self.projection_path.write_text(json.dumps(dict(record=body, revision=revision),
            ensure_ascii=False, allow_nan=False), encoding='utf-8')

    def connection(self):
        raise AssertionError('Fixture catalog cannot open a write SQL connection')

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
        if kind == 'research_session':
            check(key == self.body['lane']+'/'+self.body['run_id'], 'fixture task changed')
            check(revision is None or revision == self.revision, 'fixture revision changed')
            return deepcopy(self.body), self.revision
        return self._production.get(kind, key, revision=revision)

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
