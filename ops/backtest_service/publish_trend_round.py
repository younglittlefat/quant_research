"""Bind one signed trend suite per cohort to native research campaign deliveries.

Freeze registers all economic comparisons before a service account is submitted.
Collect only projects independently verified service bytes; it never replays money.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from hashlib import sha256
from io import BytesIO
import json
from math import fsum
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory

import numpy as np
import pandas as pd

from quant_research_backtest_service.protocol import receipt_identity, receipt_authority, verify_attestation_manifest
from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research.adapters.research_efficiency import workload_rows
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.campaign_delivery import comparison_spec, final_result, prepare_base, verify_contract
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.continuity.account_summary import summarize_account, compare_summaries
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.ledger import reuse_verified_ledger_reads
from quant_research.continuity.provider_binding import _signed_service_scope
from quant_research.continuity.session import (economic_reviews, load_session, record_deliveries,
                                                reference, register_campaign, register_campaign_comparison, register_signed_campaign_batch,
                                                verify_workspace_runtime)
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session_io import ReadCatalog
from quant_research.core.experiment import Experiment, canonical_hash, validate_campaign
from quant_research.core.evaluation import (benchmark_trial_v1, block_evidence, holm, metrics,
                                            paired_metrics, session_returns)
from quant_research_signal_runtime import trend_qualification
from quant_research_backtest_service.protocol import (canonical_bytes, exact_fields, member_name, parse_json, plan_filename, require,
                                                        verify_attestation)
from quant_research_backtest_service.trend_opening_policy import POLICY
from quant_research_backtest_service.trend_order_contract import financial_execution, strategy_digest
from quant_research_backtest_service.trend_round import (COHORTS, COMMON_ROLES, LIVE_DAILY_COST, SCENARIOS, _identity, _prepare,
                                                          check_cost_attestation, common_roles,
                                                          computation_files, execution_identity_fields,
                                                          matrix, suite_roles)
try:  # Direct script invocation and package import use different module roots.
    from .verify import verification_summary
    from .verify_trend_drawdown import check_metrics as check_drawdown_metrics, _verify_incumbent
except ImportError:
    from verify import verification_summary
    from verify_trend_drawdown import check_metrics as check_drawdown_metrics, _verify_incumbent


WORKSPACE = Path(__file__).resolve().parents[2]
LANE = 'trend_following'
COHORT_ORDER = ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
TITLES = ('假设与历史差异', '盈亏来源', '风险与年度表现', '成本与仓位', '机制对照与资格', '结论及下一项检验')


def _bytes_ref(path, raw):
    return {'path': str(Path(path).resolve()), 'sha256': sha256(raw).hexdigest()}


def _retain_exact(path, raw):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with NamedTemporaryFile(dir=path.parent, prefix='signed-', delete=False) as tmp:
            temporary = Path(tmp.name)
            tmp.write(raw)
        try:
            require(file_hash(temporary) == sha256(raw).hexdigest(), 'trend_exact_copy_changed')
            try:
                temporary.rename(path)
            except FileExistsError:
                pass
        finally:
            temporary.unlink(missing_ok=True)
    require(path.read_bytes() == raw, 'trend_existing_evidence_differs')
    return reference(path)


def _archive_files(store, paths):
    objects = [store.stage_object(path, file_hash(path)) for path in paths]
    store.register_objects(objects)
    sizes = {obj['sha256']: obj['byte_size'] for obj in objects}
    store.resolve_many(sizes, expected_sizes=sizes)


def _release_source_check(release, files, plans=None):
    """Match source digests to the Rust account bindings or the legacy installation."""
    if plans and all(plan.get('runner') == 'historical' for plan in plans.values()):
        for plan in plans.values():
            execution = plan['execution']
            financial_execution(plan)
            bindings = execution['accounts']
            require(bindings and len(bindings) == len(plan['accounts']) and
                    all(b['account_identity']['identity']['computation_files'] == files and
                        canonical_hash(b['account_identity']['identity']) == b['account_identity']['account_id']
                        for b in bindings), 'trend_release_formation_sources_differ')
        return
    for name, digest in files.items():
        relative = ('quant_research/' + name if name.startswith('markets/') else
                    name.replace('.', '/') + '.py')
        path = release / 'src' / relative
        require(path.is_file() and file_hash(path) == digest, 'trend_release_source_differs:' + name)


def _service_plans(release, task_id, runtime_sha, definition_sha, suite):
    result = {}
    for path in (release / 'plans').glob('*.json'):
        plan = read_json(path)
        if plan.get('task_id') != task_id or (plan.get('runner') != 'trend_round' and
                not (plan.get('runner') == 'historical' and plan['execution'].get('formation_contract') == 'trend_round')):
            continue
        if strategy_digest(plan) != definition_sha:
            continue
        execution = financial_execution(plan)
        if execution.get('candidate') != suite or execution.get('runtime_ref', {}).get('sha256') != runtime_sha:
            continue
        cohort = execution['cohort']
        require(cohort in COHORTS and cohort not in result and
                execution['definition_ref']['sha256'] == definition_sha and
                execution['initial_cash'] == 100000 and execution['opening_policy'] == POLICY,
                'trend_service_plan_differs')
        require(path.name == plan_filename(plan['trial_id'], plan['definition_sha256']), 'trend_service_plan_name_differs')
        result[cohort] = plan
    require(set(result) == set(COHORT_ORDER), 'trend_service_cohorts_incomplete')
    require(len({(plan['runner'], canonical_hash(execution_identity_fields(financial_execution(plan), 'normal')))
                 for plan in result.values()}) == 1, 'trend_service_cost_policy_differs_across_cohorts')
    return result


def _binding(state, task, mandate, account):
    version = state['versions'][state['active_version']]
    require(version['mandate'] == mandate and mandate['lane'] == LANE and mandate['purpose'] == 'research'
            and mandate['execution']['initial_cash'] == account.initial_cash == 100000
            and mandate['target'] in mandate['benchmarks'] and
            task.get('completion_contract', {}).get('implementation_checks') is True,
            'trend_central_mandate_differs')
    return {'version': state['active_version'], 'mandate_sha256': version['sha256'],
            'base_role': mandate['target'], 'base_provider': mandate['benchmarks'][mandate['target']],
            'sessions': [str(day.date()) for day in account.sessions],
            'required_tables': list(account.account_tables), 'implementation_checks': True}


def _jobs(owned_controls, shared_roles=COMMON_ROLES):
    peers = sorted(shared_roles | set(owned_controls))
    jobs = [('candidate:' + scenario, 'candidate', cost, delay, False)
            for scenario, (cost, delay) in SCENARIOS.items()]
    jobs.extend(('control:' + role + ':' + scenario, role, cost, delay, False)
                for role in peers for scenario, (cost, delay) in SCENARIOS.items())
    return jobs


def _native_inventory(jobs, identities, candidate_role):
    result = {}
    for name, target, cost, delay, withdrawal in jobs:
        role = candidate_role if target == 'candidate' else target
        scenario = next(s for s, values in SCENARIOS.items() if values == (cost, delay))
        identity = identities[role, scenario]
        result[name] = {'identity': identity, 'account_id': canonical_hash(identity)}
    return result


def _item_role_sources(formed, definition, item_id, controls):
    """Declare only this candidate's signed comparison accounts."""
    peers = common_roles(definition) | set(controls[item_id])
    require('candidate' not in peers, 'trend_candidate_source_override')
    return {role: formed[role][0].sources for role in sorted(peers)}


def frozen_visibility(definition):
    """Read the declared exposure snapshot verbatim, including on publication retries."""
    if 'freeze_ts' not in definition and 'prior_results_visible' not in definition:
        return {}  # Older frozen studies predate A7.
    from quant_research.core.visibility import prior_results_visible
    cutoff = definition['freeze_ts']
    rows = definition['prior_results_visible']
    if prior_results_visible(rows, lane=LANE, freeze_ts=cutoff) != rows:
        raise ValueError('Trend publications differ from the declared pre-freeze snapshot')
    return dict(freeze_ts=cutoff, prior_results_visible=rows)


def _campaign_plan(task, state, mandate, definition, experiment, candidate_role, controls,
                   account, base, files, service_plan, *, role_sources=None):
    jobs = _jobs(controls, common_roles(definition))
    require(role_sources is None or (isinstance(role_sources, dict) and
            set(role_sources) == common_roles(definition) | set(controls) and
            'candidate' not in role_sources), 'trend_item_role_sources_differ')
    binding = _binding(state, task, mandate, account)
    require(mandate['constraints'] == definition['constraints'] and
            {name: (float(cost), delay) for name, (cost, delay) in SCENARIOS.items()} ==
            {'normal': (mandate['execution']['cost_multiple'], mandate['execution']['delay_sessions']),
             'cost': (mandate['execution']['stress_cost_multiple'], mandate['execution']['delay_sessions']),
             'delay': (mandate['execution']['cost_multiple'], mandate['execution']['stress_delay_sessions'])},
            'trend_execution_contract_differs')
    roles = [row[0] for row in jobs]
    plan = {'lane': LANE, 'round_number': task['round_number'], 'experiments': [experiment],
            'classification': definition['classifications'][experiment['item_id']],
            'quota': validate_campaign([Experiment(**experiment)], minimum=1, maximum=1),
            'source_identities': account.sources,
            'role_source_identities': (role_sources if role_sources is not None
                                       else {'family_mix': base.sources}),
            'code_files': files, 'initial_cash': 100000, 'statistical_plan': {
                'block_sessions': 20, 'bootstrap_draws': 2000, 'seed': 731,
                'holm_family': len(definition['candidates']),
                'historical_sample_reused': True},
            'roles': roles, 'comparison_protocol': 'descriptive_comparison_v1',
            'account_jobs': jobs, 'target_directions': {'candidate': 1, **{role: 0 for role in controls}},
            'strategy_keys': {experiment['item_id']: definition['roles'][candidate_role]['mechanism']},
            'delivery_contract': binding, **frozen_visibility(definition),
            'signed_suite': {'trial_id': service_plan['trial_id'],
                             'candidate_role': candidate_role,
                             'definition_sha256': service_plan['definition_sha256'],
                             'plan_sha256': canonical_hash(service_plan),
                             'build_sha256': service_plan['build_sha256']}}
    verify_contract(state, plan)
    return plan


def _base_provider_is_frozen(binding, files, execution):
    provider = binding['base_provider']
    config = provider.get('config', {})
    require(provider.get('function') == 'prepare_provider' and
            provider.get('entrypoint', {}).get('sha256') ==
            files['quant_research_signal_runtime.trend_spiral'] and
            config.get('role') == 'family_mix' and
            config.get('runtime_ref', {}).get('sha256') == execution['runtime_ref']['sha256'] and
            config.get('definition_ref', {}).get('sha256') == execution['definition_ref']['sha256'],
            'trend_true_base_provider_differs')


def _reuse_base_proof(proof, plan, native):
    """Reuse one cohort's prepared Base identity, never account state or a role label."""
    binding, family_rows, prepared, provider_sha = proof
    require(plan['delivery_contract'] == binding and
            provider_sha == canonical_hash(binding['base_provider']),
            'trend_reused_base_contract_differs')
    bases, aliases = {}, {}
    for scenario in SCENARIOS:
        family = 'control:family_mix:' + scenario
        name = 'base:candidate:' + scenario
        row = native[family]
        identity = prepared[name]
        require(row == family_rows[family] and
                identity['computation_files']['provider'] == provider_sha and
                {k: v for k, v in identity.items() if k != 'computation_files'} ==
                {k: v for k, v in row['identity'].items() if k != 'computation_files'},
                'trend_reused_base_identity_differs')
        bases[name] = row
        aliases[name] = {'native_role': family, 'prepared_identity': identity}
    return bases, aliases


