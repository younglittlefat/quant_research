"""Small operational task wrapper around the existing lane ledger and archive.

This stores task identity and evidence references, not a second research state
machine. It cannot select a strategy or authorize a lane transition.
"""
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar
from copy import deepcopy
from functools import wraps
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import sys
import threading
import uuid

from .contracts import require, verify_ref
from .documents import collect_documents, git_documents
from ..adapters.storage import ResearchTiming, read_json, write_json, file_hash, timing_context
from ..adapters.central import read_evidence_operation
from .session_io import parallel_inventory
from ..adapters.research_efficiency import summarize, export, efficiency_alerts
from ..core.experiment import canonical_hash, EvidenceError


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def flow_identity():
    # Representative runtime binds the financial core, just like Source.
    # Qualified pipeline bytes remain pinned in the owner and golden receipt.
    from .financial_identity import financial_runtime
    return financial_runtime()


def verify_workspace_runtime(workspace):
    """Reject an accidental editable import from another source checkout.

    A source-less directory remains valid for engineering fixtures and isolated
    output. Frozen economic providers are checked separately by provider_call.
    """
    expected = Path(workspace).resolve()/'src'/'quant_research'
    actual = Path(__file__).resolve().parents[1]
    if expected.is_dir():
        require(expected == actual, 'research workspace imports another checkout; '
                'set PYTHONPATH to the workspace src directory and invoke python -m quant_research.cli',
                expected_source=str(expected), actual_source=str(actual))
    return {'workspace': str(Path(workspace).resolve()), 'source_root': str(actual)}


def history_view(state, previous=None):
    directions = [{'parent_mechanism': key, 'mechanism': d['mechanism'],
                   'status': d['status'], 'difference': d.get('difference'),
                   'convergence': d.get('convergence'), 'version': d.get('version')}
                  for key, d in state['directions'].items()]
    trials = [{'trial_id': key, 'parent_mechanism': t['direction_id'], 'status': t['status'],
               'stage': t.get('stage'), 'reflection': t.get('reflection'),
               'outcome_status': t.get('outcome', {}).get('status')}
              for key, t in state['trials'].items()]
    completed = None
    if previous is not None:
        require(previous['lane'] == state['lane'] and previous['status'] == 'completed',
                'history predecessor must be a completed task in this lane')
        # Both trial and native campaign deliveries live in this existing task.
        # Keep references, not another interpretation or copied result ledger.
        completed = {key:previous.get(key) for key in
                     ('run_id','round_number','goal','round_scope','closeout_ref','report_directory')}
        completed['comparisons'] = [{key:s.get(key) for key in
            ('comparison_id','kind','trial_id','item_id','name','candidate_id')}
            for s in previous.get('comparisons', [])]
        ids = {s['comparison_id'] for s in previous.get('comparisons', [])}
        trial_ids = {s.get('trial_id') for s in previous.get('comparisons', []) if s.get('trial_id')}
        completed['deliveries'] = [row for row in previous.get('deliveries', [])
            if row.get('comparison_id') in ids or (row.get('trial_id') and row['trial_id'] in trial_ids)]
        completed['scope'] = 'Read linked original reviews before selection. Past suggestions are not authorization; exposed results are not fresh candidates.'
    return {'lane': state['lane'], 'directions': directions, 'trials': trials,
            'previous_completed_task': completed,
            'legacy_decisions': state.get('legacy_decisions', []),
            'history_complete': state.get('history_complete', False),
            'history_note': state.get('history_note'),
            'scope': 'Projection of central records; missing legacy originals remain unknown. Exact candidate lookup is still required.'}


def _pointer(ledger, lane):
    return ledger.workspace/'artifacts'/'research-sessions'/('active-'+lane+'.json')


ACCOUNT_STORAGE = 'campaign_workload_accounts_v1'


_operation_workloads = ContextVar('session_operation_workloads', default=None)
_operation_materializations = ContextVar('session_operation_materializations', default=None)


@contextmanager
def readonly_session_reads():
    """One synchronous read boundary; callers end it before wait/archive/API."""
    owner = (os.getpid(), threading.get_ident())
    current = _operation_materializations.get()
    if current is not None and not current.get('closed'):
        require(current['owner'] == owner, 'session read operation changed owner')
        yield
        return
    verified, memo = {}, {'owner': owner, 'kind': 'readonly', 'values': {}, 'closed': False}
    workload_token = _operation_workloads.set(verified)
    materialization_token = _operation_materializations.set(memo)
    try:
        # Only immutable evidence uses this store. Its connection ends at this
        # read boundary, before the caller waits, archives, or invokes an API.
        from ..adapters.central import _evidence_read_store
        with read_evidence_operation():
            _evidence_read_store()
            yield
    finally:
        verified.clear(); memo['values'].clear(); memo['closed'] = True
        _operation_materializations.reset(materialization_token)
        _operation_workloads.reset(workload_token)


def _workload_operation(function):
    @wraps(function)
    def operation(*args, **kwargs):
        # Every PUBLIC mutation has its own verification lifetime. An outer
        # campaign/Snapshot context never lends this operation a workload cache.
        parent = _operation_materializations.get()
        if parent is not None:
            parent['values'].clear()
            if parent.get('kind') == 'readonly':
                parent['closed'] = True
                inherited = _operation_workloads.get()
                if inherited is not None:
                    inherited.clear()
        verified = {}
        token = _operation_workloads.set(verified)
        memo = {'owner': (os.getpid(), threading.get_ident()), 'kind': 'mutation', 'values': {}, 'closed': False}
        materialization_token = _operation_materializations.set(memo)
        try:
            return function(*args, **kwargs)
        finally:
            verified.clear(); memo['values'].clear(); memo['closed'] = True
            _operation_materializations.reset(materialization_token)
            _operation_workloads.reset(token)
    return operation


def _workload_signature(path):
    stat = path.stat()
    return (str(path), stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns,
            stat.st_dev, stat.st_ino)


def _workload_inventory(spec, workspace, *, _storage_only=False):
    ref = spec['workload_ref']
    requested = (Path(workspace)/ref['path']).resolve()
    key = (canonical_hash(ref), str(requested), spec['campaign_id'], spec['item_id'])
    verified = _operation_workloads.get()
    cached = verified.get(key) if verified is not None else None
    if cached is not None:
        require(requested.exists() == cached['local_exists'] and
                _workload_signature(cached['path']) == cached['signature'],
                'immutable workload changed during session operation')
        inventory = cached['inventory']
    else:
        local_exists = requested.exists()
        local_signature = _workload_signature(requested) if local_exists else None
        path = verify_ref(ref, workspace)
        if not local_exists:
            path = path.resolve()
        before = _workload_signature(path)
        require(not local_exists or local_signature == before,
                'immutable workload changed during initial verification')
        workload = read_json(path)
        require(_workload_signature(path) == before,
                'immutable workload changed during decoding')
        require(workload.get('plan_id') == spec['campaign_id'] and
                workload.get('item_id') == spec['item_id'], 'session account workload identity differs')
        native, bases = workload['native_accounts'], workload['base_accounts']
        require(not set(native).intersection(bases), 'session workload has overlapping account roles')
        accounts = {**native, **bases}
        require(all(canonical_hash(row['identity']) == row['account_id'] for row in accounts.values()),
                'session workload account identity differs')
        inventory = (accounts, canonical_hash(accounts),
                     {role: {'account_id': row['account_id']} for role, row in accounts.items()})
        if verified is not None:
            verified[key] = {'path':path, 'signature':before, 'local_exists':local_exists, 'inventory':inventory}
    if _storage_only:
        # Only stored_session_body uses this read-only comparison. Never return
        # borrowed accounts or ids from the operation's verified inventory.
        accounts, digest, ids = inventory
        if 'accounts_digest' in spec:
            require(spec['accounts'] == ids and spec['accounts_digest'] == digest,
                    'stored session account inventory differs')
        else:
            require(spec['accounts'] == accounts, 'session accounts differ from frozen workload')
        return digest, deepcopy(ids)
    # Materialization and dirty callers keep their original independent copy.
    return deepcopy(inventory) if verified is not None else inventory


def _workload_accounts(spec, workspace):
    return _workload_inventory(spec, workspace)[0]


def stored_session_body(body, workspace):
    """Opt-in storage factoring; the existing frozen workload owns account data.

    The CAS revision identifies this stored body. load_session returns the full
    comparison inventory for execution/review, using that same revision for CAS.
    Default and old sessions retain their exact body representation.
    """
    policy = body.get('account_inventory_storage')
    if policy is None:
        return body
    require(policy == ACCOUNT_STORAGE, 'unknown session account storage policy')
    require(body.get('scope') == 'historical_supplement',
            'account storage factoring currently requires a historical supplement')
    specs = []
    for spec in body.get('comparisons', []):
        if spec.get('kind') != 'campaign':
            require('accounts_digest' not in spec, 'non-campaign accounts cannot use workload storage')
            specs.append(spec)
            continue
        digest, ids = _workload_inventory(spec, workspace, _storage_only=True)
        specs.append({**spec, 'accounts': ids, 'accounts_digest': digest})
    return {**body, 'comparisons': specs}


def materialize_session_body(body, workspace):
    """Restore exact account inventories, verifying every frozen workload byte."""
    memo = _operation_materializations.get()
    if memo is None or memo.get('closed') or body.get('account_inventory_storage') != ACCOUNT_STORAGE:
        return _materialize_session_body_uncached(body, workspace)
    require(memo['owner'] == (os.getpid(), threading.get_ident()),
            'session materialization cannot cross threads or processes')
    key = (str(Path(workspace).resolve()), canonical_hash(body))
    cached = memo['values'].get(key)
    if cached is not None:
        for requested, entry in cached['workloads']:
            require(requested.exists() == entry['local_exists'] and
                    _workload_signature(entry['path']) == entry['signature'],
                    'immutable workload changed during session operation')
        return deepcopy(cached['body'])
    result = _materialize_session_body_uncached(body, workspace)
    verified = _operation_workloads.get()
    workloads = []
    for spec in body.get('comparisons', []):
        if spec.get('kind') == 'campaign':
            ref = spec['workload_ref']
            requested = (Path(workspace)/ref['path']).resolve()
            workload_key = (canonical_hash(ref), str(requested), spec['campaign_id'], spec['item_id'])
            workloads.append((requested, verified[workload_key]))
    memo['values'][key] = {'body': deepcopy(result), 'workloads': workloads}
    return result


def _materialize_session_body_uncached(body, workspace):
    """The original complete materialization; actual work is counted here."""
    with read_evidence_operation():
        policy = body.get('account_inventory_storage')
        if policy is None:
            require(not any('accounts_digest' in spec for spec in body.get('comparisons', [])),
                    'factored accounts lack a session storage policy')
            return body
        require(policy == ACCOUNT_STORAGE and body.get('scope') == 'historical_supplement',
                'unknown or inapplicable session account storage policy')
        from .session_io import parallel_inventory
        inventories = iter(parallel_inventory(
            [spec for spec in body.get('comparisons', []) if spec.get('kind') == 'campaign'],
            workspace, _workload_inventory, _operation_workloads))
        specs = []
        for spec in body.get('comparisons', []):
            if spec.get('kind') != 'campaign':
                require('accounts_digest' not in spec, 'non-campaign accounts cannot use workload storage')
                specs.append(spec)
                continue
            accounts, digest, ids = next(inventories)
            require(spec.get('accounts_digest') == digest and spec['accounts'] == ids,
                    'stored session account inventory differs')
            specs.append({**{k: v for k, v in spec.items() if k != 'accounts_digest'}, 'accounts': accounts})
        return {**body, 'comparisons': specs}


