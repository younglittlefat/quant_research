from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
import os
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
import shutil
import uuid
from typing import Any

import numpy as np
import pandas as pd

from quant_research.core.experiment import EvidenceError, canonical_hash


def json_value(value: Any):
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, pd.Index, np.ndarray)):
        return [json_value(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (pd.Timestamp, datetime, Path)):
        return str(value)
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def write_json(path: Path, value: Any):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix+".writing")
    temporary.write_text(json.dumps(json_value(value), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    # A Windows reader/virus scanner may briefly deny an otherwise atomic rename.
    # Retry only that failed operation; never regenerate the research output.
    for attempt in range(4):
        try:
            temporary.replace(path)
            break
        except PermissionError:
            if os.name != 'nt' or attempt == 3:
                raise
            time.sleep(.025 * 2**attempt)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_hash(path: Path) -> str:
    h = sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


_timing_context = ContextVar('research_task', default={})
_timing_parent = ContextVar('research_span', default=None)
_snapshot_scope = ContextVar('verified_snapshot_scope', default=None)


def timing_context():
    inherited = json.loads(os.environ.get('QR_RESEARCH_CONTEXT', '{}'))
    return {**inherited, **_timing_context.get()}


class ResearchTiming:
    """Task clock and phase records; operational observations never change budgets."""
    def __init__(self, path, *, run_id, lane, trial_id=None, **metadata):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.context = {**metadata, 'schema': 1, 'run_id': run_id, 'lane': lane, 'trial_id': trial_id}

    @contextmanager
    def activate(self):
        token = _timing_context.set({**timing_context(), **self.context})
        try:
            yield self
        finally:
            _timing_context.reset(token)

    def _write(self, event):
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({**self.context, 'pid': os.getpid(), **event}, ensure_ascii=False, allow_nan=False)+'\n')
            stream.flush()

    def _task_events(self):
        if not self.path.exists():
            return []
        return [r for r in map(json.loads, self.path.read_text(encoding='utf-8').splitlines())
                if r.get('run_id') == self.context['run_id'] and r.get('event', '').startswith('task_')]

    @contextmanager
    def _clock_lock(self):
        lock = self.path.with_suffix(self.path.suffix+'.lock')
        handle = lock.open('x', encoding='utf-8')
        try:
            with handle:
                yield
        finally:
            lock.unlink()

    def start_task(self):
        with self._clock_lock():
            if self._task_events():
                raise ValueError('Use a new run_id; an existing task clock cannot reset')
            self._write({'event': 'task_started', 'at': datetime.now(timezone.utc).isoformat()})

    def finish_task(self, status='completed'):
        with self._clock_lock():
            rows = self._task_events()
            if len(rows) != 1 or rows[0]['event'] != 'task_started':
                raise ValueError('Expected one unfinished task clock')
            end = datetime.now(timezone.utc)
            seconds = (end-datetime.fromisoformat(rows[0]['at'])).total_seconds()
            self._write({'event': 'task_finished', 'at': end.isoformat(), 'status': status,
                         'wall_seconds': seconds if seconds >= 0 else None,
                         'clock_anomaly': seconds < 0,
                         'scope': 'UTC elapsed task time; phase coverage and waiting reported separately'})

    @contextmanager
    def stage(self, phase, *, parent_mechanism=None, **fields):
        span = uuid.uuid4().hex
        row = {'span_id': span, 'parent_span_id': _timing_parent.get(), 'phase': phase,
               'parent_mechanism': parent_mechanism, **fields,
               'started_at': datetime.now(timezone.utc).isoformat()}
        mark = _timing_parent.set(span)
        start, cpu = time.perf_counter(), time.process_time()
        self._write({**row, 'event': 'started'})
        counters = {}
        status, error = 'completed', None
        try:
            with self.activate():
                yield counters
        except BaseException as exc:
            status, error = 'failed', {'type': type(exc).__name__}
            raise
        finally:
            self._write({**row, 'event': 'finished', 'status': status, 'error': error,
                         'finished_at': datetime.now(timezone.utc).isoformat(),
                         'wall_seconds': time.perf_counter()-start, 'cpu_seconds': time.process_time()-cpu,
                         'cpu_scope': 'this process', 'aggregation': 'inclusive; do not sum parents and children',
                         'counters': counters})
            _timing_parent.reset(mark)


class Snapshot:
    @staticmethod
    @contextmanager
    def reuse_scope():
        """Share verified immutable inputs only within one preparation operation."""
        current = _snapshot_scope.get()
        token = _snapshot_scope.set(current if current is not None else {})
        try:
            yield
        finally:
            _snapshot_scope.reset(token)

    def __init__(self, root: Path, *, verify=True):
        self.root = Path(root)
        self.manifest = read_json(self.root/"manifest.json")
        self.identity = canonical_hash(self.manifest)
        self.frames = {}
        scope = _snapshot_scope.get() if verify else None
        key = (str(self.root.resolve()), self.identity)
        signatures = None
        if scope is not None:
            signatures = []
            for entry in self.manifest['entries'].values():
                path = (self.root/entry['file']).resolve()
                if not path.is_relative_to(self.root.resolve()):
                    raise EvidenceError('source', 'snapshot path leaves root')
                stat = path.stat()
                signatures.append((str(path), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
            previous = scope.get(key)
            if previous is not None:
                if previous[0] != signatures:
                    raise EvidenceError('source', 'immutable snapshot changed during preparation')
                # Independent Snapshot callers may mutate their DataFrames.
                # Share verification, not mutable per-provider table objects.
                return
        if verify:
            for name, entry in self.manifest["entries"].items():
                path = (self.root/entry["file"]).resolve()
                if not path.is_relative_to(self.root.resolve()):
                    raise EvidenceError("source", "snapshot path leaves root", entry=name)
                if file_hash(path) != entry["sha256"]:
                    raise EvidenceError("source", "snapshot hash mismatch", entry=name, file=str(path))
        if scope is not None:
            scope[key] = (signatures, None)

    def table(self, name: str) -> pd.DataFrame:
        if name not in self.frames:
            self.frames[name] = pd.read_parquet(self.root/self.manifest["entries"][name]["file"])
        return self.frames[name]


class RunStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def freeze(self, name: str, payload: dict):
        path = self.root/name
        value = json_value(payload)
        if path.exists() and read_json(path) != value:
            raise EvidenceError("identity", "attempt to overwrite frozen definition", file=str(path))
        if not path.exists():
            write_json(path, value)
        return canonical_hash(value)

    def event(self, phase: str, **payload):
        context = timing_context()
        row = {**context, "at": datetime.now(timezone.utc).isoformat(), "phase": phase,
               'pid': os.getpid(), **payload}
        # A bound task may have multiple workers. Each owns a separate journal.
        filename = f"events-{os.getpid()}.jsonl" if context else 'events.jsonl'
        with (self.root/filename).open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(json_value(row), ensure_ascii=False, allow_nan=False)+"\n")

    @contextmanager
    def timed(self, stage: str, **payload):
        begin, cpu = time.perf_counter(), time.process_time()
        span = uuid.uuid4().hex
        fields = {'span_id': span, 'parent_span_id': _timing_parent.get(), **payload}
        token = _timing_parent.set(span)
        self.event("started", stage=stage, **fields)
        counters = {}
        try:
            yield counters
        except BaseException as exc:
            self.event("failed", stage=stage, elapsed_seconds=time.perf_counter()-begin,
                       cpu_seconds=time.process_time()-cpu, counters=counters,
                       error_type=type(exc).__name__, **fields)
            raise
        else:
            self.event("completed", stage=stage, elapsed_seconds=time.perf_counter()-begin,
                       cpu_seconds=time.process_time()-cpu, counters=counters, **fields)
        finally:
            _timing_parent.reset(token)

    def save_account(self, name: str, tables: dict[str, pd.DataFrame], identity: dict, audit: dict):
        folder = self.root/"accounts"/name
        if not folder.resolve().is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        if (folder/'manifest.json').exists():
            raise EvidenceError('identity','refuse overwriting completed account; use a new run or verified checkpoint',account=name)
        folder.mkdir(parents=True, exist_ok=True)
        manifest = {"identity": identity, "audit": audit, "tables": {}}
        for key, frame in tables.items():
            if not isinstance(frame, pd.DataFrame):
                continue
            target = folder/(key+".parquet")
            temporary = target.with_suffix(".parquet.writing")
            frame.to_parquet(temporary, index=False)
            temporary.replace(target)
            manifest["tables"][key] = {"file": target.name, "sha256": file_hash(target), "rows": len(frame), "columns": list(frame.columns)}
        write_json(folder/"manifest.json", manifest)
        return manifest

    def load_account(self, name: str, identity: dict | None = None, *, required=False):
        folder = self.root/"accounts"/name
        if not folder.resolve().is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        path = folder/"manifest.json"
        if not path.exists():
            if required:
                raise EvidenceError('persistence', 'completed account manifest missing', account=name)
            return None
        manifest = read_json(path)
        if identity is not None and manifest["identity"] != json_value(identity):
            raise EvidenceError("identity", "account checkpoint differs from request", account=name)
        if not isinstance(manifest.get('tables'), dict) or not manifest['tables']:
            raise EvidenceError('persistence', 'empty account table manifest', account=name)
        tables = {}
        for key, ref in manifest["tables"].items():
            table_path = (folder/ref['file']).resolve()
            if not table_path.is_relative_to(folder.resolve()):
                raise EvidenceError('persistence', 'table path leaves account', account=name, table=key)
            if not table_path.is_file():
                raise EvidenceError('persistence', 'completed account table missing', account=name, table=key)
            if file_hash(table_path) != ref["sha256"]:
                raise EvidenceError("persistence", "account table corrupted", account=name, table=key)
            tables[key] = pd.read_parquet(table_path)
            if len(tables[key]) != ref['rows'] or list(tables[key].columns) != ref['columns']:
                raise EvidenceError('persistence', 'account schema or row count differs', account=name, table=key)
        return tables, manifest

    def copy_account_from(self, source: 'RunStore', name: str, identity: dict):
        """Publish an independent copy atomically. A competing writer fails closed."""
        if canonical_hash(identity) != name:
            raise EvidenceError('identity', 'shared account address differs from identity')
        manifest = source.verify_account_files(name, identity)
        accounts = self.root/'accounts'
        accounts.mkdir(parents=True, exist_ok=True)
        destination = accounts/name
        lock = accounts/(name+'.lock')
        try:
            handle = lock.open('x', encoding='utf-8')
        except FileExistsError as exc:
            raise EvidenceError('persistence', 'shared account writer already active', account=name) from exc
        temporary = accounts/(name+'.copy-'+uuid.uuid4().hex)
        try:
            with handle:
                if destination.exists():
                    self.verify_account_files(name, identity)
                    if file_hash(destination/'manifest.json') != file_hash(source.root/'accounts'/name/'manifest.json'):
                        raise EvidenceError('identity', 'same account identity has different durable content', account=name)
                    return
                temporary.mkdir()
                for ref in manifest['tables'].values():
                    shutil.copy2(source.root/'accounts'/name/ref['file'], temporary/ref['file'])
                shutil.copy2(source.root/'accounts'/name/'manifest.json', temporary/'manifest.json')
                # Validate the copied bytes before making the manifest discoverable.
                for ref in manifest['tables'].values():
                    if file_hash(temporary/ref['file']) != ref['sha256']:
                        raise EvidenceError('persistence', 'shared account copy corrupted', account=name)
                temporary.rename(destination)
        finally:
            if temporary.exists() and temporary.resolve().is_relative_to(accounts.resolve()):
                shutil.rmtree(temporary)
            lock.unlink(missing_ok=True)

    def verify_account_files(self, name: str, identity: dict):
        """Check complete immutable bytes and Parquet schema without decoding books.

        Account consumers still load and financially audit all required tables.
        Copying needs the same file/schema checks, not another DataFrame allocation.
        """
        import pyarrow.parquet as parquet
        folder = self.root/'accounts'/name
        if not folder.resolve().is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        path = folder/'manifest.json'
        if not path.is_file():
            raise EvidenceError('persistence', 'completed account manifest missing', account=name)
        manifest = read_json(path)
        if manifest.get('identity') != json_value(identity):
            raise EvidenceError('identity', 'account checkpoint differs from request', account=name)
        if not isinstance(manifest.get('tables'), dict) or not manifest['tables']:
            raise EvidenceError('persistence', 'empty account table manifest', account=name)
        for key, ref in manifest['tables'].items():
            target = (folder/ref['file']).resolve()
            if not target.is_relative_to(folder.resolve()) or not target.is_file():
                raise EvidenceError('persistence', 'account table missing or outside account', table=key)
            if file_hash(target) != ref['sha256']:
                raise EvidenceError('persistence', 'account table corrupted', table=key)
            metadata = parquet.read_metadata(target)
            if metadata.num_rows != ref['rows'] or metadata.schema.to_arrow_schema().names != ref['columns']:
                raise EvidenceError('persistence', 'account schema or row count differs', table=key)
        return manifest