def prepare_freeze(ledger, archive, release, runtime_path, definition_path, folder):
    """Form exact account identities without executing or writing an account."""
    task, _, _ = load_session(ledger, materialize_accounts=False)
    state = ledger.status()['state']
    require(task['status'] == 'active' and task['scope'] == 'research' and task['lane'] == LANE,
            'trend_round_needs_active_research_task')
    runtime_raw, definition_raw = runtime_path.read_bytes(), definition_path.read_bytes()
    runtime, definition = parse_json(runtime_raw), parse_json(definition_raw)
    candidates, controls = suite_roles(definition, definition['candidate_id'])
    require(definition['initial_cash'] == 100000 and
            set(definition['classifications']) == set(candidates) and
            set(definition['classifications'].values()) <=
            {'new', 'inherited', 'variant', 'reopening', 'duplicate', 'unknown'},
            'trend_round_definition_differs')
    files = computation_files()
    plans = _service_plans(release, task['run_id'], sha256(runtime_raw).hexdigest(),
                           sha256(definition_raw).hexdigest(), definition['candidate_id'])
    _release_source_check(release, files, plans)
    mandate = state['versions'][state['active_version']]['mandate']
    # Reject an incompatible transport before preparing every cohort's signals.
    from quant_research.continuity.provider_binding import require_binding
    require_binding(task, mandate, ledger.workspace, dispatch=True)
    result = []
    for cohort in COHORT_ORDER:
        service_plan = plans[cohort]
        execution = financial_execution(service_plan)
        require(execution['runtime_ref']['bytes'] == len(runtime_raw) and
                execution['definition_ref']['bytes'] == len(definition_raw) and
                service_plan['accounts'] == matrix(execution, definition),
                'trend_service_plan_matrix_differs')
        _, _, formed = _prepare(execution, archive)
        identities = {(role, scenario): _identity(scenario, *formed[role], files=files, execution=execution)
                      for role in definition['roles'] for scenario in SCENARIOS}
        base_execution = ({'candidate:' + scenario: execution_identity_fields(execution, scenario)
                           for scenario in SCENARIOS} if 'cost_policy' in execution else None)
        base = formed['family_mix'][0]
        # The exact pinned prepare_provider reads cohort/config, not experiment.
        # Prove it once, then reuse only its prepared identities within this cohort.
        base_proof = None
        for item_id, role in sorted(candidates.items()):
            account = formed[role][0]
            experiment = definition['experiments'][role]
            require(experiment['item_id'] == item_id and experiment['round_number'] == task['round_number']
                    and experiment['lane'] == LANE, 'trend_experiment_task_differs')
            plan = _campaign_plan(task, state, mandate, definition, experiment, role, controls[item_id],
                                  account, base, files, service_plan,
                                  role_sources=(_item_role_sources(formed, definition, item_id, controls)
                                                if 'passive8' in common_roles(definition) else None))
            _base_provider_is_frozen(plan['delivery_contract'], files, execution)
            jobs = plan['account_jobs']
            native = _native_inventory(jobs, identities, role)
            if base_proof is None:
                bases, work, aliases = prepare_base(ledger, account, plan, Experiment(**experiment), native,
                                                    signed_execution_fields=base_execution)
                require(not work and len(aliases) == len(SCENARIOS) and
                        all(aliases['base:candidate:' + scenario]['native_role'] ==
                            'control:family_mix:' + scenario for scenario in SCENARIOS),
                        'trend_true_base_alias_unproved')
                prepared = {name: aliases[name]['prepared_identity'] for name in aliases}
                base_proof = (plan['delivery_contract'],
                              {name: native[name] for name in native if name.startswith('control:family_mix:')},
                              prepared, canonical_hash(plan['delivery_contract']['base_provider']))
            else:
                bases, aliases = _reuse_base_proof(base_proof, plan, native)
            item_root = folder / cohort / item_id
            plan_path = item_root / 'plan.json'
            workload_path = item_root / 'items' / item_id / 'workload.json'
            result_path = item_root / 'items' / item_id / 'result.json'
            account_root = folder / cohort / '_accounts'
            plan_id = canonical_hash(plan)
            def identify(target, cost, delay, withdrawal):
                name = next(name for name, key, c, d, w in jobs
                            if (key, c, d, w) == (target, cost, delay, withdrawal))
                row = native[name]
                return row['identity'], row['account_id']
            workload = workload_rows(LANE, item_id, jobs, identify)
            workload.update(item_id=item_id, plan_id=plan_id, native_accounts=native,
                            base_accounts=bases, base_equivalences=aliases,
                            computation_files=files, result_path=str(result_path.resolve()))
            result.append({'cohort': cohort, 'item_id': item_id, 'plan': plan, 'workload': workload,
                           'plan_path': plan_path, 'workload_path': workload_path,
                           'account_root': account_root, 'service_plan': service_plan})
    require(len(result) == len(candidates) * len(COHORT_ORDER),
            'trend_round_comparison_inventory_incomplete')
    return result


def freeze(ledger, rows, *, apply):
    require(all(not (row['account_root'] / 'accounts').exists() and
                not Path(row['workload']['result_path']).exists() for row in rows),
            'trend_round_freeze_after_accounts')
    expected = {'campaign:' + canonical_hash(row['plan']) + ':' + row['item_id'] for row in rows}
    if not apply:
        return {'comparisons': len(expected), 'service_suites': len({r['cohort'] for r in rows}),
                'comparison_ids': sorted(expected)}
    store = getattr(ledger, 'store', None)
    connection_scope = (store.batch_connections()
                        if store is not None and not store.batch_connections_active else nullcontext())
    with reuse_verified_ledger_reads(), connection_scope:
        # A full matrix has two durable boundaries. All plans are registered
        # before creating workloads, and all workloads before submitting money.
        if len(expected) >= 5 * len(COHORT_ORDER) and {r['cohort'] for r in rows} == set(COHORT_ORDER):
            plan_refs = []
            for row in rows:
                path = row['plan_path']
                RunStore(path.parent).freeze(path.name, row['plan'])
                plan_refs.append(reference(path))
            register_signed_campaign_batch(ledger, plan_refs=plan_refs)
            workloads = []
            for row, plan_ref in zip(rows, plan_refs):
                path = row['workload_path']
                RunStore(path.parent).freeze(path.name, row['workload'])
                workloads.append((plan_ref, reference(path), row['account_root']))
            register_signed_campaign_batch(ledger, workloads=workloads)
        else:
            for row in rows:
                plan_path, workload_path = row['plan_path'], row['workload_path']
                RunStore(plan_path.parent).freeze(plan_path.name, row['plan'])
                plan_ref = reference(plan_path)
                register_campaign(ledger, plan_ref=plan_ref)
                RunStore(workload_path.parent).freeze(workload_path.name, row['workload'])
                workload_ref = reference(workload_path)
                spec = register_campaign_comparison(ledger, plan_ref=plan_ref, workload_ref=workload_ref,
                                                    account_root=row['account_root'])
                conditions = {name: account['identity'] for name, account in spec['accounts'].items()}
                if any(conditions[candidate].get('execution_sources') !=
                       conditions[base].get('execution_sources')
                       for candidate, base in spec['pairs'].values()):
                    from quant_research.continuity.trend_single_etf_contract import execution_sources
                    require(execution_sources(spec, conditions, ledger.workspace) is not None,
                            'trend_mixed_sources_lack_frozen_proof')
        task, _, _ = load_session(ledger, materialize_accounts=False)
    require(expected <= {row['comparison_id'] for row in task['comparisons']},
            'trend_round_registration_incomplete')
    return {'comparisons': len(expected), 'service_suites': len({r['cohort'] for r in rows}),
            'comparison_ids': sorted(expected)}


def _client(instance, build, *arguments):
    require(re.fullmatch('[a-z0-9][a-z0-9-]*', instance), 'invalid_trend_service_instance')
    env = dict(os.environ, QR_BACKTEST_INSTANCE=instance, QR_BACKTEST_EXPECT_SUBMIT_BUILD=build)
    env.pop('QR_BACKTEST_RELEASE_NAME', None)
    raw = subprocess.check_output([shutil.which('pwsh') or 'powershell', '-NoProfile', '-File', str(Path(__file__).with_name('client.ps1')),
                                   *arguments], env=env)
    return raw, parse_json(raw)


def _service_receipt(instance, service_plan, run_id, archive, trust, verify_raw=None):
    from quant_research.adapters.order_timing import task_timer, stage
    timer = task_timer(service_plan.get('task_id'), LANE, service_plan['trial_id'])
    with stage(timer, 'order_readback', service_run_id=run_id):
        envelope_raw, _ = _client(instance, service_plan['build_sha256'], 'result', run_id)
        return checked_service_receipt(service_plan, run_id, archive, trust, verify_raw, envelope_raw)


def checked_service_receipt(service_plan, run_id, archive, trust, verify_raw, envelope_raw):
    """Verify the saved client responses and their full archive using the enrolled release."""
    trial, definition_sha = service_plan['trial_id'], service_plan['definition_sha256']
    build = service_plan['build_sha256']
    envelope = parse_json(envelope_raw)
    require(isinstance(envelope, dict) and isinstance(envelope.get('manifest'), dict), 'trend_signed_suite_incomplete')
    manifest = envelope['manifest']
    expected = {(row['role'], row['cohort'], row['scenario']) for row in service_plan['accounts']}
    actual = {(row['role'], row['cohort'], row['scenario']) for row in manifest['accounts']}
    require(actual == expected and len(actual) == len(service_plan['accounts']) and
            manifest['environment'] == 'engineering' and manifest['run_id'] == run_id and
            manifest['trial_id'] == trial and
            manifest['definition_sha256'] == definition_sha and
            manifest['plan_sha256'] == canonical_hash(service_plan) and
            manifest['build_sha256'] == build,
            'trend_signed_suite_incomplete')
    bundle_ref = manifest['artifact_ref']
    bundle_raw = archive.resolve(bundle_ref['sha256']).read_bytes()
    require(sha256(bundle_raw).hexdigest() == bundle_ref['sha256'] and
            len(bundle_raw) == bundle_ref['bytes'], 'trend_signed_bundle_changed')
    verify_attestation(envelope, receipt_authority(trust, archive),
                       environment='engineering', trial_id=trial, task_id=service_plan['task_id'],
                       lane=LANE, definition_sha256=definition_sha,
                       plan_revision=service_plan['plan_revision'],
                       expected_accounts=service_plan['accounts'],
                       resolve_many=archive.resolve_many, build_sha256=build,
                       run_id=run_id, plan_sha256=canonical_hash(service_plan),
                       resolve_expected=lambda sizes: archive.resolve_many(sizes, expected_sizes=sizes),
                       verified_bundle_bytes=bundle_raw)
    summary = verification_summary(manifest)
    if verify_raw is None:
        verify_raw = canonical_bytes(summary)
    else:
        require(parse_json(verify_raw) == summary, 'trend_collected_verification_differs')
    check_cost_attestation(financial_execution(service_plan), manifest)
    bundle = parse_json(bundle_raw)
    require(bundle['schema'] == 1 and isinstance(bundle['files'], dict), 'trend_signed_bundle_invalid')
    by_role = {(row['role'], row['scenario']): row for row in manifest['accounts']}
    for row in manifest['accounts']:
        account_id = row['computation_id']
        path = 'accounts/' + account_id + '/manifest.json'
        require(any(ref['path'] == path and ref['sha256'] == bundle['files'][path]['sha256']
                    for ref in row['evidence']), 'trend_signed_account_manifest_absent')
    return {'verify_raw': verify_raw, 'envelope_raw': envelope_raw, 'bundle_raw': bundle_raw,
            'manifest': manifest,
            'bundle': bundle, 'by_role': by_role}