def _save(ledger, body, path, *, expected=None):
    stored = stored_session_body(body, ledger.workspace)
    if getattr(ledger, 'store', None):
        ref = body.get('history_ref')
        if ref:
            obj = ledger.store.stage_object(verify_ref(ref, ledger.workspace), ref['sha256'])
            ledger.store.register_objects([obj])
        revision = ledger.store.put('research_session', body['lane']+'/'+body['run_id'], stored, expected=expected)
    else:
        revision = canonical_hash(stored)
    # This mutable local projection is read as JSON; the central body/revision
    # and frozen evidence keep their existing representation and identity.
    write_json(path, {'record': stored, 'revision': revision}, compact=True)
    return revision


def load_session(ledger, path=None, *, state=None, materialize_accounts=True):
    """Read authoritative task state; clock-only callers need no account expansion.

    The default still verifies and expands every frozen workload. A metadata
    read authenticates the same central body and revision but does not certify
    account data, and must not be used to execute or verify a comparison.
    """
    verify_workspace_runtime(ledger.workspace)
    state = state if state is not None else ledger.status()['state']
    pointer_path = _pointer(ledger, state['lane'])
    pointer = read_json(pointer_path) if path is None and pointer_path.exists() else None
    require(path is not None or pointer is not None, 'Prepare the research task before registration: research task --lane LANE')
    path = Path(path or pointer['path'])
    local = read_json(path)
    if getattr(ledger, 'store', None):
        body, revision = ledger.store.get('research_session', local['record']['lane']+'/'+local['record']['run_id'])
    else:
        body, revision = local['record'], local['revision']
    require(canonical_hash(body) == revision, 'task context identity changed')
    require(body['lane'] == state['lane'], 'task belongs to another lane')
    if materialize_accounts:
        body = materialize_session_body(body, ledger.workspace)
    return body, path, revision


def factor_account_inventories(ledger, *, evidence_ref):
    """Explicit same-task storage migration after the execution owner is idle.

    No candidate, account, exposure, result, clock or completion contract is
    changed. Old central revisions and original workloads remain recoverable.
    """
    state = ledger.status()['state']
    require(not state['lease'] and
            not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values()),
            'cannot change task storage during lane execution')
    body, path, revision = load_session(ledger, state=state)
    require(body['scope'] == 'historical_supplement' and body['status'] == 'active',
            'task storage migration requires an active historical supplement')
    require(getattr(ledger, 'store', None), 'task storage migration requires central authority')
    verify_ref(evidence_ref, ledger.workspace)
    selected = {**body, 'account_inventory_storage': ACCOUNT_STORAGE}
    stored = stored_session_body(selected, ledger.workspace)
    require(materialize_session_body(stored, ledger.workspace) == selected,
            'task storage migration changed account data')
    refs = [evidence_ref, *[s['workload_ref'] for s in body.get('comparisons', []) if s.get('kind') == 'campaign']]
    archive = ledger.store.archive_evidence(refs, ledger.workspace)
    new_revision = _save(ledger, selected, path, expected=revision)
    readback, _, verified = load_session(ledger, path, state=state)
    require(readback == selected and verified == new_revision, 'task storage migration readback differs')
    return {'status': 'passed', 'run_id': body['run_id'], 'started_at': body['started_at'],
            'before_revision': revision, 'after_revision': new_revision,
            'account_inventory_storage': ACCOUNT_STORAGE, 'evidence_ref': evidence_ref,
            'archive': archive, 'comparisons': len(body.get('comparisons', [])),
            'semantic_body_sha256': canonical_hash(selected)}


def prepare_session(ledger, *, goal=None, run_id=None, scope='research', resume=False, round_scope=None,
                    linked_active_run_id=None, authorization_ref=None, provider_execution_ref=None,
                    provider_execution_repair_ref=None, provider_execution_cohort_ref=None,
                    provider_execution_model_ref=None, recover_start=False):
    startup = ResearchTiming.mark()
    runtime = verify_workspace_runtime(ledger.workspace)
    flow = flow_identity()  # Fail missing runtime classification before creating a task clock.
    require(not recover_start or (run_id and not resume and linked_active_run_id is None),
            'startup recovery needs the original explicit run id')
    state = ledger.status()['state']
    require(scope in ('research', 'historical_supplement', 'historical_diagnostic', 'engineering_fixture'), 'unknown task scope')
    require(round_scope is None or (isinstance(round_scope, str) and round_scope.strip()),
            'round scope must describe the question and end conditions')
    require(not state['lease'], 'another execution holds the lane; inspect handoff before task preparation')
    require(provider_execution_repair_ref is None or (resume and provider_execution_ref is not None),
            'provider repair requires an explicit same-task resume and repaired binding')
    require(provider_execution_cohort_ref is None or (resume and provider_execution_ref is not None
            and provider_execution_repair_ref is None), 'cohort transition needs one explicit same-task binding')
    require(provider_execution_model_ref is None or (resume and provider_execution_ref is not None
            and provider_execution_repair_ref is None and provider_execution_cohort_ref is None),
            'model transition needs one explicit same-task binding')
    if provider_execution_ref is not None:
        from .provider_binding import load_binding
        load_binding(provider_execution_ref, ledger.workspace, lane=state['lane'])
    linked = None
    if linked_active_run_id is not None or authorization_ref is not None:
        require(not resume and scope == 'historical_supplement' and linked_active_run_id and authorization_ref
                and goal and round_scope and run_id != linked_active_run_id,
                'a linked active task requires a separately authorized historical supplement')
        require(not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values()),
                'finish or recover pending trials before linking a historical supplement')
        verify_ref(authorization_ref, ledger.workspace)
        if getattr(ledger, 'store', None):
            original, original_revision = ledger.store.get('research_session', state['lane']+'/'+linked_active_run_id)
        else:
            original, _, original_revision = load_session(ledger, state=state, materialize_accounts=False)
        require(canonical_hash(original) == original_revision and original['lane'] == state['lane']
                and original['run_id'] == linked_active_run_id and original['scope'] == 'research'
                and original['status'] == 'active',
                'linked predecessor must be the exact active research task in this lane')
        linked = {'record': original, 'revision': original_revision}
    if resume:
        if run_id and getattr(ledger, 'store', None):
            restored, rev = ledger.store.get('research_session', state['lane']+'/'+run_id)
            path = ledger.workspace/'artifacts'/'research-sessions'/run_id/'session.json'
            require(restored['run_id'] == run_id and restored['lane'] == state['lane'], 'restored task differs')
            # Preserve original clock location, including a known gap if unavailable.
            write_json(path, {'record': restored, 'revision': rev}, compact=True)
            write_json(_pointer(ledger, state['lane']), {'path': str(path.resolve()), 'run_id': run_id})
        body, path, revision = load_session(ledger, state=state)
        require(body['status'] == 'active', 'completed task cannot restart its clock; prepare a new task')
        previous = None
        if body.get('previous_completed_run_id'):
            if getattr(ledger, 'store', None):
                previous, _ = ledger.store.get('research_session', state['lane']+'/'+body['previous_completed_run_id'])
            else:
                old_history = read_json(verify_ref(body['history_ref'], ledger.workspace))
        view = history_view(state, previous)
        if body.get('previous_completed_run_id') and not getattr(ledger, 'store', None):
            view['previous_completed_task'] = old_history.get('previous_completed_task')
        history_path = path.parent/('history-'+canonical_hash(view)+'.json')
        write_json(history_path, view)
        body['history_ref'] = reference(history_path)
        body['mandate_sha256'] = state['versions'][state['active_version']]['sha256']
        body.setdefault('origin_workspace', body.get('runtime_location', {}).get('workspace', str(ledger.workspace)))
        body['runtime_location'] = runtime
        if round_scope is not None:
            require(isinstance(round_scope, str) and round_scope.strip(), 'round scope must describe the question and end conditions')
            body['round_scope'] = round_scope
        if provider_execution_ref is not None:
            from .provider_binding import extend_binding, repair_binding, transition_cohort_binding
            previous_ref = body.get('provider_execution_ref')
            if provider_execution_model_ref is not None:
                from .model_transition import transition_models
                transitioned = transition_models(previous_ref, provider_execution_ref, body, state,
                                                  ledger.workspace, provider_execution_model_ref,
                                                  store=ledger.store)
                body.setdefault('provider_execution_model_transitions', []).append(transitioned)
            elif provider_execution_cohort_ref is not None:
                transitioned = transition_cohort_binding(previous_ref, provider_execution_ref, body, state,
                                                         ledger.workspace, provider_execution_cohort_ref)
                body.setdefault('provider_execution_cohort_transitions', []).append(transitioned)
            elif provider_execution_repair_ref is None:
                extend_binding(previous_ref, provider_execution_ref, body, state, ledger.workspace)
            else:
                repaired = repair_binding(previous_ref, provider_execution_ref, body, state,
                                          ledger.workspace, provider_execution_repair_ref)
                require(not any(r['previous_binding_ref'] == previous_ref for r in
                                body.get('provider_execution_repairs', [])),
                        'provider binding already has a repaired successor')
                body.setdefault('provider_execution_repairs', []).append(
                    {**repaired, 'repair_evidence_ref': provider_execution_repair_ref})
            if previous_ref is not None and previous_ref != provider_execution_ref:
                body.setdefault('provider_execution_history', []).append(previous_ref)
            body['provider_execution_ref'] = provider_execution_ref
        if body.get('round_key') and body.get('round_number') is None:
            body.update(ledger.reserve_round(body['round_key']))
        _save(ledger, body, path, expected=revision)
        return {**body, 'session_path': str(path), 'next_action': state.get('next_action')}
    pointer = _pointer(ledger, state['lane'])
    previous = None
    if pointer.exists():
        previous, _, _ = load_session(ledger)
        require(previous['status'] != 'active' or (linked and previous['run_id'] == linked_active_run_id),
                'unfinished task exists; use research continue')
        if previous['status'] == 'active':
            previous = None
    if scope == 'historical_diagnostic' and previous and previous['status'] == 'retired':
        previous = None
        if getattr(ledger, 'store', None):
            completed = ledger.store.latest_completed_session(state['lane'])
            previous = completed[0] if completed else None
    if scope in ('research','historical_supplement') and getattr(ledger, 'store', None):
        completed = ledger.store.latest_completed_session(state['lane'])
        previous = completed[0] if completed else None
    inherited = None
    inheritance = None
    if scope in ('research','historical_supplement') and ledger.mandate(state).get('reference_matrix_ref'):
        from .reference_delivery import inherit_completed
        inherited, inheritance = inherit_completed(previous, state, ledger.workspace,
                                                    store=getattr(ledger, 'store', None))
    run_id = run_id or ('research-'+uuid.uuid4().hex)
    require(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,100}', run_id)), 'invalid research task id')
    root = ledger.workspace/'artifacts'/'research-sessions'/run_id
    recovered_start = None
    if recover_start:
        require(root.is_dir() and {p.name for p in root.iterdir()} in
                ({'history.json', 'timing.jsonl'}, {'timing.jsonl'}),
                'startup recovery only accepts clock/history before session publication; otherwise continue')
        rows = [json.loads(line) for line in (root/'timing.jsonl').read_text(encoding='utf8').splitlines()]
        require(rows and rows[0].get('event') == 'task_started' and
                all(r.get('run_id') == run_id and r.get('lane') == state['lane'] for r in rows) and
                all(r.get('phase') == 'history_prepare' and r.get('event') in ('started', 'finished') for r in rows[1:]),
                'startup clock contains work beyond history preparation')
        if (root/'history.json').exists():
            require(read_json(root/'history.json') == history_view(state, previous),
                    'startup history changed; do not replace the original snapshot')
        else:
            require(rows[-1].get('event') == 'finished' and rows[-1].get('status') == 'failed'
                    and not any(r.get('event') == 'finished' and r.get('status') != 'failed' for r in rows),
                    'missing startup history without a recorded preparation failure')
        if getattr(ledger, 'store', None):
            try:
                ledger.store.get('research_session', state['lane']+'/'+run_id)
            except EvidenceError as exc:
                require(exc.layer == 'central_storage' and exc.reason ==
                        'central record not registered: research_session/'+state['lane']+'/'+run_id,
                        'central startup status could not be established')
            else:
                require(False, 'task already published centrally; use continue')
        recovered_start = rows[0]['at']
        require(datetime.fromisoformat(recovered_start).tzinfo is not None, 'startup clock lacks timezone')
    else:
        require(not root.exists(), 'task output already exists')
        root.mkdir(parents=True)
    linked_ref = None
    if linked:
        # This distinct user goal does not convert, complete, or restart the old
        # task. Preserve its exact contract, comparisons, clock and obligations.
        linked_path = root/'linked-active-research.json'
        write_json(linked_path, linked, compact=True)
        linked_ref = reference(linked_path)
        if getattr(ledger, 'store', None):
            ledger.store.archive_evidence([linked_ref, authorization_ref], ledger.workspace)
    timer = ResearchTiming(root/'timing.jsonl', run_id=run_id, lane=state['lane'])
    history_path = root/'history.json'
    if recovered_start is None:
        timer.start_task(started_at=startup[0])
    if recovered_start is None or not history_path.exists():
        with timer.stage('history_prepare'):
            view = history_view(state, previous)
            write_json(history_path, view)
    from .delivery import COMPLETION_CONTRACT, SUPPLEMENT_COMPLETION_CONTRACT
    if scope == 'historical_supplement':
        require(ledger.mandate(state).get('period_coverage_policy'), 'historical supplement requires period coverage mandate')
    body = {'schema': 2, 'run_id': run_id, 'lane': state['lane'], 'scope': scope,
            'status': 'active', 'goal': goal or ledger.mandate(state)['objective'],
            'mandate_sha256': state['versions'][state['active_version']]['sha256'],
            'started_at': recovered_start or datetime.now(timezone.utc).isoformat(), 'history_ref': reference(history_path),
            'flow_identity': flow, 'runtime_location': runtime, 'timing_path': str(timer.path.resolve()),
            'origin_workspace': str(ledger.workspace.resolve()),
            'round_scope': round_scope, 'document_baseline': git_documents(ledger.workspace),
            'report_directory': 'reports/'+run_id,
            'report_owner': 'task_primary_agent', 'reviews': [], 'deliveries': [], 'validation_ref': None,
            'completion_contract': (dict(COMPLETION_CONTRACT) if scope == 'research' else
                                    dict(SUPPLEMENT_COMPLETION_CONTRACT) if scope == 'historical_supplement' else None),
            'comparisons': [], 'campaigns': [],
            'previous_completed_run_id': previous['run_id'] if previous else None}
    if provider_execution_ref is not None:
        from .provider_binding import extend_binding
        extend_binding(None, provider_execution_ref, body, state, ledger.workspace)
        body['provider_execution_ref'] = provider_execution_ref
    if linked_ref:
        body['linked_active_research'] = {'run_id': linked_active_run_id, 'session_ref': linked_ref,
            'authorization_ref': authorization_ref, 'relation': 'distinct_authorized_historical_supplement'}
    if scope in ('research','historical_supplement') and ledger.mandate(state).get('period_coverage_policy'):
        body['period_coverage_policy'] = dict(ledger.mandate(state)['period_coverage_policy'])
    if scope == 'research' and (ledger.mandate(state)['purpose'] == 'research'
                               or ledger.mandate(state).get('efficiency_policy', {}).get('require_session')):
        body.update(round_key='task:'+run_id, round_number=None)
    if inheritance is not None:
        body['reference_inheritance'] = inheritance
    if inherited is not None:
        body['deliveries'].append(inherited)
        timer.event('research_delivery', **inherited, reference_matrix=True)
    path = root/'session.json'; revision = _save(ledger, body, path)
    write_json(pointer, {'path': str(path.resolve()), 'run_id': run_id})
    # Persist the task/pointer first: a failure between allocation and session
    # save can be recovered by continue, reusing the same central round key.
    if body.get('round_key'):
        body.update(ledger.reserve_round(body['round_key']))
        _save(ledger, body, path, expected=revision)
    from ..adapters.research_efficiency import previous_hotspot
    startup_timer = _operation_timer(body, path)
    with startup_timer.stage('task_startup', observed_start=startup):
        prior = previous_hotspot(previous, body['lane'], ledger.workspace)
        if prior:
            startup_timer.event('performance_followup', prior=prior)
    return {**body, 'performance_followup': prior, 'session_path': str(path.resolve()), 'next_action': state.get('next_action'),
            'lane_mode': state['mode'], 'pending_trials': [k for k,t in state['trials'].items() if t['status'] in ('planned','retryable','running')]}


