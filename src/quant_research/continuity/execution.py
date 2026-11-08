"""Frozen providers -> audited accounts -> fixed comparison -> review packet.

Providers are trusted local Python files, pinned before use. This is an audit
boundary, not a sandbox for adversarial strategy code or an autonomous scheduler.
"""
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from contextlib import contextmanager
from contextvars import ContextVar
from collections import OrderedDict

import numpy as np
import pandas as pd

from .contracts import environment_identity, require, runtime_identity, verify_provider, verify_ref, window
from .ledger import ResearchLedger
from ..adapters.admission import admit_research
from ..adapters.storage import RunStore, ResearchTiming, timing_context, file_hash, read_json, write_json
from ..core.evaluation import paired_metrics, block_evidence
from ..core.experiment import Experiment, EvidenceError, canonical_hash
from ..runner import account_identity, execute_account


ECONOMIC_MODULES = {
    'etf.py': 'quant_research.lanes.etf',
    'aer_actual.py': 'quant_research.lanes.aer_actual',
    'aer_correlation.py': 'quant_research.lanes.aer_correlation',
    'aer_funding_provider.py': 'aer_funding_provider',
}

_provider_modules = ContextVar('verified_provider_modules', default=None)


@contextmanager
def provider_scope():
    """Reuse pinned provider modules within one bounded worker lifetime.

    This caches neither prepared results, account books nor authority. The pool
    verifies the full frozen input graph before each call; provider/dependency
    byte verification below still runs on every invocation.
    """
    current = _provider_modules.get()
    token = _provider_modules.set(current if current is not None else OrderedDict())
    try:
        yield
    finally:
        _provider_modules.reset(token)


@contextmanager
def provider_dependencies(provider, workspace, *, strict=False):
    """Known project economic modules only; shared execution stays live.

    Frozen loading is explicit. An old declaration alone is not proof that
    imports use those bytes. Returned objects retain their module globals.
    """
    mapped = dict(provider.get('dependency_modules', {}))
    for ref in provider['dependencies']:
        name = ECONOMIC_MODULES.get(Path(ref['path']).name)
        if name:
            require(name not in mapped or mapped[name]['sha256'] == ref['sha256'], 'conflicting dependency mapping')
            mapped[name] = ref
    unbound = [r for r in provider['dependencies'] if Path(r['path']).suffix == '.py'
               and r not in mapped.values() and r != provider['entrypoint']]
    require(not strict or not unbound, 'economic Python dependency needs an explicit module mapping')
    mapped = {name: mapped[name] for name in [*ECONOMIC_MODULES.values(), *mapped]
              if name in mapped}
    receipt, saved = [], []
    try:
        if provider.get('dependency_mode') == 'frozen':
            for name, ref in mapped.items():
                require(not name.startswith(('quant_research.core.', 'quant_research.adapters.', 'quant_research.continuity.'))
                        and name != 'quant_research.runner', 'shared execution modules cannot be mounted as economic dependencies')
                path = verify_ref(ref, workspace)
                old = sys.modules.get(name)
                if old and getattr(old, '__file__', None) and file_hash(old.__file__) == ref['sha256']:
                    continue
                parent_name, _, attr = name.rpartition('.')
                parent = importlib.import_module(parent_name) if parent_name else None
                had_attr = parent is not None and hasattr(parent, attr)
                saved.append((name, old, parent, attr, had_attr, getattr(parent, attr, None) if parent else None))
                spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name, str(path)))
                module = importlib.util.module_from_spec(spec)
                sys.modules[name] = module
                if parent: setattr(parent, attr, module)
                exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
        yield receipt
        for name, ref in mapped.items():
            module = sys.modules.get(name)
            require(module is not None and getattr(module, '__file__', None), 'declared dependency was not imported', module=name)
            path = Path(module.__file__).resolve()
            digest = file_hash(path)
            require(digest == ref['sha256'], 'actual imported dependency differs from frozen declaration', module=name)
            receipt.append({'module': name, 'path': str(path), 'sha256': digest})
        if unbound:
            receipt.append({'status': 'legacy_unmapped', 'declared_files': [r['sha256'] for r in unbound]})
    finally:
        for name, old, parent, attr, had_attr, old_attr in reversed(saved):
            if old is None: sys.modules.pop(name, None)
            else: sys.modules[name] = old
            if parent:
                if had_attr: setattr(parent, attr, old_attr)
                elif hasattr(parent, attr): delattr(parent, attr)


