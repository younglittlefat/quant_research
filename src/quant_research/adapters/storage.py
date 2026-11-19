from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import os
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
import shutil
import uuid
import warnings
from typing import Any

import numpy as np
import pandas as pd

from quant_research.core.experiment import EvidenceError, canonical_hash
from collections import OrderedDict
from threading import Lock

_current = ContextVar('collection_content_reuse', default=None)


class ContentCache:
    def __init__(self, limit):
        self.limit, self.bytes = limit, 0
        self.entries = OrderedDict()
        self.lock = Lock()
        self.hits = self.misses = 0

    def get(self, key):
        with self.lock:
            found = self.entries.get(key)
            if found is None:
                self.misses += 1
                return None
            self.entries.move_to_end(key)
            self.hits += 1
            return found[0]

    def put(self, key, value, size):
        with self.lock:
            if size > self.limit:
                return
            old = self.entries.pop(key, None)
            if old:
                self.bytes -= old[1]
            while self.entries and self.bytes + size > self.limit:
                _, (_, removed) = self.entries.popitem(last=False)
                self.bytes -= removed
            self.entries[key] = value, size
            self.bytes += size


def content_cache(kind):
    scope = _current.get()
    return None if scope is None else scope.get(kind)


@contextmanager
def collection_reuse(*, components=('source', 'market', 'signal')):
    """Nested callers inherit the explicit outer scope and its memory budget."""
    existing = _current.get()
    if existing is not None:
        yield existing
        return
    limits = {'source': 16 << 20, 'market': 512 << 20, 'signal': 64 << 20}
    scope = {kind: ContentCache(limits[kind]) for kind in components}
    token = _current.set(scope)
    try:
        yield scope
    finally:
        _current.reset(token)
        for cache in scope.values():
            cache.entries.clear()
            cache.bytes = 0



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


def write_json(path: Path, value: Any, *, compact=False):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix+".writing")
    temporary.write_text(json.dumps(json_value(value), ensure_ascii=False, sort_keys=True,
        indent=None if compact else 2, separators=(",", ":") if compact else None,
        allow_nan=False), encoding="utf-8")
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


def _parallel(function, items):
    """Independent per-file NAS steps run concurrently; results, or the first error, in input order."""
    items = list(items)
    if len(items) <= 1:
        return [function(item) for item in items]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=min(8, len(items)), thread_name_prefix='qr-account-file') as pool:
        futures = [pool.submit(function, item) for item in items]
    return [future.result() for future in futures]


def file_hash(path: Path) -> str:
    h = sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


_timing_context = ContextVar('research_task', default={})
_timing_parent = ContextVar('research_span', default=None)
_snapshot_scope = ContextVar('verified_snapshot_scope', default=None)
_event_streams = ContextVar('open_event_journals', default=None)
_event_lock = __import__('threading').Lock()


@contextmanager
def event_streams():
    """Keep event journals open for one synchronous operation (EP-4).

    Opening and closing a NAS journal per event costs about 7 ms; inside this scope each
    journal is opened once, every event is written and flushed immediately, and all journals
    are closed on exit, so the run folder can be moved or archived afterwards."""
    if _event_streams.get() is not None:
        yield
        return
    streams = {}
    token = _event_streams.set(streams)
    try:
        yield
    finally:
        _event_streams.reset(token)
        for stream in streams.values():
            try:
                stream.close()
            except OSError:
                pass


def observation_error(owner, error):
    """Optional observations must not replace account or publication failures."""
    owner.observation_incomplete = True
    if not getattr(owner, '_observation_warned', False):
        owner._observation_warned = True
        try:
            warnings.warn('Research observation incomplete: '+type(error).__name__, RuntimeWarning, stacklevel=2)
        except Warning:
            pass


def process_cpu():
    try:
        return time.process_time()
    except (OSError, AttributeError, NotImplementedError):
        return None


def timing_context():
    inherited = json.loads(os.environ.get('QR_RESEARCH_CONTEXT', '{}'))
    return {**inherited, **_timing_context.get()}