def _project_original(archive, production, bundle, root):
    """Copy original signed bytes once, then archive those same bytes under the central store."""
    members = bundle['files']
    require(all(member_name(name) for name in members), 'trend_signed_bundle_unsafe_path')
    sizes = {ref['sha256']: ref['byte_size'] for ref in members.values()}
    sources = archive.resolve_many(sizes, expected_sizes=sizes)
    root = root.resolve()
    expected = {name: {'sha256': ref['sha256'], 'bytes': ref['byte_size']} for name, ref in members.items()}
    members_by_path = [(Path(name), ref) for name, ref in expected.items()]

    directories = {}
    for relative in sorted({path.parent for path, _ in members_by_path}):
        directory = (root / relative).resolve()
        require(directory.is_relative_to(root), 'trend_signed_bundle_escapes_root')
        directory.mkdir(parents=True, exist_ok=True)
        directories[relative] = directory

    def project(entry):
        path, ref = entry
        destination = (directories[path.parent] / path.name).resolve()
        require(destination.is_relative_to(root), 'trend_signed_bundle_escapes_root')
        if not destination.exists():
            temporary = None
            try:
                with NamedTemporaryFile(dir=destination.parent, prefix='signed-', delete=False) as tmp:
                    temporary = Path(tmp.name)
                    with sources[ref['sha256']].open('rb') as source:
                        shutil.copyfileobj(source, tmp)
                require(artifact_file_identity(temporary) == ref, 'trend_signed_copy_changed')
                try:
                    # Windows rename and POSIX link both refuse an existing destination.
                    if os.name == 'nt':
                        temporary.rename(destination)
                    else:
                        os.link(temporary, destination)
                except FileExistsError:
                    pass
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
        require(artifact_file_identity(destination) == ref, 'trend_signed_projection_changed')

    with ThreadPoolExecutor(max_workers=4, thread_name_prefix='qr-signed-projection') as pool:
        for _ in pool.map(project, members_by_path):
            pass
    production.freeze_tree(root, expected_files=expected, io_workers=4)


def _result_ref(row, signed, role, scenario):
    service = signed['by_role'][role, scenario]
    planned = row['workload']['native_accounts']
    expected_id = planned[row['job']]['account_id']
    require(service['computation_id'] == expected_id, 'trend_service_account_identity_differs')
    path = 'accounts/' + expected_id + '/manifest.json'
    raw = (row['account_root'] / path).read_bytes()
    manifest = parse_json(raw)
    digest = sha256(raw).hexdigest()
    require(manifest['identity'] == planned[row['job']]['identity'] and
            manifest['audit']['status'] == 'passed' and digest == signed['bundle']['files'][path]['sha256'],
            'trend_signed_account_readback_differs')
    return {**planned[row['job']], 'audit': manifest['audit'], 'manifest_sha256': digest,
            'reused': True, 'cache_origin': 'signed_service'}


def _projected_result(row, signed, evidence):
    role = row['plan']['signed_suite']['candidate_role']
    accounts = {}
    for name in row['workload']['native_accounts']:
        target = next(j[1] for j in row['plan']['account_jobs'] if j[0] == name)
        service_role = role if target == 'candidate' else target
        scenario = name.rsplit(':', 1)[-1]
        accounts[name] = _result_ref({**row, 'job': name}, signed, service_role, scenario)
    bases = {name: accounts[alias['native_role']]
             for name, alias in row['workload']['base_equivalences'].items()}
    return {'status': 'completed', 'item_id': row['item_id'],
            'plan_id': canonical_hash(row['plan']),
            'delivery_comparison_id': row['spec']['comparison_id'],
            'design': row['plan']['experiments'][0], 'accounts': accounts,
            'base_accounts': bases, 'base_equivalences': row['workload']['base_equivalences'],
            'qualification': signed['manifest']['evaluation'].get('qualification', {}),
            'deployment_allowed': False, 'signed_service': evidence, **frozen_visibility(row['plan'])}


def _collected_suite(group, workspace, settings, service_plan, run_id, production):
    paths = [Path(row['workload']['result_path']) for row in group]
    if not all(path.is_file() for path in paths):
        return False
    # A crash can leave a subset of comparison files. Reuse a whole cohort
    # only after reproducing its exact projection from the original signed data.
    results = [read_json(path) for path in paths]
    evidence = results[0]['signed_service']
    manifest, bundle_path = _review_attestation(evidence, workspace, settings, service_plan)
    require(manifest['run_id'] == run_id, 'trend_collected_run_differs')
    signed_dir = group[0]['account_root'].parent/'signed-service'
    for key, name in (('envelope_ref', 'envelope.json'), ('verification_ref', 'verification.json'),
                      ('artifact_bundle_ref', 'artifact_bundle.json')):
        require(Path(evidence[key]['path']).resolve() == (signed_dir/name).resolve(),
                'trend_collected_evidence_path_differs')
    proof = read_json(verify_ref(evidence['verification_ref'], workspace))
    require(proof['verified_accounts'] == len(service_plan['accounts']) and
            proof['scope'] == manifest['environment'] and proof['run_id'] == run_id and
            proof['trial_id'] == service_plan['trial_id'] and proof['artifact'] == manifest['artifact_ref'],
            'trend_collected_verification_differs')
    signed = {'manifest': manifest, 'bundle': read_json(bundle_path),
              'by_role': {(a['role'], a['scenario']): a for a in manifest['accounts']}}
    for row, result in zip(group, results):
        require(result == _projected_result(row, signed, evidence), 'trend_collected_projection_differs')
    # Complete the final archival boundary if interrupted just after the last write.
    _archive_files(production, paths)
    return True


def collect(ledger, archive, production, rows, runs, instance, trust, *, apply, resume=False):
    """Verify each full signed suite, then bind only the item's frozen subset."""
    state = ledger.status()['state']
    task, _, _ = load_session(ledger, state=state, materialize_accounts=False)
    expected = {'campaign:' + canonical_hash(row['plan']) + ':' + row['item_id'] for row in rows}
    require(expected <= {row['comparison_id'] for row in task['comparisons']} and
            set(runs) == set(COHORT_ORDER), 'trend_round_not_fully_preregistered')
    for row in rows:
        _registered_spec(state, task, row, ledger.workspace)
    outputs = []
    for cohort in COHORT_ORDER:
        group = [row for row in rows if row['cohort'] == cohort]
        service_plan = group[0]['service_plan']
        if resume and apply and _collected_suite(group, ledger.workspace, trust, service_plan, runs[cohort], production):
            outputs.append({'cohort': cohort, 'run_id': runs[cohort],
                            'verified_accounts': len(service_plan['accounts'])})
            continue
        account_root = group[0]['account_root']
        saved = account_root.parent / 'signed-service' / 'verification.json'
        signed = _service_receipt(instance, service_plan, runs[cohort], archive, trust,
                                  saved.read_bytes() if saved.exists() else None)
        for row in group:
            for name, job in row['workload']['native_accounts'].items():
                target = next(j[1] for j in row['plan']['account_jobs'] if j[0] == name)
                role = row['plan']['signed_suite']['candidate_role'] if target == 'candidate' else target
                scenario = name.rsplit(':', 1)[-1]
                require(signed['by_role'][role, scenario]['computation_id'] == job['account_id'],
                        'trend_signed_account_identity_differs')
        if not apply:
            outputs.append({'cohort': cohort, 'run_id': runs[cohort],
                            'verified_accounts': len(service_plan['accounts'])})
            continue
        _project_original(archive, production, signed['bundle'], account_root)
        signed_dir = account_root.parent / 'signed-service'
        for name, raw in (('verification.json', signed['verify_raw']),
                          ('envelope.json', signed['envelope_raw']),
                          ('artifact_bundle.json', signed['bundle_raw'])):
            _retain_exact(signed_dir / name, raw)
        _archive_files(production, [signed_dir / name for name in
                                    ('verification.json', 'envelope.json', 'artifact_bundle.json')])
        evidence = {'verification_ref': reference(signed_dir / 'verification.json'),
                    'envelope_ref': reference(signed_dir / 'envelope.json'),
                    'artifact_bundle_ref': reference(signed_dir / 'artifact_bundle.json'),
                    'service_artifact_ref': signed['manifest']['artifact_ref']}
        state = ledger.status()['state']
        current, _, _ = load_session(ledger, state=state, materialize_accounts=False)
        require(current['run_id'] == task['run_id'] and current['status'] == 'active',
                'trend_collect_task_changed')
        for row in group:
            spec = _registered_spec(state, current, row, ledger.workspace)
            result = _projected_result({**row, 'spec': spec}, signed, evidence)
            final_result(spec, ledger.workspace, result=result)
            RunStore(Path(row['workload']['result_path']).parent).freeze('result.json', result)
        _archive_files(production, [Path(row['workload']['result_path']) for row in group])
        outputs.append({'cohort': cohort, 'run_id': runs[cohort],
                        'verified_accounts': len(service_plan['accounts'])})
    return outputs