def provider_call(provider, request, workspace):
    verify_provider(provider, workspace)
    path = verify_ref(provider['entrypoint'], workspace)
    name = '_research_provider_'+provider['entrypoint']['sha256']
    # Content-addressed archive paths intentionally have no .py extension.
    # Compile exact verified source bytes: stale timestamp-based pyc must not
    # bypass a frozen provider. Dependencies remain declared trusted code.
    strict = request.get('mandate', {}).get('purpose') == 'research' or request.get('require_dependency_modules', False)
    with provider_dependencies(provider, workspace, strict=strict) as receipt:
        cache = _provider_modules.get()
        cache_key = canonical_hash({key: provider.get(key) for key in
            ('entrypoint', 'dependencies', 'dependency_modules', 'dependency_mode')})
        module = cache.get(cache_key) if cache is not None else None
        if module is None:
            spec = importlib.util.spec_from_file_location(name, path, loader=SourceFileLoader(name,str(path)))
            module = importlib.util.module_from_spec(spec)
            exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
            if cache is not None:
                cache[cache_key] = module
                # Only a bounded set of factories is retained; evicting a module
                # cannot change a frozen account or its financial identity.
                if len(cache) > 32:
                    cache.popitem(last=False)
        elif cache is not None:
            cache.move_to_end(cache_key)
        from .native_execution_rules import bind_native_prepare_module
        bind_native_prepare_module(module, provider, request)
        result = getattr(module, provider['function'])({**request, 'config': provider['config'], 'workspace': str(workspace)})
    if isinstance(result, dict):
        result['_dependency_receipt'] = {'economic_modules': receipt, 'shared_runtime': runtime_identity()}
    return result


def prepare(provider, request, workspace, *, role=None):
    from ..adapters.central import read_evidence_operation
    # One evidence read connection for the whole preparation (EP-4); every resolve still
    # queries the catalog and verifies all bytes, and nothing is cached.
    with read_evidence_operation():
        result = provider_call(provider, request, workspace)
    require(isinstance(result, dict) and {'adapter','targets','details','sessions'} <= set(result), 'provider must return adapter, targets, details and sessions')
    if 'source_preflight' in result:
        require(result['source_preflight']['execution_inputs_ready'], 'source preflight has unresolved execution inputs',
                unresolved_cells=result['source_preflight']['unresolved_input_cells'])
    adapter, targets, details = result['adapter'], result['targets'], result['details']
    require(adapter.lane == request['lane'] and adapter.initial_cash == request['execution']['initial_cash'], 'provider changed lane or capital')
    # EP-8: account workers repeat exactly this public preparation.
    try:
        adapter.prepare_spec = (provider, request, str(workspace), role)
    except AttributeError:
        pass
    require(adapter.sources, 'provider must identify frozen sources')
    adapter.preflight(targets, details)
    sessions = pd.DatetimeIndex(result['sessions'])
    require(len(sessions) >= 2 and sessions.is_unique and sessions.is_monotonic_increasing, 'invalid evaluation calendar')
    start, end = window(request['window'])
    require(sessions.min().date() >= start and sessions.max().date() <= end, 'provider calendar leaves frozen window')
    weights = targets.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) if 'formation_date' in targets else targets
    values = weights.to_numpy(dtype=float)
    require(np.isfinite(values).all() and (values >= 0).all(), 'nonfinite or short target outside contract')
    require((np.abs(values).sum(axis=1) <= request['constraints']['max_gross']+1e-9).all(), 'target gross exposure exceeds lane limit')
    candidate = role in ('candidate','information') if role is not None else provider == request.get('trial', {}).get('candidate')
    if request.get('implementation_checks') and candidate:
        from .implementation import prepare_check
        details['_implementation_check'] = prepare_check(adapter, targets, details, sessions, request['constraints'])
    result['sessions'] = sessions
    context = timing_context()
    if context.get('timing_path'):
        from ..runner import frame_identity
        ResearchTiming(context['timing_path'], run_id=context['run_id'], lane=context['lane']).event(
            'evidence_available', evidence_kind='targets', provider_sha256=canonical_hash(provider),
            targets_sha256=frame_identity(targets), scope='prepared targets; return evidence not yet available')
    return result


def variants(execution):
    return {'normal': (execution['cost_multiple'], execution['delay_sessions']),
            'cost': (execution['stress_cost_multiple'], execution['delay_sessions']),
            'delay': (execution['cost_multiple'], execution['stress_delay_sessions'])}


def definitions(request):
    return {'candidate': request['trial']['candidate'], **request['mandate']['benchmarks'],
            **{'control:'+k:v for k,v in request['trial'].get('controls', {}).items()}}


def session_identity(prepared):
    from ..runner import frame_identity
    session = getattr(prepared['adapter'], 'session', None)
    return None if session is None else {k:frame_identity(v) if isinstance(v,pd.DataFrame) else v for k,v in session.items()}