@contextmanager
def session_scope(ledger):
    body, path, _ = load_session(ledger, materialize_accounts=False)
    with _session_timing_scope(body, path) as timer:
        yield timer


@contextmanager
def _session_timing_scope(body, path):
    """Use an already authenticated task read within this operation only."""
    require(body['status'] == 'active', 'task already completed')
    timer = ResearchTiming(body['timing_path'], run_id=body['run_id'], lane=body['lane'],
                           root_run_id=body['run_id'], root_lane=body['lane'], session_path=str(path))
    previous = os.environ.get('QR_RESEARCH_CONTEXT')
    os.environ['QR_RESEARCH_CONTEXT'] = json.dumps(timer.context)
    try:
        with timer.activate():
            yield timer
    finally:
        if previous is None: os.environ.pop('QR_RESEARCH_CONTEXT', None)
        else: os.environ['QR_RESEARCH_CONTEXT'] = previous


def stage_session(ledger, *, phase=None, span_id=None, status='completed'):
    with session_scope(ledger) as timer:
        if span_id:
            timer.finish_stage(span_id, status=status)
            body, path, _ = load_session(ledger, materialize_accounts=False)
            return {'finished': span_id, 'alerts': efficiency_alerts(summarize(task_logs(body, path)))}
        require(phase, 'stage name required')
        return {'span_id': timer.start_stage(phase)}


def task_logs(body, path, *, refresh_orders=False):
    from ..adapters.order_timing import job_logs
    paths = {body['timing_path']}
    paths.update(job_logs(Path(path).parent, body['run_id'], body.get('lane'), refresh=refresh_orders))
    links = Path(path).parent/'timing-links.jsonl'
    if links.exists():
        paths.add(str(links))  # Preserve incomplete mapping records in observation QA.
        try: lines = links.read_text(encoding='utf-8').splitlines()
        except OSError: lines = []
        for line in lines:
            try: row = json.loads(line)
            except json.JSONDecodeError: continue
            if row.get('run_id') == body['run_id']: paths.add(row['path'])
    return sorted(paths)


def _require_selection_history(ledger, state, payload):
    selection = payload.get('selection_card', payload)
    require(selection.get('classification') in ('new','inherited','variant','reopening','duplicate','unknown'), 'mechanism classification required')
    refs = selection.get('history_refs') or payload.get('feasibility', {}).get('history_refs')
    require(refs, 'exact history evidence required before proposing a mechanism')
    for ref in refs: verify_ref(ref, ledger.workspace)
    if selection['classification'] == 'reopening':
        reopen = payload.get('reopening', selection.get('reopening', {}))
        require(reopen.get('parent_mechanism') in state['directions'] and reopen.get('evidence_refs') and reopen.get('reason'), 'reopening needs an existing parent and new evidence')
        for ref in reopen['evidence_refs']: verify_ref(ref, ledger.workspace)


def require_session(ledger, state, *, payload=None, batch=False, publication=False,
                    materialize_accounts=True, order_plan=None):
    mandate = ledger.mandate(state)
    if mandate['purpose'] != 'research' and not mandate.get('efficiency_policy', {}).get('require_session'):
        return None
    if not materialize_accounts:
        memo = _operation_materializations.get()
        require(memo is not None and memo['kind'] == 'readonly' and not memo['closed']
                and payload is None and (not batch or publication),
                'compact session checks require a readonly publication boundary')
    body, path, _ = load_session(ledger, state=state, materialize_accounts=materialize_accounts)
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement'), 'active research task required for economic registration')
    require(body['mandate_sha256'] == state['versions'][state['active_version']]['sha256'], 'task contract changed; research continue refreshes context')
    if body.get('period_coverage_policy') and batch and not publication:
        require(body.get('period_plan_ref'), 'freeze the complete period plan before targets or returns')
    if body.get('period_scope_ref') and batch and not publication:
        from .period_coverage import scope_admission
        from .delivery import candidate_identity
        designs = [payload['experiment']] if payload and payload.get('experiment') else []
        lease = state.get('lease')
        if lease and state['trials'][lease['trial_id']].get('experiment'):
            designs.append(state['trials'][lease['trial_id']]['experiment'])
        scope_admission([candidate_identity(e) for e in designs], body, ledger.workspace)
    require(body.get('round_scope'), 'record the round question and end conditions with research continue --input before registration')
    if body.get('round_key'):
        require(body.get('round_number') is not None
                and state['rounds'].get(body['round_key']) == body['round_number'],
                'research task round allocation missing or changed; continue the task')
    verify_ref(body['history_ref'], ledger.workspace)
    from .batch_policy import flow_summary_required
    if not publication and flow_summary_required(body['lane'], body['run_id']):
        summary = summarize(task_logs(body, path))
        alerts = efficiency_alerts(summary)
        streak = []
        for trial in sorted(state['trials'].values(), key=lambda t:t.get('planned_at','')):
            if trial.get('planned_at','') < body['started_at']: continue
            if trial.get('stage') != 'source_check':
                streak = []
            elif trial['status'] in ('completed','blocked','abandoned'):
                streak.append(trial['trial_id'])
                if len(streak) == 3:
                    alerts.append({'reason': 'three_source_steps_without_economic_trial', 'trials': streak})
                    streak = []
        for alert in alerts:
            key = canonical_hash(alert)
            reviewed = any(r['trigger'] == key for r in body['reviews'])
            if not reviewed:
                from .batch_policy import record_flow
                require(record_flow('efficiency_checkpoint', trigger=key, alert=alert),
                        'efficiency checkpoint requires a recorded review', trigger=key, alert=alert)
    if batch:
        require(body.get('validation_ref'), 'representative delivery validation required before batch')
        validate_representative(body['validation_ref'], ledger.workspace)
        if not publication:
            from .provider_binding import require_binding
            require_binding(body, mandate, ledger.workspace, dispatch=True, order_plan=order_plan)
    if payload is not None:
        _require_selection_history(ledger, state, payload)
    return body


REPRESENTATIVE_STEPS = ('prepare', 'replay', 'audit', 'comparison', 'report', 'archive', 'readback')


def guard_campaign(adapter, feasibility):
    """Shared standard adapters cannot bypass task/history/representative gates."""
    from .central_ledger import MySQLResearchLedger
    from ..adapters.admission import assess_feasibility
    ledger = MySQLResearchLedger(adapter.lane, workspace=Path.cwd())
    from .order_service import reject_legacy_dispatch
    reject_legacy_dispatch(ledger)
    state = ledger.status()['state']
    ledger._preflight(state)
    body = require_session(ledger, state, batch=True)
    require(body is not None and timing_context().get('root_run_id') == body['run_id'],
            'campaign must run inside its prepared task context')
    validate_representative(body['validation_ref'], ledger.workspace, adapter=adapter)
    if body.get('round_key'):
        require(all(e.round_number == body['round_number'] for e in adapter.specs),
                'campaign round must match research task', expected=body['round_number'])
    require(feasibility and set(feasibility) == {e.item_id for e in adapter.specs}, 'every campaign item needs exact history and readiness evidence')
    for card in feasibility.values():
        # This operation already checked the full task, inventory and alerts.
        # Each item still verifies its own history and reopening evidence.
        _require_selection_history(ledger, state, card)
        if body['scope'] == 'historical_supplement':
            require(card.get('classification') in ('inherited','duplicate'), 'supplement replays original definitions only')
        else:
            require(card.get('classification') not in ('duplicate','unknown'), 'unresolved novelty cannot enter a new campaign')
        require(assess_feasibility(card, workspace=ledger.workspace)['decision'] == 'proceed_historical', 'campaign inputs not ready')
    if body['scope'] == 'historical_supplement':
        from .period_coverage import supplement_admission
        supplement_admission([e.to_dict() for e in adapter.specs], body, ledger.workspace)
    return body