def publish(ledger, rows, analyses, *, apply, previous_reviews=None):
    """Register researcher-written six-section reviews through the native task API."""
    ids = {('campaign:' + canonical_hash(row['plan']) + ':' + row['item_id']): row for row in rows}
    require(set(analyses) == set(ids), 'trend_analysis_inventory_incomplete')
    if previous_reviews is not None:
        require(set(previous_reviews) == set(ids), 'trend_previous_review_inventory_differs')
    saved_deliveries = {}
    saved_revisions = []
    if previous_reviews is not None and apply:
        task, _, _ = load_session(ledger, materialize_accounts=False)
        saved_deliveries = {row['comparison_id']: row for row in task['deliveries']
                            if row.get('comparison_id') in ids}
        saved_revisions = task.get('delivery_review_revisions', [])
    reviews = []
    for cid, row in ids.items():
        analysis = analyses[cid]
        require(set(analysis) == {'classification', *ANALYSIS_FIELDS} and
                analysis['classification'] in ('new', 'inherited', 'variant', 'reopening', 'duplicate', 'unknown') and
                analysis['classification'] == row['plan']['classification'] and
                all(isinstance(analysis[name], str) and analysis[name].strip() for name in ANALYSIS_FIELDS),
                'trend_economic_analysis_incomplete')
        result_path = Path(row['workload']['result_path'])
        result = read_json(result_path)
        report = result_path.with_name('review.md')
        content = '# ' + row['item_id'] + ' · ' + row['cohort'] + '\n\n' + '\n\n'.join(
            '## ' + title + '\n\n' + analysis[name].strip()
            for name, title in zip(ANALYSIS_FIELDS, TITLES)) + '\n'
        require(not report.exists() or report.read_bytes() == content.encode(),
                'trend_existing_review_differs')
        if apply:
            _retain_exact(report, content.encode())
        output = result_path.with_name('economic-review.json')
        if previous_reviews is not None:
            previous = previous_reviews[cid]
            verified = verify_ref(previous, ledger.workspace)
            require(verified.parent.resolve() == output.parent.resolve()
                    and read_json(verified)['comparison_id'] == cid,
                    'trend_previous_review_comparison_differs')
            output = output.with_name('economic-review-after-' + previous['sha256'] + '.json')
        reviews.append({'comparison_id': cid, 'report_ref': _bytes_ref(report, content.encode()),
                        'analysis': {name: analysis[name] for name in ANALYSIS_FIELDS},
                        'evidence_refs': [reference(result_path), result['signed_service']['envelope_ref']],
                        'output': output})
    if not apply:
        return {'reviews': len(reviews), 'registered': False}
    _archive_files(ledger.store, [Path(row['report_ref']['path']) for row in reviews])
    # Compare the newly observed bytes before publishing to an occupied evidence path.
    # In particular a changed comparator must not overwrite an already registered review.
    with TemporaryDirectory(prefix='.economic-reviews-', dir=reviews[0]['output'].parent) as temporary:
        staged = [{**row, 'output': Path(temporary)/f'{index}.json'}
                  for index, row in enumerate(reviews)]
        rebuilt = economic_reviews(ledger, reviews=staged)
        require(len(rebuilt) == len(reviews), 'trend_rebuilt_review_inventory_differs')
        refs = [_retain_exact(row['output'], verify_ref(ref, ledger.workspace).read_bytes())
                for row, ref in zip(reviews, rebuilt)]
    _archive_files(ledger.store, [Path(row['output']) for row in reviews])
    deliveries = []
    for cid, ref in zip(ids, refs):
        old = saved_deliveries.get(cid)
        if old is not None:
            require(previous_reviews is not None and
                    old.get('economic_review_ref') in (previous_reviews[cid], ref),
                    'trend_previous_review_receipt_differs')
        linked_revision = old is not None and any(
            revision.get('comparison_id') == cid and
            revision.get('previous_economic_review_ref') == previous_reviews[cid] and
            revision.get('economic_review_ref') == ref for revision in saved_revisions)
        replacing = old is not None and (old.get('economic_review_ref') == previous_reviews[cid]
                                         or linked_revision)
        deliveries.append({'item_id': cid, 'comparison_id': cid,
                           'classification': analyses[cid]['classification'], 'status': 'completed',
                           'result_ref': reference(Path(ids[cid]['workload']['result_path'])),
                           'economic_review_ref': ref,
                           **({'previous_economic_review_ref': previous_reviews[cid]}
                              if replacing else {})})
    record_deliveries(ledger, deliveries=deliveries)
    return {'reviews': len(refs), 'registered': True}


def _registered_spec(state, task, row, workspace):
    plan_ref = reference(row['plan_path'])
    workload_ref = reference(row['workload_path'])
    cid = 'campaign:' + canonical_hash(row['plan']) + ':' + row['item_id']
    registered = next((spec for spec in task['comparisons'] if spec['comparison_id'] == cid), None)
    require(registered is not None and registered['plan_ref'] == plan_ref and
            registered['workload_ref'] == workload_ref, 'trend_round_registered_comparison_changed')
    spec = comparison_spec(state, plan_ref, workload_ref, row['account_root'], workspace)
    require(registered == spec == row.get('spec', spec), 'trend_round_registered_comparison_changed')
    return spec


def _registered_rows(ledger, folder, *, task=None, state=None):
    """Authenticate the preregistered matrix before any result exists."""
    state = ledger.status()['state'] if state is None else state
    if task is None:
        task, _, _ = load_session(ledger, state=state, materialize_accounts=False)
    rows, binding = [], None
    folder = folder.resolve()
    for cohort in COHORT_ORDER:
        cohort_root = folder / cohort
        paths = sorted(cohort_root.glob('*/plan.json'))
        require(paths, 'trend_review_missing_frozen_cohort:' + cohort)
        for plan_path in paths:
            item_id = plan_path.parent.name
            workload_path = plan_path.parent / 'items' / item_id / 'workload.json'
            require(workload_path.is_file(), 'trend_review_missing_workload:' + item_id)
            plan_raw, workload_raw = plan_path.read_bytes(), workload_path.read_bytes()
            plan, workload = parse_json(plan_raw), parse_json(workload_raw)
            result_path = workload_path.with_name('result.json')
            require(plan['experiments'][0]['item_id'] == item_id and
                    workload['item_id'] == item_id and
                    result_path.resolve().is_relative_to(folder) and
                    Path(workload['result_path']).resolve() == result_path.resolve() and
                    plan['signed_suite']['trial_id'] and
                    plan['delivery_contract']['mandate_sha256'],
                    'trend_review_frozen_plan_differs')
            current = (plan['delivery_contract']['version'],
                       plan['delivery_contract']['mandate_sha256'])
            require(binding is None or binding == current, 'trend_review_mixed_mandates')
            binding = current
            mandate = verify_contract(state, plan)
            row = {'cohort': cohort, 'item_id': item_id, 'plan': plan, 'workload': workload,
                   'plan_path': plan_path, 'workload_path': workload_path,
                   'account_root': cohort_root / '_accounts'}
            spec = _registered_spec(state, task, row, ledger.workspace)
            require(spec['plan_ref']['sha256'] == sha256(plan_raw).hexdigest() and
                    spec['workload_ref']['sha256'] == sha256(workload_raw).hexdigest(),
                    'trend_round_registered_comparison_changed')
            row.update(comparison_id=spec['comparison_id'], spec=spec)
            rows.append(row)
    inventory = {row['item_id'] for row in rows if row['cohort'] == 'continuous'}
    require(len(inventory) >= 5 and all({row['item_id'] for row in rows if row['cohort'] == cohort} == inventory
                                        for cohort in COHORT_ORDER) and
            len(rows) == len(inventory) * len(COHORT_ORDER),
            'trend_review_comparison_inventory_incomplete')
    original = _signed_service_scope(task, mandate, ledger.workspace)
    transport, approved, _, _ = original
    frozen = approved
    if task.get('signed_service_repair'):
        from quant_research.continuity.provider_binding import _signed_service_execution_scope
        transport, approved, _, _ = _signed_service_execution_scope(task, mandate, ledger.workspace, original=original)
    for row in rows:
        service_plan = frozen[row['cohort']]
        suite = row['plan']['signed_suite']
        require(suite['trial_id'] == service_plan['trial_id'] and
                suite['plan_sha256'] == canonical_hash(service_plan) and
                suite['definition_sha256'] == service_plan['definition_sha256'] and
                suite['build_sha256'] == service_plan['build_sha256'],
                'trend_review_unapproved_service_plan')
        row['service_plan'] = approved[row['cohort']]
        row['registered_service_plan'] = service_plan
    return rows, mandate, transport, approved


def _frozen_review_rows(ledger, folder, *, task=None, state=None):
    """Add collected original bytes to the centrally registered comparison matrix."""
    rows, mandate, transport, approved = _registered_rows(ledger, folder, task=task, state=state)
    for row in rows:
        result_path = Path(row['workload']['result_path'])
        require(result_path.is_file(), 'trend_review_missing_collected_result')
        raw = result_path.read_bytes()
        result = parse_json(raw)
        final_result(row['spec'], ledger.workspace, result=result)
        require(result.get('signed_service') and result.get('deployment_allowed') is False,
                'trend_review_requires_signed_collected_result')
        result_ref = _bytes_ref(result_path, raw)
        if task is not None and task['status'] == 'completed':
            require(any(delivery.get('comparison_id') == row['comparison_id'] and
                        delivery['result_ref'] == result_ref and delivery['status'] == 'completed'
                        for delivery in task['deliveries']), 'trend_review_delivered_result_differs')
        row.update(result=result, result_ref=result_ref)
    return rows, mandate, transport, approved


def _publish_frozen_rows(ledger, archive, release, runtime_path, definition_path, folder, settings,
                         *, for_collect=False):
    """Revalidate original source bytes and native plans without forming targets."""
    action = 'collect' if for_collect else 'publish'
    task, _, _ = load_session(ledger, materialize_accounts=False)
    require(task['status'] == 'active' and task['scope'] == 'research' and task['lane'] == LANE,
            'trend_' + action + '_needs_active_research_task')
    rows, mandate, transport, approved = (_registered_rows(ledger, folder, task=task) if for_collect else
                                           _frozen_review_rows(ledger, folder))
    state = ledger.status()['state']
    active = state['versions'][state['active_version']]
    require(active['mandate'] == mandate and all(
                row['plan']['delivery_contract']['version'] == state['active_version'] and
                row['plan']['delivery_contract']['mandate_sha256'] == active['sha256']
                for row in rows), 'trend_publish_active_mandate_differs_from_frozen_plan')
    # The registered Rust accounts already bind the formation sources. New
    # formations still hash the executing checkout in prepare_freeze().
    files = (rows[0]['plan']['code_files'] if approved and
             all(plan.get('runner') == 'historical' for plan in approved.values()) else computation_files())
    _release_source_check(release, files, approved)
    require(all(settings[key] == transport[key] for key in
                ('environment', 'store_prefix', 'archive_root', 'build_sha256')) and receipt_identity(settings) == receipt_identity(transport)
            and transport['task_id'] == task['run_id'], 'trend_publish_release_or_task_differs')
    runtime_raw, definition_raw = runtime_path.read_bytes(), definition_path.read_bytes()
    runtime, definition = parse_json(runtime_raw), parse_json(definition_raw)
    first = financial_execution(next(iter(approved.values())))
    for raw, ref in ((runtime_raw, first['runtime_ref']),
                     (definition_raw, first['definition_ref'])):
        exact_fields(ref, ('sha256', 'bytes'), 'invalid_trend_source_ref')
        require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
                'trend_publish_input_differs_from_frozen_suite')
    candidates, controls = suite_roles(definition, definition['candidate_id'])
    require(definition['source_identity'] == canonical_hash(runtime)
            and runtime['initial_cash'] == definition['initial_cash'] == 100000
            and definition['constraints'] == mandate['constraints']
            and set(definition['classifications']) == set(candidates)
            and set(definition['classifications'].values()) <=
                {'new', 'inherited', 'variant', 'reopening', 'duplicate', 'unknown'},
            'trend_publish_frozen_definition_differs')
    refs = runtime['sources']
    require(isinstance(refs, dict) and {'quotes', 'events', 'calendar', 'event_proofs'} <= set(refs),
            'trend_publish_source_inventory_differs')
    sizes = {}
    extra = runtime.get('eight_asset_extension')
    extension_refs = (() if extra is None else
                      (extra['manifest_ref'], extra['old_prefix_quotes_ref'],
                       extra['full_calendar_ref'], *extra['sources'].values()))
    from quant_research_signal_runtime.trend_growth_sources import source_refs
    growth_refs = source_refs(runtime, definition)
    for ref in (first['runtime_ref'], first['definition_ref'], *refs.values(), *extension_refs, *growth_refs.values()):
        exact_fields(ref, ('sha256', 'bytes'), 'invalid_trend_source_ref')
        require(ref['sha256'] not in sizes or sizes[ref['sha256']] == ref['bytes'],
                'trend_publish_source_identity_collision')
        sizes[ref['sha256']] = ref['bytes']
    archive.resolve_many(sizes, expected_sizes=sizes, io_workers=1)
    release_plans = _service_plans(release, task['run_id'], sha256(runtime_raw).hexdigest(),
                                   sha256(definition_raw).hexdigest(), definition['candidate_id'])
    require(release_plans == approved and set(release_plans) == set(COHORT_ORDER),
            'trend_publish_release_plans_differ')
    require(all({row['item_id'] for row in rows if row['cohort'] == cohort} == set(candidates)
                for cohort in {row['cohort'] for row in rows}),
            'trend_publish_candidate_inventory_differs')
    if for_collect:
        from quant_research.continuity.provider_binding import _signed_service_spec
        frozen = {row['cohort']: row['registered_service_plan'] for row in rows}
        require(all(plan['accounts'] == matrix(financial_execution(plan), definition) for plan in approved.values()),
                'trend_service_plan_matrix_differs')
        for row in rows:
            cohort, *_ = _signed_service_spec(row['spec'], mandate, ledger.workspace,
                                              frozen, runtime, definition)
            require(cohort == row['cohort'], 'trend_collect_native_cohort_differs')
    for row in rows:
        role = row['plan']['signed_suite']['candidate_role']
        item_id = row['item_id']
        require(item_id in candidates and candidates[item_id] == role
                and row['plan']['round_number'] == task['round_number']
                and row['plan']['experiments'] == [definition['experiments'][role]]
                and row['plan']['classification'] == definition['classifications'][item_id]
                and row['plan']['code_files'] == row['workload']['computation_files'] == files
                and set(controls[item_id]) <= set(definition['roles']),
                'trend_publish_registered_plan_differs_from_frozen_definition')
        _base_provider_is_frozen(row['plan']['delivery_contract'], files,
                                 financial_execution(approved[row['cohort']]))
    return rows