def register_timing_log(owner, path, context):
    session = context.get('session_path')
    if not session: return
    key = (session, str(Path(path).resolve()))
    seen = getattr(owner, '_registered_logs', set())
    if key in seen: return
    try:
        with (Path(session).parent/'timing-links.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'path': key[1], 'run_id': context.get('root_run_id', context.get('run_id'))})+'\n')
        seen.add(key); owner._registered_logs = seen
    except OSError as exc:
        observation_error(owner, exc)


class ResearchTiming:
    """Task clock and phase records; operational observations never change budgets."""
    def __init__(self, path, *, run_id, lane, trial_id=None, **metadata):
        self.path = Path(path)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            observation_error(self, exc)
        inherited = timing_context()
        self.context = {**{k: inherited[k] for k in ('root_run_id', 'root_lane', 'session_path') if k in inherited},
                        **metadata, 'schema': 1, 'run_id': run_id, 'lane': lane, 'trial_id': trial_id,
                        'timing_path': str(self.path.resolve())}

    @contextmanager
    def activate(self):
        token = _timing_context.set({**timing_context(), **self.context})
        try:
            yield self
        finally:
            _timing_context.reset(token)

    def _write(self, event):
        register_timing_log(self, self.path, self.context)
        try:
            with self.path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps({**self.context, 'pid': os.getpid(), **event}, ensure_ascii=False, allow_nan=False)+'\n')
                stream.flush()
            return True
        except OSError as exc:
            observation_error(self, exc)
            return False

    def event(self, event, **fields):
        if event not in ('account_result', 'research_delivery', 'evidence_available', 'shared_preparation_used', 'efficiency_review',
                         'batch_expectation', 'candidate_performance', 'performance_followup'):
            raise ValueError('Unknown research observation event')
        return self._write({'event': event, 'at': datetime.now(timezone.utc).isoformat(), **fields})

    def start_stage(self, phase, *, span_id=None, **fields):
        span_id = span_id or uuid.uuid4().hex
        self._write({'event': 'started', 'phase': phase, 'span_id': span_id,
                     'started_at': datetime.now(timezone.utc).isoformat(), **fields})
        return span_id

    def finish_stage(self, span_id, *, status='completed', **fields):
        try:
            return self._finish_stage(span_id, status=status, **fields)
        except OSError as exc:
            observation_error(self, exc)
            return False

    def _finish_stage(self, span_id, *, status, **fields):
        rows = self._read_events()
        matching = [r for r in rows if r.get('run_id') == self.context['run_id'] and r.get('span_id') == span_id]
        if len(matching) != 1 or matching[0]['event'] != 'started':
            raise ValueError('Expected one unfinished stage')
        start = matching[0]
        now = datetime.now(timezone.utc)
        self._write({**start, **fields, 'event': 'finished', 'status': status,
                     'finished_at': now.isoformat(), 'cpu_seconds': None,
                     'wall_seconds': (now-datetime.fromisoformat(start['started_at'])).total_seconds()})

    def _task_events(self):
        if not self.path.exists():
            return []
        return [r for r in self._read_events() if r.get('run_id') == self.context['run_id'] and r.get('event', '').startswith('task_')]

    def _read_events(self):
        rows = []
        for line in self.path.read_text(encoding='utf-8').splitlines():
            if not line.strip(): continue
            try: rows.append(json.loads(line))
            except json.JSONDecodeError as exc: observation_error(self, exc)
        return rows

    @contextmanager
    def _clock_lock(self):
        lock = self.path.with_suffix(self.path.suffix+'.lock')
        handle = lock.open('x', encoding='utf-8')
        try:
            with handle:
                yield
        finally:
            lock.unlink()

    def start_task(self, *, started_at=None):
        try:
            with self._clock_lock():
                if self._task_events():
                    raise ValueError('Use a new run_id; an existing task clock cannot reset')
                self._write({'event': 'task_started', 'at': started_at or datetime.now(timezone.utc).isoformat()})
        except OSError as exc:
            observation_error(self, exc)

    def finish_task(self, status='completed'):
        try:
            return self._finish_task(status)
        except OSError as exc:
            observation_error(self, exc)
            return False

    def _finish_task(self, status):
        if not self._task_events():
            observation_error(self, OSError('missing task clock'))
            return False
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

    @staticmethod
    def mark():
        return datetime.now(timezone.utc).isoformat(), time.perf_counter(), process_cpu()

    @contextmanager
    def stage(self, phase, *, parent_mechanism=None, observed_start=None, **fields):
        span = uuid.uuid4().hex
        utc, start, cpu = observed_start or self.mark()
        row = {'span_id': span, 'parent_span_id': _timing_parent.get(), 'phase': phase,
               'parent_mechanism': parent_mechanism, **fields,
               'started_at': utc}
        mark = _timing_parent.set(span)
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
                         'wall_seconds': time.perf_counter()-start, 'cpu_seconds': (end_cpu-cpu) if cpu is not None and (end_cpu := process_cpu()) is not None else None,
                         'cpu_scope': 'this process', 'aggregation': 'inclusive; do not sum parents and children',
                         'counters': counters})
            _timing_parent.reset(mark)


