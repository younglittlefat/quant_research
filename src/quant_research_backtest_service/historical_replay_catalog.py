"""Read historical originals from an operator-pinned, exact NAS object catalog."""

from contextlib import contextmanager
from os import getpid
from pathlib import Path
from threading import get_ident

from quant_research.adapters import central
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.core.experiment import EvidenceError


_SCHEMA = 'backtest_historical_read_catalog_v1'


def _is_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _restored_path(digest, ref):
    path = Path(ref['path']).resolve(strict=True)
    require(_is_digest(digest) and ref['sha256'] == digest and path.name == digest
            and path.stat().st_size == ref['bytes'] and file_hash(path) == digest,
            'restored original evidence bytes differ from their approved digest', digest=digest)
    return path


class _ReadOnlyCatalog:
    def __init__(self, reference, restored=None):
        self.objects = {}
        self.restored = restored or {}
        if reference is None:
            return
        path = Path(reference['path']).resolve(strict=True)
        require(path.stat().st_size == reference['bytes'] and file_hash(path) == reference['sha256'],
                'historical read-only catalog differs from the admitted plan')
        catalog = read_json(path)
        require(catalog['schema'] == _SCHEMA, 'unknown historical read-only catalog')
        self.root = Path(catalog['object_root']).resolve(strict=True)
        self.objects = catalog['objects']

    def resolve(self, digest):
        if digest in self.restored:
            return _restored_path(digest, self.restored[digest])
        require(_is_digest(digest) and digest in self.objects, 'historical object is absent from the admitted read-only catalog', digest=digest)
        record = self.objects[digest]
        path = Path(record['path']).resolve(strict=True)
        expected = self.root / digest[:2] / digest[2:4] / digest
        require(path == expected and path.stat().st_size == record['bytes'] and file_hash(path) == digest,
                'historical NAS object differs from the admitted catalog', digest=digest)
        return path

    def resolve_many(self, digests):
        return {digest: self.resolve(digest) for digest in dict.fromkeys(digests)}


def current_read_only_catalog():
    """Read the caller's pure file resolver without transferring the enclosing read scope."""
    state = central._EVIDENCE_READ.get()
    if state is not None and state['owner'] == (getpid(), get_ident()) and type(state['store']) is _ReadOnlyCatalog:
        return state['store']
    return None


@contextmanager
def historical_catalog_scope(execution):
    """Route original verify_ref calls through this attempt's only allowed lookup."""
    with central.read_evidence_operation():
        state = central._EVIDENCE_READ.get()
        previous = state['store']
        state['store'] = _ReadOnlyCatalog(execution.get('archive_catalog_ref'), execution.get('restored_source_refs'))
        try:
            yield
        finally:
            state['store'] = previous


def _references(value):
    if isinstance(value, dict):
        if isinstance(value.get('path'), str) and _is_digest(value.get('sha256')):
            yield value
        for child in value.values():
            yield from _references(child)
    elif isinstance(value, list):
        for child in value:
            yield from _references(child)


def _registered_objects(store, digests, *, required=True):
    digests = sorted(digests)
    rows = {}
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        for start in range(0, len(digests), 500):
            batch = digests[start:start + 500]
            placeholders = ','.join(['%s'] * len(batch))
            cursor.execute(f'SELECT sha256,byte_size FROM {store.prefix}object WHERE sha256 IN ({placeholders})', batch)
            rows.update(cursor.fetchall())
    require(not required or set(rows) == set(digests), 'historical comparison references an unregistered archive object',
            missing=sorted(set(digests) - set(rows))[:10])
    return {digest: {'path': str(store.object_path(digest)), 'bytes': rows[digest]} for digest in digests if digest in rows}


@contextmanager
def observe_operator_lookups(store, restored=None):
    """Record exact source-object reads made by preflight using the operator's existing authority."""
    digests = set()
    restored = restored or {}

    class Recorder:
        def resolve(self, digest):
            if digest in restored:
                return _restored_path(digest, restored[digest])
            try:
                path = store.resolve(digest)
            except EvidenceError as error:
                raise EvidenceError('historical_catalog', 'historical registered source unavailable', digest=digest,
                                    archive_failure=str(error)) from error
            digests.add(digest)
            return path

        def resolve_many(self, values):
            values = set(values)
            registered = values - restored.keys()
            paths = store.resolve_many(registered) if registered else {}
            digests.update(paths)
            paths.update({digest: _restored_path(digest, restored[digest]) for digest in values & restored.keys()})
            return paths

    with central.read_evidence_operation():
        state = central._EVIDENCE_READ.get()
        previous = state['store']
        state['store'] = Recorder()
        try:
            yield digests
        finally:
            state['store'] = previous