def _frozen_qualification(mandate, workspace):
    provider = mandate.get('qualification')
    require(isinstance(provider, dict) and provider.get('function') == 'qualify' and
            provider.get('dependency_mode') == 'frozen', 'trend_review_qualification_not_frozen')
    source = provider['entrypoint']
    frozen = verify_ref(source, workspace)
    current = Path(trend_qualification.__file__).resolve()
    require(file_hash(current) == source['sha256'] == file_hash(frozen) and
            current.stat().st_size == source['bytes'] == frozen.stat().st_size and
            provider['dependency_modules']['quant_research_signal_runtime.trend_qualification'] == source,
            'trend_review_qualification_source_differs')
    return source


def _review_rolling(daily, months):
    """Every complete calendar-month lookback, retaining actual account returns."""
    dates = daily.index
    require(dates.is_unique and dates.is_monotonic_increasing, 'trend_review_unordered_rolling_calendar')
    cutoffs = dates - pd.DateOffset(months=months)
    starts = dates.searchsorted(cutoffs, side='right')
    ends = np.flatnonzero((cutoffs >= dates[0]) & (np.arange(len(dates)) + 1 - starts >= 2))
    if not len(ends):
        return {'status': 'unavailable', 'reason': 'No complete calendar lookback in this account.'}
    values = daily.to_numpy(dtype=float)
    # Rank in the same compounding order as metrics(). Compute the complete
    # metrics only for the four reported windows. Equal extrema keep the first.
    annual, drawdown = [], []
    for end in ends:
        section = values[starts[end]:end + 1]
        if not np.isfinite(section).all() or (section <= -1).any():
            metrics(section)  # Preserve the ordinary invalid-return diagnostic.
        nav = np.cumprod(1 + section)
        peaks = np.maximum.accumulate(nav).clip(min=1.)
        annual.append(nav[-1] ** (252 / len(section)) - 1)
        drawdown.append((nav / peaks - 1).min())

    def row(i):
        end = ends[i]
        start = starts[end]
        return {'start': str(dates[start].date()), 'end': str(dates[end].date()),
                **metrics(values[start:end + 1])}

    indices = range(len(ends))
    return {'status': 'available', 'months': months, 'windows': len(ends),
            'basis': '(end minus calendar months, end], 252-session annualization',
            'latest': row(-1), 'worst_annual_return': row(min(indices, key=annual.__getitem__)),
            'best_annual_return': row(max(indices, key=annual.__getitem__)), 'deepest_drawdown': row(min(indices, key=drawdown.__getitem__))}


def _calendar_sensitivity(daily):
    span = (daily.index[-1] - daily.index[0]).days
    require(span > 0, 'trend_review_calendar_span_missing')
    total = metrics(daily)['total_return']
    return {'annual_return': float((1 + total) ** (365.2425 / span) - 1),
            'elapsed_calendar_days_first_to_last': span, 'year_days': 365.2425}


def _weighted_annual_gap(returns, item_role, peer, scenario):
    pairs = [paired_metrics(returns[cohort][item_role, scenario], returns[cohort][peer, scenario])
             for cohort in COHORT_ORDER if cohort != 'continuous']
    sessions = sum(pair['candidate']['sessions'] for pair in pairs)
    return {'weighted': {'annual_return_gap': sum(pair['annual_return_gap'] * pair['candidate']['sessions']
                                                  for pair in pairs) / sessions},
            'weighting': 'matched_trading_sessions', 'sessions': sessions}


def _review_attestation(signed, workspace, transport, service_plan):
    envelope_path = verify_ref(signed['envelope_ref'], workspace)
    verify_ref(signed['verification_ref'], workspace)
    bundle_path = verify_ref(signed['artifact_bundle_ref'], workspace)
    envelope = read_json(envelope_path)
    require(transport['environment'] == 'engineering' and transport['lane'] == LANE
            and service_plan['build_sha256'] == transport['build_sha256'], 'trend_review_signed_scope_differs')
    manifest = verify_attestation_manifest(envelope, receipt_authority(transport),
        environment=transport['environment'], trial_id=service_plan['trial_id'], task_id=transport['task_id'],
        lane=LANE, definition_sha256=service_plan['definition_sha256'], plan_revision=service_plan['plan_revision'],
        expected_accounts=service_plan['accounts'], build_sha256=transport['build_sha256'],
        plan_sha256=canonical_hash(service_plan))
    require(signed['artifact_bundle_ref']['sha256'] == manifest['artifact_ref']['sha256'] and
            bundle_path.stat().st_size == manifest['artifact_ref']['bytes'] and
            signed['service_artifact_ref'] == manifest['artifact_ref'],
            'trend_review_signed_artifact_differs')
    return manifest, bundle_path


def _review_cohort(group, workspace, transport, service_plan, shared_roles=COMMON_ROLES, *,
                   include_stress=False):
    cohort = group[0]['cohort']
    require(all(row['cohort'] == cohort and row['account_root'] == group[0]['account_root'] for row in group),
            'trend_review_cohort_mixed')
    inventory, candidates, controls = {}, {}, {}
    signed = group[0]['result']['signed_service']
    for row in group:
        plan, workload, result = row['plan'], row['workload'], row['result']
        require(result['signed_service'] == signed and
                result['accounts'].keys() == workload['native_accounts'].keys(),
                'trend_review_collected_result_differs')
        item_id, candidate = row['item_id'], plan['signed_suite']['candidate_role']
        candidates[item_id] = candidate
        controls[item_id] = sorted({target for _, target, *_ in plan['account_jobs']
                                    if target not in shared_roles | {'candidate'}})
        for name, target, cost, delay, withdrawal in plan['account_jobs']:
            scenario = name.rsplit(':', 1)[-1]
            require(scenario in SCENARIOS and (cost, delay, withdrawal) == (*SCENARIOS[scenario], False),
                    'trend_review_job_contract_differs')
            role = candidate if target == 'candidate' else target
            key = role, scenario
            planned = workload['native_accounts'][name]
            observed = result['accounts'][name]
            require(observed['account_id'] == planned['account_id'] and
                    observed['identity'] == planned['identity'] and
                    observed['manifest_sha256'], 'trend_review_account_result_differs')
            if key in inventory:
                require(inventory[key] == observed, 'trend_review_shared_account_differs')
            else:
                inventory[key] = observed
        for alias, equivalence in workload['base_equivalences'].items():
            require(result['base_accounts'][alias] == result['accounts'][equivalence['native_role']] and
                    equivalence['native_role'].startswith('control:family_mix:'),
                    'trend_review_base_alias_differs')
    require(len(inventory) == len({role for role, _ in inventory}) * len(SCENARIOS) and
            set(inventory) == {(role, scenario) for role, _ in inventory for scenario in SCENARIOS},
            'trend_review_role_matrix_incomplete')
    manifest, _ = _review_attestation(signed, workspace, transport, service_plan)
    evaluation = manifest.get('evaluation')
    required = {'scope', 'candidates', 'controls', 'cohort', 'period', 'comparisons',
                'activity', 'trend_attribution_registry_ref', 'trend_attribution', 'qualification'}
    require(isinstance(evaluation, dict) and required <= set(evaluation) and
            evaluation['scope'] == 'trend_following_round' and evaluation['cohort'] == cohort and
            evaluation['candidates'] == candidates and
            {item: sorted(values) for item, values in evaluation['controls'].items()} == controls and
            set(evaluation['activity']) == set(evaluation['trend_attribution']) ==
            {f'{role}/{scenario}' for role, scenario in inventory} and
            evaluation['qualification'].get('production_adoption_certified') is False and
            evaluation['qualification'].get('live_opening_tradability_certified') is False,
            'trend_review_signed_evaluation_incomplete')
    for item, peers in controls.items():
        expected = {f'{peer}/{scenario}' for peer in shared_roles | set(peers) for scenario in SCENARIOS}
        require(set(evaluation['comparisons'].get(item, {})) == expected,
                'trend_review_signed_comparisons_incomplete')
    signed_accounts = {(row['role'], row['scenario']): row['computation_id']
                       for row in manifest['accounts']}
    require(len(signed_accounts) == len(manifest['accounts']) and
            {(row['role'], row['cohort'], row['scenario']) for row in manifest['accounts']} ==
            {(row['role'], row['cohort'], row['scenario']) for row in service_plan['accounts']} and
            signed_accounts == {key: value['account_id'] for key, value in inventory.items()},
            'trend_review_signed_matrix_differs')
    sessions = pd.DatetimeIndex(group[0]['plan']['delivery_contract']['sessions'])
    period = evaluation['period']
    require(period['sessions'] == len(sessions) and period['start'] == str(sessions[0].date()) and
            period['end'] == str(sessions[-1].date()) and period['initial_cash_cny'] == 100000 and
            period['annualization_sessions'] == 252, 'trend_review_signed_period_differs')
    store = RunStore(group[0]['account_root'])
    daily, summaries, audits, normal_books, performance, loaded = {}, {}, {}, {}, {}, {}
    keep = set(candidates.values()) | {'family_mix'}
    for (role, scenario), ref in sorted(inventory.items()):
        aid, identity = ref['account_id'], ref['identity']
        require(canonical_hash(identity) == aid, 'trend_review_account_id_differs')
        if aid not in loaded:
            tables, account_manifest = store.load_account(aid, identity, required=True)
            path = group[0]['account_root'] / 'accounts' / aid / 'manifest.json'
            require(file_hash(path) == ref['manifest_sha256'] and
                    account_manifest['audit'] == ref['audit'] and
                    account_manifest['audit']['status'] == 'passed' and
                    account_manifest['audit'].get('implementation', {}).get('status', 'passed') == 'passed',
                    'trend_review_original_account_differs')
            values = session_returns(tables['daily_equity'], sessions)
            summary = summarize_account(tables, identity, version=2)
            loaded[aid] = (tables, account_manifest, values, summary, ref['manifest_sha256'])
        tables, account_manifest, values, summary, digest = loaded[aid]
        require(account_manifest['identity'] == identity and digest == ref['manifest_sha256'] and
                account_manifest['audit'] == ref['audit'], 'trend_review_reused_account_differs')
        daily[role, scenario], summaries[role, scenario] = values, summary
        audits[role, scenario] = account_manifest['audit']
        performance[f'{role}/{scenario}'] = {
            'metrics_252': metrics(values), 'calendar_annualization_sensitivity': _calendar_sensitivity(values),
            'account_summary': summary,
            'signed_trend_attribution': evaluation['trend_attribution'][f'{role}/{scenario}']}
        if cohort == 'continuous':
            performance[f'{role}/{scenario}']['rolling_12m'] = _review_rolling(values, 12)
            performance[f'{role}/{scenario}']['rolling_36m'] = _review_rolling(values, 36)
        if scenario == 'normal' and role in keep:
            normal_books[role] = {name: tables[name] for name in
                                  ('daily_equity', 'daily_account', 'positions', 'fills', 'execution_contract')}
    comparisons = {}
    for item, role in candidates.items():
        comparisons[item] = {}
        for peer in sorted(shared_roles | set(controls[item])):
            for scenario in SCENARIOS:
                pair = paired_metrics(daily[role, scenario], daily[peer, scenario])
                require(pair == evaluation['comparisons'][item][f'{peer}/{scenario}'],
                        'trend_review_signed_comparison_differs')
                comparisons[item][f'{peer}/{scenario}'] = {
                    **pair,
                    'account_summary_difference': compare_summaries(summaries[role, scenario],
                                                                    summaries[peer, scenario])}
    return {'cohort': cohort, 'period': period, 'roles': performance, 'comparisons': comparisons,
            'approved_service_plan_sha256': canonical_hash(service_plan),
            'original_account_manifests': {
                f'{role}/{scenario}': {'account_id': ref['account_id'],
                                       'manifest_sha256': ref['manifest_sha256']}
                for (role, scenario), ref in sorted(inventory.items())},
            'signed_evaluation_ref': signed['envelope_ref'],
            'signed_qualification': evaluation['qualification'],
            'signed_activity': evaluation['activity'],
            **({'stress_reference': evaluation['stress_reference'], 'service_result': {
                'environment': manifest['environment'], 'run_id': manifest['run_id'],
                'trial_id': manifest['trial_id'], 'artifact': manifest['artifact_ref'],
            }} if include_stress else {}),
            'trend_attribution_registry_ref': evaluation['trend_attribution_registry_ref']}, \
        daily, audits, normal_books, candidates, controls