def account_request(request, provider, prepared, cost, delay):
    # Package, candidate and benchmark dependencies are all part of computation
    # identity. This protects the adapter bridge without modifying core runners.
    computation = {**request['runtime'], 'provider': canonical_hash(provider)}
    return account_identity(prepared['adapter'], prepared['targets'], prepared['details'], cost=cost, delay=delay,
                            withdrawal=False, computation_files=computation)


def request_for(state, trial_id, workspace):
    t = state['trials'][trial_id]; version = state['versions'][t['version']]; m = version['mandate']
    require(version['runtime'] == runtime_identity(), 'frozen evaluator/runtime changed')
    require(version['environment'] == environment_identity(), 'frozen execution environment changed')
    data_refs = t.get('sealed_data_refs', t['data_refs'])
    require(data_refs, 'confirmation data is not sealed')
    for ref in data_refs: verify_ref(ref, workspace)
    if t.get('data_contract_ref'): verify_ref(t['data_contract_ref'], workspace)
    for provider in m['benchmarks'].values():
        for ref in provider.get('reference_refs', []): verify_ref(ref, workspace)
    checks = False
    provider_execution_ref = None
    if m['purpose'] == 'research':
        from .session import load_session
        from .central_ledger import MySQLResearchLedger
        task, _, _ = load_session(MySQLResearchLedger(state['lane'], workspace=workspace), state=state)
        checks = task.get('completion_contract', {}).get('implementation_checks', False)
        provider_execution_ref = task.get('provider_execution_ref')
    return {'trial': t, 'mandate': m, 'mandate_sha256': version['sha256'], 'runtime': version['runtime'], 'environment':version['environment'],
            'implementation_checks': checks,
            'lane': state['lane'], 'window': t['window'], 'execution': m['execution'], 'constraints': m['constraints'],
            'experiment': t['experiment'], 'data_refs': data_refs,
            **({'provider_execution_ref': provider_execution_ref} if provider_execution_ref else {}),
            **({'account_cache': m['account_cache']} if m.get('account_cache') else {})}


