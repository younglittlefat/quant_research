from __future__ import annotations
from pathlib import Path
from datetime import datetime,timezone
from contextlib import contextmanager, nullcontext
import hashlib,json,time
import numpy as np
import pandas as pd
from .adapters.storage import RunStore,write_json,read_json,file_hash,json_value
from .core.experiment import canonical_hash,validate_campaign,EvidenceError
from .core.evaluation import holm,target_interventions,campaign_spec,CAMPAIGN_GATES,CAMPAIGN_EVALUATORS,CAMPAIGN_RESULT_RESERVED
from .core.evaluation import daily_returns as daily
from .adapters.admission import admit_research


def code_identity():
    root=Path(__file__).parent
    return {str(p.relative_to(root)).replace('\\','/'):file_hash(p) for p in sorted(root.rglob('*'))
            if p.is_file() and p.suffix in ('.py', '.json') and '__pycache__' not in str(p)}


def frame_identity(frame):
    return hashlib.sha256(pd.util.hash_pandas_object(frame,index=True).values.tobytes()+str(list(frame.columns)).encode()).hexdigest()


def computation_identity(adapter):
    # Targets already bind feature/selection output. Account reuse additionally
    # binds actual execution code; every reused account receives today's audit.
    all_files=code_identity()
    return {name:all_files[name] for name in adapter.computation_dependencies}


def account_identity(adapter, targets, details, *, cost, delay, withdrawal, computation_files=None):
    result = {'sources':adapter.sources,'computation_files':computation_files or computation_identity(adapter),
            'targets':frame_identity(targets),'formation_receipt':frame_identity(details['receipt']),
            'decision_dates':[str(d) for d in details['decisions']], 'engine':type(adapter).__name__,
            'fire':adapter.is_fire,'cost':cost,'delay':delay,'withdrawal':withdrawal,'initial_cash':adapter.initial_cash}
    if getattr(adapter, 'session', None) is not None:
        result['execution_session'] = {k: frame_identity(v) if isinstance(v, pd.DataFrame) else v
                                       for k,v in adapter.session.items()}
    for name in ('execution_units', 'slot_limit', 'account_window'):
        if hasattr(adapter, name):
            result[name] = getattr(adapter, name)
    if hasattr(adapter, 'execution_sources'):
        from .continuity.execution import execution_sources
        result['execution_sources'] = execution_sources(adapter)
    if details.get('asset_classes') is not None:
        result['asset_classes'] = details['asset_classes']
    if details.get('_implementation_check') is not None:
        result['implementation_check'] = details['_implementation_check']
    return result


def role_adapter(adapter, target_key):
    """The adapter that prepared, identifies and replays ``target_key``'s targets.

    A campaign adapter over independent frozen role providers declares ``role_adapters``; any
    other campaign adapter produces every target set itself."""
    adapters = getattr(adapter, 'role_adapters', None)
    if adapters is None:
        return adapter
    if target_key not in adapters:
        raise EvidenceError('identity', 'campaign target has no prepared role adapter', role=target_key)
    return adapters[target_key]


def _replay_account(adapter, job):
    """Replay and fully audit one account from the parent's exact inputs; nothing is written."""
    started = time.perf_counter()
    identity = job['identity']
    requested = account_identity(adapter, job['targets'], job['details'], cost=job['cost'], delay=job['delay'],
                                 withdrawal=job['withdrawal'], computation_files=identity['computation_files'])
    if json_value(requested) != json_value(identity):
        raise EvidenceError('identity', 'parallel account worker inputs differ from the parent account identity',
                            account_id=job['account_id'])
    tables, audit = adapter.replay(job['targets'], job['details'], cost=job['cost'], delay=job['delay'],
                                   withdrawal=job['withdrawal'], account_id=job['account_id'])
    if identity.get('implementation_check'):
        from .continuity.implementation import inspect_participation
        audit['implementation'] = inspect_participation(tables, identity['implementation_check'], job['delay'])
    return job['account_id'], tables, audit, time.perf_counter()-started


_ACCOUNT_WORKER = {}


def _account_worker_init(spec):
    """Each worker prepares its own adapter through the same public provider call.

    ``spec`` is one (provider, request, workspace, role) prepared now, or a mapping of roles to
    such specs (a trial's candidate, Base and controls); a role is then prepared on its first job."""
    try:
        from .adapters import placement
        placement.apply()  # EP-1: the worker computes on the same core type as its parent
        if isinstance(spec, dict):
            _ACCOUNT_WORKER.update(specs=dict(spec), adapters={})
            return
        from .continuity.execution import prepare
        provider, request, workspace, role = spec
        _ACCOUNT_WORKER['adapter'] = prepare(provider, request, Path(workspace), role=role)['adapter']
    except BaseException as exc:
        # Raised errors do not cross processes intact; the parent raises with this text.
        _ACCOUNT_WORKER['error'] = 'worker preparation failed: '+type(exc).__name__+': '+str(exc)


def _account_worker_reset(spec):
    """Between completed cohorts, discard every prior adapter before public preparation."""
    import gc
    _ACCOUNT_WORKER.clear()
    gc.collect()
    _account_worker_init(spec)
    return _account_worker_ready()


def _worker_adapter(job):
    if 'specs' not in _ACCOUNT_WORKER:
        if job.get('role') is not None:
            # One prepared adapter cannot stand in for another role's provider: the account
            # identity does not name the provider mode that replays it (record 7.4).
            raise EvidenceError('execution', 'a role account job needs workers started with role prepare specs',
                                role=job['role'])
        return _ACCOUNT_WORKER['adapter']
    role, adapters = job['role'], _ACCOUNT_WORKER['adapters']
    if role not in adapters:
        from .continuity.execution import prepare
        provider, request, workspace, name = _ACCOUNT_WORKER['specs'][role]
        adapters[role] = prepare(provider, request, Path(workspace), role=name)['adapter']
    return adapters[role]


def _account_worker_replay(job):
    import os
    if 'error' in _ACCOUNT_WORKER:
        return {'error': _ACCOUNT_WORKER['error']}
    try:
        return (*_replay_account(_worker_adapter(job), job), os.getpid())
    except BaseException as exc:
        return {'error': type(exc).__name__+': '+str(exc)}


def _account_worker_measure(job):
    """Prepare the job's role in this worker, then report this worker's measured memory."""
    import os
    if 'error' in _ACCOUNT_WORKER:
        return {'error': _ACCOUNT_WORKER['error']}
    try:
        _worker_adapter(job)
        from .adapters import placement
        memory = placement.process_memory(os.getpid()) or {}
        return {'pid': os.getpid(), 'bytes': max(memory.values(), default=0)}
    except BaseException as exc:
        return {'error': type(exc).__name__+': '+str(exc)}