BASE_STUDY_ROUTES = [
    {'annual_return_gap_to_trend58_min': .02, 'drawdown_magnitude_max_reference': 't43'},
    {'annual_return_gap_to_trend58_min': 0., 'drawdown_magnitude_improvement_to_trend58_min': .015},
]
HIGH_RETURN_ROUTE = {'annual_return_min': .30, 'drawdown_magnitude_max_reference': 'candidate_annual_return'}
OFFENSIVE_ROUTE = {'continuous_annual_return_min': .30, 'session_weighted_independent_annual_return_min': .30}
DRAWDOWN_ROUTE = {'continuous_annual_return_min': .30,
                  'session_weighted_independent_annual_return_min': .30,
                  'continuous_max_drawdown_improvement_to_incumbent_min': .05,
                  'continuous_sharpe_improvement_to_incumbent_min': .10}
ABSOLUTE_OFFENSIVE_ROUTE = {**OFFENSIVE_ROUTE,
                            'continuous_max_drawdown_magnitude_max': .30,
                            'continuous_sharpe_min': 1.12}
ABSOLUTE_OFFENSIVE_OPPONENT = {'role': 'incumbent', 'item_id': 'TS85-09'}


def _is_absolute_offensive(criteria):
    return criteria['routes'] == [ABSOLUTE_OFFENSIVE_ROUTE]


def validate_absolute_offensive_opponent(definition):
    """Check the frozen executable role used for the TS85-09 comparisons."""
    criteria = definition['criteria']
    role = ABSOLUTE_OFFENSIVE_OPPONENT['role']
    require(criteria['scope'] == 'continuous_and_independent_annual_normal' and
            criteria['annualization_sessions'] == 252 and
            criteria.get('research_opponent') == ABSOLUTE_OFFENSIVE_OPPONENT and
            definition['roles'].get(role) == {'mechanism': 'trend_held_commodity_protection', 'parameters': {}} and
            all(role in peers for peers in definition['controls'].values()),
            'trend_review_absolute_offensive_opponent_differs')


def _absolute_offensive_checks(main, annual):
    require(annual is not None and set(annual) == set(COHORT_ORDER[1:]),
            'trend_review_offensive_missing_annual_cohort')
    years = {cohort: accounts['candidate'] for cohort, accounts in annual.items()}
    route = ABSOLUTE_OFFENSIVE_ROUTE
    drawdown = main['max_drawdown']
    sharpe = main['sharpe']
    require(all(type(year['sessions']) is int and year['sessions'] >= 2
                and np.isfinite(year['annual_return']) for year in years.values()) and
            np.isfinite(main['annual_return']) and -1 <= drawdown <= 0 and
            (sharpe is None or np.isfinite(sharpe)), 'trend_review_invalid_absolute_offensive_metrics')
    floor = route['session_weighted_independent_annual_return_min']
    sessions = sum(year['sessions'] for year in years.values())
    # Center on the floor so exact boundary values compare equal.
    gap = fsum(year['sessions'] * (year['annual_return'] - floor) for year in years.values()) / sessions
    checks = {'continuous_annual_return': main['annual_return'] >= route['continuous_annual_return_min'],
              'session_weighted_independent_annual_return': gap >= 0.,
              'continuous_max_drawdown': -drawdown <= route['continuous_max_drawdown_magnitude_max'],
              'continuous_sharpe': sharpe is not None and sharpe >= route['continuous_sharpe_min']}
    return {'checks': checks, 'passed': all(checks.values()), 'diagnostics': {
        'continuous_annual_return': main['annual_return'],
        'session_weighted_independent_annual_return': floor + gap,
        'weighted_annual_return_gap_to_floor': gap,
        'annual_sessions': sessions,
        'annual_cohort_sessions': {cohort: row['sessions'] for cohort, row in years.items()},
        'continuous_max_drawdown_magnitude': -drawdown,
        'continuous_sharpe': sharpe,
    }}


def _continuous_drawdown_episode(daily):
    """Locate the deepest loss, including the initial cash peak and an unrecovered last drawdown."""
    nav = np.r_[1., np.cumprod(1. + daily.to_numpy(dtype=float))]
    peaks = np.maximum.accumulate(nav)
    loss = 1. - nav / peaks
    trough = int(np.argmax(loss))
    depth = float(loss[trough])
    if depth == 0.:
        return {'max_drawdown_magnitude': 0., 'status': 'no_drawdown',
                'peak_close': None, 'trough_close': None, 'recovery_close': None,
                'peak_at_initial_funding': False, 'gain_required_from_trough': 0.}
    # Use the most recent visit to that high before the first deepest trough.
    peak = int(np.flatnonzero(nav[:trough] == peaks[trough])[-1])
    recovered = np.flatnonzero(nav[trough + 1:] >= peaks[trough])
    return {'max_drawdown_magnitude': depth,
            'status': 'recovered' if len(recovered) else 'underwater_at_cutoff',
            'peak_close': str(daily.index[peak - 1].date()) if peak else None,
            'peak_at_initial_funding': peak == 0,
            'trough_close': str(daily.index[trough - 1].date()),
            'recovery_close': str(daily.index[trough + int(recovered[0])].date()) if len(recovered) else None,
            'gain_required_from_trough': float(peaks[trough] / nav[trough] - 1.)}


def _second_continuous_drawdown_episode(daily):
    """Rank separate high-water drawdown cycles, including the open final cycle."""
    nav = np.r_[1., np.cumprod(1. + daily.to_numpy(dtype=float))]
    episodes = []
    peak = 0
    trough = None
    for index in range(1, len(nav)):
        if nav[index] >= nav[peak]:
            if trough is not None:
                episodes.append((1. - nav[trough] / nav[peak], peak, trough, index))
                trough = None
            peak = index
        elif trough is None or nav[index] < nav[trough]:
            trough = index
    if trough is not None:
        episodes.append((1. - nav[trough] / nav[peak], peak, trough, None))
    if len(episodes) < 2:
        return {'status': 'unavailable', 'reason': 'fewer_than_two_distinct_drawdown_episodes'}
    depth, peak, trough, recovery = sorted(episodes, key=lambda row: (-row[0], row[2]))[1]
    return {'status': 'recovered' if recovery is not None else 'underwater_at_cutoff',
            'max_drawdown_magnitude': float(depth),
            'peak_close': str(daily.index[peak - 1].date()) if peak else None,
            'peak_at_initial_funding': peak == 0,
            'trough_close': str(daily.index[trough - 1].date()),
            'recovery_close': str(daily.index[recovery - 1].date()) if recovery else None}


def _study_routes(criteria, main, parent, live, *, annual=None):
    declared = criteria['routes']
    if _is_absolute_offensive(criteria):
        require(criteria['scope'] == 'continuous_and_independent_annual_normal' and
                criteria['annualization_sessions'] == 252 and
                criteria.get('research_opponent') == ABSOLUTE_OFFENSIVE_OPPONENT,
                'trend_review_unrecognized_frozen_study_routes')
        return {'absolute_offensive_four_thresholds': _absolute_offensive_checks(main, annual)}
    if criteria['scope'] == 'continuous_and_independent_annual_normal' and declared == [DRAWDOWN_ROUTE]:
        require(criteria['annualization_sessions'] == 252 and annual is not None,
                'trend_review_unrecognized_frozen_study_routes')
        checked = check_drawdown_metrics(main, {cohort: row['candidate'] for cohort, row in annual.items()})
        return {'drawdown_four_thresholds': checked}
    if criteria['scope'] == 'continuous_and_independent_annual_normal':
        require(criteria['annualization_sessions'] == 252 and declared == [OFFENSIVE_ROUTE],
                'trend_review_unrecognized_frozen_study_routes')
        require(annual is not None and set(annual) == set(COHORT_ORDER) - {'continuous'},
                'trend_review_offensive_missing_annual_cohort')
        years = [row['candidate'] for row in annual.values()]
        require(all(type(year['sessions']) is int and year['sessions'] >= 2
                    and np.isfinite(year['annual_return']) for year in years)
                and np.isfinite(main['annual_return']), 'trend_review_invalid_annual_metrics')
        floor = OFFENSIVE_ROUTE['session_weighted_independent_annual_return_min']
        sessions = sum(year['sessions'] for year in years)
        # Center at the frozen floor so seven exact boundary values still compare equal.
        gap = fsum(year['sessions'] * (year['annual_return'] - floor) for year in years) / sessions
        continuous_pass = main['annual_return'] >= OFFENSIVE_ROUTE['continuous_annual_return_min']
        return {'offensive_continuous_and_annual_30pct': {
            'continuous_annual_return': main['annual_return'], 'weighted_annual_return': floor + gap,
            'weighted_annual_return_gap_to_floor': gap, 'annual_sessions': sessions,
            'years_at_or_above_floor': sum(year['annual_return'] >= floor for year in years),
            'continuous_passed': continuous_pass, 'weighted_annual_passed': gap >= 0.,
            'passed': continuous_pass and gap >= 0.}}
    require(criteria['scope'] == 'continuous_normal' and criteria['annualization_sessions'] == 252
            and declared in (BASE_STUDY_ROUTES, BASE_STUDY_ROUTES + [HIGH_RETURN_ROUTE]),
            'trend_review_unrecognized_frozen_study_routes')
    annual = main['annual_return']
    drawdown = abs(main['max_drawdown'])
    checks = {
        'return_plus_2pp_t43_drawdown': {
            'annual_return': annual >= parent['annual_return'] + .02,
            'drawdown': drawdown <= abs(live['max_drawdown'])},
        'return_at_least_trend58_drawdown_minus_1_5pp': {
            'annual_return': annual >= parent['annual_return'],
            'drawdown': drawdown <= abs(parent['max_drawdown']) - .015},
    }
    if HIGH_RETURN_ROUTE in declared:
        checks['high_return_30pct_drawdown_within_annual_return'] = {
            'annual_return': annual >= HIGH_RETURN_ROUTE['annual_return_min'],
            'drawdown': drawdown <= annual}
    for result in checks.values():
        result['passed'] = result['annual_return'] and result['drawdown']
    return checks