def validate_representative(ref, workspace, *, adapter=None):
    receipt = read_json(verify_ref(ref, workspace))
    require(receipt.get('flow_identity') == flow_identity(), 'representative validation is stale for this implementation')
    if adapter is not None:
        require(receipt.get('adapter_engine') == type(adapter).__name__ and receipt.get('initial_cash') == adapter.initial_cash,
                'representative trading model or capital differs')
    require(set(receipt.get('steps', {})) == set(REPRESENTATIVE_STEPS), 'representative delivery steps incomplete')
    for step in receipt['steps'].values():
        require(step.get('status') == 'passed' and step.get('evidence_refs'), 'representative step did not pass')
        for item in step['evidence_refs']: verify_ref(item, workspace)
    require(receipt.get('account_refs'), 'representative has no verified account')
    from ..adapters.storage import RunStore
    for row in receipt['account_refs']:
        store = RunStore(Path(row['root']))
        tables, manifest = store.load_account(row['account_id'], row['identity'], required=True)
        require(file_hash(store.root/'accounts'/row['account_id']/'manifest.json') == row.get('manifest_sha256'), 'representative manifest identity differs')
        require(manifest['audit'].get('status') == 'passed', 'representative account audit failed')
    return receipt


def record_validation(ledger, ref):
    mark = ResearchTiming.mark()
    body, path, revision = load_session(ledger)
    with _operation_timer(body, path).stage('representative_register', observed_start=mark):
        receipt = validate_representative(ref, ledger.workspace)
        if getattr(ledger, 'store', None):
            ledger.store.archive_evidence([ref, *[item for step in receipt['steps'].values()
                                                for item in step['evidence_refs']]], ledger.workspace)
        body['validation_ref'] = ref
        _save(ledger, body, path, expected=revision)
        return ref


def record_review(ledger, *, trigger, reason, gap, alternative):
    require(all(isinstance(v, str) and v.strip() for v in (trigger,reason,gap,alternative)), 'review needs reason, gap and alternative')
    body, path, revision = load_session(ledger)
    if not any(row['trigger'] == trigger for row in body['reviews']):
        body['reviews'].append({'trigger': trigger, 'reason': reason, 'gap': gap, 'alternative': alternative})
        _save(ledger, body, path, expected=revision)
    return {'reviewed': trigger}


def register_comparison(ledger, *, trial_id, account_root, accounts, candidate_role='candidate'):
    """Bind the real account inventory before execution, including interrupted work."""
    from .delivery import comparison_spec
    state = ledger.status()['state']
    body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement'), 'active research task required')
    require(not body.get('period_coverage_policy') or body.get('period_plan_ref'),
            'freeze period plan before registering economic accounts')
    trial = state['trials'][trial_id]
    require(body['scope'] == 'historical_supplement' or trial.get('planned_at', '') >= body['started_at'], 'old trial cannot fill a new round quota')
    spec = comparison_spec(state, trial_id, account_root, accounts, candidate_role)
    from .delivery import validate_implementation_inventory
    validate_implementation_inventory(spec, body, state, ledger.workspace)
    attempts = [s for s in body.get('comparisons', []) if s.get('trial_id') == trial_id]
    old = next((s for s in attempts if s['account_root'] == spec['account_root']), None)
    require(old is None or old == spec, 'comparison inventory changed; preserve the frozen attempt')
    if old is None:
        from .period_coverage import scope_admission
        scope_admission([spec['candidate_id']], body, ledger.workspace)
        if attempts:
            lease = state.get('lease')
            require(lease and lease['trial_id'] == trial_id and trial['status'] == 'running' and
                    len(trial['attempts']) > len(attempts), 'new account root requires a new fenced trial attempt')
            require(all(s['accounts'] == accounts and s['candidate_role'] == candidate_role for s in attempts),
                    'retry changed frozen account inventory')
        root = Path(account_root)
        require(body['scope'] == 'historical_supplement' or
                not any((root/'accounts'/r['account_id']/'manifest.json').exists()
                        for r in accounts.values()), 'register comparison before creating its accounts')
        from .provider_binding import start_delivery
        start_delivery(body, ledger.mandate(state), ledger.workspace, spec)
        body.setdefault('comparisons', []).append(spec)
        _save(ledger, body, path, expected=revision)
    return spec


@_workload_operation
def register_campaign(ledger, *, plan_ref, trial_ids=None):
    state = ledger.status()['state']
    body, path, revision = load_session(ledger, state=state)
    row, added = _register_plan(ledger, state, body, plan_ref, trial_ids)
    if added:
        _save(ledger, body, path, expected=revision)
    return row


def _register_plan(ledger, state, body, plan_ref, trial_ids=None):
    plan = read_json(verify_ref(plan_ref, ledger.workspace))
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement'), 'active research task required')
    require(not body.get('period_coverage_policy') or body.get('period_plan_ref'),
            'freeze period plan before registering economic campaign')
    require(plan['lane'] == body['lane'] and plan.get('experiments'), 'campaign belongs to another lane')
    if body['scope'] == 'historical_supplement':
        from .period_coverage import supplement_admission
        require(plan.get('historical_supplement') == supplement_admission(plan['experiments'], body, ledger.workspace),
                'campaign does not bind the original supplemental definitions')
    if body.get('round_key'):
        require(body.get('round_number') is not None
                and state['rounds'].get(body['round_key']) == body['round_number']
                and plan.get('round_number') == body['round_number']
                and all(e['round_number'] == body['round_number'] for e in plan['experiments']),
                'campaign round must match research task', expected=body['round_number'])
    row = {'plan_ref': plan_ref, 'trial_ids': trial_ids or {}}
    old = next((r for r in body.get('campaigns', []) if r['plan_ref']['sha256'] == plan_ref['sha256']), None)
    require(old is None or old == row, 'campaign registration changed')
    if old is None:
        if plan.get('delivery_contract'):
            from .campaign_delivery import verify_contract
            verify_contract(state, plan)
            require(body['scope'] == 'historical_supplement' or
                    not list((Path(plan_ref['path']).parent/'items').glob('*/workload.json')),
                    'register native campaign before its first account workload')
        if getattr(ledger, 'store', None):
            obj = ledger.store.stage_object(verify_ref(plan_ref, ledger.workspace), plan_ref['sha256'])
            ledger.store.register_objects([obj])
        body.setdefault('campaigns', []).append(row)
    return row, old is None


@_workload_operation
def register_campaign_comparison(ledger, *, plan_ref, workload_ref, account_root):
    from .provider_binding import start_delivery
    state = ledger.status()['state']
    body, path, revision = load_session(ledger, state=state)
    spec, added = _register_comparison(ledger, state, body, plan_ref, workload_ref, account_root)
    if added:
        start_delivery(body, ledger.mandate(state), ledger.workspace, spec)
        body.setdefault('comparisons', []).append(spec)
        _save(ledger, body, path, expected=revision)
    return spec


def _register_comparison(ledger, state, body, plan_ref, workload_ref, account_root):
    from .campaign_delivery import comparison_spec
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement'), 'active research task required')
    require(any(row['plan_ref'] == plan_ref for row in body.get('campaigns', [])), 'campaign plan is not registered')
    spec = comparison_spec(state, plan_ref, workload_ref, account_root, ledger.workspace)
    if spec.get('recovery_of'):
        parent = next((row for row in body.get('comparisons', [])
                       if row['comparison_id'] == spec['recovery_of']), None)
        require(parent is not None and not parent.get('recovery_of') and all(
            spec[key] == parent[key] for key in ('candidate_id','formula_key','provider_id','window',
                'sessions','required_tables','initial_cash','pairs','candidate_accounts','base_role')),
            'execution recovery must continue the original comparison in this task')
    from .delivery import validate_implementation_inventory
    validate_implementation_inventory(spec, body, state, ledger.workspace)
    old = next((row for row in body.get('comparisons', []) if row.get('comparison_id') == spec['comparison_id']), None)
    require(old is None or old == spec, 'native campaign workload changed')
    if old is None:
        require(body['scope'] == 'historical_supplement' or not Path(spec['result_path']).exists(), 'old campaign result cannot fill a new round quota')
        from .period_coverage import scope_admission
        scope_admission([spec['candidate_id']], body, ledger.workspace)
        if getattr(ledger, 'store', None):
            obj = ledger.store.stage_object(verify_ref(workload_ref, ledger.workspace), workload_ref['sha256'])
            ledger.store.register_objects([obj])
    return spec, old is None


@_workload_operation
def register_campaign_batch(ledger, campaigns):
    """Register ordered (plan, workloads) groups under a single task revision."""
    from .provider_binding import start_delivery
    status = ledger.status()
    state = status['state']
    body, path, revision = load_session(ledger, state=state)
    specs, refs, fresh = [], [], []
    mandate = ledger.mandate(state)
    changed = False
    for plan, workloads in campaigns:
        _, added = _register_plan(ledger, state, body, plan)
        changed |= added
        refs.append(plan)
        for workload, account_root in workloads:
            spec, added = _register_comparison(ledger, state, body, plan, workload, account_root)
            if added:
                require(not body.get("provider_execution_ref") or "formed_service_study" in spec,
                        "reserve external provider jobs through their individual registrations")
                start_delivery(body, mandate, ledger.workspace, spec)
                fresh.append(spec)
                body.setdefault('comparisons', []).append(spec)
            refs.append(workload)
            specs.append(spec)
            changed |= added
    if changed:
        for ref in refs:
            verify_ref(ref, ledger.workspace)
        require(body["scope"] == "historical_supplement" or all(not Path(s["result_path"]).exists() for s in fresh),
                "campaign result predates registration")
        require(ledger.status()['sha256'] == status['sha256'], 'lane changed during campaign registration')
        _save(ledger, body, path, expected=revision)
    return specs


@_workload_operation
def register_signed_campaign_batch(ledger, *, plan_refs=None, workloads=None):
    """Commit one complete planning phase. All plans must be durable before any workload."""
    from .provider_binding import _carried_comparison, _signed_service_scope, _signed_service_spec
    entries = plan_refs if workloads is None else workloads
    require((plan_refs is None) != (workloads is None) and isinstance(entries, (list, tuple)) and entries,
            'expected one finite, nonempty signed campaign registration phase')
    status = ledger.status()
    state = status['state']
    body, path, revision = load_session(ledger, state=state)
    mandate = ledger.mandate(state)
    require(body['status'] == 'active' and body['scope'] == 'research' and
            body['lane'] == mandate['lane'] == 'trend_following' and
            mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1',
            'batch registration requires active signed trend research')
    changed = False
    specs = []
    new_plans = []
    if plan_refs:
        for ref in plan_refs:
            _, added = _register_plan(ledger, state, body, ref)
            if added:
                new_plans.append(ref)
            changed |= added
    else:
        _, plans, runtime, definition = _signed_service_scope(body, mandate, ledger.workspace)
        for plan_ref, workload_ref, account_root in workloads:
            spec, added = _register_comparison(ledger, state, body, plan_ref, workload_ref, account_root)
            if added:
                require(not _carried_comparison(body, spec['comparison_id']), 'completed carry cannot open another delivery')
                _signed_service_spec(spec, mandate, ledger.workspace, plans, runtime, definition)
                body.setdefault('comparisons', []).append(spec)
            conditions = {key: value['identity'] for key, value in spec['accounts'].items()}
            if any(conditions[a].get('execution_sources') != conditions[b].get('execution_sources')
                   for a, b in spec['pairs'].values()):
                from .trend_single_etf_contract import execution_sources
                require(execution_sources(spec, conditions, ledger.workspace) is not None,
                        'trend_mixed_sources_lack_frozen_proof')
            specs.append(spec)
            changed |= added
    if changed:
        # Immutable objects may have been staged. They acquire authority only
        # through this revision CAS, after a fresh check of the lane head.
        for ref in plan_refs or [ref for plan, work, _ in workloads for ref in (plan, work)]:
            verify_ref(ref, ledger.workspace)
        for ref in new_plans:
            require(not any((Path(ref['path']).parent / 'items').glob('*/workload.json')),
                    'register native campaign before its first account workload')
        if specs:
            _signed_service_scope(body, mandate, ledger.workspace)
            require(all(not Path(spec['result_path']).exists() for spec in specs),
                    'signed service result predates campaign registration')
        require(ledger.status()['sha256'] == status['sha256'], 'lane changed during signed registration')
        _save(ledger, body, path, expected=revision)
    return specs


