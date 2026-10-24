"""Bind the process transport and a separate delivery clock to an existing task.

These are dispatch brakes, not owner/CP/publication authority.  Nothing here
creates a research session or changes a financial definition.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import platform
import time

from ..adapters.performance_gate import PerformanceGate
from ..adapters.storage import RunStore, file_hash, read_json, write_json
from ..core.experiment import canonical_hash
from ..core.nas_paths import resolved_nas_unc
from .contracts import require, verify_ref


def reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def require_native_pool_account_storage(parent_root, cache_root, shared_cache):
    """Reject local controller/account destinations before native research copies."""
    for name, original in (('parent output root', parent_root),
                           ('parent account root', cache_root),
                           ('shared account cache', shared_cache)):
        if original is None:
            require(name == 'shared account cache', 'native parent/account root is required')
            continue
        require(isinstance(original, (str, Path)) and Path(original).is_absolute(),
                'native account destination needs an absolute path', destination=name)
        resolved = resolved_nas_unc(original)
        require(resolved is not None,
                'native research output/account destination must resolve to NAS',
                destination=name, path=str(original), resolved=str(resolved))


def _read(ref, workspace):
    require(isinstance(ref, dict) and set(ref) == {'path', 'sha256', 'bytes'},
            'provider execution evidence needs path/sha256/bytes')
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref['bytes'], 'provider execution evidence length changed')
    return read_json(path)


def load_binding(ref, workspace, *, lane):
    binding = _read(ref, workspace)
    require(set(binding) == {'schema', 'profile_ref', 'jobs_ref', 'closure_group', 'pilot'} and
            binding['schema'] == 'native_provider_execution_binding_v1' and
            type(binding['pilot']) is bool, 'unknown provider execution binding')
    from .provider_pool import ProviderPool, _comparison_models
    pool = ProviderPool(binding['profile_ref'], workspace)
    group = binding['closure_group']
    require(isinstance(group, dict) and set(group) == {
        'lane', 'model_key', 'comparable_key', 'entry_version', 'acceptance_ref',
        'baseline_ref', 'max_inflight', 'output_root'} and group['lane'] == lane and
        group['entry_version'] == pool.entry_version and
        group['model_key'] in pool.core['approved_models'] and
        pool.core['approved_models'][group['model_key']]['lane'] == lane,
        'delivery clock must bind this exact native model and entry version')
    require(group['comparable_key'] not in {g['comparable_key'] for g in pool.envelope['groups'].values()} and
            type(group['max_inflight']) is int and 1 <= group['max_inflight'] <= 3,
            'delivery and compute require separate comparable clocks')
    require(resolved_nas_unc(group['output_root']) is not None,
            'delivery observations must go directly to NAS')
    jobs = _read(binding['jobs_ref'], workspace)
    require(set(jobs) == {'schema', 'comparisons'} and
            jobs['schema'] in ('native_provider_execution_jobs_v1',
                               'native_provider_execution_jobs_v2') and
            isinstance(jobs['comparisons'], dict) and jobs['comparisons'],
            'provider execution needs a finite comparison/job inventory')
    for value in jobs['comparisons'].values():
        role_models = _comparison_models(value, jobs['schema'])
        require(value['model_key'] == group['model_key'] and
                all(model in pool.core['approved_models'] and
                    pool.core['approved_models'][model]['lane'] == lane
                    for model in role_models.values()),
                'cohort primary and every finite Base compute model must be approved in one lane')
        # Role refs are checked for exact shape above. Selected job bytes are
        # checked by Pool immediately before prepare, not for every future cell.
    return binding, pool, jobs


def extend_binding(previous_ref, next_ref, body, state, workspace):
    """Append frozen cells without changing their fixed execution baseline.

    Existing reservations retain their original binding reference. Therefore an
    extension is possible only between closed comparisons, never during work.
    """
    next_binding, next_pool, next_jobs = load_binding(next_ref, workspace, lane=state['lane'])
    require(not state.get('lease') and not state.get('pending') and not body.get('pending') and
            not any(t['status'] in ('retryable', 'running') for t in state['trials'].values()),
            'finish or recover active work before extending provider authorization')
    delivered = {d.get('comparison_id') for d in body.get('deliveries', [])}
    require(all(s['comparison_id'] in delivered for s in body.get('comparisons', [])),
            'finish existing comparison observations before extending provider authorization')
    require(all(key in next_jobs['comparisons'] for key, trial in state['trials'].items()
                if trial['status'] == 'planned'),
            'planned trials must already have frozen provider jobs')
    if previous_ref is None or previous_ref == next_ref:
        return
    previous, old_pool, old_jobs = load_binding(previous_ref, workspace, lane=state['lane'])
    old_group = previous['closure_group']
    old_delivery = old_pool.gate.check(old_group['lane'], old_group['comparable_key'], old_pool.entry_version)
    require(old_delivery['pending_count'] == 0,
            'close original provider delivery reservations before appending authorization')
    require(old_pool.entry_version == next_pool.entry_version and old_pool.core == next_pool.core and
            previous['closure_group'] == next_binding['closure_group'],
            'execution rules, concurrency and fixed compute/delivery baselines cannot change on append')
    require(not (previous['pilot'] is False and next_binding['pilot'] is True),
            'a completed pilot cannot be restarted by appending authorization')
    for name in ('gate_root', 'output_root', 'parent_writer_authority_ref', 'groups'):
        require(old_pool.envelope[name] == next_pool.envelope[name],
                'append cannot change provider execution locations, authority or gate evidence', field=name)
    for model, authorization in old_pool.envelope['authorizations'].items():
        target = next_pool.envelope['authorizations'][model]
        require(all(set(values) <= set(target[name]) for name, values in authorization.items()),
                'append cannot remove previous cell authorization')
    require(all(next_jobs['comparisons'].get(key) == value for key, value in old_jobs['comparisons'].items()),
            'append cannot alter or remove a previously frozen comparison/job')


def require_binding(body, mandate, workspace, *, dispatch=False):
    ref = body.get('provider_execution_ref')
    required = (mandate.get('efficiency_policy', {}).get('require_provider_pool', False) or
                (mandate.get('purpose') == 'research' and bool(mandate.get('period_coverage_policy'))))
    require(not required or ref is not None, 'native provider pool binding is required before dispatch')
    if ref is None:
        return None
    binding, pool, jobs = load_binding(ref, workspace, lane=body['lane'])
    # Publication and already-running work can close even after a stop.  A
    # recorded review never substitutes for a positive new-dispatch decision.
    if dispatch:
        from .provider_pool import _comparison_models
        used_models = {model for comparison in jobs['comparisons'].values()
                       for model in _comparison_models(comparison, jobs['schema']).values()}
        for model_key in sorted(used_models):
            group = pool.envelope['groups'][model_key]
            decision = pool.gate.register(group['lane'], group['comparable_key'], pool.entry_version,
                group['acceptance_ref'], stage='compute', max_inflight=pool.core['max_workers'],
                baseline_ref=group['baseline_ref'])
            require(decision['allowed'], 'provider compute dispatch is blocked', model=model_key,
                    decision=decision)
        group = binding['closure_group']
        gate = PerformanceGate(pool.envelope['gate_root'])
        decision = gate.register(group['lane'], group['comparable_key'], group['entry_version'],
            group['acceptance_ref'], stage='research_delivery', max_inflight=group['max_inflight'],
            baseline_ref=group['baseline_ref'])
        require(decision['allowed'], 'native delivery dispatch is blocked', decision=decision)
    return binding, pool, jobs


def _completed_carry(ref, link, spec, body, workspace, previous_ref, next_ref, old_jobs, new_jobs):
    """Carry a closed comparison unchanged; it never becomes dispatchable again."""
    from .session import _workload_inventory
    row = _read(ref, workspace)
    require(set(row) == {'schema', 'author', 'old_binding_ref', 'new_binding_ref',
                        'comparison_id', 'workload_ref', 'delivery'} and
            row['schema'] == 'native_completed_binding_carry_v1' and row['author'] == '/root' and
            row['old_binding_ref'] == previous_ref and row['new_binding_ref'] == next_ref and
            row['comparison_id'] == link['old_comparison_id'] == link['new_comparison_id'] and
            link['old_plan_ref'] == link['new_plan_ref'] and link['failure_ref'] is None and
            canonical_hash(old_jobs) == canonical_hash(new_jobs) and
            row['workload_ref'] == spec['workload_ref'], 'completed carry changed an original plan or job')
    delivery = row['delivery']
    require(delivery in body['deliveries'] and delivery.get('comparison_id') == row['comparison_id'] and
            delivery.get('status') == 'completed' and delivery.get('economic_review_ref'),
            'completed carry needs the original complete economic delivery')
    verify_ref(delivery['result_ref'], workspace)
    review = read_json(verify_ref(delivery['economic_review_ref'], workspace))
    require(review.get('complete') is True, 'completed carry review is incomplete')
    original_manifests = {r['sha256'] for r in review.get('account_refs', [])
                          if Path(r['path']).name == 'manifest.json'}
    require(original_manifests, 'completed carry lacks original reviewed manifest hashes')
    accounts, _, _ = _workload_inventory(spec, workspace)
    store, seen = RunStore(spec['account_root']), set()
    for account in accounts.values():
        aid, identity = account['account_id'], account['identity']
        require(canonical_hash(identity) == aid, 'completed carry full NI changed')
        if aid in seen:
            continue
        tables, manifest = store.load_account(aid, identity, required=True)
        require(canonical_hash(manifest['identity']) == aid and
                file_hash(store.root/'accounts'/aid/'manifest.json') in original_manifests and
                manifest['audit'].get('status') == 'passed' and tables and
                (not spec.get('required_tables') or set(tables) == set(spec['required_tables'])),
                'completed carry original books or audit missing')
        seen.add(aid)


def _unsubmitted_repair(ref, link, spec, body, workspace, previous_ref, next_ref, old_pool, old_jobs):
    """Recover a user-interrupted parent only when no worker was ever submitted."""
    row = _read(ref, workspace)
    require(set(row) == {'schema', 'author', 'old_binding_ref', 'new_binding_ref',
                        'old_comparison_id', 'new_comparison_id', 'failure_ref'} and
            row['schema'] == 'native_unsubmitted_interruption_successor_v1' and row['author'] == '/root' and
            row['old_binding_ref'] == previous_ref and row['new_binding_ref'] == next_ref and
            row['old_comparison_id'] == link['old_comparison_id'] and
            row['new_comparison_id'] == link['new_comparison_id'] and row['failure_ref'] == link['failure_ref'],
            'unsubmitted repair is not linked to the original interrupted comparison')
    failure = _read(row['failure_ref'], workspace)
    require(failure.get('schema') == 'Root_original_user_interruption_recovery_fact_v1' and
            failure.get('author') == '/root' and failure.get('status') == 'blocked' and
            failure.get('delivery_comparison_id') == row['old_comparison_id'] and
            failure.get('workload_ref') == spec['workload_ref'] and
            failure.get('original_binding_ref') == previous_ref and
            all(type(failure.get(k)) is int and failure[k] == 0
                for k in ('new_account_manifests_found', 'new_financial_calls')) and
            failure.get('automatic_retry') is False and
            any(d.get('comparison_id') == row['old_comparison_id'] and d.get('status') == 'blocked' and
                d.get('result_ref') == row['failure_ref'] for d in body['deliveries']),
            'unsubmitted interruption lacks its original closed failure')
    original_root = Path(spec['account_root'])
    if original_root.exists():
        require(all(p.name == 'accounts' and p.is_dir() and not any(p.iterdir())
                    for p in original_root.iterdir()), 'unsubmitted interruption contains saved accounts')
    require(not Path(spec['result_path']).exists(), 'interrupted comparison already has a result')
    declared = failure.get('original_worker_roots')
    require(isinstance(declared, list) and len(declared) == len(old_jobs['jobs']),
            'unsubmitted interruption lacks every original worker')
    for job_ref in old_jobs['jobs'].values():
        job = _read(job_ref, workspace)
        root = Path(old_pool.envelope['output_root']) / job['job_id']
        require(not root.exists() and any(d.get('job_ref') == job_ref and d.get('job_id') == job['job_id'] and
                d.get('original_worker_root') == str(root) and d.get('exists') is False for d in declared),
                'unsubmitted interruption has worker output; use exact saved resume instead')
        group = old_pool.envelope['groups'][job['model_key']]
        journal = old_pool.gate._folder(group['lane'], group['comparable_key']) / 'events.jsonl'
        require(json.dumps(job['job_id'], ensure_ascii=False) not in journal.read_text(encoding='utf-8'),
                'original Gate records this job; unsubmitted recovery is forbidden')


def _carried_comparison(body, comparison_id):
    return any(comparison_id in r.get('completed_carry_refs', {}) and
               r['next_binding_ref'] == body.get('provider_execution_ref')
               for r in body.get('provider_execution_repairs', []))


def _point_model_admission(admission_ref, old_pool, pool, workspace):
    """The authorized AER true Base addition; ordinary repairs stay immutable."""
    evidence = _read(admission_ref, workspace)
    require(set(evidence) == {'schema', 'author', 'authorization_ref', 'contract_ref',
                             'model_key', 'new_group_ref', 'validation_ref'} and
            evidence['schema'] == 'native_provider_point_model_admission_v1' and
            evidence['author'] == '/root', 'unknown point model admission')
    model = evidence['model_key']
    authorization = _read(evidence['authorization_ref'], workspace)
    require(model == 'AER2024_true_Base3_054ad8556b' and
            authorization.get('schema') == 'round13_point_model_admission_user_authorization' and
            authorization.get('author') == '/root' and authorization.get('model_key') == model and
            authorization.get('user_answer') == '授权独立 Base 定点准入',
            'model addition lacks the exact user point authorization')
    original = _read(evidence['contract_ref'], workspace)
    contract = original['execution_contract']
    require(model == 'AER2024_true_Base3_' + canonical_hash(contract)[:10] and
            original.get('provider_code_and_original_Base_unchanged') is True and
            original.get('financial_calls') == original.get('production_writes') == 0,
            'point admission changed the actual original Base contract')
    old_models, models = old_pool.core['approved_models'], pool.core['approved_models']
    require(set(models) == set(old_models) | {model} and model not in old_models and
            all(canonical_hash(models[key]) == canonical_hash(value) for key, value in old_models.items()) and
            canonical_hash(models[model]) == canonical_hash(
                {'lane': 'adaptive_etf_rotation', 'execution_contract': contract}),
            'point admission may only add the authorized Base; old models are immutable')
    require(set(pool.envelope['groups']) == set(old_pool.envelope['groups']) | {model},
            'point admission changed an unrelated compute group')
    group = _read(evidence['new_group_ref'], workspace)
    require(group == pool.envelope['groups'][model] and group['baseline_ref'] is None and
            group['comparable_key'] not in
            {g['comparable_key'] for g in old_pool.envelope['groups'].values()},
            'new Base must have its own original first-five calibration')
    validation = _read(evidence['validation_ref'], workspace)
    require(validation.get('schema') == 'native_point_model_validation_v1' and
            validation.get('model_key') == model and
            validation.get('contract_ref') == evidence['contract_ref'] and
            validation.get('all_fields_exact') is True and
            validation.get('timing_gate_passed') is True and
            validation.get('all_downstream_prewrite_passed') is True,
            'point model admission requires exact, timing and downstream evidence')
    for key in ('exact_result_ref', 'timing_result_ref', 'downstream_result_ref'):
        result = _read(validation[key], workspace)
        require(result.get('status') == 'passed', 'point model validation did not pass', field=key)
    accepted = _read(group['acceptance_ref'], workspace)
    require(accepted.get('point_model_validation_ref') == evidence['validation_ref'],
            'new group acceptance does not bind the validated point model')
    folder = pool.gate._folder(group['lane'], group['comparable_key'])
    current = pool.gate._load(folder)['state']
    require(current['entry_version'] == pool.entry_version and
            current['acceptance_ref'] == group['acceptance_ref'] and
            current['baseline'] is current['baseline_source_ref'] is current['block'] is None and
            current['max_inflight'] == pool.core['max_workers'] and
            current['parallel_pilot'] is False and
            all(current[key] == 0 for key in ('successful_cells', 'failed_attempts',
                'unknown_attempts', 'window_count', 'recovery_count')) and
            all(not current[key] for key in ('baseline_pending', 'window_pending',
                'recent_windows', 'pending')) and not (folder / 'completed.jsonl').read_bytes(),
            'new Base calibration must be genuinely unused; old counts cannot be moved')
    return model


def repair_binding(previous_ref, next_ref, body, state, workspace, repair_ref):
    """Explicit runtime-only repair after a closed partial failure.

    Ordinary append stays immutable. This route preserves every original job,
    comparison and gate byte prefix and verifies the finite old/new economic
    mapping before replacing the task's transport reference.
    """
    from .provider_pool import _resume_financial_projection
    repair = _read(repair_ref, workspace)
    fields = {'schema', 'author', 'previous_binding_ref', 'next_binding_ref',
              'reason', 'change_ref', 'gate_transitions', 'comparison_links', 'resume_refs'}
    zero_repair = repair.get('schema') == 'native_provider_execution_repair_v2'
    model_repair = repair.get('schema') == 'native_provider_execution_model_admission_v1'
    carry_repair = repair.get('schema') == 'native_provider_execution_repair_v3' or model_repair
    extra = ({'zero_account_repair_refs'} if zero_repair else
             {'completed_carry_refs', 'unsubmitted_repair_refs'} if carry_repair else set())
    if model_repair:
        extra |= {'model_admission_ref'}
    require(set(repair) == fields | extra and
            repair['schema'] in ('native_provider_execution_repair_v1', 'native_provider_execution_repair_v2',
                                 'native_provider_execution_repair_v3',
                                 'native_provider_execution_model_admission_v1') and
            repair['author'] == '/root' and isinstance(repair['reason'], str) and repair['reason'].strip() and
            repair['previous_binding_ref'] == previous_ref and repair['next_binding_ref'] == next_ref and
            previous_ref != next_ref, 'provider repair needs an explicit original and repaired binding')
    zero_refs = repair.get('zero_account_repair_refs', {})
    carry_refs, unsubmitted_refs = (repair.get(k, {}) for k in ('completed_carry_refs', 'unsubmitted_repair_refs'))
    require(isinstance(carry_refs, dict) and isinstance(unsubmitted_refs, dict) and
            not set(carry_refs).intersection(unsubmitted_refs) and
            not (set(carry_refs) | set(unsubmitted_refs)).intersection(set(zero_refs) | set(repair['resume_refs'])),
            'completed, unsubmitted and saved recovery modes must be disjoint')
    require(isinstance(zero_refs, dict) and (not zero_repair or zero_refs) and
            not set(zero_refs).intersection(repair['resume_refs']),
            'zero-account successor cannot borrow a partial saved resume')
    _read(repair['change_ref'], workspace)
    require(not state.get('lease') and not state.get('pending') and not body.get('pending') and
            not any(t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values()),
            'provider repair requires idle original execution')
    delivered = {d.get('comparison_id') for d in body.get('deliveries', [])}
    require(all(s['comparison_id'] in delivered for s in body.get('comparisons', [])),
            'close original delivery observations before provider repair')
    old, old_pool, old_jobs = load_binding(previous_ref, workspace, lane=state['lane'])
    new, pool, jobs = load_binding(next_ref, workspace, lane=state['lane'])
    if model_repair:
        _point_model_admission(repair['model_admission_ref'], old_pool, pool, workspace)
    excluded_core = {'runtime', 'approved_models'} if model_repair else {'runtime'}
    require(old_pool.entry_version != pool.entry_version and
            canonical_hash({k:v for k,v in old_pool.core.items() if k not in excluded_core}) ==
            canonical_hash({k:v for k,v in pool.core.items() if k not in excluded_core}) and old['pilot'] == new['pilot'],
            'provider repair may only change runtime, not economics, models, environment or worker count')
    require(old_pool.envelope['gate_root'] == pool.envelope['gate_root'] and
            old_pool.envelope['output_root'] != pool.envelope['output_root'] and
            old['closure_group']['output_root'] != new['closure_group']['output_root'],
            'provider repair must preserve the gate and retain distinct old attempt outputs')
    require(old_pool.envelope['parent_writer_authority_ref'] == pool.envelope['parent_writer_authority_ref'],
            'provider repair cannot replace Root authority')
    if not model_repair:
        require(set(old_pool.envelope['groups']) == set(pool.envelope['groups']), 'provider repair changed models')
    pairs = []
    for model, group in old_pool.envelope['groups'].items():
        target = pool.envelope['groups'][model]
        require({k:v for k,v in group.items() if k != 'acceptance_ref'} ==
                {k:v for k,v in target.items() if k != 'acceptance_ref'},
                'repair changed compute comparability, concurrency or baseline')
        pairs.append((group, target, pool.core['max_workers']))
    a, b = old['closure_group'], new['closure_group']
    excluded = {'entry_version', 'acceptance_ref', 'output_root'}
    require({k:v for k,v in a.items() if k not in excluded} ==
            {k:v for k,v in b.items() if k not in excluded}, 'repair changed delivery comparability or baseline')
    pairs.append(({**a, 'stage':'research_delivery'}, {**b, 'stage':'research_delivery'}, b['max_inflight']))
    transitions = repair['gate_transitions']
    require(isinstance(transitions, list) and len(transitions) == len(pairs) and
            len({t['comparable_key'] for t in transitions}) == len(pairs), 'every original gate needs one transition')
    for original, target, limit in pairs:
        selected = [t for t in transitions if t['comparable_key'] == original['comparable_key']]
        require(len(selected) == 1, 'missing original gate transition')
        t = selected[0]
        require(set(t) == {'comparable_key', 'before_state_ref', 'before_events_ref',
                           'before_index_ref', 'transition_ref'}, 'unknown gate transition evidence')
        before = _read(t['before_state_ref'], workspace)['state']
        _read(t['transition_ref'], workspace)
        folder = pool.gate._folder(original['lane'], original['comparable_key'])
        decision = pool.gate.check(original['lane'], original['comparable_key'], pool.entry_version)
        require(decision['allowed'] and decision['pending_count'] == 0,
                'provider repair requires actual recovered or unused-upgraded original gates')
        current = read_json(folder/'state.json')['state']
        require(before['entry_version'] == old_pool.entry_version and
                before['acceptance_ref'] == original['acceptance_ref'] and
                current['entry_version'] == pool.entry_version and
                current['acceptance_ref'] == target['acceptance_ref'] and
                current['max_inflight'] == limit, 'gate entry/acceptance linkage changed')
        for key in ('lane', 'comparable_key', 'stage', 'max_inflight', 'parallel_pilot',
                    'baseline_source_ref', 'baseline', 'baseline_pending', 'successful_cells',
                    'failed_attempts', 'unknown_attempts', 'window_count'):
            require(canonical_hash(before[key]) == canonical_hash(current[key]),
                    'repair reset original gate history or samples', field=key)
        require(not before['pending'] and current['recovery_count'] ==
                before['recovery_count'] + int(before['block'] is not None), 'repair lost original recovery count')
        for name, key in (('events.jsonl','before_events_ref'), ('completed.jsonl','before_index_ref')):
            evidence = t[key]
            old_path = verify_ref(evidence, workspace)
            require(old_path.stat().st_size == evidence['bytes'] and
                    (folder/name).read_bytes().startswith(old_path.read_bytes()),
                    'provider repair changed an original append-only gate prefix')
    links = repair['comparison_links']
    require(isinstance(links, list) and len(links) == len(old_jobs['comparisons']) and
            {l['old_comparison_id'] for l in links} == set(old_jobs['comparisons']) and
            {l['new_comparison_id'] for l in links} == set(jobs['comparisons']),
            'provider repair needs the complete original and repaired comparison mapping')
    original_specs = {s['comparison_id']:s for s in body.get('comparisons', [])}
    validated_zero = set()
    validated_carry, validated_unsubmitted = set(), set()
    for link in links:
        require(set(link) == {'old_comparison_id', 'new_comparison_id', 'old_plan_ref', 'new_plan_ref',
                             'failure_ref'}, 'unknown partial comparison link')
        old_plan, new_plan = _read(link['old_plan_ref'], workspace), _read(link['new_plan_ref'], workspace)
        for plan, cid in ((old_plan, link['old_comparison_id']), (new_plan, link['new_comparison_id'])):
            require(len(plan['experiments']) == 1 and cid ==
                    'campaign:'+canonical_hash(plan)+':'+plan['experiments'][0]['item_id'],
                    'comparison repair does not bind its exact frozen plan')
        excluded = {'code_files', 'delivery_contract', 'feasibility'}
        require(canonical_hash({k:v for k,v in old_plan.items() if k not in excluded}) ==
                canonical_hash({k:v for k,v in new_plan.items() if k not in excluded}),
                'partial campaign repair changed an original definition or source')
        require(canonical_hash({k:v for k,v in old_plan['delivery_contract'].items() if k != 'version'}) ==
                canonical_hash({k:v for k,v in new_plan['delivery_contract'].items() if k != 'version'}) and
                canonical_hash(old_plan['feasibility']) == canonical_hash(new_plan['feasibility']),
                'partial campaign repair changed original cohort, Base, mandate or admission')
        a = old_jobs['comparisons'][link['old_comparison_id']]
        b = jobs['comparisons'][link['new_comparison_id']]
        require(a['model_key'] == b['model_key'] and a['job_models'] == b['job_models'] and
                set(a['jobs']) == set(b['jobs']), 'repair changed complete role/model inventory')
        for role in a['jobs']:
            require(canonical_hash(_resume_financial_projection(_read(a['jobs'][role], workspace))) ==
                    canonical_hash(_resume_financial_projection(_read(b['jobs'][role], workspace))),
                    'repair changed an original financial job', role=role)
        if link['old_comparison_id'] in original_specs:
            spec = original_specs[link['old_comparison_id']]
            if link['new_comparison_id'] in carry_refs:
                _completed_carry(carry_refs[link['new_comparison_id']], link, spec, body, workspace,
                                 previous_ref, next_ref, a, b)
                validated_carry.add(link['new_comparison_id'])
                continue
            require(link['failure_ref'] is not None and
                    (link['new_comparison_id'] in repair['resume_refs'] or link['new_comparison_id'] in zero_refs or
                     link['new_comparison_id'] in unsubmitted_refs),
                    'partially executed comparison must bind failure and exact saved resume')
            failure = _read(link['failure_ref'], workspace)
            require(failure.get('status') == 'blocked' and
                    failure.get('delivery_comparison_id') == link['old_comparison_id'] and
                    failure.get('workload_ref') == original_specs[link['old_comparison_id']]['workload_ref'],
                    'partial recovery lacks this exact closed original workload failure')
            if link['new_comparison_id'] in unsubmitted_refs:
                _unsubmitted_repair(unsubmitted_refs[link['new_comparison_id']], link, spec, body, workspace,
                                    previous_ref, next_ref, old_pool, a)
                validated_unsubmitted.add(link['new_comparison_id'])
            elif link['new_comparison_id'] in zero_refs:
                from .campaign_zero_account_repair import validate_zero_account_successor
                row = _read(zero_refs[link['new_comparison_id']], workspace)
                old_id, new_id, _ = validate_zero_account_successor(row, body, workspace)
                require((old_id, new_id) == (link['old_comparison_id'], link['new_comparison_id']) and
                        row['old_binding_ref'] == previous_ref and row['new_binding_ref'] == next_ref and
                        row['old_failure_ref'] == link['failure_ref'] and
                        row['old_plan_ref'] == link['old_plan_ref'] and row['new_plan_ref'] == link['new_plan_ref'],
                        'zero-account repair differs from its exact provider comparison link')
                validated_zero.add(new_id)
            else:
                saved = _read(repair['resume_refs'][link['new_comparison_id']], workspace)
                require(saved['original_comparison_id'] == link['old_comparison_id'] and
                        saved['comparison_id'] == link['new_comparison_id'] and
                        saved['original_binding_ref'] == previous_ref and saved['repaired_binding_ref'] == next_ref,
                        'partial comparison resume linkage changed')
        else:
            require(link['failure_ref'] is None and link['new_comparison_id'] not in repair['resume_refs'] and
                    link['new_comparison_id'] not in zero_refs,
                    'unstarted comparison cannot borrow a saved result')
    require(validated_zero == set(zero_refs), 'zero-account repair contains an unrelated successor')
    require(validated_carry == set(carry_refs) and validated_unsubmitted == set(unsubmitted_refs),
            'carry or unsubmitted repair contains an unrelated comparison')
    return repair


def campaign_accounts(body, mandate, workspace, comparison_id, work, cache, output_root, *, account_cache):
    """Run exact original native campaign accounts through the bound transport.

    ``work`` is constructed by the original runner after native/true-Base
    admission. Only complete original NIs cross this boundary; bundle test NIs
    cannot stand in for those accounts. Existing aliases stay aliases.
    """
    require(not _carried_comparison(body, comparison_id), 'completed carry cannot dispatch accounts again')
    context = require_binding(body, mandate, workspace, dispatch=True)
    if context is None:
        return None
    if mandate.get('purpose') == 'research':
        require_native_pool_account_storage(output_root, cache.root, account_cache)
    binding, pool, inventory = context
    require(comparison_id in inventory['comparisons'], 'native comparison lacks frozen provider jobs')
    job_refs = list(inventory['comparisons'][comparison_id]['jobs'].values())
    original = {}
    for row in work.values():
        identity = row['identity']
        key = canonical_hash(identity)
        if key in original:
            require(original[key]['identity'] == identity, 'native alias changed its complete NI')
        else:
            original[key] = row
    # Original runner adds base: roles only after prepare_base. A Base alias
    # shares its native NI; only a genuinely separate Base uses continuity NI.
    require(all(isinstance(role, str) for role in work), 'invalid native/Base role inventory')
    native_keys = {canonical_hash(row['identity']) for role, row in work.items()
                   if not role.startswith('base:')}
    true_base_keys = {canonical_hash(row['identity']) for role, row in work.items()
                      if role.startswith('base:')} - native_keys
    expected = {}
    for job_ref in job_refs:
        job = _read(job_ref, workspace)
        mode = job['computation_mode']
        require(mode in ('native', 'continuity') and
                job['request'].get('account_cache') == account_cache,
                'campaign job changed original identity mode or cache rules')
        if mode == 'continuity':
            require(isinstance(job['request'].get('runtime'), dict),
                    'separate Base needs its frozen complete runtime identity')
        for scenario in job['scenarios']:
            identity = scenario['expected_identity']
            key = canonical_hash(identity)
            require(key in original and original[key]['identity'] == identity and
                    key not in expected, 'native job omits, duplicates or replaces an original account')
            if mode == 'continuity':
                require(key in true_base_keys and identity.get('computation_files') ==
                        {**job['request']['runtime'], 'provider': canonical_hash(job['provider'])},
                        'continuity identity is reserved for an exact non-alias true Base')
            else:
                require(key in native_keys, 'native mode cannot replace a separate true Base')
            expected[key] = identity
    require(set(expected) == set(original), 'native provider inventory must include all original controls and true Base')
    references = {}

    def validate(outcome):
        result = _read(outcome['result_ref'], workspace)
        source = RunStore(Path(outcome['result_ref']['path']).parent)
        checked = {}
        for saved in result['accounts'].values():
            key = saved['account_id']
            require(key in expected and expected[key] == saved['identity'] and
                    canonical_hash(saved['identity']) == key, 'native provider returned another complete NI')
            tables, manifest = source.load_account(key, saved['identity'], required=True)
            require(file_hash(source.root/'accounts'/key/'manifest.json') == saved['manifest_sha256'],
                    'native provider physical manifest changed')
            row = original[key]
            audit = row['adapter'].audit(tables, row['targets'], saved['identity']['cost'])
            require(audit.get('status') == 'passed' and saved['audit'].get('status') == 'passed',
                    'original native parent audit did not pass')
            cache.copy_account_from(source, key, saved['identity'])
            references[key] = saved
            checked[key] = {'identity': saved['identity'], 'audit': audit, 'tables': manifest['tables']}
        proof = Path(output_root)/('native-pool-validation-'+result['job_id']+'.json')
        write_json(proof, {'status': 'passed', 'accounts': checked,
                          'scope': 'original native NIs, original parent audit, copied books and readback'})
        return {'correctness_passed': True, 'observation_complete': True, 'validation_ref': reference(proof)}

    resumes = [r['resume_refs'][comparison_id] for r in body.get('provider_execution_repairs', [])
               if r['next_binding_ref'] == body['provider_execution_ref'] and comparison_id in r['resume_refs']]
    require(len(resumes) <= 1, 'comparison has multiple saved recovery instructions')
    result = pool.run(job_refs, validate=validate, pilot=binding['pilot'],
                      resume_ref=resumes[0] if resumes else None)
    write_json(Path(output_root)/'provider-pool-run.json', result)
    require(result['submitted'] == result['requested'] and not result.get('dispatch_stopped_reason') and
            all(r['status'] == 'completed' and r['gate_decision']['allowed'] for r in result['results']) and
            set(references) == set(expected), 'native pool stopped; preserve accounts and inspect the gate')
    daily, refs, consumed = {}, {}, set()
    for role, row in work.items():
        key = canonical_hash(row['identity'])
        tables, _ = cache.load_account(key, row['identity'], required=True)
        saved = references[key]
        if key in consumed:
            saved = {**saved, 'reused': True, 'cache_origin': 'run'}
        daily[role], refs[role] = {'daily_equity': tables['daily_equity']}, saved
        consumed.add(key)
    return daily, refs


def start_delivery(body, mandate, workspace, spec):
    require(not _carried_comparison(body, spec['comparison_id']), 'completed carry cannot open another delivery')
    context = require_binding(body, mandate, workspace, dispatch=True)
    if context is None:
        return
    binding, pool, jobs = context
    key = spec.get('trial_id') or spec['comparison_id']
    require(key in jobs['comparisons'], 'comparison absent from frozen provider job inventory')
    group = binding['closure_group']
    folder = Path(group['output_root']) / canonical_hash(spec['comparison_id'])
    # No automatic orphan recovery: a failed Central CAS leaves its saved
    # reservation visible until a separately evidenced recovery.
    require(not (folder / 'started.json').exists(), 'delivery attempt already reserved')
    started = {'at_utc': datetime.now(timezone.utc).isoformat(),
               'monotonic_seconds': time.perf_counter(), 'host': platform.node()}
    decision = pool.gate.check(group['lane'], group['comparable_key'], group['entry_version'])
    pilot = binding['pilot'] and decision['pilot_only']
    reservation = pool.gate.reserve(group['lane'], group['comparable_key'],
        spec['comparison_id'], group['entry_version'], cell_id=spec['candidate_id'] + ':' + key,
        pilot=pilot, max_inflight=1 if pilot else group['max_inflight'])
    RunStore(folder).freeze('started.json', {'schema': 'native_delivery_started_v1',
        'reservation': reservation, 'started': started, 'binding_ref': body['provider_execution_ref'],
        'comparison_id': spec['comparison_id']})


def finish_delivery(body, mandate, workspace, spec, *, correct, evidence_refs):
    context = require_binding(body, mandate, workspace)
    if context is None:
        return
    binding, pool, _ = context
    group = binding['closure_group']
    folder = Path(group['output_root']) / canonical_hash(spec['comparison_id'])
    original = read_json(folder / 'started.json')
    require(original['binding_ref'] == body['provider_execution_ref'] and
            original['comparison_id'] == spec['comparison_id'], 'delivery reservation changed')
    if (folder / 'observation.json').exists():
        # Reuse only the original closed observation. This also finishes the
        # safe crash gap after its write but before the gate save; no account
        # replay, new clock, or successful-cell increment is involved.
        old = read_json(folder / 'observation.json')
        decision = pool.gate.observe(original['reservation'], status=old['status'],
            wall_seconds=old['wall_seconds'], correctness_passed=old['correctness_passed'],
            observation_complete=old['observation_complete'],
            evidence_ref=reference(folder / 'observation.json'), failure_code=old['failure_code'])
        write_json(folder / 'gate-receipt.json', decision)
        return
    for ref in evidence_refs:
        verify_ref(ref, workspace)
    known_clock = original['started']['host'] == platform.node()
    elapsed = time.perf_counter() - original['started']['monotonic_seconds'] if known_clock else None
    complete = known_clock and bool(evidence_refs) and elapsed is not None and elapsed > 0
    status = 'completed' if correct and complete else 'unknown'
    require(correct is None or type(correct) is bool, 'delivery correctness must be explicit or unknown')
    observation = {'schema': 'performance_gate_observation_v1', **original['reservation'],
        'stage': 'research_delivery', 'entry_version': group['entry_version'],
        'status': status, 'wall_seconds': elapsed, 'correctness_passed': correct,
        'observation_complete': complete, 'failure_code': None if status == 'completed' else 'delivery_incomplete',
        'evidence_refs': evidence_refs, 'finished_at_utc': datetime.now(timezone.utc).isoformat(),
        'boundary': 'comparison reservation through accepted delivery and evidence readback; includes Root waiting'}
    write_json(folder / 'observation.json', observation)
    decision = pool.gate.observe(original['reservation'], status=status, wall_seconds=elapsed,
        correctness_passed=correct, observation_complete=complete,
        evidence_ref=reference(folder / 'observation.json'), failure_code=observation['failure_code'])
    write_json(folder / 'gate-receipt.json', decision)