def review_numeric(rows, mandate, workspace, transport, approved_plans, *, criteria,
                   shared_roles=COMMON_ROLES):
    """Derive descriptive and frozen scientific evidence from collected original books only."""
    qualification_ref = _frozen_qualification(mandate, workspace)
    by_cohort = {cohort: [row for row in rows if row['cohort'] == cohort] for cohort in COHORT_ORDER}
    require(all(by_cohort.values()), 'trend_review_missing_cohort')
    item_rows = {row['item_id']: row for row in by_cohort['continuous']}
    plans = {item: row['plan']['statistical_plan'] for item, row in item_rows.items()}
    require(len(item_rows) >= 5 and all(value == next(iter(plans.values())) for value in plans.values()) and
            next(iter(plans.values()))['holm_family'] == len(item_rows),
            'trend_review_statistical_family_differs')
    statistical = next(iter(plans.values()))
    reports, returns, audits, books = {}, {}, {}, {}
    candidates, controls = None, None
    absolute_offensive = _is_absolute_offensive(criteria)
    for cohort in COHORT_ORDER:
        args = (by_cohort[cohort], workspace, transport, approved_plans[cohort])
        report, daily, cohort_audits, normal_books, item_map, item_controls = (
            _review_cohort(*args, shared_roles, include_stress=True) if absolute_offensive else
            _review_cohort(*args) if shared_roles == COMMON_ROLES else
            _review_cohort(*args, shared_roles))
        require(candidates is None or candidates == item_map and controls == item_controls,
                'trend_review_candidate_map_differs')
        candidates, controls = item_map, item_controls
        reports[cohort], returns[cohort], audits[cohort], books[cohort] = (
            report, daily, cohort_audits, normal_books)
    drawdown_study = criteria['routes'] == [DRAWDOWN_ROUTE]
    if drawdown_study:
        require(all('incumbent' in peers for peers in controls.values()),
                'trend_review_incumbent_direct_control_missing')
        _verify_incumbent({'cohorts': reports})
    if absolute_offensive:
        require(all('incumbent' in peers for peers in controls.values()),
                'trend_review_incumbent_direct_control_missing')
    base_role = mandate['target']
    require(base_role in mandate['benchmarks'], 'trend_review_frozen_base_missing')
    results, pvalues = {}, {}
    for item, role in sorted(candidates.items()):
        continuous = returns['continuous']
        candidate, trend58, t43 = (continuous[key, 'normal'] for key in (role, 'trend58', 't43'))
        paired_metrics(candidate, trend58)
        paired_metrics(candidate, t43)
        main, parent, live = metrics(candidate), metrics(trend58), metrics(t43)
        candidate_books = {cohort: {'candidate:normal': books[cohort][role],
                                    'deployed:normal': books[cohort]['family_mix']}
                           for cohort in COHORT_ORDER}
        qualification_audits = {cohort: {'candidate:normal': audits[cohort][role, 'normal'],
                                         'deployed:normal': audits[cohort]['family_mix', 'normal']}
                                  for cohort in COHORT_ORDER}
        trial_daily = {f'candidate:{scenario}': continuous[role, scenario] for scenario in SCENARIOS}
        trial_daily.update({f'{base_role}:{scenario}': continuous['family_mix', scenario]
                            for scenario in SCENARIOS})
        # The ordinary-trial control inventory was not preregistered for this
        # descriptive campaign. Diagnose the frozen direct mechanisms and cash;
        # keep TREND58, T43 and passive as separately reported references.
        role_controls = sorted(set(controls[item]) | {'cash'})
        for peer in role_controls:
            trial_daily.update({f'control:{peer}:{scenario}': continuous[peer, scenario]
                                for scenario in SCENARIOS})
        def qualify(comparisons):
            translated = {'deployed': comparisons[base_role],
                          **{f'control:{peer}': comparisons[f'control:{peer}']
                             for peer in role_controls}}
            return trend_qualification.qualify_tables(
                candidate_books['continuous'], mandate=mandate, comparisons=translated,
                audits={f'{r}/{s}': audit for (r, s), audit in audits['continuous'].items()},
                initial_cash=100000)
        trial = benchmark_trial_v1(
            trial_daily, mandate=mandate, variants=tuple(SCENARIOS),
            roles=['candidate', *(f'control:{peer}' for peer in role_controls)],
            trial_kind='exploratory', qualify=qualify,
            verify_handoff=lambda ref: verify_ref(ref, workspace))
        annual_comparisons = {}
        for peer in ['family_mix', *role_controls]:
            key = 'deployed' if peer == 'family_mix' else f'control:{peer}'
            annual_comparisons[key] = {scenario: _weighted_annual_gap(returns, role, peer, scenario)
                                       for scenario in SCENARIOS}
        annual_qualification = trend_qualification.qualify_annual(
            candidate_books, mandate=mandate, comparisons=annual_comparisons,
            audits_by_cohort=qualification_audits, initial_cash=100000)
        annual = {cohort: {'candidate': reports[cohort]['roles'][f'{role}/normal']['metrics_252'],
                           'trend58': reports[cohort]['roles']['trend58/normal']['metrics_252'],
                           't43': reports[cohort]['roles']['t43/normal']['metrics_252'],
                           **({'incumbent': reports[cohort]['roles']['incumbent/normal']['metrics_252']}
                              if drawdown_study or absolute_offensive else {})}
                  for cohort in COHORT_ORDER if cohort != 'continuous'}
        routes = _study_routes(criteria, main, parent, live, annual=annual)
        worst_return = min(annual, key=lambda name: annual[name]['candidate']['annual_return'])
        worst_drawdown = max(annual, key=lambda name: abs(annual[name]['candidate']['max_drawdown']))
        block, draws, seed = (statistical[key] for key in ('block_sessions', 'bootstrap_draws', 'seed'))
        if len(candidate) >= 3 * block:
            inference = block_evidence(candidate.to_numpy() -
                                       continuous['family_mix', 'normal'].to_numpy(),
                                       block=block, draws=draws, seed=seed)
            pvalues[item] = inference['one_sided_p']
        else:
            inference = {'status': 'unavailable', 'reason': 'Fewer than three frozen blocks.'}
        results[item] = {
            'candidate_role': role, 'direct_controls': controls[item],
            'scientific_diagnostic_roles': {'benchmark': base_role,
                                           'controls': [f'control:{peer}' for peer in role_controls],
                                           'status': 'conditional_diagnostic_not_preregistered_ordinary_trial'},
            'stop_routes': routes, 'stop_goal_met': any(value['passed'] for value in routes.values()),
            'continuous_normal': {'candidate': main, 'trend58': parent, 't43': live,
                                  **({'incumbent': reports['continuous']['roles']['incumbent/normal']['metrics_252']}
                                      if drawdown_study or absolute_offensive else {})},
            'independent_annual': annual,
            'worst_annual_return_cohort': worst_return,
            'deepest_annual_drawdown_cohort': worst_drawdown,
            'original_evaluator_continuous_diagnostic': trial,
            'original_qualification_annual_diagnostic': annual_qualification,
            'exploratory_block_vs_frozen_base': inference}
        if (HIGH_RETURN_ROUTE in criteria['routes'] or OFFENSIVE_ROUTE in criteria['routes'] or
                drawdown_study or absolute_offensive):
            episode = _continuous_drawdown_episode(candidate)
            require(episode['max_drawdown_magnitude'] == abs(main['max_drawdown']),
                    'trend_review_continuous_drawdown_episode_differs')
            results[item]['continuous_drawdown_episode'] = episode
        if drawdown_study or absolute_offensive:
            results[item]['continuous_second_drawdown_episode'] = _second_continuous_drawdown_episode(candidate)
    holm_field = 'exploratory_holm_five' if len(candidates) == 5 else 'exploratory_holm_family'
    if set(pvalues) == set(candidates):
        corrected = holm([pvalues[item] for item in sorted(candidates)])
        for item, adjusted in zip(sorted(candidates), corrected):
            results[item][holm_field] = {
                'status': 'available', 'raw_p': pvalues[item], 'adjusted_p': float(adjusted),
                'family': sorted(candidates), 'comparison': 'candidate minus frozen Base, continuous normal',
                'historical_sample_reused': True}
    else:
        for item in results:
            results[item][holm_field] = {
                'status': 'unavailable', 'reason': 'An item lacks frozen block evidence.'}
    return {'schema': 'trend_round_review_v1', 'status': 'derived_from_collected_original_accounts',
            'mandate_sha256': rows[0]['plan']['delivery_contract']['mandate_sha256'],
            'frozen_service_transport_ref': mandate['efficiency_policy']['service_execution_ref'],
            'frozen_qualification_ref': qualification_ref,
            **({'research_opponent': criteria['research_opponent']} if absolute_offensive else {}),
            'statistical_plan': statistical,
            'cohorts': reports, 'candidates': results,
            'scope': 'historically viewed exploratory engineering accounts; no production or live qualification'}


def central_task(ledger, task_id):
    """Look up the central task directly, independent of the active workspace pointer."""
    require(re.fullmatch(r'research-[0-9a-f]{32}', task_id), 'trend_review_invalid_task_id')
    verify_workspace_runtime(ledger.workspace)
    task, revision = ledger.store.get('research_session', LANE + '/' + task_id)
    require(canonical_hash(task) == revision and task['run_id'] == task_id and
            task['scope'] == 'research' and task['lane'] == LANE,
            'trend_review_central_task_differs')
    return task


def comparison_folder(task, research_root):
    roots = {Path(spec['account_root']).resolve().parent.parent
             for spec in task['comparisons'] if spec.get('kind') == 'campaign'}
    task_root = research_root / task['run_id']
    require(len(roots) == 1 and next(iter(roots)).is_relative_to(task_root),
            'trend_review_task_evidence_root_differs')
    return next(iter(roots))


def _task_review_folder(ledger, task_id, research_root):
    task = central_task(ledger, task_id)
    return task, comparison_folder(task, research_root)


def _review_rows(ledger, folder, task):
    state = None
    if task is not None:
        # Named historical reads never take the lane's mutation/stream lock.
        with ledger.store.connection() as connection, connection.cursor() as cursor:
            state, _, _ = ledger._read(cursor)
    return _frozen_review_rows(ledger, folder, task=task, state=state)