def _compute_with_pool(request, root, workspace, prepared, work, store):
    """Use the bound native factory jobs, retaining the original account layout."""
    from .provider_binding import load_binding
    binding, pool, inventory = load_binding(request['provider_execution_ref'], workspace, lane=request['lane'])
    key = request['trial']['trial_id']
    require(key in inventory['comparisons'], 'trial absent from the frozen provider execution inventory')
    job_refs = inventory['comparisons'][key]['jobs']
    require(set(job_refs) == set(prepared), 'provider pool must include every original Base and control')
    frozen_request = {k: v for k, v in request.items() if k != 'provider_execution_ref'}
    expected_by_role = {}
    for role in prepared:
        job = read_json(verify_ref(job_refs[role], workspace))
        expected = {variant: identity for r, variant, _, _, identity, _ in work if r == role}
        require(job['request'] == frozen_request and job['provider'] == definitions(request)[role] and
                job['selection'] is None and job['computation_mode'] == 'continuity',
                'pool job changed the frozen provider request or NI mode')
        require({s['name']: s['expected_identity'] for s in job['scenarios']} == expected,
                'pool scenarios omit or change original complete account identities')
        expected_by_role[job['job_id']] = (role, expected)
    refs = {}

    def validate(outcome):
        result = read_json(verify_ref(outcome['result_ref'], workspace))
        role, expected = expected_by_role[result['job_id']]
        require(set(result['accounts']) == set(expected), 'pool account scenario inventory changed')
        source = RunStore(Path(outcome['result_ref']['path']).parent)
        proof = {}
        for variant, identity in expected.items():
            ref = result['accounts'][variant]
            require(ref['identity'] == identity and ref['account_id'] == canonical_hash(identity),
                    'pool output full NI changed')
            tables, manifest = source.load_account(ref['account_id'], identity, required=True)
            require(file_hash(source.root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'],
                    'pool account manifest changed')
            audit = prepared[role]['adapter'].audit(tables, prepared[role]['targets'], identity['cost'])
            require(audit.get('status') == 'passed', 'parent original provider audit failed')
            store.copy_account_from(source, ref['account_id'], identity)
            refs[role+':'+variant] = ref
            proof[variant] = {'account_id': ref['account_id'], 'manifest_sha256': ref['manifest_sha256'],
                              'audit': audit, 'tables': manifest['tables']}
        path = Path(root)/('pool-validation-'+result['job_id']+'.json')
        write_json(path, {'status': 'passed', 'role': role, 'accounts': proof,
                          'validation': 'complete NI, original parent audit, NAS account byte copy/readback'})
        return {'correctness_passed': True, 'observation_complete': True,
                'validation_ref': {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}}

    result = pool.run(list(job_refs.values()), validate=validate, pilot=binding['pilot'])
    write_json(Path(root)/'provider-pool-run.json', result)
    require(result['submitted'] == result['requested'] and
            not result.get('dispatch_stopped_reason') and
            all(row['status'] == 'completed' and row['gate_decision']['allowed'] for row in result['results']),
            'provider pool stopped; preserve completed accounts and inspect the saved gate decision')
    return refs


def _parallel_trial_accounts(request, workspace, prepared, work, store, shared_cache):
    """EP-8: replay a trial's pending accounts in planned worker processes; empty when serial.

    Every worker repeats the public preparation of the roles it is given, and each book is
    still looked up, written, read back and published by execute_account in the parent."""
    from ..runner import ACCOUNT_PROCESSES_ALLOWED, AccountWorkers, compute_accounts_parallel
    pending, seen = [], set()
    for role, variant, cost, delay, identity, account_id in work:
        if account_id in seen or (store.root/'accounts'/account_id/'manifest.json').exists() or (
                shared_cache is not None and (Path(shared_cache)/'accounts'/account_id).exists()):
            continue
        seen.add(account_id)
        pending.append({'role': role, 'account_id': account_id, 'identity': identity, 'targets': prepared[role]['targets'],
                        'details': prepared[role]['details'], 'cost': cost, 'delay': delay, 'withdrawal': False})
    if len(pending) < 2:
        return {}
    specs = {role: (provider, request, str(workspace), role) for role, provider in definitions(request).items()}
    with AccountWorkers(ACCOUNT_PROCESSES_ALLOWED, specs, start=False) as workers:
        processes = workers.plan(len(pending))
        if processes < 2:
            return {}
        with store.timed('parallel_accounts', accounts=len(pending), processes=processes, plan=workers.plan_record):
            return compute_accounts_parallel({role: p['adapter'] for role, p in prepared.items()}, pending, workers)


def _parallel_evaluation_audits(store, auditor, jobs, workers):
    """EP-8: audit a trial's saved accounts in planned worker processes; empty when serial.

    Each worker prepares only the fixed auditor's role through the public prepare and must
    match the parent auditor; evaluate applies every check to the results in its own order.
    The auditor's preparation is far less than this parent's, so the probe worker's measured
    memory sizes the plan."""
    from ..runner import audit_accounts_parallel
    if len(jobs) < 2:
        return {}
    processes = workers.plan(len(jobs), probe={'role': jobs[0]['role']})
    if processes < 2:
        return {}
    with store.timed('parallel_audits', accounts=len(jobs), processes=processes, plan=workers.plan_record):
        return audit_accounts_parallel(auditor, jobs, workers)


def compute(request, root, workspace):
    from ..adapters.storage import Snapshot
    require(runtime_identity() == request['runtime'], 'worker runtime differs from frozen evaluator')
    require(environment_identity() == request['environment'], 'worker environment differs from frozen environment')
    require(canonical_hash(request['mandate']) == request['mandate_sha256'], 'frozen mandate changed')
    if request['mandate']['purpose'] == 'research':
        from .provider_binding import require_native_pool_account_storage
        require_native_pool_account_storage(root, root, request.get('account_cache'))
        required_pool = (request['mandate'].get('efficiency_policy', {}).get('require_provider_pool', False) or
                         bool(request['mandate'].get('period_coverage_policy')))
        require(not required_pool or request.get('provider_execution_ref') is not None,
                'native provider pool binding is required before dispatch')
    require(request['trial']['resources']['data_calls'] == 0, 'automatic replay is offline; record backfill separately as a diagnostic')
    for ref in request['data_refs']: verify_ref(ref, workspace)
    store = RunStore(root); prepared = {}; refs = {}
    with Snapshot.reuse_scope():
        for role, provider in definitions(request).items():
            with store.timed('input_prepare', role=role, parent_mechanism=request['trial'].get('direction_id')):
                prepared[role] = prepare(provider, request, workspace, role=role)
    if request['mandate']['purpose'] == 'research':
        from .session import require_session, validate_representative
        from .central_ledger import MySQLResearchLedger
        ledger = MySQLResearchLedger(request['lane'], workspace=workspace)
        state = ledger.status()['state']
        task = require_session(ledger, state, batch=True)
        require(timing_context().get('root_run_id') == task['run_id'], 'execution requires its prepared task context')
        validate_representative(task['validation_ref'], workspace, adapter=prepared['candidate']['adapter'])
    work = []
    for role, provider in definitions(request).items():
        p = prepared[role]
        if role == 'candidate':
            spec = Experiment(**request['experiment'])
            admission = admit_research([spec], p['adapter'].sources, request['trial'].get('reopening'), adapter=p['adapter'])
            write_json(Path(root)/'admission.json', admission)
        else:
            require(p['adapter'].sources == prepared['candidate']['adapter'].sources, 'Base and candidate use different sources')
            require(p['sessions'].equals(prepared['candidate']['sessions']), 'Base and candidate calendars differ')
            require(type(p['adapter']).__name__ == type(prepared['candidate']['adapter']).__name__, 'Base and candidate execution engines differ')
            require(session_identity(p) == session_identity(prepared['candidate']), 'Base and candidate execution session inputs differ')
        for variant, (cost, delay) in variants(request['execution']).items():
            identity = account_request(request, provider, p, cost, delay)
            account_id = canonical_hash(identity)
            work.append((role, variant, cost, delay, identity, account_id))
    store.freeze('workload.json', {'comparisons': [
        {'role': role, 'variant': variant, 'cost': cost, 'delay': delay, 'account_id': account_id,
         'window': request['window'], 'initial_cash': request['execution']['initial_cash']}
        for role, variant, cost, delay, identity, account_id in work],
        'unique_accounts': len({row[-1] for row in work})})
    if request['mandate']['purpose'] == 'research' and task.get('completion_contract'):
        from .session import register_comparison
        register_comparison(ledger, trial_id=request['trial']['trial_id'], account_root=root,
                            accounts={role+':'+variant:{'identity':identity,'account_id':account_id}
                                      for role,variant,cost,delay,identity,account_id in work})
    shared_cache = request.get('account_cache')
    require(shared_cache == request['mandate'].get('account_cache'), 'shared cache differs from frozen mandate')
    if shared_cache is not None:
        require(isinstance(shared_cache, str) and Path(shared_cache).is_absolute(), 'shared cache needs an explicit absolute path')
    if request.get('provider_execution_ref'):
        refs = _compute_with_pool(request, root, workspace, prepared, work, store)
    else:
        require(not request['mandate'].get('efficiency_policy', {}).get('require_provider_pool'),
                'native provider pool binding is required before account dispatch')
        precomputed = _parallel_trial_accounts(request, workspace, prepared, work, store, shared_cache)
        for role, variant, cost, delay, identity, account_id in work:
            p = prepared[role]
            with store.timed('account', role=role+':'+variant, account_id=account_id,
                             parent_mechanism=request['trial'].get('direction_id')) as counters:
                _, refs[role+':'+variant] = execute_account(p['adapter'], store, store, account_id, identity,
                    p['targets'], p['details'], cost=cost, delay=delay, withdrawal=False, shared_cache=shared_cache,
                    **({'precomputed': precomputed.pop(account_id)} if account_id in precomputed else {}))
                counters.update(new_accounts=int(not refs[role+':'+variant]['reused']),
                                reused_accounts=int(refs[role+':'+variant]['reused']))
    write_json(Path(root)/'accounts.json', {'plan_hash': request['trial']['plan_hash'],
        'mandate_sha256': request['mandate_sha256'], 'accounts': refs})


def _evaluation_accounts(request, root, store, bundle, providers, prepared, target, auditor, workers):
    """Every account's identity, manifest and fixed-auditor audit, in the original order of checks."""
    expected_roles = {role+':'+variant for role in providers for variant in variants(request['execution'])}
    require(set(bundle['accounts']) == expected_roles, 'account roles missing or unexpected')
    daily = {}; audits = {}; jobs = []
    for role, provider in providers.items():
        p = prepared[role]
        require(p['adapter'].sources == auditor.sources and p['sessions'].equals(prepared[target]['sessions']), 'comparison conditions differ')
        require(session_identity(p) == session_identity(prepared[target]), 'comparison execution session inputs differ')
        for variant, (cost,delay) in variants(request['execution']).items():
            key = role+':'+variant; ref = bundle['accounts'][key]
            identity = account_request(request, provider, p, cost, delay)
            require(identity == ref['identity'] and canonical_hash(identity) == ref['account_id'], 'account does not match frozen strategy/Base', role=key)
            require(file_hash(root/'accounts'/ref['account_id']/'manifest.json') == ref['manifest_sha256'], 'account manifest changed')
            jobs.append({'key': key, 'role': target, 'source_role': role, 'account_id': ref['account_id'],
                         'identity': identity, 'root': str(root), 'targets': p['targets'], 'cost': cost})
    # EP-8: the same load and fixed-auditor audit of every account, in planned processes.
    audited = _parallel_evaluation_audits(store, auditor, jobs, workers)
    for job in jobs:
        key, p = job['key'], prepared[job['source_role']]
        if key in audited:
            audit, daily_equity, _ = audited[key]
        else:
            tables, _ = store.load_account(job['account_id'], job['identity'], required=True)
            audit, daily_equity = auditor.audit(tables, p['targets'], job['cost']), tables['daily_equity']
        require(audit.get('status') == 'passed', 'fixed Base auditor did not pass', role=key)
        audits[key] = audit
        frame = daily_equity.copy(); frame['trade_date'] = pd.to_datetime(frame['trade_date'])
        frame = frame.set_index('trade_date')
        require(frame.index.equals(p['sessions']), 'daily account has gaps, duplicates or extra sample')
        daily[key] = frame.daily_return
    return audits, daily


def evaluate(request, root, workspace):
    """Rebuild identity and audit through the frozen Base, never submitted metrics."""
    require(runtime_identity() == request['runtime'], 'fixed evaluator changed')
    require(environment_identity() == request['environment'], 'fixed evaluator environment changed')
    require(canonical_hash(request['mandate']) == request['mandate_sha256'], 'frozen mandate changed')
    for ref in request['data_refs']: verify_ref(ref, workspace)
    root = Path(root); store = RunStore(root); bundle = read_json(root/'accounts.json')
    require(bundle['plan_hash'] == request['trial']['plan_hash'] and bundle['mandate_sha256'] == request['mandate_sha256'], 'account bundle belongs to a different trial/Base')
    providers = definitions(request)
    target = request['mandate']['target']
    from ..adapters.storage import Snapshot
    from ..runner import ACCOUNT_PROCESSES_ALLOWED, AccountWorkers
    # EP-8: audit workers prepare only the fixed auditor; one starts now, overlapping the parent's preparation.
    with AccountWorkers(ACCOUNT_PROCESSES_ALLOWED, {target: (providers[target], request, str(workspace), target)},
                        start=False) as workers:
        workers.start_probe({'role': target})
        with Snapshot.reuse_scope():
            prepared = {role: prepare(p, request, workspace) for role,p in providers.items()}
        auditor = prepared[target]['adapter']
        audits, daily = _evaluation_accounts(request, root, store, bundle, providers, prepared, target, auditor, workers)
    m = request['mandate']; stat = m['statistics']; c = m['criteria']; checks = {}; comparisons = {}
    checks['enough_sessions'] = len(daily['candidate:normal']) >= stat['min_sessions']
    for role in m['benchmarks']:
        comparisons[role] = {}
        for variant in variants(request['execution']):
            pair = paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
            comparisons[role][variant] = pair
            if role == 'mechanism_control': continue
            prefix = role+':'+variant+':'
            checks[prefix+'return'] = pair['annual_return_gap'] >= (c['min_annual_return_gap'] if variant == 'normal' else c['min_stress_return_gap'])
            checks[prefix+'volatility'] = pair['volatility_increment'] <= c['max_volatility_increment']
            checks[prefix+'drawdown'] = pair['drawdown_increment'] <= c['max_drawdown_increment']
            if variant == 'normal':
                a,b = pair['candidate']['sharpe'],pair['control']['sharpe']
                checks[prefix+'sharpe'] = a is not None and b is not None and a-b >= c['min_sharpe_gap']
    for role in providers:
        if role.startswith('control:'):
            comparisons[role] = {variant:paired_metrics(daily['candidate:'+variant], daily[role+':'+variant])
                                 for variant in variants(request['execution'])}
    qualification = {'checks': {}, 'limitations': ['No frozen lane execution qualification provider'], 'eligible': False}
    if m.get('qualification') is not None:
        qualification = provider_call(m['qualification'], {**request, 'accounts_root': str(root),
            'accounts': bundle['accounts'], 'comparisons': comparisons, 'audits': audits}, workspace)
    required_checks = ['point_in_time', 'execution', 'capacity', 'risk_exposure', 'negative_controls', 'switching']
    if request['trial']['kind'] == 'confirmation': required_checks.append('shadow')
    for name in required_checks:
        checks['qualification:'+name] = qualification.get('checks', {}).get(name) is True
    for name, passed_check in qualification.get('checks', {}).items():
        checks['qualification:'+name] = passed_check is True
    if request['trial']['kind'] == 'confirmation' and m['purpose'] == 'research':
        for name in ['shadow', 'switching', 'rollback']:
            ref = qualification.get('handoff_refs', {}).get(name)
            checks['handoff:'+name] = ref is not None
            if ref is not None: verify_ref(ref, workspace)
    inference = {}
    if checks['enough_sessions']:
        for role in m['benchmarks']:
            if role == 'mechanism_control': continue
            evidence = block_evidence(daily['candidate:normal']-daily[role+':normal'],
                block=stat['block_sessions'], draws=stat['bootstrap_draws'], seed=731)
            # Fixed maximum number of confirmation looks across the whole lane
            # ledger. This is not a correction for all exploratory data mining.
            if request['trial']['kind'] == 'confirmation':
                evidence['sample_status'] = 'registered prospective window; validity still depends on lane PIT and frozen implementation'
                checks[role+':confirmation'] = evidence['one_sided_p'] <= stat['alpha']/stat['max_confirmations']
            inference[role] = evidence
    passed = all(checks.values())
    if not passed:
        if any(not v for k,v in checks.items() if k.startswith(('qualification:','handoff:'))): status = 'blocked_qualification'
        elif not checks['enough_sessions']: status = 'inconclusive'
        else: status = 'not_better'
    elif request['trial']['kind'] == 'confirmation':
        status = 'fixture_passed' if m['purpose'] == 'engineering_fixture' else 'review_ready'
    else:
        status = 'promising'
    result = {'status': status, 'checks': checks, 'comparisons': comparisons, 'inference': inference,
        'qualification': qualification, 'plan_hash': request['trial']['plan_hash'],
        'mandate_sha256': request['mandate_sha256'], 'runtime_sha256': canonical_hash(request['runtime']),
        'accounts_sha256': file_hash(root/'accounts.json'), 'deployment_allowed': False,
        'evaluator_path':str(Path(__file__).resolve()),
        'purpose': m['purpose'], 'limits': ['No production permission or automatic champion update',
            'Historical trial inventory is incomplete; exploratory significance is not a replacement certificate',
            'Qualification code is trusted and pinned, not a sandbox against a privileged file owner']}
    return result


def complete_evaluation(ledger, token, root, *, usage, reflection):
    required_reflection = ['observed','explanation','next_action','memory_application']
    from .contracts import required
    required(reflection, required_reflection)
    current = ledger.status()['state']; t = ledger._owned(current, token)
    request = request_for(current, current['lease']['trial_id'], ledger.workspace)
    result = evaluate(request, root, ledger.workspace)
    report_path = Path(root)/'evaluation.json'; write_json(report_path, result)
    RunStore(root).event('evidence_available', trial_id=request['trial']['trial_id'], evidence_path=str(report_path))
    return _commit_evaluation(ledger, token, root, result, usage=usage, reflection=reflection)


def _commit_evaluation(ledger, token, root, result, *, usage, reflection, sealed=False):
    from .workflow import persistent_value, evidence_status, validate_reflection
    from .publication import seal, anchored
    result, usage, reflection = map(persistent_value, (result, usage, reflection))
    current = ledger.status()['state']; t = ledger._owned(current, token)
    validate_reflection(t, ledger.mandate(current), reflection)
    version = current['versions'][t['version']]
    require(version['runtime'] == runtime_identity(), 'evaluator changed before result commit')
    for provider in version['mandate']['benchmarks'].values():
        verify_provider(provider, ledger.workspace)
        for ref in provider.get('reference_refs',[]): verify_ref(ref, ledger.workspace)
    require(result['plan_hash'] == t['plan_hash'] and result['mandate_sha256'] == version['sha256'] and
            result['runtime_sha256'] == canonical_hash(version['runtime']), 'evaluation belongs to a different plan/Base/runtime')
    require(result['accounts_sha256'] == file_hash(Path(root)/'accounts.json'), 'accounts changed after evaluation')
    report_path = Path(root)/'evaluation.json'
    require(read_json(report_path) == result, 'evaluation file differs from the computed result')
    if t['kind'] == 'confirmation':
        write_json(Path(root)/'review_packet.json', {'outcome':result, 'mandate':version['mandate'],
            'strategy':t['candidate'], 'window':t['window'], 'data_refs':t.get('sealed_data_refs',[]),
            'data_contract_ref':t.get('data_contract_ref'), 'account_bundle':read_json(Path(root)/'accounts.json'),
            'environment':version['environment'], 'code_identity':version['runtime'],
            'ledger_trial':t['trial_id'], 'deployment_allowed':False,
            'next_action':'Review qualification, shadow, switching and rollback evidence; production requires explicit authorization'})
    if sealed:
        payload = anchored(ledger, current, t['trial_id'])
        require(payload['kind'] == 'evaluation' and payload['result'] == result, 'sealed evaluation changed')
        artifact_ref = payload.get('artifact_ref')
    else:
        artifact_ref = ledger.store.freeze_tree(root) if getattr(ledger,'central_lane',None) else None
        seal(ledger, token, root, kind='evaluation', result=result, usage=usage,
             reflection=reflection, artifact_ref=artifact_ref)
    def change(s):
        trial = ledger._owned(s, token)
        require(trial['plan_hash'] == t['plan_hash'] and trial['version'] == s['active_version'], 'stale candidate/Base')
        ledger._settle(s, trial, usage)
        # A continued task may execute in several workspaces. Keep this
        # attempt's declared location; SHA recovery handles later retirement.
        ref_path = str(report_path.resolve())
        trial.update(status='completed', outcome=result, reflection=reflection,
            evaluation_ref={'path': ref_path, 'sha256': file_hash(report_path)})
        trial['evidence_status'] = evidence_status(result)
        trial['archive_status'] = 'archived' if artifact_ref is not None else 'fixture_local'
        if artifact_ref is not None: trial['artifact_manifest_ref'] = artifact_ref
        trial['attempts'][-1]['status'] = 'completed'; s['lease'] = None
        if result['status'] in ['review_ready','fixture_passed'] and s['mode'] != 'paused': s['mode'] = result['status']
        s['next_reason'] = reflection['explanation']; s['next_action'] = reflection['next_action']
        s['notifications'].append({'mode': s['mode'], 'trial_id': t['trial_id'], 'result': result['status']})
    return ledger._change('evaluated', {'token': token, 'report_sha256': file_hash(report_path)}, change)


def size_bytes(root):
    return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file())