def observe_machine_operation(stage):
    """Observe the entire public operation without another authoritative read.

    The validated task still owns execution. Its existing local timing-link
    journal owns these observations; absent task clocks stay unobserved.
    """
    def decorate(function):
        @wraps(function)
        def observed(ledger, *args, **kwargs):
            run_id = kwargs.get('run_id')
            if not run_id and isinstance(kwargs.get('plan_ref'), dict):
                try:
                    run_id = read_json(kwargs['plan_ref']['path']).get('run_id')
                except (OSError, ValueError, TypeError, KeyError, AttributeError):
                    pass  # The actual entry still performs its original validation.
            import re
            if not isinstance(run_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', run_id):
                return function(ledger, *args, **kwargs)
            root = ledger.workspace/'artifacts'/'research-sessions'/run_id
            if not root.is_dir():
                return function(ledger, *args, **kwargs)
            lane = getattr(ledger, 'central_lane', None) or timing_context().get('lane', 'unknown')
            if lane == 'unknown':
                try:
                    with (root/'timing.jsonl').open(encoding='utf-8') as stream:
                        first = json.loads(stream.readline())
                    if first.get('run_id') == run_id:
                        lane = first.get('lane', lane)
                except (ValueError, OSError):
                    pass
            timer = ResearchTiming(root/'machine.jsonl',run_id=run_id,lane=lane,
                root_run_id=run_id,root_lane=lane,session_path=str(root/'session.json'))
            caches = _current.get() or {}
            before = {k:(v.hits,v.misses) for k,v in caches.items()}
            with timer.stage(stage, code_ref={'path':function.__code__.co_filename,
                             'sha256':file_hash(Path(function.__code__.co_filename))},
                             input_ref=kwargs.get('plan_ref') or kwargs.get('input_ref')) as counters:
                counters['dry_run'] = bool(kwargs.get('dry_run', False))
                try:
                    result = function(ledger, *args, **kwargs)
                    if isinstance(result, dict):
                        counters.update({k:result[k] for k in ('dispatched_cohorts','cohorts','registered','reused')
                                         if isinstance(result.get(k), (int,bool))})
                        if stage == 'base_stream':
                            counters.update({k:result[k] for k in ('stream_mode','dates_count','native_base_ref') if k in result})
                        measurement = result.get('measurement') or {}
                        counters['resources'] = {k:measurement[k] for k in
                            ('peak_process_tree_rss_bytes','parent_cpu_seconds','wall_seconds') if k in measurement}
                    return result
                finally:
                    counters['content_reuse'] = {k:{'hits':v.hits-before[k][0], 'misses':v.misses-before[k][1],
                        'resident_bytes':v.bytes,'limit_bytes':v.limit} for k,v in caches.items()}
        return observed
    return decorate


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
        register_timing_log(self, self.root/filename, context)
        path, streams = self.root/filename, _event_streams.get()
        try:
            line = json.dumps(json_value(row), ensure_ascii=False, allow_nan=False)+"\n"
            if streams is None:
                with path.open("a", encoding="utf-8") as stream:
                    stream.write(line)
            else:
                # Inside event_streams the journal stays open; each event is still written
                # and flushed at once, in order (EP-4).
                with _event_lock:  # background verification spans write from a second thread
                    stream = streams.get(path)
                    if stream is None:
                        stream = streams[path] = path.open("a", encoding="utf-8")
                    stream.write(line)
                    stream.flush()
        except OSError as exc:
            if streams is not None:
                stale = streams.pop(path, None)
                if stale is not None:
                    try:
                        stale.close()
                    except OSError:
                        pass
            observation_error(self, exc)

    @contextmanager
    def timed(self, stage: str, **payload):
        begin, cpu = time.perf_counter(), process_cpu()
        span = uuid.uuid4().hex
        fields = {'span_id': span, 'parent_span_id': _timing_parent.get(), **payload}
        token = _timing_parent.set(span)
        self.event("started", stage=stage, **fields)
        counters = {}
        try:
            yield counters
        except BaseException as exc:
            self.event("failed", stage=stage, elapsed_seconds=time.perf_counter()-begin,
                       cpu_seconds=(end_cpu-cpu) if cpu is not None and (end_cpu := process_cpu()) is not None else None, counters=counters,
                       error_type=type(exc).__name__, **fields)
            raise
        else:
            self.event("completed", stage=stage, elapsed_seconds=time.perf_counter()-begin,
                       cpu_seconds=(end_cpu-cpu) if cpu is not None and (end_cpu := process_cpu()) is not None else None, counters=counters, **fields)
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

        def write(item):
            key, frame = item
            target = folder/(key+".parquet")
            default_index = (isinstance(frame.index, pd.RangeIndex)
                             and frame.index.name is None
                             and frame.index.start == 0 and frame.index.stop == len(frame)
                             and frame.index.step == 1)
            # Serialize once and hash the exact bytes written. The ordinary
            # load_account readback still rehashes and compares all tables.
            from io import BytesIO
            with BytesIO() as encoded:
                frame.to_parquet(encoded, index=not default_index)
                payload = encoded.getbuffer()
                try:
                    digest = sha256(payload).hexdigest()
                    with target.open('wb') as output:
                        output.write(payload)
                finally:
                    payload.release()
            return key, {"file": target.name, "sha256": digest, "rows": len(frame), "columns": list(frame.columns)}
        # Independent table files are written concurrently straight to their root (EP-4). The
        # manifest is the commit point: it keeps table order, is written only after every table
        # completed, and every reader checks each table's bytes against it, so an interrupted
        # account has no manifest and a partial table can never verify. (Concurrent per-table
        # renames in one new NAS folder were refused by the SMB client as missing files.)
        frames = [(key, frame) for key, frame in tables.items() if isinstance(frame, pd.DataFrame)]
        manifest["tables"].update(_parallel(write, frames))
        write_json(folder/"manifest.json", manifest)
        return manifest

    def load_account(self, name: str, identity: dict | None = None, *, required=False):
        folder = (self.root/"accounts"/name).resolve()
        if not folder.is_relative_to((self.root/'accounts').resolve()):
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

        def read(item):
            key, ref = item
            table_path = (folder/ref['file']).resolve()
            if not table_path.is_relative_to(folder):
                raise EvidenceError('persistence', 'table path leaves account', account=name, table=key)
            if not table_path.is_file():
                raise EvidenceError('persistence', 'completed account table missing', account=name, table=key)
            # One read serves both the byte check and the decode of those same bytes.
            from io import BytesIO
            data = table_path.read_bytes()
            if sha256(data).hexdigest() != ref["sha256"]:
                raise EvidenceError("persistence", "account table corrupted", account=name, table=key)
            frame = pd.read_parquet(BytesIO(data))
            if len(frame) != ref['rows'] or list(frame.columns) != ref['columns']:
                raise EvidenceError('persistence', 'account schema or row count differs', account=name, table=key)
            return key, frame
        # Tables are read concurrently (EP-4); the first failure in manifest order is raised.
        return dict(_parallel(read, manifest["tables"].items())), manifest

    def copy_account_from(self, source: 'RunStore', name: str, identity: dict):
        """Publish an independent copy atomically. A competing writer fails closed."""
        if canonical_hash(identity) != name:
            raise EvidenceError('identity', 'shared account address differs from identity')
        payloads = {}
        manifest = source.verify_account_files(name, identity, payloads=payloads)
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
                refs = list(manifest['tables'].values())
                # Write exactly the verified source bytes; the copies are hashed again below.
                _parallel(lambda ref: (temporary/ref['file']).write_bytes(payloads[ref['file']]), refs)
                shutil.copy2(source.root/'accounts'/name/'manifest.json', temporary/'manifest.json')
                # Validate the copied bytes before making the manifest discoverable.
                for ref, digest in zip(refs, _parallel(lambda ref: file_hash(temporary/ref['file']), refs)):
                    if digest != ref['sha256']:
                        raise EvidenceError('persistence', 'shared account copy corrupted', account=name)
                temporary.rename(destination)
        finally:
            if temporary.exists() and temporary.resolve().is_relative_to(accounts.resolve()):
                shutil.rmtree(temporary)
            lock.unlink(missing_ok=True)

    def verify_account_files(self, name: str, identity: dict, *, payloads: dict | None = None):
        """Check complete immutable bytes and Parquet schema without decoding books.

        Account consumers still load and financially audit all required tables.
        Copying needs the same file/schema checks, not another DataFrame allocation.
        ``payloads`` receives the verified bytes of every table, so a copy writes exactly
        the bytes that were checked (EP-4).
        """
        import pyarrow as arrow
        import pyarrow.parquet as parquet
        folder = (self.root/'accounts'/name).resolve()
        if not folder.is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        path = folder/'manifest.json'
        if not path.is_file():
            raise EvidenceError('persistence', 'completed account manifest missing', account=name)
        manifest = read_json(path)
        if manifest.get('identity') != json_value(identity):
            raise EvidenceError('identity', 'account checkpoint differs from request', account=name)
        if not isinstance(manifest.get('tables'), dict) or not manifest['tables']:
            raise EvidenceError('persistence', 'empty account table manifest', account=name)

        def fetch(ref):
            # NAS reads of all tables run concurrently, one read per table serving the byte
            # check and the footer (EP-4); every check below keeps its order.
            target = (folder/ref['file']).resolve()
            if not target.is_relative_to(folder) or not target.is_file():
                return None
            data = target.read_bytes()
            digest = sha256(data).hexdigest()
            try:
                return digest, parquet.read_metadata(arrow.BufferReader(data)), None, data
            except Exception as exc:  # reported only after the byte check, as before
                return digest, None, exc, data
        fetched = _parallel(fetch, manifest['tables'].values())
        for (key, ref), found in zip(manifest['tables'].items(), fetched):
            target = (folder/ref['file']).resolve()
            if found is None:
                raise EvidenceError('persistence', 'account table missing or outside account', table=key)
            if found[0] != ref['sha256']:
                raise EvidenceError('persistence', 'account table corrupted', table=key)
            if found[2] is not None:
                raise found[2]
            metadata = found[1]
            schema = metadata.schema.to_arrow_schema()
            columns = schema.names
            try:
                pandas_metadata = schema.pandas_metadata
            except (ValueError, TypeError, UnicodeError) as exc:
                raise EvidenceError('persistence', 'invalid pandas schema metadata', table=key) from exc
            if pandas_metadata is not None:
                if not isinstance(pandas_metadata, dict):
                    raise EvidenceError('persistence', 'invalid pandas schema metadata', table=key)
                indexes = pandas_metadata.get('index_columns')
                fields = pandas_metadata.get('columns')
                if (not isinstance(indexes, list) or not isinstance(fields, list)
                        or any(not isinstance(field, dict) or 'name' not in field for field in fields)):
                    raise EvidenceError('persistence', 'invalid pandas schema metadata', table=key)
                field_names = [field.get('field_name') for field in fields]
                if (field_names != columns or any(not isinstance(name, str) for name in field_names)
                        or len(set(field_names)) != len(field_names)):
                    raise EvidenceError('persistence', 'pandas fields differ from physical schema', table=key)
                physical_indexes = []
                for index in indexes:
                    if isinstance(index, str):
                        if index not in columns or index in physical_indexes:
                            raise EvidenceError('persistence', 'invalid physical index metadata', table=key)
                        physical_indexes.append(index)
                    elif isinstance(index, dict):
                        limits = [index.get(name) for name in ('start', 'stop', 'step')]
                        if (len(indexes) != 1 or index.get('kind') != 'range' or 'name' not in index
                                or any(type(value) is not int for value in limits) or limits[2] == 0):
                            raise EvidenceError('persistence', 'invalid range index metadata', table=key)
                        try:
                            length = len(range(*limits))
                        except (ValueError, OverflowError) as exc:
                            raise EvidenceError('persistence', 'invalid range index metadata', table=key) from exc
                        if length != metadata.num_rows:
                            raise EvidenceError('persistence', 'range index row count differs', table=key)
                    else:
                        raise EvidenceError('persistence', 'invalid index metadata', table=key)
                columns = [name for name in columns if name not in physical_indexes]
                logical_names = [field.get('name') for field in fields
                                 if field['field_name'] not in physical_indexes]
                if logical_names != columns:
                    raise EvidenceError('persistence', 'pandas data columns differ from physical schema', table=key)
            if metadata.num_rows != ref['rows'] or columns != ref['columns']:
                raise EvidenceError('persistence', 'account schema or row count differs', table=key)
        if payloads is not None:
            payloads.update({ref['file']: found[3] for ref, found in zip(manifest['tables'].values(), fetched)})
        return manifest