def _account_worker_ready():
    import os
    return {'error': _ACCOUNT_WORKER['error']} if 'error' in _ACCOUNT_WORKER else os.getpid()


# EP-5 / B8: research uses at most two account processes (the parent included) until the user rules
# on more (execution-performance record section 8.6). Engineering measurements may pass a larger count.
ACCOUNT_PROCESSES_ALLOWED = 2
ACCOUNT_PROCESS_LIMIT = 16
ACCOUNT_MEMORY_BUDGET = 4 << 30  # EP-A5: peak process-tree memory of one campaign


def account_process_count(pending, *, allowed, cores, budget, parent_bytes, worker_bytes):
    """Processes for one campaign's pending accounts, the parent included (record section 8.6).

    The hard caps come first: the allowed count and the physical performance cores. Within them the
    measured memory of the prepared parent decides, since each worker prepares the same adapter.
    Without a memory reading the campaign stays serial."""
    if pending < 2 or not worker_bytes:
        return 1
    by_memory = 1+int(max(0, budget-parent_bytes)//worker_bytes)
    return max(1, min(allowed, cores, pending, by_memory))


class AccountWorkers:
    """Account worker processes for a campaign, sized by EP-5 (record section 8.6).

    ``count`` is the most processes allowed, the parent included. With ``start`` the first worker
    spawns now and prepares while the parent prepares (the FSTA batch entry). Otherwise workers
    spawn when the campaign submits its first jobs, after the parent has prepared and measured
    itself. ``plan`` fixes the process count once from that measurement; the workers then share a
    job object whose committed-memory limit is the safety net, never the scheduler.
    """
    def __init__(self, count, spec=None, *, initializer=None, initargs=None, start=True, budget=ACCOUNT_MEMORY_BUDGET):
        from concurrent.futures import ProcessPoolExecutor
        import multiprocessing
        if type(count) is not int or not 2 <= count <= ACCOUNT_PROCESS_LIMIT:
            raise EvidenceError('execution', f'parallel accounts use 2 to {ACCOUNT_PROCESS_LIMIT} processes, the parent included')
        if (spec is None) == (initializer is None):
            raise EvidenceError('execution', 'account workers need the public prepare request')
        self.count, self.budget, self.active, self.plan_record, self.guard = count, budget, None, None, None
        self._probe = None
        self.pool = ProcessPoolExecutor(max_workers=count-1, mp_context=multiprocessing.get_context('spawn'),
            initializer=initializer or _account_worker_init,
            initargs=initargs or (dict(spec) if isinstance(spec, dict) else tuple(spec),))
        self.ready = self.pool.submit(_account_worker_ready) if start else None  # spawns the first worker now

    def check(self):
        if self.ready is None:
            return None
        from concurrent.futures.process import BrokenProcessPool
        try:
            outcome = self.ready.result()
        except BrokenProcessPool as exc:
            raise EvidenceError('execution', 'account worker process could not start; run the entry as a module or script file',
                                error=str(exc))
        if isinstance(outcome, dict):
            raise EvidenceError('execution', 'parallel account worker failed', error=outcome['error'])
        return outcome

    def reset(self, spec):
        """Reuse the sole child after a completed campaign; prepare the new cohort afresh.

        More than one child would require a broadcast/barrier protocol and is deliberately
        unsupported. No account or adapter state is carried into the next cohort.
        """
        if self.count != 2:
            raise EvidenceError('execution', 'cohort worker reuse requires exactly one child')
        self.check()
        self.ready = self.pool.submit(_account_worker_reset, spec)
        self.check()
        self.active, self.plan_record, self._probe = None, None, None

    def plan(self, pending, *, probe=None):
        """Processes for these pending accounts; the count is fixed at the first call.

        With ``probe`` (a job naming one role) one worker prepares that role first, inside the
        memory guard, and its measured memory sizes the workers instead of the parent's peak:
        for workers that prepare much less than the parent did (record section 8.6)."""
        import os
        from .adapters import placement
        self.check()
        if self.active is None:
            memory = placement.process_memory(os.getpid()) or {}
            held = max(memory.get('working_set', 0), memory.get('commit', 0))
            # A worker repeats the parent's preparation, so it needs what the parent needed at its
            # peak, transient preparation arrays included, not only what the parent holds now.
            peak = max(held, memory.get('peak_working_set', 0), memory.get('peak_commit', 0))
            worker = peak
            if probe is not None:
                started = self.start_probe(probe)
                if started is None:
                    worker = self.budget  # no probe fits: plan one process
                else:
                    outcome = started.result()
                    if 'error' in outcome:
                        raise EvidenceError('execution', 'account worker preparation failed', error=outcome['error'])
                    worker = outcome['bytes']
            cores = placement.performance_cores()
            self.active = account_process_count(pending, allowed=self.count, cores=cores, budget=self.budget,
                                                parent_bytes=held, worker_bytes=worker)
            if self.active > 1:
                if self.guard is None:
                    # Slightly above what the workers are expected to need together.
                    self.guard = placement.MemoryGuard(max(self.budget-held, peak)*5//4)
                self.enlist()
            self.plan_record = {'allowed': self.count, 'performance_cores': cores, 'budget_bytes': self.budget,
                                'prepared_parent_bytes': held, 'worker_estimate_bytes': worker,
                                'worker_measured': probe is not None, 'processes': self.active}
        return max(1, min(self.active, pending))

    def start_probe(self, job):
        """Spawn one worker now, inside the memory guard, to prepare ``job``'s role; ``plan`` measures it.

        Started before the parent's own preparation, the worker's start-up overlaps it."""
        import os
        from .adapters import placement
        if self._probe is None:
            memory = placement.process_memory(os.getpid()) or {}
            held = max(memory.get('working_set', 0), memory.get('commit', 0))
            peak = max(held, memory.get('peak_working_set', 0), memory.get('peak_commit', 0))
            if held+peak > self.budget:
                # Not even a worker as large as this parent fits the budget: stay serial, spawn nothing.
                self._probe = False
            else:
                if self.guard is None:
                    self.guard = placement.MemoryGuard(max(self.budget-held, peak)*5//4)
                self._probe = self.pool.submit(_account_worker_measure, job)
                self.enlist()
        return self._probe or None

    def enlist(self):
        """Put every spawned worker into the memory guard."""
        if self.guard is not None:
            for pid in list(getattr(self.pool, '_processes', None) or {}):
                self.guard.add(pid)

    def close(self):
        try:
            self.pool.shutdown(wait=True, cancel_futures=True)
        finally:
            if self.guard is not None:
                self.guard.close()
                if self.plan_record is not None:
                    self.plan_record['memory_guard'] = self.guard.record()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def compute_accounts_parallel(adapter, pending, workers):
    """Replay independent accounts in the parent and the planned workers.

    Workers take jobs from the front, the parent from the back. Each account stays
    isolated; nothing is written here and any failure stops the whole set. With a
    mapping of roles to adapters every job names its role (the workers then need
    the matching mapping of prepare specs).
    """
    from collections import deque
    from concurrent.futures import FIRST_COMPLETED, wait
    import os
    if not isinstance(workers, AccountWorkers):
        raise EvidenceError('execution', 'parallel accounts need started account workers')
    pool = workers.pool
    count = workers.plan(len(pending))
    queue, results, running = deque(pending), {}, {}
    try:
        while queue or running:
            while queue and len(running) < count-1:
                job = queue.popleft()
                running[pool.submit(_account_worker_replay, job)] = job['account_id']
                workers.enlist()
            if queue:
                job = queue.pop()
                own = adapter[job['role']] if isinstance(adapter, dict) else adapter
                results[job['account_id']] = (*_replay_account(own, job)[1:], os.getpid())
            if running:
                done, _ = wait(list(running), timeout=0 if queue else None, return_when=FIRST_COMPLETED)
                for future in done:
                    job_id = running.pop(future)
                    from concurrent.futures.process import BrokenProcessPool
                    try:
                        outcome = future.result()
                    except BrokenProcessPool as exc:
                        raise EvidenceError('execution', 'account worker process terminated',
                                            account_id=job_id, error=str(exc))
                    if isinstance(outcome, dict):
                        raise EvidenceError('execution', 'parallel account worker failed',
                                            account_id=job_id, error=outcome['error'])
                    account_id, tables, audit, seconds, pid = outcome
                    results[account_id] = (tables, audit, seconds, pid)
    except BaseException:
        workers.close()
        raise
    # One cohort replays one market panel. The parent replays at least one account
    # itself, so every account's recorded panel fingerprints must agree across processes.
    panels = {}
    for account_id, (tables, audit, seconds, pid) in results.items():
        contract = (audit.get('engine_integrity') or {}).get('execution_contract') or {}
        key = (contract.get('execution_panel_fingerprint'), contract.get('valuation_panel_fingerprint'))
        if any(key):
            panels.setdefault(key, set()).add(pid)
    if len(panels) > 1:
        raise EvidenceError('execution', 'parallel account processes replayed different market panels',
                            panels=[[list(key), sorted(pids)] for key, pids in panels.items()])
    return results


def auditor_fingerprint(adapter):
    """What a fixed auditor audits against: its engine, sources, execution session and capital."""
    session = getattr(adapter, 'session', None)
    return json_value({'engine': type(adapter).__name__, 'lane': adapter.lane, 'sources': adapter.sources,
                       'initial_cash': adapter.initial_cash,
                       'execution_session': None if session is None else {
                           k: frame_identity(v) if isinstance(v, pd.DataFrame) else v for k, v in session.items()}})


def _audit_saved_account(auditor, job):
    """Load one saved account with its identity check and audit it with the fixed auditor."""
    tables, _ = RunStore(job['root']).load_account(job['account_id'], job['identity'], required=True)
    return auditor.audit(tables, job['targets'], job['cost']), tables['daily_equity']


def _account_worker_audit(job):
    import os
    if 'error' in _ACCOUNT_WORKER:
        return {'error': _ACCOUNT_WORKER['error']}
    try:
        auditor = _worker_adapter(job)
        if auditor_fingerprint(auditor) != job['auditor']:
            raise EvidenceError('identity', 'worker auditor differs from the parent auditor')
        return (job['key'], *_audit_saved_account(auditor, job), os.getpid())
    except BaseException as exc:
        return {'error': type(exc).__name__+': '+str(exc)}


def audit_accounts_parallel(auditor, jobs, workers):
    """Audit saved accounts with the fixed auditor in the parent and the planned workers.

    The same checks as one serial loop: each worker prepares the auditor's role through the
    public prepare, must match the parent auditor exactly, loads each book with its identity
    check and runs the same audit. Nothing is written; any failure stops the whole set.
    Returns key -> (audit, daily_equity, pid); the caller applies every check in its own order.
    """
    from collections import deque
    from concurrent.futures import FIRST_COMPLETED, wait
    import os
    if not isinstance(workers, AccountWorkers):
        raise EvidenceError('execution', 'parallel audits need started account workers')
    pool = workers.pool
    count = workers.plan(len(jobs))
    fingerprint = auditor_fingerprint(auditor)
    queue, results, running = deque({**job, 'auditor': fingerprint} for job in jobs), {}, {}
    try:
        while queue or running:
            while queue and len(running) < count-1:
                job = queue.popleft()
                running[pool.submit(_account_worker_audit, job)] = job['key']
                workers.enlist()
            if queue:
                job = queue.pop()
                results[job['key']] = (*_audit_saved_account(auditor, job), os.getpid())
            if running:
                done, _ = wait(list(running), timeout=0 if queue else None, return_when=FIRST_COMPLETED)
                for future in done:
                    key = running.pop(future)
                    from concurrent.futures.process import BrokenProcessPool
                    try:
                        outcome = future.result()
                    except BrokenProcessPool as exc:
                        raise EvidenceError('execution', 'audit worker process terminated', account=key, error=str(exc))
                    if isinstance(outcome, dict):
                        raise EvidenceError('execution', 'parallel audit worker failed', account=key, error=outcome['error'])
                    results[outcome[0]] = outcome[1:]
    except BaseException:
        workers.close()
        raise
    if set(results) != {job['key'] for job in jobs}:
        raise EvidenceError('execution', 'parallel audits lost or duplicated an account')
    return results


class _AccountVerification:
    """Ordered background readback and shared-cache publish of saved accounts (EP-4).

    The write and its manifest stay synchronous. The durable readback check and the
    shared-cache publish of each newly computed account run in submission order on one
    thread while the next account is computed. The campaign waits for all of them before
    it compares or delivers anything, an account is looked up again only after its own
    work finished, and the first failure stops the campaign as before.
    """

    def __init__(self):
        from concurrent.futures import ThreadPoolExecutor
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='qr-account-verify')
        self._pending = {}

    def submit(self, account_id, work):
        import contextvars
        self._raise_finished()
        self._pending[account_id] = self._pool.submit(contextvars.copy_context().run, work)

    def _raise_finished(self):
        for key, future in list(self._pending.items()):
            if future.done():
                del self._pending[key]
                future.result()

    def wait(self, account_id=None):
        keys = list(self._pending) if account_id is None else [account_id]
        for key in keys:
            future = self._pending.pop(key, None)
            if future is not None:
                future.result()

    def close(self, *, raise_errors=True):
        try:
            for key in list(self._pending):
                future = self._pending.pop(key)
                try:
                    future.result()
                except BaseException:
                    if raise_errors:
                        raise
        finally:
            self._pool.shutdown(wait=True)


def execute_account(adapter, cache, events, account_id, identity, targets, details, *, cost, delay,
                    withdrawal, shared_cache=None, execution_recovery=None, precomputed=None,
                    verification=None):
    """Audit complete books, durably verify them, then retain only daily evaluation data.

    ``precomputed`` carries books and audit replayed in a parallel account process
    from these exact inputs; lookup, write, readback, publish and the reference
    are unchanged. With ``verification`` the readback check and publish of a newly
    computed account run in its ordered background queue (EP-4).
    """
    if verification is not None:
        verification.wait(account_id)
    if canonical_hash(identity) != account_id:
        raise EvidenceError('identity','account address differs from request')
    requested=account_identity(adapter,targets,details,cost=cost,delay=delay,withdrawal=withdrawal,
                               computation_files=identity['computation_files'])
    recovered = False
    if json_value(requested)!=json_value(identity):
        if execution_recovery is None:
            raise EvidenceError('identity','account identity differs from actual inputs or execution settings')
        from .continuity.campaign_recovery import validate, equivalent
        proof, _ = validate(*execution_recovery)
        if not any(row['identity'] == identity and row['account_id'] == account_id
                   for row in proof['saved_accounts'].values()):
            raise EvidenceError('identity', 'recovery account is not an original saved book')
        equivalent(identity, account_identity(adapter, targets, details, cost=cost, delay=delay,
                                              withdrawal=withdrawal))
        recovered = True
    shared=RunStore(shared_cache) if shared_cache is not None else None
    origin='computed'
    with events.timed('account_lookup',account_id=account_id):
        loaded=cache.load_account(account_id,identity,required=recovered)
        if loaded is not None:
            origin='run'
        elif shared is not None and (shared.root/'accounts'/account_id).exists():
            cache.copy_account_from(shared,account_id,identity)
            loaded=cache.load_account(account_id,identity,required=True)
            origin='shared'
    if loaded is not None:
        tables,manifest=loaded
        with events.timed('account_audit',account_id=account_id):
            audit=adapter.audit(tables,targets,cost)
            if identity.get('implementation_check'):
                from .continuity.implementation import inspect_participation
                audit['implementation'] = inspect_participation(tables, identity['implementation_check'], delay)
    elif precomputed is not None:
        tables, audit, seconds, pid = precomputed
        events.event('account_parallel_replay_and_audit', account_id=account_id, seconds=seconds, worker_pid=pid)
    else:
        with events.timed('account_replay_and_audit',account_id=account_id):
            tables,audit=adapter.replay(targets,details,cost=cost,delay=delay,withdrawal=withdrawal,account_id=account_id)
            if identity.get('implementation_check'):
                from .continuity.implementation import inspect_participation
                audit['implementation'] = inspect_participation(tables, identity['implementation_check'], delay)
    if loaded is None:
        with events.timed('account_write',account_id=account_id):
            manifest=cache.save_account(account_id,tables,identity,audit)

        def verify_and_publish():
            with events.timed('account_readback',account_id=account_id):
                readback,_=cache.load_account(account_id,identity,required=True)
                persisted={name:frame for name,frame in tables.items() if isinstance(frame,pd.DataFrame)}
                if set(readback)!=set(persisted):
                    raise EvidenceError('persistence','account readback table set differs')
                for name,frame in readback.items():
                    # Parquet may restore an entirely schema-less 0x0 table with
                    # an empty object Index instead of RangeIndex. There are no
                    # column labels or cells in that case; all other schema and
                    # value checks remain exact, including named zero-row tables.
                    empty_schema=frame.shape==persisted[name].shape==(0,0)
                    pd.testing.assert_frame_equal(frame,persisted[name],check_exact=True,
                                                   check_column_type=False if empty_schema else 'equiv')
                del readback,frame
            if shared is not None:
                with events.timed('account_cache_publish',account_id=account_id):
                    shared.copy_account_from(cache,account_id,identity)
        if verification is None:
            verify_and_publish()
        else:
            verification.submit(account_id, verify_and_publish)
    elif shared is not None and origin!='shared':
        with events.timed('account_cache_publish',account_id=account_id):
            shared.copy_account_from(cache,account_id,identity)
    reference={'account_id':account_id,'identity':identity,'audit':audit,
               'manifest_sha256':file_hash(cache.root/'accounts'/account_id/'manifest.json'),
               'reused':origin!='computed','cache_origin':origin}
    events.event('account_result', account_id=account_id, cache_origin=origin,
                 new_accounts=int(origin == 'computed'), reused_accounts=int(origin != 'computed'))
    if audit.get('implementation', {}).get('status') == 'failed':
        # Save/verify first: failed real accounts stay in the review denominator.
        raise EvidenceError('implementation', 'required new-rule participation failed; account preserved',
                            account_id=account_id, receipt=audit['implementation'])
    # Keep FIRE's withdrawal columns too; this tiny daily table is the evaluation contract.
    return {'daily_equity':tables['daily_equity']},reference


def run_campaign(adapter, root, **options):
    """Always retain the original delivery denominator, including interrupted items."""
    engineering_fixture = options.pop('engineering_fixture', False)
    if type(engineering_fixture) is not bool:
        raise EvidenceError('continuity', 'engineering fixture scope must be explicit boolean')
    if not hasattr(adapter, 'context') and options.get('_ledger') is None and not engineering_fixture:
        raise EvidenceError('continuity', 'native campaign requires its task ledger; standalone calls must declare engineering_fixture')
    if engineering_fixture and (hasattr(adapter, 'context') or options.get('_ledger') is not None):
        raise EvidenceError('continuity', 'standalone fixture cannot inherit a research context or task ledger')
    if hasattr(adapter, 'context'):
        from .continuity.session import guard_campaign
        task = guard_campaign(adapter, options.get('feasibility'))
        if task.get('completion_contract'):
            options['comparison_protocol'] = 'descriptive_comparison_v1'
        from .continuity.central_ledger import MySQLResearchLedger
        options['_ledger'] = MySQLResearchLedger(adapter.lane, workspace=Path.cwd())
        if task.get('scope') == 'historical_supplement':
            from .continuity.period_coverage import supplement_admission
            if options.get('reopening'):
                raise EvidenceError('design','a historical supplement cannot reopen or revise an archived definition')
            options['_historical_admission'] = supplement_admission(
                [e.to_dict() for e in adapter.specs], task, Path.cwd())
    if options.get('_ledger') is not None:
        state = options['_ledger'].status()['state']
        mandate = state['versions'][state['active_version']]['mandate']
        if mandate['purpose'] == 'research':
            from .continuity.provider_binding import require_native_pool_account_storage
            parent_root = Path(root)
            require_native_pool_account_storage(
                parent_root, parent_root/'_accounts', options.get('account_cache'))

    error = None
    validated = set()
    automatic = None
    declared_processes = options.pop('account_processes', None)
    allowed = ACCOUNT_PROCESSES_ALLOWED if declared_processes is None else declared_processes
    if type(allowed) is not int or not 1 <= allowed <= ACCOUNT_PROCESSES_ALLOWED:
        raise EvidenceError('execution', 'campaign process count leaves the adopted account scope')
    if declared_processes is not None and options.get('account_workers') is not None and options['account_workers'].count > allowed:
        raise EvidenceError('execution', 'supplied account workers exceed the declared process count')
    try:
        from .continuity.provider_pool import _engineering_offline
        from .adapters.storage import event_streams
        # EP-8: an adapter from the public prepare gets account workers by default; each worker
        # prepares the same request, and the process count follows EP-5 (record section 8.6).
        if (allowed > 1 and options.get('account_workers') is None and options.get('execution_recovery_ref') is None
                and getattr(adapter, 'prepare_spec', None) is not None):
            automatic = AccountWorkers(allowed, adapter.prepare_spec, start=False)
            automatic.automatic = True
            options['account_workers'] = automatic
        # Event journals stay open for this campaign only; each event is flushed at once, and
        # newly saved accounts are verified and published in order in the background (EP-4).
        with _engineering_offline() if engineering_fixture else nullcontext(), event_streams(), \
                _verification_scope(options.get('execution_recovery_ref') is None) as verification:
            return _run_campaign(adapter, root, _validated=validated, _verification=verification, **options)
    except BaseException as exc:
        error = type(exc).__name__+': '+str(exc)
        raise
    finally:
        if automatic is not None:
            automatic.close()
        folder = Path(root)/adapter.lane
        if (folder/'plan.json').exists():
            frozen_plan = read_json(folder/'plan.json')
            rows = []
            for item in frozen_plan['experiments']:
                result_path = folder/'items'/item['item_id']/'result.json'
                result = read_json(result_path) if result_path.exists() else None
                valid = item['item_id'] in validated
                rows.append({'item_id': item['item_id'], 'status': 'completed' if valid else 'not_delivered',
                             'reason': None if valid else error or 'limit_or_incomplete',
                             'result_path': str(result_path) if valid else None})
            write_json(folder/'delivery-summary.json', {'planned': len(rows),
                'completed': sum(r['status'] == 'completed' for r in rows), 'items': rows})
            if error and options.get('_ledger') is not None:
                from .continuity.session import record_delivery, reference
                for row in rows:
                    item_root = folder/'items'/row['item_id']
                    if row['status'] == 'completed' or not (item_root/'workload.json').exists(): continue
                    workload = read_json(item_root/'workload.json')
                    if 'native_accounts' not in workload: continue
                    comparison_id = 'campaign:'+workload['plan_id']+':'+row['item_id']
                    failure = {'delivery_comparison_id': comparison_id, 'status':'blocked', 'reason':error,
                               'workload_ref':reference(item_root/'workload.json')}
                    name = 'failure-'+canonical_hash(failure)+'.json'
                    RunStore(item_root).freeze(name, failure)
                    record_delivery(options['_ledger'],item_id=comparison_id+':'+name,
                        comparison_id=comparison_id,classification=frozen_plan.get('feasibility',{}).get(row['item_id'],{}).get('classification','unknown'),
                        status='blocked',result_ref=reference(item_root/name))


@contextmanager
def _verification_scope(enabled):
    if not enabled:
        yield None
        return
    verification = _AccountVerification()
    completed = False
    try:
        yield verification
        completed = True
    finally:
        # Always let queued checks finish; their failure is raised unless another already is.
        verification.close(raise_errors=completed)


def _run_campaign(adapter,root,*,limit=None,reopening=None,account_cache=None,feasibility=None,_validated=None,comparison_protocol=None,_ledger=None,_historical_admission=None,execution_recovery_ref=None,account_workers=None,_verification=None,gate_receipt=None):
    if account_workers is not None and not isinstance(account_workers, AccountWorkers):
        raise EvidenceError('execution', 'account workers must be started by the caller before the campaign')
    if account_workers is not None and execution_recovery_ref is not None:
        raise EvidenceError('execution', 'account recovery keeps its original serial path')
    store=RunStore(Path(root)/adapter.lane)
    jobs=getattr(adapter,'account_jobs',None)
    if jobs is None:
        jobs=[('candidate','candidate',1.,1,False),('control','control',1.,1,False),('reverse','reverse',1.,1,False),
              ('candidate_cost','candidate',2.,1,False),('control_cost','control',2.,1,False),
              ('candidate_delay','candidate',1.,2,False),('control_delay','control',1.,2,False)]
        if adapter.is_fire:jobs += [('candidate_withdrawal','candidate',1.,1,True),('control_withdrawal','control',1.,1,True),('candidate_withdrawal_cost','candidate',2.,1,True),('control_withdrawal_cost','control',2.,1,True)]
    directions=getattr(adapter,'target_directions',{'candidate':1,'control':0,'reverse':-1})
    designs=[e.to_dict() for e in adapter.specs]
    if len({(e.decision_time,e.execution_time,e.timezone) for e in adapter.specs})!=1:
        raise EvidenceError('timing','one adapter campaign must use one declared decision/execution clock')
    plan={'lane':adapter.lane,'round_number':adapter.specs[0].round_number,'experiments':designs,
          'quota':validate_campaign(adapter.specs,minimum=1,maximum=max(25,len(adapter.specs))),'source_identities':adapter.sources,'code_files':code_identity(),
          'initial_cash':adapter.initial_cash,'statistical_plan':{'block_sessions':20,'bootstrap_draws':2000,'seed':731,'holm_family':len(designs),'historical_sample_reused':True},
          'roles':[j[0] for j in jobs]}
    # Skeleton 3b-1: the gate and evaluator follow the adapter's declared spec, frozen in the plan;
    # without a declaration the default applies and the plan keeps its earlier bytes.
    declared_spec=getattr(adapter,'evaluation_spec',None)
    evaluation_spec=campaign_spec(declared_spec)
    if declared_spec is not None:
        plan['evaluation_spec']=evaluation_spec
    # Skeleton 3b-3/3b-4: what a declared evaluator judges against, and a pooled gate's frozen batch
    # receipt (its reference and this campaign's cohort), are part of the campaign identity.
    if getattr(adapter,'evaluation_identity',None) is not None:
        if declared_spec is None:
            raise EvidenceError('design','evaluation inputs need their declared evaluation spec')
        plan['evaluation_inputs']=json_value(adapter.evaluation_identity)
    if hasattr(adapter, 'role_source_identities'):
        plan['role_source_identities'] = json_value(adapter.role_source_identities)
    pooled_gate = evaluation_spec['gate'].get('level') == 'pooled'
    if (gate_receipt is not None) != pooled_gate:
        raise EvidenceError('design','a pooled evidence gate and its batch receipt go together',
                            level=evaluation_spec['gate'].get('level'))
    if gate_receipt is not None:
        if set(gate_receipt) != {'ref','cohort'}:
            raise EvidenceError('design','gate receipt names its frozen reference and this cohort')
        plan['evidence_gate_receipt']=json_value(gate_receipt)
    if comparison_protocol is not None:
        if comparison_protocol != 'descriptive_comparison_v1':
            raise EvidenceError('design','unknown comparison protocol')
        plan['comparison_protocol'] = comparison_protocol
    if _historical_admission is not None:
        if _ledger is None or comparison_protocol != 'descriptive_comparison_v1':
            raise EvidenceError('design','supplement requires its central task and descriptive delivery contract')
        plan['historical_supplement'] = _historical_admission
    if _ledger is not None:
        from .continuity.campaign_delivery import contract_binding
        plan.update(account_jobs=jobs, target_directions=directions,
                    strategy_keys={e.item_id:key for e,key in zip(adapter.specs,adapter.keys)},
                    delivery_contract=contract_binding(_ledger, adapter))
    if feasibility is not None:
        from .adapters.admission import assess_feasibility
        plan['feasibility'] = {key: assess_feasibility(value) for key, value in feasibility.items()}
        if set(plan['feasibility']) != {e.item_id for e in adapter.specs} or any(
                c['decision'] != 'proceed_historical' for c in plan['feasibility'].values()):
            raise EvidenceError('research_feasibility', 'campaign needs ready inputs for every frozen item')
    if hasattr(adapter,'research_policy'):
        plan['research_policy']=adapter.research_policy
        plan['account_jobs']=jobs
        plan['target_directions']=directions
    if execution_recovery_ref is not None:
        if _ledger is None:
            raise EvidenceError('continuity', 'account execution recovery requires its original central task')
        plan['execution_recovery_ref'] = execution_recovery_ref
    if (store.root/'plan.json').exists():
        previous=read_json(store.root/'plan.json')
        if _ledger is not None:
            plan['delivery_contract'] = contract_binding(_ledger, adapter, frozen=previous)
        expected={k:v for k,v in previous.items() if k not in ['admission','reopening']}
        if json_value(plan)!=expected:
            raise EvidenceError('identity','resume differs from frozen campaign; historical versions require explicit replay',lane=adapter.lane)
        plan=previous
    else:
        plan['admission']=(_historical_admission if _historical_admission is not None else
                           admit_research(adapter.specs,adapter.sources,reopening,adapter=adapter))
        plan['reopening']=reopening
    recovery = None
    if execution_recovery_ref is not None:
        from .continuity.campaign_recovery import validate
        recovery = (execution_recovery_ref, json_value(plan), _ledger.workspace)
        validate(*recovery, state=_ledger.status()['state'])
    plan_id=store.freeze('plan.json',plan)
    if _ledger is not None:
        from .continuity.session import register_campaign, reference
        register_campaign(_ledger, plan_ref=reference(store.root/'plan.json'))
    cache=RunStore(Path(root)/'_accounts')
    results=[];start=time.perf_counter()
    computation_files=None
    for experiment,key in list(zip(adapter.specs,adapter.keys))[:limit]:
        item_start=time.perf_counter();item_dir=store.root/'items'/experiment.item_id
        item_dir.mkdir(parents=True,exist_ok=True)
        if (item_dir/'result.json').exists():
            existing=read_json(item_dir/'result.json')
            if existing.get('status')!='completed':
                raise EvidenceError('persistence','result exists without completed state',item=experiment.item_id)
            if existing['plan_id']!=plan_id:raise EvidenceError('identity','completed item plan mismatch')
            if set(existing.get('accounts',{}))!=set(plan['roles']):
                raise EvidenceError('persistence','completed item account roles missing',item=experiment.item_id)
            if plan.get('delivery_contract'):
                expected_base = {'base:'+role for role,target,*_ in plan['account_jobs'] if target == 'candidate'}
                if set(existing.get('base_accounts',{})) != expected_base:
                    raise EvidenceError('persistence','completed item actual Base roles missing',item=experiment.item_id)
            for name,ref in {**existing['accounts'], **existing.get('base_accounts',{})}.items():
                if canonical_hash(ref['identity'])!=ref['account_id']:
                    raise EvidenceError('identity','account identity and address disagree',role=name)
                tables,_ = cache.load_account(ref['account_id'],ref['identity'],required=True)
                manifest_path=cache.root/'accounts'/ref['account_id']/'manifest.json'
                if ref.get('manifest_sha256')!=file_hash(manifest_path):
                    raise EvidenceError('persistence','completed account manifest changed',item=experiment.item_id,role=name)
                if plan.get('delivery_contract'):
                    _validate_campaign_account(cache, ref, tables, plan['delivery_contract'])
            results.append(existing)
            for ref in existing['accounts'].values():
                store.event('account_result', account_id=ref['account_id'], new_accounts=0, reused_accounts=1,
                            cache_origin='verified_checkpoint')
            from .continuity.delivery import candidate_identity
            store.event('research_delivery', item_id=experiment.item_id, status='completed',
                        comparison_id=existing.get('delivery_comparison_id'),
                        candidate_id=candidate_identity(experiment.to_dict()) if existing.get('delivery_comparison_id') else None,
                        classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'))
            store.event('evidence_available', item_id=experiment.item_id, evidence_kind='returns',
                        evidence_path=str(item_dir/'result.json'))
            if _validated is not None: _validated.add(experiment.item_id)
            if _ledger is not None:
                from .continuity.session import record_delivery, reference
                record_delivery(_ledger, item_id=existing['delivery_comparison_id'],
                    comparison_id=existing['delivery_comparison_id'], classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'),
                    status='completed', result_ref=reference(item_dir/'result.json'))
            print(experiment.item_id,'verified checkpoint',flush=True);continue
        target_sets={}
        with store.timed('target_preflight',item=experiment.item_id):
            for name,direction in directions.items():
                target_sets[name]=adapter.targets(key,direction)
        c,details=target_sets['candidate']
        if plan.get('delivery_contract', {}).get('implementation_checks'):
            from .continuity.implementation import prepare_check
            from .continuity.campaign_delivery import verify_contract
            mandate = verify_contract(_ledger.status()['state'], plan)
            constraints = mandate['constraints']
            from .continuity.delivery import candidate_identity
            if candidate_identity(experiment.to_dict()) in mandate.get('historical_execution_scopes', {}):
                from .continuity.period_coverage import implementation_constraints
                from .continuity.session import load_session
                task, _, _ = load_session(_ledger)
                constraints = implementation_constraints(mandate, task, candidate_identity(experiment.to_dict()),
                    _ledger.workspace, experiment=experiment.to_dict())
            inactive = details.get('implementation', {}).get('signal_start', 'absent') is None
            if inactive:
                if comparison_protocol != 'descriptive_comparison_v1' or _historical_admission is None:
                    raise EvidenceError('implementation', 'inactive archived rule needs exact descriptive admission')
                # Only the verified finite carrier can supply full real Base/source evidence.
                for target_key, (target_frame, target_details) in target_sets.items():
                    if target_details.get('implementation', {}).get('signal_start', 'absent') is None:
                        evidence = adapter.historical_inactive_evidence(target_key, mandate)
                        target_details['_implementation_check'] = prepare_check(adapter, target_frame,
                            target_details, adapter.evaluation_sessions, constraints,
                            historical_admission=_historical_admission, historical_inactive_rule=evidence)
            else:
                details['_implementation_check'] = prepare_check(role_adapter(adapter, 'candidate'), c, details,
                    adapter.evaluation_sessions, constraints, historical_admission=_historical_admission)
        feasibility={name:role_adapter(adapter,name).preflight(t,d) for name,(t,d) in target_sets.items()}
        stateful = details.get('implementation', {}).get('version') == 3
        if stateful:
            from .continuity.session import load_session
            if _ledger is None or comparison_protocol != 'descriptive_comparison_v1':
                raise EvidenceError('implementation', 'stateful input replay needs a descriptive historical task')
            task, _, _ = load_session(_ledger)
            if task.get('scope') != 'historical_supplement':
                raise EvidenceError('implementation', 'stateful input replay cannot enter ordinary candidate research')
            # These are source observations. Calling them realized target
            # differences would confuse independent inputs with account state.
            interventions = 0
        gate_count, gate_check, _ = CAMPAIGN_GATES[evaluation_spec['gate']['rule']]
        if not stateful:
            interventions = gate_count(target_sets, details['decisions'], evaluation_spec['gate'])
        receipt = None
        if gate_receipt is not None:
            from .continuity.contracts import verify_ref
            receipt = read_json(verify_ref(gate_receipt['ref'], _ledger.workspace if _ledger is not None else Path.cwd()))
        gate_record = gate_check(interventions, comparison_protocol, item=experiment.item_id, rule=evaluation_spec['gate'],
                                 receipt=receipt, cohort=None if gate_receipt is None else gate_receipt['cohort'])
        # A receipt column is the lane's own; a campaign over providers without it records none.
        source_min = (int(details['receipt'].source_qualified.min()) if 'source_qualified' in details['receipt']
                      else None)
        write_json(item_dir/'admission.json',{'status':('descriptive_not_activated' if details.get('_implementation_check', {}).get('historical_inactive_rule') else 'passed'),'interventions':interventions,'source_identities':adapter.sources,'design_hash':experiment.design_hash,'source_min':source_min,'feasibility':feasibility,'return_observed':False,**({'original_rule_implementation_passed':False,'actual_rule_formations':0,'scientific_qualification':False} if details.get('_implementation_check', {}).get('historical_inactive_rule') else {}),**({'evidence_gate':gate_record} if gate_record is not None else {})})
        store.event('evidence_available', item_id=experiment.item_id, evidence_kind='targets',
                    evidence_path=str(item_dir/'admission.json'))
        accounts={};refs={}
        if computation_files is None:computation_files=computation_identity(adapter)
        from .adapters.research_efficiency import workload_rows
        def identify(target_key, cost, delay, withdrawal):
            targets, target_details = target_sets[target_key]
            identity = account_identity(role_adapter(adapter, target_key), targets, target_details, cost=cost, delay=delay,
                                        withdrawal=withdrawal, computation_files=computation_files)
            return identity, canonical_hash(identity)
        native_inventory = {role: {'identity': identity, 'account_id': account_id}
            for role,target_key,cost,delay,withdrawal in jobs
            for identity,account_id in [identify(target_key,cost,delay,withdrawal)]}
        current_inventory = native_inventory
        if recovery is not None:
            from .continuity.campaign_recovery import reuse
            native_inventory = reuse(execution_recovery_ref, plan, current_inventory, cache, _ledger.workspace)
        selected = {current_inventory[role]['account_id']: row for role,row in native_inventory.items()}
        def identify_selected(*args):
            identity, account_id = identify(*args)
            row = selected[account_id]
            return row['identity'], row['account_id']
        workload = workload_rows(adapter.lane, experiment.item_id, jobs, identify_selected)
        base_inventory = {}; base_work = {}; base_equivalences = {}; delivery_spec = None
        if _ledger is not None:
            from .continuity.campaign_delivery import prepare_base
            from .continuity.session import register_campaign_comparison, reference
            try:
                base_inventory, base_work, base_equivalences = prepare_base(_ledger, adapter, plan, experiment,
                    native_inventory, current_native_accounts=current_inventory)
            except Exception as exc:
                failure = {'item_id': experiment.item_id, 'plan_id': plan_id,
                           'reason': type(exc).__name__+': '+str(exc), 'status': 'Base comparison unavailable'}
                RunStore(item_dir).freeze('base-failure-'+canonical_hash(failure)+'.json', failure)
                raise
            workload.update(item_id=experiment.item_id, plan_id=plan_id,
                native_accounts=native_inventory, base_accounts=base_inventory, base_equivalences=base_equivalences,
                computation_files=computation_files, result_path=str((item_dir/'result.json').resolve()))
            if recovery is not None:
                workload['current_native_accounts'] = current_inventory
        RunStore(item_dir).freeze('workload.json', workload)
        if _ledger is not None:
            delivery_spec = register_campaign_comparison(_ledger, plan_ref=reference(store.root/'plan.json'),
                workload_ref=reference(item_dir/'workload.json'), account_root=cache.root)
        pooled = None
        if _ledger is not None:
            from .continuity.provider_binding import campaign_accounts
            from .continuity.session import load_session
            pool_state = _ledger.status()['state']
            task, _, _ = load_session(_ledger, state=pool_state, materialize_accounts=False)
            native_work = {role: {'adapter': adapter, 'targets': target_sets[target_key][0],
                'details': target_sets[target_key][1], 'identity': native_inventory[role]['identity']}
                for role,target_key,*_ in jobs}
            for role, row in base_inventory.items():
                if role in base_equivalences:
                    native_work[role] = native_work[base_equivalences[role]['native_role']]
                else:
                    native_work[role] = {**base_work[role]['prepared'], 'identity': row['identity']}
            pooled = campaign_accounts(task, _ledger.mandate(pool_state), _ledger.workspace,
                delivery_spec['comparison_id'], native_work, cache, item_dir, account_cache=account_cache)
        precomputed = {}
        if account_workers is not None and not (pooled is not None and getattr(account_workers, 'automatic', False)):
            if pooled is not None:
                raise EvidenceError('execution', 'a bound provider pool already schedules these accounts')
            pending, seen = [], set()
            for role,target_key,cost,delay,withdrawal in jobs:
                account_id = native_inventory[role]['account_id']
                if account_id in seen or (cache.root/'accounts'/account_id/'manifest.json').exists() or (
                        account_cache is not None and (Path(account_cache)/'accounts'/account_id).exists()):
                    continue
                seen.add(account_id)
                targets, target_details = target_sets[target_key]
                job = {'account_id': account_id, 'identity': native_inventory[role]['identity'],
                       'targets': targets, 'details': target_details,
                       'cost': cost, 'delay': delay, 'withdrawal': withdrawal}
                if getattr(adapter, 'role_adapters', None) is not None:
                    job['role'] = target_key  # workers prepare that role's own provider
                pending.append(job)
            if len(pending) > 1 and (processes := account_workers.plan(len(pending))) > 1:
                with store.timed('parallel_accounts', item=experiment.item_id, accounts=len(pending),
                                 processes=processes, plan=account_workers.plan_record):
                    precomputed = compute_accounts_parallel(getattr(adapter, 'role_adapters', None) or adapter,
                                                            pending, account_workers)
        for role,target_key,cost,delay,withdrawal in jobs:
            targets,target_details=target_sets[target_key]
            identity=native_inventory[role]['identity']
            account_id=native_inventory[role]['account_id']
            with store.timed('account',item=experiment.item_id,role=role,account_id=account_id) as counters:
                if pooled is not None:
                    accounts[role], refs[role] = pooled[0][role], pooled[1][role]
                else:
                    accounts[role],refs[role]=execute_account(role_adapter(adapter,target_key),cache,store,account_id,identity,targets,target_details,
                        cost=cost,delay=delay,withdrawal=withdrawal,shared_cache=account_cache,
                        precomputed=precomputed.pop(account_id, None), verification=_verification,
                        **({'execution_recovery':recovery} if recovery is not None else {}))
                if delivery_spec:
                    _validate_campaign_account(cache, refs[role], accounts[role], delivery_spec)
                counters.update(new_accounts=int(not refs[role]['reused']), reused_accounts=int(refs[role]['reused']))
            print(experiment.item_id,role,'readback' if refs[role]['reused'] else 'replayed',flush=True)
        base_refs = {}; base_daily = {}
        for role,row in base_inventory.items():
            if role in base_equivalences:
                alias = base_equivalences[role]['native_role']
                base_refs[role], base_daily[role] = refs[alias], accounts[alias]
            else:
                job = base_work[role]; p = job['prepared']
                if pooled is not None:
                    base_daily[role], base_refs[role] = pooled[0][role], pooled[1][role]
                else:
                    base_daily[role], base_refs[role] = execute_account(p['adapter'],cache,store,row['account_id'],row['identity'],
                        p['targets'],p['details'],cost=job['cost'],delay=job['delay'],withdrawal=job['withdrawal'],shared_cache=account_cache,
                        verification=_verification)
                _validate_campaign_account(cache, base_refs[role], base_daily[role], delivery_spec)
        if _verification is not None:
            _verification.wait()  # every saved account is verified and published before any comparison
        # A declared evaluator may need what the adapter froze (mandate, roles, qualification call).
        context = (adapter.evaluation_context(refs, cache.root) if hasattr(adapter, 'evaluation_context') else None)
        evaluation = CAMPAIGN_EVALUATORS[evaluation_spec['evaluator']]({
            'accounts': accounts, 'interventions': interventions, 'comparison_protocol': comparison_protocol,
            'implementation_check': details.get('_implementation_check', {}), 'stateful': stateful,
            'base_daily': base_daily if delivery_spec else None, 'fire': adapter.is_fire, 'context': context})
        if CAMPAIGN_RESULT_RESERVED & set(evaluation):
            raise EvidenceError('evaluation', 'evaluator returned a runner-owned result field',
                                fields=sorted(CAMPAIGN_RESULT_RESERVED & set(evaluation)))
        late = ('qualification', 'base_comparisons', 'household')
        result={'item_id':experiment.item_id,'plan_id':plan_id,'design':experiment.to_dict(),'interventions':interventions,'accounts':refs,
                **{name: value for name, value in evaluation.items() if name not in late},
                'status':'completed','deployment_allowed':False,'elapsed_seconds':time.perf_counter()-item_start}
        result['qualification'] = evaluation['qualification']
        if gate_record is not None:
            result['evidence_gate'] = gate_record
        if delivery_spec:
            result.update(delivery_comparison_id=delivery_spec['comparison_id'], base_accounts=base_refs,
                base_equivalences=base_equivalences, base_comparisons=evaluation['base_comparisons'])
        if 'household' in evaluation:
            result['household'] = evaluation['household']
        write_json(item_dir/'result.json',result)
        if delivery_spec:
            from .continuity.session import record_delivery, reference
            record_delivery(_ledger, item_id=delivery_spec['comparison_id'], comparison_id=delivery_spec['comparison_id'],
                classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'),
                status='completed', result_ref=reference(item_dir/'result.json'))
        write_json(item_dir/'delivery.json', {'planned_roles': plan['roles'], 'completed_roles': list(refs),
                                            'missing_roles': sorted(set(plan['roles'])-set(refs)),
                                            'unique_accounts': len({r['account_id'] for r in refs.values()})})
        store.event('research_delivery', item_id=experiment.item_id, status='completed',
                    comparison_id=delivery_spec['comparison_id'] if delivery_spec else None,
                    candidate_id=delivery_spec['candidate_id'] if delivery_spec else None,
                    classification=plan.get('feasibility', {}).get(experiment.item_id, {}).get('classification', 'unknown'))
        store.event('evidence_available', item_id=experiment.item_id, evidence_kind='returns', evidence_path=str(item_dir/'result.json'))
        results.append(result)
        if _validated is not None: _validated.add(experiment.item_id)
        write_json(store.root/'progress.json',{'requested':len(designs),'completed':len(results),'status':'incomplete','elapsed_seconds':time.perf_counter()-start})
        store.event('research_item_completed',item=experiment.item_id,elapsed_seconds=result['elapsed_seconds'])
        print(experiment.item_id,'research completed',flush=True)
    write_json(store.root/'results.json',results)
    write_json(store.root/'progress.json',{'requested':len(designs),'completed':len(results),'status':'completed' if len(results)==len(designs) else 'incomplete','elapsed_seconds':time.perf_counter()-start})
    return results


def _validate_campaign_account(store, ref, account, spec):
    from .continuity.contracts import require
    manifest = read_json(store.root/'accounts'/ref['account_id']/'manifest.json')
    require(set(spec['required_tables']) <= set(manifest['tables']) and
            ref['audit'].get('status') == 'passed', 'campaign native book or audit is incomplete')
    require(pd.DatetimeIndex(account['daily_equity'].trade_date).equals(pd.DatetimeIndex(spec['sessions'])),
            'campaign account does not cover its complete frozen calendar')