def run_trial(ledger, trial_id, *, owner='agent'):
    """One bounded subprocess; an external agent owns the next research decision."""
    s = ledger.status()['state']; t = s['trials'][trial_id]
    require(t['kind'] != 'diagnostic', 'diagnostics use claim/finish with hashed evidence')
    request = request_for(s, trial_id, ledger.workspace)
    lease = ledger.claim(trial_id, owner=owner); token = lease['token']
    # An expired process may still be alive. Its output directory must never be
    # shared with a new fencing token, even though both attempts retain trial ID.
    root = ledger.path.parent/'runs'/trial_id/token
    start = time.monotonic(); proc = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        # Attempts retain one statistical identity and separate physical outputs.
        frozen = {**request, 'trial': {k:v for k,v in t.items() if k not in ['status','attempts','outcome']}}
        RunStore(root).freeze('request.json', frozen)
        (root/'failure.json').unlink(missing_ok=True)
        with (root/'worker.log').open('ab') as log:
            env = os.environ.copy()
            from ..adapters.storage import timing_context
            env['QR_RESEARCH_CONTEXT'] = json.dumps({**timing_context(),
                'run_id': timing_context().get('run_id', trial_id), 'lane': s['lane'], 'trial_id': trial_id})
            # A parent loaded from an isolated wheel must spawn that exact
            # package too, rather than silently returning to an editable install.
            env['PYTHONPATH'] = os.pathsep.join([str(Path(__file__).resolve().parents[2]), env.get('PYTHONPATH','')])
            proc = subprocess.Popen([sys.executable, '-m', 'quant_research.continuity.worker',
                '--request', str(root/'request.json'), '--out', str(root), '--workspace', str(ledger.workspace)],
                stdout=log, stderr=subprocess.STDOUT, env=env)
            last_heartbeat = start
            while proc.poll() is None:
                elapsed = time.monotonic()-start
                if elapsed > t['resources']['seconds'] or size_bytes(root) > t['resources']['storage_bytes']:
                    proc.kill(); proc.wait()
                    ledger.fail(token, kind='budget', reason='worker exceeded its reserved time or storage')
                    return ledger.handoff(compact=True)
                if time.monotonic()-last_heartbeat > 25:
                    ledger.heartbeat(token); last_heartbeat = time.monotonic()
                time.sleep(.1)
        if proc.returncode:
            failure = read_json(root/'failure.json') if (root/'failure.json').exists() else {'kind':'implementation','reason':'worker exited without a completion receipt; inspect worker.log'}
            ledger.fail(token, kind=failure['kind'], reason=failure['reason'])
            return ledger.handoff(compact=True)
        # The bounded child executes the fixed evaluator after replay, rebuilding
        # and auditing accounts through the frozen Base. Parent only commits the
        # resulting evidence under the current fencing token.
        ledger.heartbeat(token)
        if time.monotonic()-start > t['resources']['seconds'] or size_bytes(root) > t['resources']['storage_bytes']:
            ledger.fail(token, kind='budget', reason='completed worker exceeded its resource reservation')
            return ledger.handoff(compact=True)
        result = _commit_evaluation(ledger, token, root, read_json(root/'evaluation.json'), usage={'seconds':time.monotonic()-start,
            'data_calls':0,'storage_bytes':size_bytes(root)}, reflection={'observed':'fixed account evaluation completed',
            'explanation':'Economic reflection is pending; inspect failed checks before choosing another experiment.',
            'next_action':'record reflection', 'memory_application':t['memory_application'], 'pending':True})
        return {'outcome': result['state']['trials'][trial_id]['outcome'], 'handoff': ledger.handoff(compact=True)}
    except BaseException as exc:
        if proc is not None and proc.poll() is None: proc.kill(); proc.wait()
        current = ledger.status()['state']
        if current['lease'] is not None and current['lease']['token'] == token:
            try: ledger.fail(token, kind='implementation', reason=str(exc))
            except EvidenceError: pass  # An expired worker cannot mutate newer ownership.
        raise