def review(ledger, folder, *, task=None):
    rows, mandate, transport, approved = _review_rows(ledger, folder, task)
    definition_ref = rows[0]['plan']['delivery_contract']['base_provider']['config']['definition_ref']
    require(all(strategy_digest(plan) == definition_ref['sha256'] for plan in approved.values()),
            'trend_review_study_definition_differs')
    definition = read_json(verify_ref(definition_ref, ledger.workspace))
    if _is_absolute_offensive(definition['criteria']):
        validate_absolute_offensive_opponent(definition)
        require(all(financial_execution(plan).get('cost_policy') == LIVE_DAILY_COST
                    for plan in approved.values()), 'trend_review_absolute_offensive_cost_policy_differs')
    return review_numeric(rows, mandate, ledger.workspace, transport, approved,
                          criteria=definition['criteria'], shared_roles=common_roles(definition))


def _signed_book(rows, workspace, transport, service_plan, cohort, role, scenario):
    group = [row for row in rows if row['cohort'] == cohort]
    first = group[0]
    signed, root = first['result']['signed_service'], first['account_root']
    require(all(row['result']['signed_service'] == signed and row['account_root'] == root for row in group),
            'trend_book_comparison_cohort_differs')
    manifest, bundle_path = _review_attestation(signed, workspace, transport, service_plan)
    matrix = {(row['role'], row['cohort'], row['scenario']): row for row in manifest['accounts']}
    require(len(matrix) == len(manifest['accounts']) and set(matrix) ==
            {(row['role'], row['cohort'], row['scenario']) for row in service_plan['accounts']},
            'trend_review_signed_matrix_differs')
    require((role, cohort, scenario) in matrix, 'trend_signed_book_role_unavailable:' + role)
    claim = matrix[role, cohort, scenario]
    found = [row['result']['accounts'][name]
             for row in group for name, target, *_ in row['plan']['account_jobs']
             if name.rsplit(':', 1)[-1] == scenario and
             (row['plan']['signed_suite']['candidate_role'] if target == 'candidate' else target) == role]
    require(found and all(ref == found[0] for ref in found) and
            found[0]['account_id'] == claim['computation_id'] and
            canonical_hash(found[0]['identity']) == claim['computation_id'],
            'trend_signed_book_identity_differs')
    bundle_raw = bundle_path.read_bytes()
    require(sha256(bundle_raw).hexdigest() == manifest['artifact_ref']['sha256'],
            'trend_review_signed_artifact_differs')
    bundle = parse_json(bundle_raw)
    require(bundle['schema'] == 1, 'trend_signed_bundle_invalid')
    prefix = 'accounts/' + claim['computation_id'] + '/'
    formations = {f'formations/{role}-{name}.parquet': f'formation-{name}.parquet'
                  for name in ('targets', 'receipt')}
    claimed = [ref for ref in claim['evidence']
               if ref['path'].startswith(prefix) or ref['path'] in formations]
    members = {ref['path']: ref for ref in claimed}
    require(len(members) == len(claimed) and all(
                member_name(name) and name in bundle['files'] and
                bundle['files'][name]['sha256'] == ref['sha256'] and
                bundle['files'][name]['byte_size'] == ref['bytes'] for name, ref in members.items()),
            'trend_signed_book_members_differ')
    name = prefix + 'manifest.json'
    require(name in members and members[name]['sha256'] == found[0]['manifest_sha256'],
            'trend_signed_book_manifest_differs')
    account = parse_json(_signed_book_bytes(root, members[name]))
    require(account['identity'] == found[0]['identity'] and account['audit'] == found[0]['audit'] and
            account['audit']['status'] == 'passed' and
            set(first['plan']['delivery_contract']['required_tables']) <= set(account['tables']) and
            all(prefix + ref['file'] in members and members[prefix + ref['file']]['sha256'] == ref['sha256']
                for ref in account['tables'].values()), 'trend_signed_book_manifest_differs')
    evaluation = manifest['evaluation']
    return {'task_id': manifest['task_id'], 'run_id': manifest['run_id'], 'account_id': claim['computation_id'],
            'account_manifest_sha256': found[0]['manifest_sha256'], 'envelope_ref': signed['envelope_ref'],
            'role': role, 'scenario': scenario, 'period': evaluation['period'], 'identity': account['identity'],
            'trend_attribution_registry_ref': evaluation['trend_attribution_registry_ref'],
            'signed_trend_attribution': evaluation['trend_attribution'][f'{role}/{scenario}']}, root, {
                formations.get(name, name.removeprefix(prefix)): ref
                for name, ref in members.items() if name.endswith('.parquet')}


def _signed_book_bytes(root, ref):
    path = (root / ref['path']).resolve()
    require(path.is_relative_to(root.resolve()), 'trend_signed_book_member_escapes_root')
    raw = path.read_bytes()
    require(len(raw) == ref['bytes'] and sha256(raw).hexdigest() == ref['sha256'],
            'trend_signed_book_member_changed')
    return raw


def compare_books(left, right):
    """Check the complete originally signed table sets and exact decoded differences."""
    a, a_root, a_refs = left
    b, b_root, b_refs = right
    tables = {}
    for name in sorted(a_refs.keys() | b_refs.keys()):
        one, two = a_refs.get(name), b_refs.get(name)
        a_raw = _signed_book_bytes(a_root, one) if one else None
        b_raw = _signed_book_bytes(b_root, two) if two else None
        if one is None or two is None:
            comparison = 'only_right' if one is None else 'only_left'
        elif one['sha256'] == two['sha256']:
            comparison = 'same_signed_bytes'
        else:
            try:
                pd.testing.assert_frame_equal(pd.read_parquet(BytesIO(a_raw)),
                                              pd.read_parquet(BytesIO(b_raw)), check_exact=True)
            except AssertionError:
                comparison = 'different_values_or_schema'
            else:
                comparison = 'same_values'
        tables[name] = {'result': comparison, 'left': one, 'right': two}
    return {'left': a, 'right': b, 'tables': tables,
            'same_period': a['period'] == b['period'],
            'same_fixed_trend_registry': a['trend_attribution_registry_ref'] ==
                                         b['trend_attribution_registry_ref']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'collect', 'publish', 'review', 'compare-books'))
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--definition', type=Path)
    parser.add_argument('--release', type=Path, help='Installed engineering release directory')
    location = parser.add_mutually_exclusive_group(required=True)
    location.add_argument('--folder', type=Path, help='Native comparison root on NAS')
    location.add_argument('--task-id', help='Central research task ID for historical readback')
    parser.add_argument('--other-task-id', help='Second central task for compare-books')
    parser.add_argument('--cohort', choices=COHORT_ORDER, default='continuous')
    parser.add_argument('--scenario', choices=tuple(SCENARIOS), default='normal')
    parser.add_argument('--role', help='Signed service role for compare-books')
    parser.add_argument('--other-role', help='Second signed service role for compare-books')
    parser.add_argument('--workspace', type=Path, default=WORKSPACE)
    parser.add_argument('--instance', help='Engineering service instance for collect')
    parser.add_argument('--runs', type=Path, help='JSON cohort-to-service-run map for collect')
    parser.add_argument('--analysis', type=Path, help='Researcher-authored comparison-to-six-section map')
    parser.add_argument('--previous-reviews', type=Path,
                        help='Explicit comparison-to-review refs for correcting incomplete signed economic projections')
    parser.add_argument('--review-output', type=Path, help='Optional immutable derived JSON evidence path')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    require(args.previous_reviews is None or args.action == 'publish',
            'trend_previous_reviews_require_publication')
    args.workspace = args.workspace.resolve()
    production = ReadCatalog() if args.task_id is not None else CentralStore()
    research_root = (production.archive_root / 'quant_research' / 'research').resolve()
    ledger = MySQLResearchLedger(LANE, workspace=args.workspace, store=production)
    task = None
    if args.task_id is not None:
        require(args.action in ('review', 'compare-books'), 'trend_review_task_id_is_read_only')
        task, args.folder = _task_review_folder(ledger, args.task_id, research_root)
    else:
        args.folder = args.folder.resolve()
    require(args.folder.is_relative_to(research_root), 'trend_round_expected_central_research_folder')
    if args.action in ('review', 'compare-books'):
        require(not args.apply and not args.analysis and not args.runs and not args.instance,
                'trend_review_is_read_only')
        if args.review_output is not None:
            path = args.review_output.resolve()
            if task is not None and task['status'] == 'completed':
                require(not path.is_relative_to(research_root / task['run_id']),
                        'trend_review_output_inside_frozen_task')
        if args.action == 'compare-books':
            require(task is not None and args.role and args.other_role and args.review_output is None,
                    'trend_book_comparison_needs_task_and_roles')
            rows, _, transport, approved = _review_rows(ledger, args.folder, task)
            args_left = (rows, ledger.workspace, transport, approved[args.cohort], args.cohort)
            args_right = args_left
            if args.other_task_id and args.other_task_id != args.task_id:
                other, other_folder = _task_review_folder(ledger, args.other_task_id, research_root)
                rows, _, transport, approved = _review_rows(ledger, other_folder, other)
                args_right = (rows, ledger.workspace, transport, approved[args.cohort], args.cohort)
            output = compare_books(_signed_book(*args_left, args.role, args.scenario),
                                   _signed_book(*args_right, args.other_role, args.scenario))
            print(json.dumps(output, ensure_ascii=False, allow_nan=False))
            return
        output = review(ledger, args.folder, task=task)
        if args.review_output is not None:
            raw = (json.dumps(output, ensure_ascii=False, sort_keys=True,
                              separators=(',', ':'), allow_nan=False) + '\n').encode()
            ref = _retain_exact(path, raw)
            print(json.dumps({'derived_review_ref': ref, 'candidates': len(output['candidates']),
                              'cohorts': len(output['cohorts'])}, ensure_ascii=False))
        else:
            print(json.dumps(output, ensure_ascii=False, allow_nan=False))
        return
    require(args.runtime and args.definition and args.release and not args.review_output,
            'trend_operational_inputs_incomplete')
    args.release = args.release.resolve()
    require(args.release.is_dir() and (args.release / 'installation.json').is_file(),
            'trend_engineering_release_missing')
    settings = read_json(args.release / 'installation.json')
    require(settings['environment'] == 'engineering', 'trend_release_not_engineering')
    archive = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    inputs = (ledger, archive, args.release, args.runtime.resolve(), args.definition.resolve(), args.folder)
    if args.action == 'freeze':
        rows = prepare_freeze(*inputs)
    elif args.action == 'collect':
        rows = _publish_frozen_rows(*inputs, settings, for_collect=True)
    else:
        rows = _publish_frozen_rows(*inputs, settings)
    if args.action == 'freeze':
        output = freeze(ledger, rows, apply=args.apply)
    elif args.action == 'collect':
        require(args.instance and args.runs and args.runs.is_file(), 'trend_collect_needs_runs_and_instance')
        output = {'cohorts': collect(ledger, archive, production, rows, read_json(args.runs),
                                     args.instance, settings, apply=args.apply)}
    else:
        require(args.analysis and args.analysis.is_file(), 'trend_publish_needs_analysis')
        options = {'previous_reviews': read_json(args.previous_reviews)} if args.previous_reviews else {}
        output = publish(ledger, rows, read_json(args.analysis), apply=args.apply, **options)
    print(json.dumps({'applied': args.apply, **output}, ensure_ascii=False))


if __name__ == '__main__':
    main()