def register_signed_service_repair(ledger, *, transport_ref, original_runs_ref, reason):
    """Bind admitted retry-service plans to the original active comparisons."""
    from .provider_binding import _signed_read, _signed_service_scope
    from .signed_service_repair import validate_registration
    status = ledger.status()
    state = status['state']
    body, path, revision = load_session(ledger, state=state)
    require(getattr(ledger, 'store', None) is not None
            and body['status'] == 'active' and body['scope'] == 'research'
            and body['lane'] == 'trend_following'
            and body['mandate_sha256'] == state['versions'][state['active_version']]['sha256']
            and isinstance(reason, str) and reason.strip(),
            'Rust trend repair requires the active original research task')
    proposed = {'transport_ref': transport_ref, 'original_runs_ref': original_runs_ref, 'reason': reason}
    previous = body.get('signed_service_repair')
    if previous is not None:
        require(all(previous[name] == value for name, value in proposed.items()),
                'Rust trend repair is already bound to another successor')
        return previous
    mandate = ledger.mandate(state)
    original = _signed_service_scope(body, mandate, ledger.workspace)
    require(not state.get('lease') and not state.get('pending') and not body.get('pending'),
            'resolve lane execution before binding the Rust trend repair')
    failures, admission_refs = validate_registration(body, ledger.workspace, proposed, original)
    successor = _signed_read(transport_ref, ledger.workspace)
    refs = [transport_ref, original_runs_ref, *successor['plan_refs'].values(), *admission_refs]
    ledger.store.archive_evidence(refs, ledger.workspace)
    require(ledger.status()['sha256'] == status['sha256'], 'lane changed during Rust trend repair registration')
    row = {**proposed, 'original_failures': failures, 'admission_refs': admission_refs}
    body['signed_service_repair'] = row
    _save(ledger, body, path, expected=revision)
    return row


def link_campaign_repair(ledger, *, old_plan_ref, new_plan_ref, failure_ref, reason,
                         original_batch_ref=None, signed_service_ref=None):
    """Link a failed, wholly unexecuted campaign to its unchanged replacement."""
    from .campaign_delivery import unexecuted_campaign_files, validate_repair
    from ..adapters.storage import RunStore
    state = ledger.status()['state']; body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement') and reason
            and not (original_batch_ref and signed_service_ref),
            'campaign repair needs an active research task and explanation')
    links = body.get('campaign_repairs', [])
    old = next((r for r in links if r['old_plan_ref'] == old_plan_ref), None)
    if old:
        require(old['new_plan_ref'] == new_plan_ref and old['failure_ref'] == failure_ref and old['reason'] == reason,
                'campaign repair already has a different successor or evidence')
        old_proof = read_json(verify_ref(old['unexecuted_ref'], ledger.workspace))
        require(old_proof.get('original_batch_ref') == original_batch_ref and
                old_proof.get('signed_service_ref') == signed_service_ref,
                'campaign repair changed its original execution route')
        validate_repair(old, body, state, ledger.workspace)
        return old
    edges = {r['old_plan_ref']['sha256']: r['new_plan_ref']['sha256'] for r in links}
    cursor = new_plan_ref['sha256']; seen = {old_plan_ref['sha256']}
    while True:
        require(cursor not in seen, 'campaign repair cycle is forbidden')
        seen.add(cursor)
        if cursor not in edges: break
        cursor = edges[cursor]
    signed_scope = None
    if signed_service_ref is not None:
        from .campaign_delivery import _signed_service_repair_scope
        signed_scope = _signed_service_repair_scope(signed_service_ref, old_plan_ref, new_plan_ref,
                                                    body, ledger.workspace)
    root = signed_scope['root'] if signed_scope is not None else Path(old_plan_ref['path']).resolve().parent.parent
    proof = {'schema': 1, 'root': str(root), 'files': unexecuted_campaign_files(
        root, original_batch_ref=original_batch_ref, workspace=ledger.workspace,
        signed_service_scope=signed_scope)}
    if original_batch_ref is not None:
        proof['original_batch_ref'] = original_batch_ref
    if signed_service_ref is not None:
        proof['signed_service_ref'] = signed_service_ref
    proof_path = path.parent/'campaign-repairs'/(canonical_hash(proof)+'.json')
    RunStore(proof_path.parent).freeze(proof_path.name, proof)
    row = {'old_plan_ref': old_plan_ref, 'new_plan_ref': new_plan_ref, 'failure_ref': failure_ref,
           'unexecuted_ref': reference(proof_path), 'reason': reason}
    _, _, refs = validate_repair(row, body, state, ledger.workspace)
    if getattr(ledger, 'store', None):
        objects = [ledger.store.stage_object(verify_ref(ref, ledger.workspace), ref['sha256']) for ref in refs]
        ledger.store.register_objects(objects)
        ledger.store.resolve_many(ref['sha256'] for ref in refs)
    body.setdefault('campaign_repairs', []).append(row)
    _save(ledger, body, path, expected=revision)
    return row


def replace_campaign_items(ledger, *, old_plan_ref, new_plan_ref, item_ids, reason_ref, reason):
    """Associate unstarted items with replacement workloads without deleting plans."""
    from .campaign_delivery import unexecuted_item_files, validate_item_replacement
    from ..adapters.storage import RunStore
    state = ledger.status()['state']; body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body['scope'] in ('research','historical_supplement') and isinstance(reason, str) and reason.strip(),
            'item replacement needs an active research task and explanation')
    require(isinstance(item_ids, list) and item_ids and all(isinstance(item, str) for item in item_ids) and
            len(set(item_ids)) == len(item_ids), 'item replacement needs distinct named items')
    row = {'old_plan_ref': old_plan_ref, 'new_plan_ref': new_plan_ref, 'item_ids': sorted(item_ids),
           'reason_ref': reason_ref, 'reason': reason}
    for previous in body.get('campaign_item_replacements', []):
        if previous['old_plan_ref'] == old_plan_ref and set(previous['item_ids']).intersection(item_ids):
            require({k:v for k,v in previous.items() if k != 'unexecuted_ref'} == row,
                    'campaign items already have a different replacement or evidence')
            validate_item_replacement(previous, body, state, ledger.workspace)
            return previous
    require(not any(repair['old_plan_ref'] == old_plan_ref for repair in body.get('campaign_repairs', [])),
            'campaign already has a whole-campaign repair')
    proof = {'schema': 1, 'root': str(Path(old_plan_ref['path']).resolve().parent.parent),
             'item_ids': row['item_ids'], 'files': unexecuted_item_files(old_plan_ref, body, item_ids)}
    proof_path = path.parent/'campaign-item-replacements'/(canonical_hash(proof)+'.json')
    RunStore(proof_path.parent).freeze(proof_path.name, proof)
    row['unexecuted_ref'] = reference(proof_path)
    _, _, _, refs = validate_item_replacement(row, body, state, ledger.workspace)
    if getattr(ledger, 'store', None):
        ledger.store.archive_evidence(refs, ledger.workspace)
        ledger.store.resolve_many(ref['sha256'] for ref in refs)
    body.setdefault('campaign_item_replacements', []).append(row)
    _save(ledger, body, path, expected=revision)
    return row


def task_progress(ledger, *, clock=False):
    from .delivery import progress
    mark = ResearchTiming.mark()
    state = ledger.status()['state']; body, path, _ = load_session(ledger, state=state)
    require(body['scope'] in ('research','historical_supplement'), 'economic progress belongs to a research task')
    if body.get('status') == 'active':
        timer = _operation_timer(body, path)
        with timer.stage('task_progress', observed_start=mark):
            result = progress(body, state, ledger.workspace, store=getattr(ledger, 'store', None))
    else:
        result = progress(body, state, ledger.workspace, store=getattr(ledger, 'store', None))
    if clock:
        measured = summarize(task_logs(body, path, refresh_orders=True), as_of=datetime.now(timezone.utc).timestamp())
        result['wall_breakdown'] = next((row['wall_breakdown'] for row in measured['overview']
            if row['run_id'] == body['run_id'] and row['lane'] == body['lane']), None)
    return {k:v for k,v in result.items() if k != 'evidence_refs'}


def record_period_plan(ledger, *, plan_ref):
    """Freeze coverage before this task observes any candidate targets or returns."""
    from .period_coverage import load_plan
    state = ledger.status()['state']; body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body.get('period_coverage_policy'), 'active period-governed task required')
    previous = body.get('period_plan_ref')
    require(previous is None or previous == plan_ref, 'period plan is frozen; do not move endpoints after results')
    if previous is None:
        # A failed source preflight is recorded before a complete calendar can
        # be admitted. Keep that failure without treating it as an economic
        # observation; actual campaigns, comparisons and trials still block.
        require(not body['comparisons'] and not body['campaigns'] and
                not any(not d.get('item_id','').startswith('reference-matrix:') and
                        (d.get('status') != 'blocked' or d.get('trial_id') or d.get('comparison_id'))
                        for d in body['deliveries']),
                'freeze period plan before economic registration')
        require(not any(t.get('planned_at','') >= body['started_at'] and t.get('experiment')
                        for t in state['trials'].values()), 'freeze period plan before candidate trials')
    plan, refs = load_plan(plan_ref, ledger.workspace, lane=body['lane'], started_at=body['started_at'])
    if plan.get('inherited_period_plan_ref') and body['scope'] != 'historical_supplement':
        from .period_coverage import validate_fixed_research_horizon
        validate_fixed_research_horizon(plan, body, ledger.mandate(state), ledger.workspace)
    if body['scope'] == 'historical_supplement':
        require(plan.get('strategy_ids') and plan.get('historical_inventory_ref'),
                'historical supplement needs the complete frozen inventory, including blocked entries')
        refs.append(plan['historical_inventory_ref']); verify_ref(plan['historical_inventory_ref'], ledger.workspace)
    if getattr(ledger, 'store', None):
        ledger.store.archive_evidence(refs, ledger.workspace)
        ledger.store.resolve_many(r['sha256'] for r in refs)
    if previous is None:
        body['period_plan_ref'] = plan_ref
        _save(ledger, body, path, expected=revision)
    return {'period_plan_ref':plan_ref, 'status':'frozen'}


def record_period_scope(ledger, *, scope_ref):
    """Freeze an authorized current goal subset without replacing the original plan."""
    from .period_coverage import load_plan, load_scope
    state = ledger.status()['state']; body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body.get('period_coverage_policy') and
            body.get('period_plan_ref') and body['scope'] == 'historical_supplement',
            'active frozen historical supplement required for native period scope')
    previous = body.get('period_scope_ref')
    require(previous is None or previous == scope_ref, 'native period scope is frozen')
    require(not state.get('lease') and not state.get('pending') and not body.get('pending') and
            not any(t['status'] in ('planned', 'retryable', 'running') for t in state['trials'].values()),
            'resolve lane execution before freezing native period scope')
    plan, refs = load_plan(body['period_plan_ref'], ledger.workspace,
                           lane=body['lane'], started_at=body['started_at'])
    ids, scope_refs = load_scope({**body, 'period_scope_ref':scope_ref}, plan, ledger.workspace)
    if getattr(ledger, 'store', None):
        refs = [*refs, *scope_refs]
        ledger.store.archive_evidence(refs, ledger.workspace)
        ledger.store.resolve_many(r['sha256'] for r in refs)
    if previous is None:
        body['period_scope_ref'] = scope_ref
        _save(ledger, body, path, expected=revision)
    return {'period_scope_ref':scope_ref, 'period_plan_ref':body['period_plan_ref'],
            'strategy_count':len(ids), 'status':'frozen'}


