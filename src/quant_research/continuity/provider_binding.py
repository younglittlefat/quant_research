"""Bind the process transport and a separate delivery clock to an existing task.

These are dispatch brakes, not owner/CP/publication authority.  Nothing here
creates a research session or changes a financial definition.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import platform
import re
import time

from ..adapters.performance_gate import PerformanceGate
from ..adapters.storage import RunStore, file_hash, read_json, write_json
from ..core.experiment import canonical_hash
from ..core.nas_paths import resolved_nas_unc
from .contracts import require, verify_provider, verify_ref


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


def _signed_read(ref, workspace):
    """Session evidence has path/SHA; operational refs may also pin byte size."""
    require(isinstance(ref, dict) and set(ref) in ({'path', 'sha256'},
                                                 {'path', 'sha256', 'bytes'}),
            'signed service evidence needs path and sha256')
    path = verify_ref(ref, workspace)
    require('bytes' not in ref or path.stat().st_size == ref['bytes'],
            'signed service evidence length changed')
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


def transition_cohort_binding(previous_ref, next_ref, body, state, workspace, transition_ref):
    """Switch an idle completed cohort without deleting its binding or clocks.

    A new calendar is a distinct execution comparability group, not a new
    economic model. Every other field of its actual mechanical contract must
    match a previously admitted native model. Other model changes remain STOP.
    """
    from .batch_policy import current_policy_ref
    policy_ref = current_policy_ref()
    require(policy_ref is not None, 'cohort transition requires the authorized Root batch scope')
    proof = _read(transition_ref, workspace)
    require(proof.get('schema') == 'native_provider_cohort_transition_v1'
            and proof.get('author') == '/root' and proof.get('policy_ref') == policy_ref
            and proof.get('previous_binding_ref') == previous_ref
            and proof.get('next_binding_ref') == next_ref and previous_ref != next_ref,
            'cohort transition is unbound or unauthorized')
    require(not state.get('lease') and not state.get('pending') and not body.get('pending')
            and not any(row['status'] in ('planned', 'running', 'retryable') for row in state['trials'].values()),
            'cohort transition requires idle central execution')
    require(proof['Source_version'] == state['active_version'] and proof['run_id'] == body['run_id']
            and proof['started_at'] == body['started_at']
            and proof['comparisons_sha256'] == canonical_hash(body['comparisons'])
            and proof['deliveries_sha256'] == canonical_hash(body['deliveries']),
            'cohort transition changed the retained task or its complete history')
    old, old_pool, old_jobs = load_binding(previous_ref, workspace, lane=state['lane'])
    new, pool, jobs = load_binding(next_ref, workspace, lane=state['lane'])
    require(old_pool.envelope['gate_root'] == pool.envelope['gate_root']
            and old_pool.envelope['output_root'] != pool.envelope['output_root']
            and old['closure_group']['output_root'] != new['closure_group']['output_root'],
            'cohort transition must preserve old gate and attempt namespaces')
    for key in ('purpose', 'environment', 'max_workers'):
        require(pool.core[key] == old_pool.core[key], 'cohort changed execution mechanics', field=key)
    require(pool.core['runtime'] == state['versions'][state['active_version']]['runtime'],
            'new cohort runtime is not the registered Source runtime')
    terminal = {row['comparison_id'] for row in body['deliveries'] if row.get('comparison_id') and
                (row['status'] == 'blocked' or row.get('economic_review_ref'))}
    require(_read(proof['prior_terminal_comparisons_ref'], workspace) == sorted(terminal),
            'retained terminal comparison inventory changed')
    registered = {row['comparison_id'] for row in body['comparisons']}
    require(set(old_jobs['comparisons']).intersection(registered) <= terminal,
            'finish the old cohort economic reviews before transition')
    old_groups = [*old_pool.envelope['groups'].values(), old['closure_group']]
    for group in old_groups:
        gate = old_pool.gate.check(group['lane'], group['comparable_key'])
        require(gate['pending_count'] == 0, 'old cohort has an unclosed reservation')
    require(not set(jobs['comparisons']).intersection(registered),
            'a new cohort cannot replay a registered or successful comparison')
    financial = _read(proof['financial_source_check_ref'], workspace)
    require(financial['count'] == len(financial['files']) == 38, 'financial source inventory changed')
    for row in financial['files']:
        require(file_hash(row['path']) == row['baseline_sha256'], 'financial source SHA changed', path=row['path'])
    prepared = _read(proof['preparation_ref'], workspace)
    require(prepared['schema'] == 'native_AER_batch_preparation_v1' and prepared['status'] == 'passed'
            and prepared['runtime'] == pool.core['runtime'] and prepared['environment'] == pool.core['environment']
            and 0 < len(prepared['cells']) <= 10 and prepared['financial_calls'] == 0,
            'cohort lacks actual frozen preparation')
    require(set(jobs['comparisons']) == {row['comparison_id'] for row in prepared['cells']}
            and prepared['execution_contracts'] == pool.core['approved_models'],
            'new cohort jobs/models differ from actual preparation')
    def financial_mechanics(model):
        require(model['lane'] == state['lane'], 'cohort changed lane')
        contract = model['execution_contract']
        require(type(contract['calendar_length']) is int and contract['calendar_length'] > 1,
                'cohort calendar is absent')
        return {key:value for key, value in contract.items() if key != 'calendar_length'}
    selection = None
    if proof.get('selection_migration_ref'):
        selection = _read(proof['selection_migration_ref'], workspace)
        require(selection['schema'] == 'original_AER_selection_full_field_admission_v1'
                and selection['author'] == '/root' and selection['status'] == 'passed'
                and selection['all_fields_exact'] is True and selection['financial_calls'] == 0
                and selection['production_writes'] == 0 and selection['B_over_A'] <= 1.10,
                'original selection migration is unqualified')
        require(selection['legacy_selector_ref']['sha256'] ==
                '9c9684f467b7492b0677c00bd0e57e2ff17cb7e7269932adfb84a18f4269e298'
                and selection['finite_constructor_sha256'] ==
                '87b1fa242ec436d38e5d93e99275a25e88bc8bac606592e63ba57c1e9112e6e4'
                and selection['selector_ref'] == prepared['selector_ref'],
                'selection migration changed the pinned original class/factory')
        _read(selection['actual_comparison_ref'], workspace)
        verify_ref(selection['selector_ref'], workspace)
        verify_ref(selection['legacy_selector_ref'], workspace)
    def selected_mechanics(model, *, previous=False):
        from copy import deepcopy
        value = deepcopy(financial_mechanics(model))
        if selection is None:
            return value
        code = value['provider_code']
        new, old = selection['selector_ref']['sha256'], selection['legacy_selector_ref']['sha256']
        if previous and code['entrypoint_sha256'] == old:
            return value
        require(code['entrypoint_sha256'] == new and code['dependency_sha256'].count(new) == 1,
                'cohort factory is not the exact reviewed selection migration')
        code['entrypoint_sha256'] = old
        code['dependency_sha256'] = [old if digest == new else digest for digest in code['dependency_sha256']]
        types = selection['original_constructor_type_mapping']
        for node in value['mechanics']:
            if node['type'] in types:
                node['type'] = types[node['type']]
        return value
    # A previous cohort can already use the reviewed Src selector/finite
    # constructor. Apply the same existing, evidence-bound projection there;
    # every other execution field still has to match exactly.
    originals = {canonical_hash(selected_mechanics(model, previous=True))
                 for model in old_pool.core['approved_models'].values()}
    old_keys = {group['comparable_key'] for group in old_groups}
    for key, model in pool.core['approved_models'].items():
        require(canonical_hash(selected_mechanics(model)) in originals,
                'cohort altered more than calendar length; separate model admission required')
        group = pool.envelope['groups'][key]
        require(group['comparable_key'] not in old_keys,
                'distinct cohort must not overwrite an original execution group')
    from .provider_pool import _json_ref, _validate_job
    for cell in prepared['cells']:
        comparison = jobs['comparisons'][cell['comparison_id']]
        require(comparison == cell['pool_inventory'], 'cohort comparison inventory changed')
        expected = {value['account_id']:value['identity'] for value in cell['native'].values()}
        actual = {}
        for job_ref in comparison['jobs'].values():
            job = _json_ref(job_ref)
            require(job['request']['window'] == prepared['window']
                    and job['computation_mode'] == 'native', 'cohort job changed window or identity mode')
            _validate_job(job, pool.core, pool.envelope['authorizations'][job['model_key']], rehash_inputs=True)
            for scenario in job['scenarios']:
                identity = scenario['expected_identity']
                aid = canonical_hash(identity)
                require(aid not in actual, 'cohort repeats a native account')
                actual[aid] = identity
        require(actual == expected, 'cohort native jobs changed complete NI')
    return dict(previous_binding_ref=previous_ref, next_binding_ref=next_ref,
        transition_evidence_ref=transition_ref, retained_completed_and_unsubmitted_inventory_ref=old['jobs_ref'],
        prior_terminal_comparisons_ref=proof['prior_terminal_comparisons_ref'],
        cohort=prepared['cohort'], closed_old_comparisons=len(terminal.intersection(old_jobs['comparisons'])))


def _limited_signal_serial(body, mandate, workspace, *, dispatch, order_plan=None):
    """A frozen new-research transport choice, never a legacy-task exemption.

    Native campaign admission, full accounts, original audits and delivery still
    run. The three-variant generic trial worker retains its pool requirement.
    """
    mode = mandate.get('efficiency_policy', {}).get('execution_mode')
    if mode is None:
        return False
    if mode == 'signal_role_batch_v1':
        return _role_signal_serial(body, mandate, workspace, dispatch=dispatch)
    if mode == 'signed_service_batch_v1':
        _, plans, _, _ = _signed_service_execution_scope(body, mandate, workspace)
        if order_plan is not None:
            require(any((plan['trial_id'], plan['definition_sha256']) == order_plan for plan in plans.values()),
                    'Rust order plan differs from the frozen signed batch')
        return True
    require(mode == 'signal_limited_serial_v1', 'unknown research execution mode')
    require(mandate.get('purpose') == 'research' and body.get('scope') == 'research' and
            body.get('lane') == mandate.get('lane') == 'financial_sector_tactical_allocation' and
            not mandate.get('efficiency_policy', {}).get('require_provider_pool') and
            body.get('provider_execution_ref') is None,
            'limited signal serial mode conflicts with the task or required pool')
    require(mandate.get('target') == 'research_base' and set(mandate.get('benchmarks', {})) == {'research_base'},
            'limited serial research requires the true FSTA Base')
    base = mandate['benchmarks']['research_base']
    verify_provider(base, workspace)
    require(base.get('strategy_id') == 'fsta_nonbank_equal_weight_control_v1' and
            base.get('dependency_mode') == 'frozen' and base.get('function') == 'prepare' and
            base.get('config', {}).get('role') == 'control', 'limited serial Base differs')
    packet = _read(base['config']['packet_ref'], workspace)
    scope = packet.get('scope', {})
    require(packet.get('schema') == 'signal_fsta_provider_v2' and packet.get('market_ref') and
            scope.get('rule') == 'signal_limited_adoption_v1' and scope.get('lane') == body['lane'] and
            scope.get('account_model') == 'fsta_adjusted_units' and scope.get('capability') == 'weights' and
            scope.get('initial_cash') == mandate['execution']['initial_cash'] == 100_000_000 and
            scope.get('concurrency') in (1, 2), 'limited serial mode needs its frozen signal/account scope')
    for field in ('task_seconds', 'prepare_seconds', 'process_tree_rss_bytes', 'max_rows', 'max_sessions', 'max_definitions'):
        value = scope.get(field)
        require(type(value) in (int, float) and 0 < value < float('inf'),
                'limited serial mode lacks a finite resource budget', field=field)
    require(scope.get('budget_basis') and scope.get('stop_rule') and scope.get('limitations'),
            'limited serial mode lacks its resource basis or limitations')
    market = _read(packet['market_ref'], workspace)
    require(market.get('schema') == 'signal_fsta_market_v1' and packet.get('cohorts') and
            all(market['cohorts'].get(name, {}).get('window') == window
                for name, window in packet['cohorts'].items()), 'limited serial market/cohort scope differs')
    if dispatch:
        started = datetime.fromisoformat(body['started_at'])
        require(started.tzinfo is not None and
                0 <= (datetime.now(timezone.utc)-started).total_seconds() <= scope['task_seconds'],
                'limited serial task time budget exhausted')
    return True


def _role_signal_serial(body, mandate, workspace, *, dispatch):
    """A declared public batch, with its actual frozen Base and finite execution scope."""
    from quant_research_signal_runtime import role_batch
    SCHEMA = role_batch.SCHEMA
    require(mandate['purpose'] == 'research' and body['scope'] in ('research', 'historical_supplement')
            and body['lane'] == mandate['lane'] and
            not mandate['efficiency_policy'].get('require_provider_pool') and
            body.get('provider_execution_ref') is None, 'public role batch conflicts with task or pool')
    base = mandate['benchmarks'][mandate['target']]
    verify_provider(base, workspace)
    require(base['function'] == 'prepare_base' and base.get('dependency_mode') == 'frozen',
            'role batch requires its frozen Base dispatcher')
    require(base['entrypoint']['sha256'] == file_hash(role_batch.__file__),
            'role batch dispatcher differs from the committed public entry')
    manifest = _read(base['config']['manifest_ref'], workspace)
    require(manifest['schema'] == SCHEMA and manifest['lane'] == body['lane'] and
            manifest['target'] == mandate['target'] and manifest['base_strategy_id'] == base['strategy_id'],
            'role batch Base identity differs')
    require(manifest.get('task_scope', 'research') == body['scope'], 'role batch task scope differs')
    if body['scope'] == 'historical_supplement':
        from .period_coverage import supplement_admission
        from ..core.experiment import Experiment
        supplement_admission([Experiment(**item['definition']).to_dict()
                              for item in manifest['items'].values()], body, workspace)
    from quant_research_signal_runtime.release import verify_release, runtime_paths
    verify_release(manifest['source_release'], workspace, required_paths=runtime_paths(workspace))
    scope = manifest['scope']
    require(scope['concurrency'] in (1, 2) and 0 < scope['process_tree_rss_bytes'] <= 8 << 30 and
            type(scope['task_seconds']) in (int, float) and 0 < scope['task_seconds'] < float('inf'),
            'role batch resource scope is invalid')
    if dispatch:
        elapsed = (datetime.now(timezone.utc)-datetime.fromisoformat(body['started_at'])).total_seconds()
        require(0 <= elapsed <= scope['task_seconds'], 'role batch task time budget exhausted')
    return True


def _signed_service_scope(body, mandate, workspace):
    """Check the frozen engineering transport, independent of financial versions."""
    from quant_research_backtest_service.protocol import PlanRegistry, receipt_identity
    from quant_research_backtest_service.trend_round import COHORTS, SCENARIOS, execution_identity_fields, suite_roles
    from quant_research_backtest_service.trend_order_contract import financial_execution, strategy_digest
    from quant_research_backtest_service.trend_opening_policy import POLICY

    policy = mandate.get('efficiency_policy', {})
    require(policy.get('execution_mode') == 'signed_service_batch_v1' and
            not policy.get('require_provider_pool') and body.get('provider_execution_ref') is None and
            mandate.get('purpose') == body.get('scope') == 'research' and
            body.get('lane') == mandate.get('lane') == 'trend_following',
            'signed service mode conflicts with the task or native pool')
    ref = policy.get('service_execution_ref')
    transport = _signed_read(ref, workspace)
    authority = receipt_identity(transport)
    require(set(transport) == {*authority, 'schema', 'task_id', 'lane', 'environment', 'build_sha256',
                               'plan_refs', 'base_provider_sha256',
                               'store_prefix', 'archive_root', 'concurrency', 'process_tree_rss_bytes'} and
            transport['schema'] == 'signed_service_batch_v1' and
            transport['task_id'] == body['run_id'] and transport['lane'] == body['lane'] and
            transport['environment'] == 'engineering' and
            transport['concurrency'] == 1 and
            type(transport['process_tree_rss_bytes']) is int and
            0 < transport['process_tree_rss_bytes'] <= 8 << 30 and
            ('receipt_schema' in authority or
             (isinstance(authority['key_id'], str) and authority['key_id']
              and isinstance(authority['public_key_hex'], str) and re.fullmatch('[0-9a-f]{64}', authority['public_key_hex']))) and
            isinstance(transport['build_sha256'], str) and
            len(transport['build_sha256']) == 64 and
            all(char in '0123456789abcdef' for char in transport['build_sha256']) and
            isinstance(transport['store_prefix'], str) and
            re.fullmatch(r'qr_[a-z0-9_]*', transport['store_prefix']) is not None and
            resolved_nas_unc(transport['archive_root']) is not None and
            isinstance(transport['plan_refs'], dict) and
            set(transport['plan_refs']) == COHORTS,
            'signed service transport manifest differs')
    base = mandate['benchmarks'][mandate['target']]
    verify_provider(base, workspace)
    execution_terms = mandate['execution']
    require((execution_terms['cost_multiple'], execution_terms['delay_sessions']) == SCENARIOS['normal'] and
            (execution_terms['stress_cost_multiple'], execution_terms['delay_sessions']) == SCENARIOS['cost'] and
            (execution_terms['cost_multiple'], execution_terms['stress_delay_sessions']) == SCENARIOS['delay'],
            'signed service financial execution terms differ')
    require(base.get('function') == 'prepare_provider' and
            base.get('dependency_mode') == 'frozen' and
            base.get('config', {}).get('role') == 'family_mix' and
            canonical_hash(base) == transport['base_provider_sha256'],
            'signed service true Base provider differs')
    definition_ref = base['config']['definition_ref']
    definition = _signed_read(definition_ref, workspace)
    suite_roles(definition, definition['candidate_id'])
    runtime_ref = base['config']['runtime_ref']
    runtime = _signed_read(runtime_ref, workspace)
    require(isinstance(runtime.get('dates'), list) and runtime['dates'] and
            all(isinstance(day, str) for day in runtime['dates']),
            'signed service cohort calendar differs')
    plans = {cohort: _signed_read(plan_ref, workspace)
             for cohort, plan_ref in transport['plan_refs'].items()}
    PlanRegistry(list(plans.values()))
    require(len({(plan['runner'],canonical_hash(execution_identity_fields(financial_execution(plan), 'normal')))
                 for plan in plans.values()}) == 1, 'signed service cost policy differs across cohorts')
    for cohort, plan in plans.items():
        execution = financial_execution(plan)
        expected = {(role, cohort, scenario)
                    for role in definition['roles'] for scenario in SCENARIOS}
        observed = {(row['role'], row['cohort'], row['scenario']) for row in plan['accounts']}
        require(plan['task_id'] == body['run_id'] and plan['lane'] == body['lane'] and
                plan['runner'] in ('trend_round', 'historical') and plan['build_sha256'] == transport['build_sha256'] and
                'research' in plan['principals'] and
                strategy_digest(plan) == definition_ref['sha256'] and
                execution.get('schema') == 'trend_round_v1' and
                execution.get('cohort') == cohort and
                execution.get('candidate') == definition['candidate_id'] and
                execution.get('initial_cash') == mandate['execution']['initial_cash'] and
                execution.get('opening_policy') == POLICY and
                execution.get('runtime_ref', {}).get('sha256') == runtime_ref['sha256'] and
                execution.get('runtime_ref', {}).get('bytes') == runtime_ref['bytes'] and
                execution.get('definition_ref', {}).get('sha256') == definition_ref['sha256'] and
                execution.get('definition_ref', {}).get('bytes') == definition_ref['bytes'] and
                len(plan['accounts']) == len(expected) and observed == expected,
                'signed service approved plan or complete role matrix differs')
    return transport, plans, runtime, definition


def _signed_service_spec(spec, mandate, workspace, plans, runtime, definition):
    from quant_research_backtest_service.trend_round import SCENARIOS, common_roles, execution_identity_fields
    from quant_research_backtest_service.trend_order_contract import financial_execution

    require(spec.get('kind') == 'campaign' and spec.get('plan_ref') and spec.get('workload_ref'),
            'signed service requires a native campaign workload')
    plan = _signed_read(spec['plan_ref'], workspace)
    workload = _signed_read(spec['workload_ref'], workspace)
    suite = plan.get('signed_suite', {})
    matches = [(cohort, service_plan) for cohort, service_plan in plans.items()
               if service_plan['trial_id'] == suite.get('trial_id')]
    require(len(matches) == 1, 'signed service cohort is not approved')
    cohort, service_plan = matches[0]
    role = suite.get('candidate_role')
    require(plan.get('lane') == service_plan['lane'] and
            suite == {'trial_id': service_plan['trial_id'], 'candidate_role': role,
                      'definition_sha256': service_plan['definition_sha256'],
                      'plan_sha256': canonical_hash(service_plan),
                      'build_sha256': service_plan['build_sha256']} and
            role in definition['candidates'].values() and
            definition['experiments'][role]['item_id'] == spec['item_id'] and
            len(plan.get('experiments', [])) == 1 and
            plan['experiments'][0]['item_id'] == spec['item_id'] and
            spec['campaign_id'] == canonical_hash(plan) and
            plan['delivery_contract']['mandate_sha256'] == spec['mandate_sha256'] and
            plan['delivery_contract']['base_role'] == spec['base_role'] and
            plan['delivery_contract']['sessions'] == spec['sessions'] and
            spec['window'] == {'start': spec['sessions'][0], 'end': spec['sessions'][-1]} and
            workload['plan_id'] == spec['campaign_id'] and
            workload['native_accounts'] == {name: spec['accounts'][name] for name in workload['native_accounts']},
            'signed service native campaign scope differs')
    year = 2020 if cohort == 'continuous' else int(cohort.removeprefix('cash_start_'))
    expected_sessions = (runtime['dates'] if cohort == 'continuous' else
                         [day for day in runtime['dates'] if day[:4] == str(year)])
    require(spec['sessions'] == expected_sessions and
            spec['initial_cash'] == mandate['execution']['initial_cash'],
            'signed service cohort calendar or capital differs')
    expected_roles = common_roles(definition) | {role, *definition['controls'][spec['item_id']]}
    jobs = plan['account_jobs']
    actual_roles = set()
    for name, target, cost, delay, withdrawal in jobs:
        scenario = name.rsplit(':', 1)[-1]
        service_role = role if target == 'candidate' else target
        require(scenario in SCENARIOS and (cost, delay) == SCENARIOS[scenario] and
                withdrawal is False and name in workload['native_accounts'] and
                workload['native_accounts'][name]['account_id'] ==
                    spec['accounts'][name]['account_id'],
                'signed service native account job differs')
        identity = workload['native_accounts'][name]['identity']
        price_fields = {key: identity[key] for key in ('cost_policy', 'slippage_bps', 'minimum_rebalance_notional')
                        if key in identity}
        require(price_fields == execution_identity_fields(financial_execution(service_plan), scenario),
                'signed service cost policy differs from the approved account job', role=name)
        actual_roles.add((service_role, scenario))
    require(len(jobs) == len(expected_roles) * len(SCENARIOS) and
            actual_roles == {(name, scenario) for name in expected_roles for scenario in SCENARIOS} and
            set(workload['base_accounts']) == set(workload['base_equivalences']) ==
                {'base:' + name for name, target, *_ in jobs if target == 'candidate'} and
            workload['base_accounts'] == {name: spec['accounts'][name]
                                          for name in workload['base_accounts']} and
            all(spec['accounts'][name] == spec['accounts'][alias['native_role']]
                for name, alias in workload['base_equivalences'].items()),
            'signed service roles, scenarios or actual Base alias differ')
    return cohort, service_plan, role, plan, workload


def _signed_service_execution_scope(body, mandate, workspace, *, original=None):
    """Return the actual service binding while leaving frozen comparison plans intact."""
    original = original if original is not None else _signed_service_scope(body, mandate, workspace)
    repair = body.get('signed_service_repair')
    if repair is None:
        return original
    from .signed_service_repair import successor_scope
    return successor_scope(repair, workspace, original)


def _signed_service_finish(body, mandate, workspace, spec, *, correct, evidence_refs):
    """Verify one full signed suite, then its exact native campaign projection."""
    require(correct is True and evidence_refs, 'signed service delivery lacks completed account evidence')
    result_ref = next((ref for ref in evidence_refs
                       if Path(ref['path']).resolve() == Path(spec['result_path']).resolve()), None)
    require(result_ref is not None, 'signed service result is absent from delivery evidence')
    result = _signed_read(result_ref, workspace)
    _signed_service_result(body, mandate, workspace, spec, result)


def _signed_service_result(body, mandate, workspace, spec, result, *, receipt_only=False):
    """Bind projected accounts to the service receipt before inspecting local books."""
    from ..adapters.central import CentralStore
    from .session import _operation_workloads
    from quant_research_backtest_service.protocol import (
        RESULT_SCHEMA, receipt_authority, verify_attestation, verify_attestation_manifest,
    )
    from quant_research_backtest_service.trend_round import check_cost_attestation
    from quant_research_backtest_service.trend_order_contract import financial_execution

    operation = _operation_workloads.get()
    scope_key = ('trend_review_service_scope', body['run_id'], str(workspace), canonical_hash(mandate))
    scope = operation.get(scope_key) if operation is not None else None
    if scope is None:
        scope = _signed_service_scope(body, mandate, workspace)
        if operation is not None:
            operation[scope_key] = scope
    transport, plans, runtime, definition = scope
    cohort, service_plan, candidate_role, plan, workload = _signed_service_spec(
        spec, mandate, workspace, plans, runtime, definition)
    if body.get('signed_service_repair') is not None:
        execution_key = ('trend_repaired_service_scope', scope_key)
        execution = operation.get(execution_key) if operation is not None else None
        if execution is None:
            execution = _signed_service_execution_scope(body, mandate, workspace, original=scope)
            if operation is not None:
                operation[execution_key] = execution
        transport, corrected, _, _ = execution
        service_plan = corrected[cohort]
    if receipt_only:
        require(transport.get('receipt_schema') == RESULT_SCHEMA and service_plan['runner'] == 'historical',
                'trend review requires the registered Rust order receipt')
    signed = result.get('signed_service', {})
    require(result.get('status') == 'completed' and
            result.get('plan_id') == spec['campaign_id'] and
            result.get('item_id') == spec['item_id'] and
            result.get('delivery_comparison_id') == spec['comparison_id'] and
            set(signed) == {'verification_ref', 'envelope_ref', 'artifact_bundle_ref',
                            'service_artifact_ref'} and
            result.get('base_equivalences') == workload['base_equivalences'] and
            set(result.get('accounts', {})) == set(workload['native_accounts']) and
            set(result.get('base_accounts', {})) == set(workload['base_accounts']),
            'signed service campaign result differs')
    artifact = signed['service_artifact_ref']
    plan_sha = canonical_hash(service_plan)
    key = ('signed_service_batch_v1', plan_sha,
           signed['envelope_ref']['sha256'], artifact['sha256'],
           canonical_hash(transport))
    packet_key = ('trend_service_evidence', key, canonical_hash(signed))
    packet = operation.get(packet_key) if operation is not None else None
    if packet is None:
        envelope = _signed_read(signed['envelope_ref'], workspace)
        proof = _signed_read(signed['verification_ref'], workspace)
        bundle = _signed_read(signed['artifact_bundle_ref'], workspace)
        require(signed['artifact_bundle_ref']['sha256'] == artifact.get('sha256') and
                verify_ref(signed['artifact_bundle_ref'], workspace).stat().st_size == artifact.get('bytes') and
                envelope.get('manifest', {}).get('artifact_ref') == artifact and
                proof.get('run_id') == envelope['manifest'].get('run_id') and
                proof.get('trial_id') == service_plan['trial_id'] and
                proof.get('scope') == transport['environment'] and
                proof.get('verified_accounts') == len(service_plan['accounts']) and
                proof.get('artifact') == artifact and
                bundle.get('schema') == 1 and isinstance(bundle.get('files'), dict),
                'signed service receipt or artifact differs')
        packet = envelope, bundle
        if operation is not None:
            operation[packet_key] = packet
    envelope, bundle = packet
    receipt_key = ('trend_review_receipt', key)
    cache_key = receipt_key if receipt_only else key
    matrix = operation.get(cache_key) if operation is not None else None
    if matrix is None:
        archive = CentralStore(prefix=transport['store_prefix'], archive_root=transport['archive_root'])
        scope = dict(environment=transport['environment'], trial_id=service_plan['trial_id'],
                     task_id=body['run_id'], lane=body['lane'], definition_sha256=service_plan['definition_sha256'],
                     plan_revision=service_plan['plan_revision'], expected_accounts=service_plan['accounts'],
                     build_sha256=transport['build_sha256'], plan_sha256=plan_sha)
        with archive.batch_connections():
            authority = receipt_authority(transport, archive)
            if receipt_only:
                manifest = verify_attestation_manifest(envelope, authority, **scope)
                require(manifest['schema'] == RESULT_SCHEMA, 'trend review received a different receipt schema')
            else:
                manifest = verify_attestation(envelope, authority, **scope, resolve_many=archive.resolve_many,
                    resolve_expected=lambda sizes: archive.resolve_many(sizes, expected_sizes=sizes))
        check_cost_attestation(financial_execution(service_plan), manifest)
        matrix = {(row['role'], row['cohort'], row['scenario']): row for row in manifest['accounts']}
        if operation is not None:
            operation[cache_key] = matrix
    from .delivery import _account_signature

    source = None if receipt_only else RunStore(spec['account_root'])
    # The registration operation owns this memo. Bound it to one physical
    # cohort and one verified suite. A new registration always reads again.
    seen = {}
    if source is not None and operation is not None:
        scope = (str(source.root.resolve()), key)
        saved_scope, saved = operation.get('signed_service_native_readback', (None, {}))
        seen = saved if saved_scope == scope else seen
        operation['signed_service_native_readback'] = scope, seen
    for name, target, _cost, _delay, _withdrawal in plan['account_jobs']:
        role = candidate_role if target == 'candidate' else target
        scenario = name.rsplit(':', 1)[-1]
        expected = spec['accounts'][name]
        aid = expected['account_id']
        attested = matrix[role, cohort, scenario]
        require(attested['computation_id'] == aid and
                result['accounts'][name]['account_id'] == aid and
                result['accounts'][name]['identity'] == expected['identity'],
                'signed service computation identity differs')
        member = 'accounts/' + aid + '/manifest.json'
        evidence = next((ref for ref in attested['evidence'] if ref['path'] == member), None)
        require(evidence is not None and bundle['files'].get(member, {}).get('sha256') ==
                evidence['sha256'] and result['accounts'][name]['manifest_sha256'] ==
                evidence['sha256'], 'signed service account manifest binding differs')
        if receipt_only:
            continue
        path = source.root / member
        digest = evidence['sha256']
        signature = _account_signature(path)
        address = (aid, digest)
        if address not in seen:
            _, local = source.load_account(aid, expected['identity'], required=True)
            require(file_hash(path) == digest and local['audit']['status'] == 'passed' and
                    local['identity'] == expected['identity'],
                    'signed service original account audit or readback differs')
            require(signature is None or _account_signature(path) == signature,
                    'signed service account changed during readback')
            audit = local['audit']
            if signature is not None:
                seen[address] = signature, audit
        else:
            previous, audit = seen[address]
            require(signature == previous and file_hash(path) == digest,
                    'signed service account changed during registration')
        require(result['accounts'][name]['audit'] == audit, 'signed service account audit differs')
    for name, alias in workload['base_equivalences'].items():
        require(result['base_accounts'][name] == result['accounts'][alias['native_role']] and
                spec['accounts'][name] == spec['accounts'][alias['native_role']],
                'signed service actual Base alias differs')
    return {**result['accounts'], **result['base_accounts']}


def require_binding(body, mandate, workspace, *, dispatch=False, order_plan=None):
    ref = body.get('provider_execution_ref')
    serial = _limited_signal_serial(body, mandate, workspace, dispatch=dispatch, order_plan=order_plan)
    required = (mandate.get('efficiency_policy', {}).get('require_provider_pool', False) or
                (mandate.get('purpose') == 'research' and bool(mandate.get('period_coverage_policy')) and not serial))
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
    carried = any(comparison_id in r.get('completed_carry_refs', {}) and
               r['next_binding_ref'] == body.get('provider_execution_ref')
               for r in body.get('provider_execution_repairs', []))
    if carried:
        return True
    known = [body.get('provider_execution_ref'), *body.get('provider_execution_history', [])]
    for transition in body.get('provider_execution_cohort_transitions', []):
        if transition['next_binding_ref'] in known:
            # Immutable NAS request evidence; no replacement task/history list.
            from .contracts import verify_ref
            reference = transition['prior_terminal_comparisons_ref']
            original = json.loads(verify_ref(reference, Path.cwd()).read_bytes())
            if comparison_id in original:
                return True
    return False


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
    carry_repair = repair.get('schema') == 'native_provider_execution_repair_v3'
    extra = ({'zero_account_repair_refs'} if zero_repair else
             {'completed_carry_refs', 'unsubmitted_repair_refs'} if carry_repair else set())
    require(set(repair) == fields | extra and
            repair['schema'] in ('native_provider_execution_repair_v1', 'native_provider_execution_repair_v2',
                                 'native_provider_execution_repair_v3') and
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
    require(old_pool.entry_version != pool.entry_version and
            canonical_hash({k:v for k,v in old_pool.core.items() if k != 'runtime'}) ==
            canonical_hash({k:v for k,v in pool.core.items() if k != 'runtime'}) and old['pilot'] == new['pilot'],
            'provider repair may only change runtime, not economics, models, environment or worker count')
    require(old_pool.envelope['gate_root'] == pool.envelope['gate_root'] and
            old_pool.envelope['output_root'] != pool.envelope['output_root'] and
            old['closure_group']['output_root'] != new['closure_group']['output_root'],
            'provider repair must preserve the gate and retain distinct old attempt outputs')
    require(old_pool.envelope['parent_writer_authority_ref'] == pool.envelope['parent_writer_authority_ref'],
            'provider repair cannot replace Root authority')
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
    if 'formed_service_study' in spec:
        from .formed_service_delivery import verified_accounts
        verified_accounts(spec, workspace)
        require(not Path(spec['result_path']).exists(), 'formed campaign publication already exists')
        return
    if mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1':
        transport, plans, runtime, definition = _signed_service_scope(body, mandate, workspace)
        _signed_service_spec(spec, mandate, workspace, plans, runtime, definition)
        require(not Path(spec['result_path']).exists(), 'signed service result predates campaign registration')
        return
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
    if 'formed_service_study' in spec:
        from .campaign_delivery import final_result
        require(correct is True and any(Path(ref['path']).resolve()==Path(spec['result_path']).resolve()
                                        for ref in evidence_refs), 'formed campaign delivery lacks its actual result')
        final_result(spec, workspace)
        return
    if _carried_comparison(body, spec['comparison_id']):
        # Its original clock and acceptance already exist. The delivery API
        # still freshly verifies every account/review before reaching here.
        return
    if mandate.get('efficiency_policy', {}).get('execution_mode') == 'signed_service_batch_v1':
        _signed_service_finish(body, mandate, workspace, spec,
                               correct=correct, evidence_refs=evidence_refs)
        return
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