def freeze_historical_catalog(execution, account_inventory, destination, *, store, source_graph=True,
                              register_only=False, source_refs=(), observed_digests=()):
    """Operator-only lookup through existing registered objects, outside the worker."""
    workspace = Path(execution['workspace']).resolve(strict=True)
    queue = list(_references({key: value for key, value in execution.items() if key != 'archive_catalog_ref'}))
    queue.extend(row['manifest_ref'] for row in account_inventory)
    queue.extend(source_refs)
    required_digests = {ref['sha256'] for ref in queue}
    manifest_paths = {row['manifest_ref']['path'] for row in account_inventory}
    objects = _registered_objects(store, observed_digests) if observed_digests else {}
    traversed, original_paths = set(), {}
    absent_optional = set()
    skip_details = {execution[key]['path'] for key in ('result_ref', 'workload_ref') if key in execution}
    while queue:
        batch = {(ref['path'], ref['sha256']): ref for ref in queue if (ref['path'], ref['sha256']) not in traversed}
        queue = []
        traversed.update(batch)
        for origin, _ in batch:
            if origin not in original_paths:
                original_paths[origin] = (workspace / origin).is_file()
        missing = {digest for origin, digest in batch if not original_paths[origin] and digest not in objects}
        if missing:
            if register_only:
                loaded = _registered_objects(store, missing, required=False)
                absent = missing - loaded.keys()
                require(not absent & required_digests, 'historical source or account evidence is not registered',
                        missing=sorted(absent & required_digests)[:10])
                absent_optional.update(absent)
                objects.update(loaded)
            else:
                for digest, path in store.resolve_many(sorted(missing)).items():
                    objects[digest] = {'path': str(path.resolve()), 'bytes': path.stat().st_size}
        for origin, digest in batch:
            if Path(origin).suffix.lower() != '.json' or origin in skip_details or (not source_graph and origin not in manifest_paths):
                continue
            if digest in absent_optional:
                continue
            path = workspace / origin
            if original_paths[origin]:
                require(file_hash(path) == digest, 'original historical source changed before catalog binding')
            else:
                path = Path(objects[digest]['path'])
                require(path.stat().st_size == objects[digest]['bytes'] and file_hash(path) == digest,
                        'historical archive JSON differs while binding the read catalog')
            body = read_json(path)
            if origin in manifest_paths:
                table_refs = [{'path': str(Path(origin).parent / info['file']), 'sha256': info['sha256']}
                              for info in body['tables'].values()]
                required_digests.update(ref['sha256'] for ref in table_refs)
                queue.extend(table_refs)
            elif origin == execution['economic_review_ref']['path']:
                queue.extend(body.get('account_refs', []))
            elif 'plan_ref' in execution and origin == execution['plan_ref']['path']:
                queue.extend(_references(body['delivery_contract']['base_provider']))
                queue.extend(_references(body.get('execution_recovery_ref')))
            elif isinstance(body, dict) and body.get('schema') == 'backtest_historical_mandate_v1':
                for record in body['alternatives']:
                    queue.extend(_references(record['version']['mandate'].get('valuation_policy_refs', {})))
            elif isinstance(body, dict) and body.get('schema') == 1 and isinstance(body.get('files'), dict):
                archived = {item['sha256'] for item in body['files'].values()
                            if isinstance(item, dict) and 'uri' in item and _is_digest(item.get('sha256'))}
                if required := archived - objects.keys():
                    objects.update(_registered_objects(store, required, required=False))
                queue.extend(_references(body))
            else:
                queue.extend(_references(body))
    path = Path(destination).resolve()
    require(not path.exists(), 'historical catalog destination already exists')
    object_root = store.object_path('0' * 64).parents[2]
    write_json(path, {'schema': _SCHEMA, 'object_root': str(object_root.resolve()), 'objects': objects,
                      'unregistered_source_references': sorted(absent_optional)})
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}