def record_definition_bindings(ledger, *, binding_ref):
    """Append recovered legacy definitions before their economic registration."""
    from .period_coverage import load_plan, definition_bindings
    from .delivery import candidate_identity
    state = ledger.status()['state']; body, path, revision = load_session(ledger, state=state)
    require(body['status'] == 'active' and body['scope'] == 'historical_supplement' and
            body.get('period_plan_ref'), 'active frozen historical supplement required')
    require(not state.get('lease') and
            not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values()),
            'resolve lane execution before binding recovered definitions')
    plan, refs = load_plan(body['period_plan_ref'], ledger.workspace,
                         lane=body['lane'], started_at=body['started_at'])
    old_aliases, _ = definition_bindings(body, plan, ledger.workspace)
    previous = body.get('historical_definition_bindings', [])
    if any(row['binding_ref'] == binding_ref for row in previous):
        return {'binding_ref':binding_ref, 'status':'frozen'}
    row = {'binding_ref':binding_ref, 'recorded_at':datetime.now(timezone.utc).isoformat()}
    proposed = {**body, 'historical_definition_bindings':[*previous, row]}
    aliases, binding_refs = definition_bindings(proposed, plan, ledger.workspace)
    new_ids = set(aliases)-set(old_aliases)
    affected = new_ids | {aliases[cid]['inventory_candidate_id'] for cid in new_ids}
    registered = {s['candidate_id'] for s in body['comparisons']}
    for campaign in body['campaigns']:
        frozen = read_json(verify_ref(campaign['plan_ref'], ledger.workspace))
        registered.update(candidate_identity(e) for e in frozen['experiments'])
    registered.update(candidate_identity(t['experiment']) for t in state['trials'].values()
                      if t.get('experiment') and t.get('planned_at','') >= body['started_at'])
    require(not affected & registered, 'bind recovered definitions before economic registration')
    if getattr(ledger, 'store', None):
        refs = [*refs, *binding_refs]
        ledger.store.archive_evidence(refs, ledger.workspace)
        ledger.store.resolve_many(r['sha256'] for r in refs)
    body['historical_definition_bindings'] = proposed['historical_definition_bindings']
    _save(ledger, body, path, expected=revision)
    return {'binding_ref':binding_ref, 'status':'frozen'}


def _comparison(body, *, trial_id=None, comparison_id=None):
    matches = [s for s in body.get('comparisons', []) if
               (s.get('comparison_id') == comparison_id if comparison_id else s.get('trial_id') == trial_id)]
    require(len(matches) == 1, 'name exactly one registered comparison; retries require comparison_id')
    spec = matches[0]
    require(trial_id is None or spec.get('trial_id') == trial_id, 'comparison belongs to another trial')
    return spec


def economic_review(ledger, *, trial_id=None, comparison_id=None, report_ref, analysis, evidence_refs, output):
    return economic_reviews(ledger, reviews=[dict(trial_id=trial_id, comparison_id=comparison_id,
        report_ref=report_ref, analysis=analysis, evidence_refs=evidence_refs, output=output)])[0]


def economic_reviews(ledger, *, reviews, expected_revision=None):
    """Build a finite read-only batch from one authenticated state.

    This does not register anything or lend authority to a later mutation.
    record_deliveries independently revalidates the current state and CAS.
    """
    from .delivery import account_projections, build_review, inspect_comparison
    # The public batch entry already validates a finite, nonempty JSON list.
    # A direct empty sequence is a no-op, just like zero pending deliveries.
    if not reviews:
        return []
    mark = ResearchTiming.mark()
    from .formed_service_delivery import formed_account_reads
    with readonly_session_reads(), formed_account_reads():
        state = ledger.status()['state']
        body, path, revision = load_session(ledger, state=state)
        require(expected_revision is None or revision == expected_revision, "economic review revision differs")
        period = None
        if body.get('period_coverage_policy') and body.get('period_plan_ref'):
            from .period_coverage import load_plan
            period = load_plan(body['period_plan_ref'], ledger.workspace,
                               lane=body['lane'], started_at=body['started_at'])
        reads = nullcontext()
        if (body['lane'] == 'trend_following' and
                ledger.mandate(state).get('efficiency_policy', {}).get('execution_mode') ==
                'signed_service_batch_v1'):
            ids = {entry.get('comparison_id') for entry in reviews
                   if isinstance(entry.get('comparison_id'), str)}
            reads = account_projections(
                (spec for spec in body['comparisons'] if spec['comparison_id'] in ids), single_root=True)
        with reads, _operation_timer(body, path).stage('economic_review_register', observed_start=mark):
            results = []
            for entry in reviews:
                trial_id, comparison_id = entry.get('trial_id'), entry.get('comparison_id')
                require(trial_id or comparison_id, 'economic review needs a registered comparison identity')
                spec = _comparison(body, trial_id=trial_id, comparison_id=comparison_id)
                observed, _, _ = inspect_comparison(spec, body, state, ledger.workspace, loaded_period_plan=period)
                results.append(build_review(spec, **{key: entry[key] for key in
                    ('report_ref', 'analysis', 'evidence_refs', 'output')}, workspace=ledger.workspace, observed=observed))
            return results


def record_delivery(ledger, *, item_id, classification, status, result_ref, trial_id=None, comparison_id=None, economic_review_ref=None):
    """Compatibility entry point; one item has the same identity and audit rules."""
    entry = dict(item_id=item_id, classification=classification,
        status=status, result_ref=result_ref, trial_id=trial_id, comparison_id=comparison_id,
        economic_review_ref=economic_review_ref)
    from .batch_policy import stage_M_delivery_proposal
    staged = stage_M_delivery_proposal(ledger, entry)
    return staged if staged is not None else record_deliveries(ledger, deliveries=[entry])[0]


def _verify_economic_review_replacement(old_ref, new_ref, spec, workspace):
    """Allow only a previously incomplete pair projection to be completed."""
    old = read_json(verify_ref(old_ref, workspace))
    new = read_json(verify_ref(new_ref, workspace))
    require(set(old) == set(new) and old.get('backtested') is True and
            old.get('complete') is False and new.get('complete') is True and
            old.get('missing_roles') == new.get('missing_roles') == [] and
            new.get('errors') == [] and isinstance(old.get('errors'), list) and old['errors'],
            'economic review replacement is not a completed pair projection')
    differences = {'complete', 'errors', 'comparisons', 'cohorts'}
    require(all(old[key] == new[key] for key in old if key not in differences),
            'economic review replacement changed frozen account or analysis evidence')
    require(isinstance(old.get('comparisons'), dict) and isinstance(new.get('comparisons'), dict) and
            isinstance(old.get('cohorts'), dict) and isinstance(new.get('cohorts'), dict) and
            all(new['comparisons'].get(key) == value for key, value in old['comparisons'].items()) and
            all(new['cohorts'].get(key) == value for key, value in old['cohorts'].items()),
            'economic review replacement changed existing comparisons')
    repaired = set(new['comparisons']) - set(old['comparisons'])
    errors = old['errors']
    require(repaired and set(new['comparisons']) == set(spec['pairs']) and
            set(new['cohorts']) == set(new['comparisons']) and
            set(old['cohorts']) == set(old['comparisons']) and
            len(errors) == len(repaired) and
            {error.get('role') for error in errors} == repaired and
            all(set(error) == {'role', 'reason'} and
                error['reason'] == 'candidate and comparison conditions differ' for error in errors),
            'economic review replacement includes unrelated failure or pair')


@_workload_operation
def record_deliveries(ledger, *, deliveries, expected_revision=None):
    """Validate a finite batch, then CAS the existing task once.

    Every review is checked against real accounts. Task/state/period-plan reads
    are operation-local, never reused across calls. Failed later items and CAS
    conflicts emit no delivery or return-availability events and save no rows.
    """
    require(isinstance(deliveries, (list, tuple)) and deliveries,
            'delivery batch must be a nonempty finite list or tuple')
    mark = ResearchTiming.mark()
    verify_workspace_runtime(ledger.workspace)
    state = ledger.status()['state']
    body, path, revision = load_session(ledger, state=state)
    require(expected_revision is None or revision == expected_revision, "delivery revision differs")
    require(body['status'] == 'active', 'completed task cannot accept deliveries')
    with _operation_timer(body, path).stage('delivery_register', observed_start=mark):
        signed = (body['lane'] == 'trend_following' and
                  any(isinstance(item, dict) and (item.get('comparison_id') or item.get('trial_id'))
                      for item in deliveries) and
                  ledger.mandate(state).get('efficiency_policy', {}).get('execution_mode') ==
                  'signed_service_batch_v1')
        if not signed:
            return _record_deliveries(ledger, deliveries, state, body, path, revision)
        from .delivery import account_projections
        ids = {entry.get('comparison_id') for entry in deliveries
               if isinstance(entry, dict) and isinstance(entry.get('comparison_id'), str)}
        specs = [spec for spec in body['comparisons'] if spec['comparison_id'] in ids]
        # Each newly sealed campaign is inspected before and after attaching the
        # delivery. Eligibility and evidence are still computed for both states.
        from .formed_service_delivery import formed_account_reads
        with account_projections(specs + specs, single_root=True), formed_account_reads():
            return _record_deliveries(ledger, deliveries, state, body, path, revision, signed=True)


def _record_deliveries(ledger, deliveries, state, body, path, revision, *, signed=False):
    # Keep the authenticated input untouched until every item passes.
    body = {**body, 'deliveries': list(body['deliveries'])}
    period_plan = None
    loaded_plan = False
    def inspect(spec):
        nonlocal period_plan, loaded_plan
        from .delivery import inspect_comparison
        if not loaded_plan and body.get('period_coverage_policy') and body.get('period_plan_ref'):
            from .period_coverage import load_plan
            period_plan = load_plan(body['period_plan_ref'], ledger.workspace,
                                    lane=body['lane'], started_at=body['started_at'])
            loaded_plan = True
        return inspect_comparison(spec, body, state, ledger.workspace, loaded_period_plan=period_plan)

    mandate = signed_service = None

    def execution_policy():
        nonlocal mandate, signed_service
        if mandate is None:
            mandate = ledger.mandate(state)
            signed_service = mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1'
        return signed_service

    from ..adapters.central import _EVIDENCE_READ
    # An explicitly scoped reader consumes its original per-delivery reference
    # order. Otherwise gather signed evidence for one fresh check before saving.
    batched_evidence = [] if signed and _EVIDENCE_READ.get() is None else None

    def verify_exposure(refs):
        if batched_evidence is None:
            _verify_delivery_refs(refs, ledger.workspace, signed=signed)
        else:
            batched_evidence.extend(refs)

    rows, pending, repairs, repair_events = [], [], [], []
    reviewed_evidence = {}
    allowed = {'item_id', 'classification', 'status', 'result_ref', 'trial_id',
               'comparison_id', 'economic_review_ref', 'previous_economic_review_ref'}
    for entry in deliveries:
        require(isinstance(entry, dict) and not set(entry).difference(allowed)
                and {'item_id', 'classification', 'status', 'result_ref'} <= set(entry),
                'invalid delivery batch item fields')
        item_id, classification, status, result_ref = (entry[k] for k in
            ('item_id', 'classification', 'status', 'result_ref'))
        trial_id, comparison_id, economic_review_ref = (entry.get(k) for k in
            ('trial_id', 'comparison_id', 'economic_review_ref'))
        previous_economic_review_ref = entry.get('previous_economic_review_ref')
        require(isinstance(item_id, str) and item_id, 'delivery item identity required')
        require(classification in ('new','inherited','variant','reopening','duplicate','unknown'), 'invalid delivery classification')
        require(status in ('completed', 'blocked'), 'invalid delivery status')
        result_path = verify_ref(result_ref, ledger.workspace)
        result = read_json(result_path) if Path(result_ref['path']).suffix.lower() == '.json' else {}
        spec = _comparison(body, trial_id=trial_id, comparison_id=comparison_id) if comparison_id else None
        trial_id = trial_id or (spec or {}).get('trial_id')
        if isinstance(result, dict):
            require(trial_id is None or result.get('trial_id', trial_id) == trial_id, 'delivery trial identity differs from result')
            trial_id = trial_id or result.get('trial_id')
        from .reference_delivery import DELIVERY_PREFIX, RESULT_SCHEMA
        matrix_delivery = item_id.startswith(DELIVERY_PREFIX)
        if matrix_delivery:
            require(result.get('schema') == RESULT_SCHEMA and not trial_id and not comparison_id and not economic_review_ref,
                    'reference matrix delivery cannot count as a research candidate')
        if trial_id:
            trial = state['trials'].get(trial_id)
            require(trial is not None, 'delivery references an unknown trial')
            require(trial['status'] not in ('planned', 'retryable', 'running'), 'trial has no terminal result')
            if isinstance(result, dict):
                require(result.get('parent_mechanism', trial['direction_id']) == trial['direction_id'], 'delivery parent differs from trial')
        row = {'item_id': item_id, 'classification': classification, 'status': status, 'result_ref': result_ref}
        if trial_id:
            row['trial_id'] = trial_id
        if comparison_id:
            if spec.get('kind') == 'campaign':
                from .campaign_delivery import final_result
                require(result.get('delivery_comparison_id') == comparison_id, 'delivery campaign identity differs from result')
                if status == 'completed': final_result(spec, ledger.workspace, result=result)
            row['comparison_id'] = comparison_id
        observed = eligible = None
        if economic_review_ref:
            require(trial_id is not None or comparison_id is not None, 'economic review must name its registered comparison')
            from .delivery import verify_review
            spec = spec or _comparison(body, trial_id=trial_id)
            observed, eligible, _ = inspect(spec)
            verify_review(economic_review_ref, spec, observed, ledger.workspace)
            if eligible and observed['complete']:
                reviewed_evidence[item_id] = [result_ref, *observed['account_refs']]
            row['economic_review_ref'] = economic_review_ref
            row['comparison_id'] = spec['comparison_id']
        old = next((r for r in body['deliveries'] if r['item_id'] == item_id), None)
        repairing = old is not None and old != row
        if repairing:
            require(execution_policy() and status == 'completed' and spec is not None and
                    previous_economic_review_ref == old.get('economic_review_ref') and
                    economic_review_ref is not None and economic_review_ref != previous_economic_review_ref and
                    {k: v for k, v in old.items() if k != 'economic_review_ref'} ==
                    {k: v for k, v in row.items() if k != 'economic_review_ref'},
                    'delivery changed; only an explicit economic review repair is allowed')
            _verify_economic_review_replacement(previous_economic_review_ref,
                                                economic_review_ref, spec, ledger.workspace)
        else:
            require(old is None or old == row, 'delivery changed; use a new explicitly linked result identity')
            if previous_economic_review_ref is not None:
                audit = next((audit for audit in body.get('delivery_review_revisions', [])
                              if audit['item_id'] == item_id and
                              audit['previous_economic_review_ref'] == previous_economic_review_ref and
                              audit['economic_review_ref'] == economic_review_ref), None)
                exposure = [result_ref, *observed['account_refs']] if observed is not None else None
                require(old is not None and execution_policy() and audit is not None and
                        observed is not None and eligible and observed['complete'] and
                        audit['evidence_sha256'] == canonical_hash(exposure) and
                        audit['evidence_count'] == len(exposure),
                        'previous economic review reference is not a completed saved repair')
                verify_exposure(exposure)
                repair_events.append((audit, exposure))
        rows.append(row)
        if old is not None and not repairing:
            continue
        if repairing:
            body['deliveries'][body['deliveries'].index(old)] = row
        else:
            body['deliveries'].append(row)
        timing_identity = {}
        if spec is None and trial_id:
            specs = [s for s in body.get('comparisons', []) if s.get('trial_id') == trial_id]
            spec = specs[0] if len(specs) == 1 else None
            candidate_ids = {s['candidate_id'] for s in specs}
            if len(candidate_ids) == 1:
                timing_identity['candidate_id'] = next(iter(candidate_ids))
        if spec:
            timing_identity.update(candidate_id=spec['candidate_id'], comparison_id=spec['comparison_id'])
        if matrix_delivery:
            timing_identity['reference_matrix'] = True
        exposure = None
        if spec and status == 'completed' and not any(r is not row and r.get('status') == 'completed' and
                (r.get('comparison_id') == spec['comparison_id'] or
                 (trial_id and r.get('trial_id') == trial_id)) for r in body['deliveries']):
            # Campaign sealing can change eligibility after the row is added;
            # keep the original pre-review/post-completion distinction.
            if observed is None or spec.get('kind') == 'campaign':
                observed, eligible, _ = inspect(spec)
            if eligible and observed['complete']:
                refs = [result_ref, *observed['account_refs']]
                verify_exposure(refs)
                exposure = refs
        if repairing:
            require(exposure is not None, 'economic review repair lacks complete eligible account evidence')
            repairs.append((row, timing_identity, exposure))
            audit = {'item_id': item_id, 'comparison_id': spec['comparison_id'],
                     'previous_economic_review_ref': previous_economic_review_ref,
                     'economic_review_ref': economic_review_ref,
                     'previous_session_revision': revision,
                     'evidence_sha256': canonical_hash(exposure), 'evidence_count': len(exposure)}
            body['delivery_review_revisions'] = [*body.get('delivery_review_revisions', []), audit]
            repair_events.append((audit, exposure))
        else:
            pending.append((row, timing_identity, exposure))
    signed_finishes = []
    if pending or repairs:
        terminal = {}
        for row, identity, exposure in [*pending, *repairs]:
            comparison_id = identity.get('comparison_id')
            if comparison_id and (comparison_id not in terminal or exposure):
                terminal[comparison_id] = (row, exposure)
        if (terminal or body.get('provider_execution_ref')) and execution_policy():
            for comparison_id, (row, exposure) in terminal.items():
                # A later review of a delivered account has evidence, but no new returns exposure.
                if exposure is None and row['item_id'] in reviewed_evidence:
                    exposure = reviewed_evidence[row['item_id']]
                    verify_exposure(exposure)
                require(exposure is not None and row['status'] == 'completed',
                        'signed service delivery lacks complete eligible account evidence')
                spec = _comparison(body, comparison_id=comparison_id)
                signed_finishes.append((spec, exposure))
    if batched_evidence:
        _verify_batched_delivery_refs(batched_evidence, ledger.workspace)
    if pending or repairs:
        if signed_finishes:
            from .provider_binding import finish_delivery
            for spec, exposure in signed_finishes:
                finish_delivery(body, mandate, ledger.workspace, spec,
                                correct=True, evidence_refs=exposure)
        _save(ledger, body, path, expected=revision)
        if pending:
            with _session_timing_scope(body, path) as timer:
                for row, timing_identity, exposure in pending:
                    timer.event('research_delivery', **{**row, **timing_identity})
                    if exposure:
                        timer.event('evidence_available', evidence_kind='returns', evidence_refs=exposure)
        if body.get('provider_execution_ref') and not execution_policy():
            from .provider_binding import finish_delivery
            for comparison_id, (row, exposure) in terminal.items():
                spec = _comparison(body, comparison_id=comparison_id)
                finish_delivery(body, mandate, ledger.workspace, spec,
                    correct=True if exposure and row['status'] == 'completed' else None,
                    evidence_refs=exposure or [row['result_ref']])
    if repair_events:
        observed_events = {}
        timing_path = Path(body['timing_path'])
        if timing_path.exists():
            with timing_path.open(encoding='utf-8') as stream:
                for line in stream:
                    event = json.loads(line)
                    if event.get('event') == 'evidence_available' and event.get('review_repair_id'):
                        prior = observed_events.setdefault(event['review_repair_id'], event)
                        require(prior == event, 'economic review repair evidence event changed')
        with _session_timing_scope(body, path) as timer:
            for audit, exposure in repair_events:
                repair_id = canonical_hash(audit)
                existing = observed_events.get(repair_id)
                if existing is not None:
                    require(existing.get('evidence_kind') == 'returns' and
                            existing.get('evidence_refs') == exposure and
                            existing.get('comparison_id') == audit['comparison_id'] and
                            existing.get('item_id') == audit['item_id'],
                            'economic review repair evidence event differs')
                else:
                    require(timer.event('evidence_available', evidence_kind='returns',
                            evidence_refs=exposure, comparison_id=audit['comparison_id'],
                            item_id=audit['item_id'], review_repair_id=repair_id),
                            'economic review repair evidence event was not recorded')
                    observed_events[repair_id] = {'evidence_kind': 'returns', 'evidence_refs': exposure,
                                                  'comparison_id': audit['comparison_id'], 'item_id': audit['item_id']}
    return rows


def record_evidence(ledger, *, evidence_kind, evidence_refs):
    require(evidence_kind in ('targets','returns') and evidence_refs, 'typed evidence with references required')
    for ref in evidence_refs: verify_ref(ref, ledger.workspace)
    with session_scope(ledger) as timer:
        timer.event('evidence_available', evidence_kind=evidence_kind, evidence_refs=evidence_refs)
    return {'evidence_kind': evidence_kind, 'evidence_refs': evidence_refs}


def _verify_delivery_refs(evidence_refs, workspace, *, signed):
    from ..adapters.central import _EVIDENCE_READ
    # An explicitly bound evidence reader belongs to its calling thread.
    if signed and _EVIDENCE_READ.get() is None:
        verify_closeout_refs(evidence_refs, workspace)
    else:
        for ref in evidence_refs:
            verify_ref(ref, workspace)


def _verify_batched_delivery_refs(evidence_refs, workspace):
    # Retain distinct path spellings and conflicting digests so the normal
    # resolver still checks every distinct frozen reference before the task CAS.
    unique = {canonical_hash(ref): ref for ref in evidence_refs}
    verify_closeout_refs(unique.values(), workspace)


def verify_closeout_refs(evidence_refs, workspace):
    """Recheck every referenced byte in order before publishing a delivery or closing a session."""
    from ..adapters.storage import _parallel
    if len(evidence_refs) >= 32:
        _parallel(lambda ref: verify_ref(ref, workspace), evidence_refs)
    else:
        for ref in evidence_refs:
            verify_ref(ref, workspace)


def _operation_timer(body, path):
    # Each invocation has its own log: a new attempt cannot change a previously frozen log.
    return ResearchTiming(path.parent/'observations'/(uuid.uuid4().hex+'.jsonl'),
        run_id=body['run_id'], lane=body['lane'], root_run_id=body['run_id'], root_lane=body['lane'],
        session_path=str(path))


def close_session(ledger, *, evidence_refs, log_paths=(), conclusion, report_dirs=(), document_metadata=None):
    """Idempotent content publication. Frozen output excludes the live timer."""
    mark = ResearchTiming.mark()
    require(conclusion and evidence_refs, 'closeout needs a conclusion and evidence')
    body, path, revision = load_session(ledger)
    if body['status'] == 'completed' and body.get('closeout_ref'):
        receipt_path = verify_ref(body['closeout_ref'], ledger.workspace)
        receipt = read_json(receipt_path)
        frozen = read_json(verify_ref(receipt['result_ref'], ledger.workspace))
        frozen_refs = {(r['path'],r['sha256']) for r in frozen['evidence_refs']}
        require(conclusion == frozen['conclusion'] and all((r['path'],r['sha256']) in frozen_refs
                for r in evidence_refs), 'new deliverables after closeout require a linked new task')
        if getattr(ledger,'store',None):
            require(ledger.store.get('operational_review', body['lane']+'/'+body['run_id'])[1] ==
                    receipt['publication_revision'], 'completed closeout readback differs')
            ledger.store.resolve(receipt['archive']['sha256'])
            # Older successful closeouts can lack only this final CAS object.
            # verify_ref above must recover the exact original bytes first.
            obj = ledger.store.stage_object(receipt_path, body['closeout_ref']['sha256'])
            ledger.store.register_objects([obj])
            ledger.store.resolve(obj['sha256'])
        return {**receipt,'already_published':True}
    timer = _operation_timer(body, path)
    with timer.stage('closeout_prepare', observed_start=mark):
        receipt_path, receipt = _prepare_closeout(ledger, body, path, timer, evidence_refs, log_paths,
                                                  conclusion, report_dirs, document_metadata)
    if receipt.get("already_published"):
        return receipt
    return _finish_closeout(ledger, body, path, revision, receipt_path, receipt)


def _prepare_closeout(ledger, body, path, timer, evidence_refs, log_paths, conclusion, report_dirs, document_metadata):
    state = ledger.status()['state']
    require(not state['lease'], 'cannot close during lane execution')
    require(not any(t['status'] in ('planned','retryable','running') for t in state['trials'].values()), 'resolve pending trials before closeout')
    from .workflow import reflection_pending
    require(not any(reflection_pending(t) for t in state['trials'].values()), 'record pending trial reflections before closeout')
    if body['scope'] in ('research','historical_supplement'):
        require(body.get('round_scope') and body['deliveries'], 'research closeout needs round scope and completed/blocked deliveries')
        delivered = {r.get('trial_id') for r in body['deliveries']}
        scope_ids = None
        if body.get('period_scope_ref'):
            from .period_coverage import load_plan, load_scope
            from .delivery import candidate_identity
            plan, _ = load_plan(body['period_plan_ref'], ledger.workspace,
                                lane=body['lane'], started_at=body['started_at'])
            scope_ids, _ = load_scope(body, plan, ledger.workspace)
        missing = [key for key, trial in state['trials'].items()
                   if trial.get('planned_at', '') >= body['started_at'] and key not in delivered and
                   (scope_ids is None or not trial.get('experiment') or
                    candidate_identity(trial['experiment']) in scope_ids)]
        require(not missing, 'new trials missing task deliveries', trials=missing)
        if body.get('completion_contract') and body['status'] != 'completed':
            from .delivery import COMPLETION_CONTRACT, SUPPLEMENT_COMPLETION_CONTRACT, progress
            legacy = {'version': 1, 'minimum_candidates': 5, 'economic_review': 'all_backtested'}
            accepted = (SUPPLEMENT_COMPLETION_CONTRACT,) if body['scope'] == 'historical_supplement' else (COMPLETION_CONTRACT, legacy)
            require(body['completion_contract'] in accepted, 'research completion contract changed')
            print('closeout: checking candidate and reference accounts', file=sys.stderr, flush=True)
            with timer.stage('task_progress'):
                delivery_progress = progress(body, state, ledger.workspace, store=getattr(ledger,'store',None))
            require(delivery_progress['ready'], 'research delivery incomplete; continue candidates or economic reviews',
                    N=delivery_progress['N'], M=delivery_progress['M'], R=delivery_progress['R'],
                    minimum=delivery_progress['minimum_candidates'],
                    unbound_results=delivery_progress['unbound_results'],
                    reference_matrix=delivery_progress['reference_matrix'],
                    period_coverage=delivery_progress['period_coverage'],
                    candidate_gaps=[{k:r[k] for k in ('trial_id','comparable','economic_review','missing_roles','errors')}
                                    for r in delivery_progress['candidates'] if not r['comparable'] or not r['economic_review']])
            evidence_refs = [*evidence_refs, *delivery_progress['evidence_refs']]
    evidence_refs = [*evidence_refs, *[r['result_ref'] for r in body['deliveries']]]
    if (repair := body.get('signed_service_repair')) is not None:
        evidence_refs.extend(repair[key] for key in ('transport_ref', 'original_runs_ref'))
    with timer.stage('evidence_collect'):
        evidence_refs, documents = collect_documents(body, ledger.workspace, evidence_refs, report_dirs, document_metadata)
    # Central archive_evidence verifies every collected path, including new
    # reports, before registration and then verifies the durable objects again.
    if not getattr(ledger, 'store', None):
        with timer.stage('prearchive_verify'):
            verify_closeout_refs(evidence_refs, ledger.workspace)
    identity = canonical_hash({'evidence_refs': evidence_refs, 'conclusion': conclusion, 'deliveries': body['deliveries'],
                               'documents': documents, 'round_scope': body.get('round_scope'),
                               **({'period_scope_ref':body['period_scope_ref']} if body.get('period_scope_ref') else {})})
    root = path.parent/'deliveries'/identity
    root.mkdir(parents=True, exist_ok=True)
    receipt_path = path.parent/('closeout-'+identity+'.json')
    if receipt_path.exists():
        receipt = read_json(receipt_path)
        if getattr(ledger, 'store', None):
            with timer.stage('prearchive_verify'):
                verify_closeout_refs(evidence_refs, ledger.workspace)
            ledger.store.resolve(receipt['archive']['sha256'])
            ledger.store.resolve_many(ref['sha256'] for ref in evidence_refs)
        if body['status'] == 'completed':
            if getattr(ledger, 'store', None):
                require(ledger.store.get('operational_review', body['lane']+'/'+body['run_id'])[1] == receipt['publication_revision'],
                        'completed closeout readback differs')
                if receipt.get('final_clock'):
                    ledger.store.resolve(receipt['final_clock']['sha256'])
            return receipt_path, {**receipt, 'already_published': True}
        return receipt_path, receipt
    require(body['status'] == 'active', 'new deliverables after closeout require a linked new task, not a reset clock')
    logs = sorted({str(Path(p).resolve()) for p in [*task_logs(body, path, refresh_orders=True), *log_paths]})
    if not (root/'result.json').exists():
        summary = summarize(logs)
        export(summary, root/'timing')
    archive_counts = None
    if getattr(ledger, 'store', None):
        def archive_progress(phase, counts):
            print(f"closeout: evidence {phase} {counts['completed']}/{counts['total']}",
                  file=sys.stderr, flush=True)
        # Content dedup is operation-local; every distinct local path is checked.
        signed_trend = (body['lane'] == 'trend_following' and body['scope'] == 'research' and
                        ledger.mandate(state).get('efficiency_policy', {}).get('execution_mode') ==
                        'signed_service_batch_v1')
        with timer.stage('evidence_archive'):
            archive_counts = ledger.store.archive_evidence(evidence_refs, ledger.workspace, progress=archive_progress,
                                                           **({'io_workers': 4} if signed_trend else {}))
    if not (root/'result.json').exists():
        write_json(root/'result.json', {'schema': 1, 'run_id': body['run_id'], 'lane': body['lane'],
               'scope': body['scope'], 'round_scope': body.get('round_scope'),
               **({'period_scope_ref':body['period_scope_ref']} if body.get('period_scope_ref') else {}),
               'round_key': body.get('round_key'), 'round_number': body.get('round_number'),
               'mandate_sha256': body['mandate_sha256'], 'conclusion': conclusion, 'deliveries': body['deliveries'],
               'documents': documents,
               'delivery_progress': {k:v for k,v in delivery_progress.items() if k != 'evidence_refs'}
                   if 'delivery_progress' in locals() else None,
               'evidence_refs': evidence_refs, 'history_ref': body['history_ref'], 'timing_logs': logs})
    receipt = {'run_id': body['run_id'], 'lane': body['lane'], 'content_id': identity,
               'documents': documents, 'result_ref': reference(root/'result.json'),
               'evidence_archive': archive_counts}
    if getattr(ledger, 'store', None):
        with session_scope(ledger) as timer, timer.stage('task_archive_readback'):
            archive_path = path.parent/('archive-'+identity+'.json')
            if archive_path.exists():
                archive = read_json(archive_path)
                ledger.store.resolve(archive['sha256'])
            else:
                archive = ledger.store.freeze_tree(root)
                write_json(archive_path, archive)
            restored = path.parent/('readback-'+identity)
            if restored.exists():
                manifest = read_json(ledger.store.resolve(archive['sha256']))
                require(all(file_hash(restored/name) == item['sha256'] for name,item in manifest['files'].items()), 'partial closeout readback differs')
            else:
                ledger.store.restore_tree(archive['sha256'], restored)
            receipt['archive'] = archive
            receipt['storage_measurements'] = dict(ledger.store.measurements) if hasattr(ledger.store, 'measurements') else None
            receipt['publication_revision'] = ledger.store.put('operational_review', body['lane']+'/'+body['run_id'], receipt)
            require(ledger.store.get('operational_review', body['lane']+'/'+body['run_id'])[1] == receipt['publication_revision'],
                    'closeout publication readback differs')
    write_json(receipt_path, receipt)
    return receipt_path, receipt


def _finish_closeout(ledger, body, path, revision, receipt_path, receipt):
    timer = ResearchTiming(body['timing_path'], run_id=body['run_id'], lane=body['lane'])
    if not any(e['event'] == 'task_finished' for e in timer._task_events()):
        timer.finish_task()
    tail = _operation_timer(body, path)
    with tail.stage('closeout_finalize'):
        return _publish_final_clock(ledger, body, path, revision, receipt_path, receipt, timer, tail.path)


def _publish_final_clock(ledger, body, path, revision, receipt_path, receipt, timer, tail_path):
    # Final clock is a separate operational record, never a rewrite of frozen evidence.
    frozen_logs = read_json(verify_ref(receipt['result_ref'], ledger.workspace))['timing_logs']
    # A resumed closeout can have new attempts after result.json was frozen.
    logs = set(frozen_logs) | set(task_logs(body, path, refresh_orders=True))
    summary = summarize(logs - {str(tail_path.resolve())})
    receipt['task_status'] = 'completed'
    receipt['final_timing'] = {'overview': summary['overview'], 'incomplete': summary['incomplete'],
        'performance_diagnostics': summary['performance_diagnostics'],
        'candidate_checkpoints': summary['candidate_checkpoints'], 'post_clock_log': str(tail_path)}
    if getattr(ledger, 'store', None) and timer.path.is_file():
        clock = ledger.store.stage_object(timer.path); ledger.store.register_objects([clock])
        ledger.store.resolve(clock['sha256'])
        ledger.store.put('operational_review', body['lane']+'/'+body['run_id']+'/clock', clock)
        require(ledger.store.get('operational_review', body['lane']+'/'+body['run_id']+'/clock')[0] == clock,
                'final clock readback differs')
        receipt['final_clock'] = clock
        final_body = {k: v for k, v in receipt.items() if k != 'publication_revision'}
        receipt['publication_revision'] = ledger.store.put('operational_review', body['lane']+'/'+body['run_id'], final_body)
        require(ledger.store.get('operational_review', body['lane']+'/'+body['run_id'])[1] == receipt['publication_revision'],
                'final closeout readback differs')
    write_json(receipt_path, receipt)
    if getattr(ledger, 'store', None):
        obj = ledger.store.stage_object(receipt_path, file_hash(receipt_path))
        ledger.store.register_objects([obj])
        ledger.store.resolve(obj['sha256'])
    body.update(status='completed', closeout_ref=reference(receipt_path))
    _save(ledger, body, path, expected=revision)
    return receipt
