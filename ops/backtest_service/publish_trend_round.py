"""Bind one signed trend suite per cohort to native research campaign deliveries.

Freeze registers all economic comparisons before a service account is submitted.
Collect only projects independently verified service bytes; it never replays money.
"""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import NamedTemporaryFile

from quant_research.adapters.central import CentralStore
from quant_research.adapters.research_efficiency import workload_rows
from quant_research.adapters.storage import RunStore, file_hash, read_json, write_json
from quant_research.continuity.campaign_delivery import comparison_spec, final_result, prepare_base, verify_contract
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.continuity.session import (economic_reviews, load_session, record_deliveries,
                                                reference, register_campaign, register_campaign_comparison)
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.core.experiment import Experiment, canonical_hash, validate_campaign
from quant_research_backtest_service.protocol import (member_name, parse_json, plan_filename, require,
                                                        verify_attestation)
from quant_research_backtest_service.trend_opening_policy import POLICY
from quant_research_backtest_service.trend_round import (COHORTS, COMMON_ROLES, SCENARIOS, _identity, _prepare,
                                                          computation_files, matrix, suite_roles)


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


def _release_source_check(release, files):
    """Reject a research checkout different from the installed financial code."""
    for name, digest in files.items():
        relative = ('quant_research/' + name if name.startswith('markets/') else
                    name.replace('.', '/') + '.py')
        path = release / 'src' / relative
        require(path.is_file() and file_hash(path) == digest, 'trend_release_source_differs:' + name)


def _service_plans(release, task_id, runtime_sha, definition_sha, suite):
    result = {}
    for path in (release / 'plans').glob('*.json'):
        plan = read_json(path)
        if (plan.get('runner') != 'trend_round' or plan.get('task_id') != task_id
                or plan.get('definition_sha256') != definition_sha):
            continue
        execution = plan['execution']
        if execution.get('candidate') != suite or execution.get('runtime_ref', {}).get('sha256') != runtime_sha:
            continue
        cohort = execution['cohort']
        require(cohort in COHORTS and cohort not in result and
                execution['definition_ref']['sha256'] == definition_sha and
                execution['initial_cash'] == 100000 and execution['opening_policy'] == POLICY,
                'trend_service_plan_differs')
        require(path.name == plan_filename(plan['trial_id'], definition_sha), 'trend_service_plan_name_differs')
        result[cohort] = plan
    require(set(result) == set(COHORT_ORDER), 'trend_service_cohorts_incomplete')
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


def _jobs(owned_controls):
    peers = sorted(COMMON_ROLES | set(owned_controls))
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


def _campaign_plan(task, state, mandate, definition, experiment, candidate_role, controls,
                   account, base, files, service_plan):
    jobs = _jobs(controls)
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
            'source_identities': account.sources, 'role_source_identities': {'family_mix': base.sources},
            'code_files': files, 'initial_cash': 100000, 'statistical_plan': {
                'block_sessions': 20, 'bootstrap_draws': 2000, 'seed': 731,
                'holm_family': len(definition['candidates']),
                'historical_sample_reused': True},
            'roles': roles, 'comparison_protocol': 'descriptive_comparison_v1',
            'account_jobs': jobs, 'target_directions': {'candidate': 1, **{role: 0 for role in controls}},
            'strategy_keys': {experiment['item_id']: definition['roles'][candidate_role]['mechanism']},
            'delivery_contract': binding,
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
    _release_source_check(release, files)
    plans = _service_plans(release, task['run_id'], sha256(runtime_raw).hexdigest(),
                           sha256(definition_raw).hexdigest(), definition['candidate_id'])
    mandate = state['versions'][state['active_version']]['mandate']
    # Reject an incompatible transport before preparing every cohort's signals.
    from quant_research.continuity.provider_binding import require_binding
    require_binding(task, mandate, ledger.workspace, dispatch=True)
    result = []
    for cohort in COHORT_ORDER:
        service_plan = plans[cohort]
        execution = service_plan['execution']
        require(execution['runtime_ref']['bytes'] == len(runtime_raw) and
                execution['definition_ref']['bytes'] == len(definition_raw) and
                service_plan['accounts'] == matrix(execution, definition),
                'trend_service_plan_matrix_differs')
        _, _, formed = _prepare(execution, archive)
        identities = {(role, scenario): _identity(scenario, *formed[role], files=files)
                      for role in definition['roles'] for scenario in SCENARIOS}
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
                                  account, base, files, service_plan)
            _base_provider_is_frozen(plan['delivery_contract'], files, execution)
            jobs = plan['account_jobs']
            native = _native_inventory(jobs, identities, role)
            if base_proof is None:
                bases, work, aliases = prepare_base(ledger, account, plan, Experiment(**experiment), native)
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
    for row in rows:
        plan_path, workload_path = row['plan_path'], row['workload_path']
        RunStore(plan_path.parent).freeze(plan_path.name, row['plan'])
        plan_ref = reference(plan_path)
        register_campaign(ledger, plan_ref=plan_ref)
        RunStore(workload_path.parent).freeze(workload_path.name, row['workload'])
        register_campaign_comparison(ledger, plan_ref=plan_ref, workload_ref=reference(workload_path),
                                     account_root=row['account_root'])
    task, _, _ = load_session(ledger, materialize_accounts=False)
    require(expected <= {row['comparison_id'] for row in task['comparisons']},
            'trend_round_registration_incomplete')
    return {'comparisons': len(expected), 'service_suites': len({r['cohort'] for r in rows}),
            'comparison_ids': sorted(expected)}


def _client(instance, build, *arguments):
    require(re.fullmatch('[a-z0-9][a-z0-9-]*', instance), 'invalid_trend_service_instance')
    env = dict(os.environ, QR_BACKTEST_INSTANCE=instance, QR_BACKTEST_EXPECT_SUBMIT_BUILD=build)
    env.pop('QR_BACKTEST_RELEASE_NAME', None)
    raw = subprocess.check_output(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('client.ps1')),
                                   *arguments], env=env)
    return raw, parse_json(raw)


def _service_receipt(instance, service_plan, run_id, archive, trust):
    trial, definition_sha = service_plan['trial_id'], service_plan['definition_sha256']
    build = service_plan['build_sha256']
    verify_raw, proof = _client(instance, build, 'verify', run_id, trial, definition_sha)
    envelope_raw, envelope = _client(instance, build, 'result', run_id)
    manifest = envelope['manifest']
    expected = {(row['role'], row['cohort'], row['scenario']) for row in service_plan['accounts']}
    actual = {(row['role'], row['cohort'], row['scenario']) for row in manifest['accounts']}
    require(actual == expected and len(actual) == len(service_plan['accounts']) and
            proof['verified_accounts'] == len(service_plan['accounts']) and
            proof['scope'] == manifest['environment'] == 'engineering' and
            proof['run_id'] == manifest['run_id'] == run_id and
            proof['trial_id'] == manifest['trial_id'] == trial and
            proof['artifact'] == manifest['artifact_ref'] and
            manifest['definition_sha256'] == definition_sha and
            manifest['plan_sha256'] == canonical_hash(service_plan) and
            manifest['build_sha256'] == build,
            'trend_signed_suite_incomplete')
    bundle_ref = manifest['artifact_ref']
    bundle_raw = archive.resolve(bundle_ref['sha256']).read_bytes()
    require(sha256(bundle_raw).hexdigest() == bundle_ref['sha256'] and
            len(bundle_raw) == bundle_ref['bytes'], 'trend_signed_bundle_changed')
    verify_attestation(envelope, {trust['key_id']: trust['public_key_hex']},
                       environment='engineering', trial_id=trial, task_id=service_plan['task_id'],
                       lane=LANE, definition_sha256=definition_sha,
                       plan_revision=service_plan['plan_revision'],
                       expected_accounts=service_plan['accounts'],
                       resolve_many=archive.resolve_many, build_sha256=build,
                       run_id=run_id, plan_sha256=canonical_hash(service_plan),
                       resolve_expected=lambda sizes: archive.resolve_many(sizes, expected_sizes=sizes),
                       verified_bundle_bytes=bundle_raw)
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
    for name, ref in members.items():
        destination = (root / name).resolve()
        require(destination.is_relative_to(root.resolve()), 'trend_signed_bundle_escapes_root')
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            with NamedTemporaryFile(dir=destination.parent, prefix='signed-', delete=False) as tmp:
                temporary = Path(tmp.name)
                with sources[ref['sha256']].open('rb') as source:
                    shutil.copyfileobj(source, tmp)
            try:
                require(file_hash(temporary) == ref['sha256'], 'trend_signed_copy_changed')
                try:
                    temporary.rename(destination)
                except FileExistsError:
                    pass
            finally:
                temporary.unlink(missing_ok=True)
        require(file_hash(destination) == ref['sha256'] and destination.stat().st_size == ref['byte_size'],
                'trend_signed_projection_changed')
    production.freeze_tree(root)


def _result_ref(row, signed, role, scenario):
    service = signed['by_role'][role, scenario]
    planned = row['workload']['native_accounts']
    expected_id = planned[row['job']]['account_id']
    require(service['computation_id'] == expected_id, 'trend_service_account_identity_differs')
    path = 'accounts/' + expected_id + '/manifest.json'
    manifest = read_json(row['account_root'] / path)
    require(manifest['identity'] == planned[row['job']]['identity'] and
            manifest['audit']['status'] == 'passed' and
            file_hash(row['account_root'] / path) == signed['bundle']['files'][path]['sha256'],
            'trend_signed_account_readback_differs')
    return {**planned[row['job']], 'audit': manifest['audit'], 'manifest_sha256': file_hash(row['account_root'] / path),
            'reused': True, 'cache_origin': 'signed_service'}


def collect(ledger, archive, production, rows, runs, instance, trust, *, apply):
    """Verify each full signed suite, then bind only the item's frozen subset."""
    task, _, _ = load_session(ledger, materialize_accounts=False)
    state = ledger.status()['state']
    expected = {'campaign:' + canonical_hash(row['plan']) + ':' + row['item_id'] for row in rows}
    require(expected <= {row['comparison_id'] for row in task['comparisons']} and
            set(runs) == set(COHORT_ORDER), 'trend_round_not_fully_preregistered')
    registered = {row['comparison_id']: row for row in task['comparisons']}
    for row in rows:
        spec = comparison_spec(state, reference(row['plan_path']), reference(row['workload_path']),
                               row['account_root'], ledger.workspace)
        require(registered[spec['comparison_id']] == spec, 'trend_round_registered_comparison_changed')
    outputs = []
    for cohort in COHORT_ORDER:
        group = [row for row in rows if row['cohort'] == cohort]
        service_plan = group[0]['service_plan']
        signed = _service_receipt(instance, service_plan, runs[cohort], archive, trust)
        account_root = group[0]['account_root']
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
        for row in group:
            spec = comparison_spec(ledger.status()['state'], reference(row['plan_path']),
                                   reference(row['workload_path']), account_root, ledger.workspace)
            role = row['plan']['signed_suite']['candidate_role']
            accounts = {}
            for name in row['workload']['native_accounts']:
                target = next(j[1] for j in row['plan']['account_jobs'] if j[0] == name)
                service_role = role if target == 'candidate' else target
                scenario = name.rsplit(':', 1)[-1]
                accounts[name] = _result_ref({**row, 'job': name}, signed, service_role, scenario)
            bases = {name: accounts[alias['native_role']]
                     for name, alias in row['workload']['base_equivalences'].items()}
            result = {'status': 'completed', 'item_id': row['item_id'],
                      'plan_id': canonical_hash(row['plan']),
                      'delivery_comparison_id': spec['comparison_id'],
                      'design': row['plan']['experiments'][0], 'accounts': accounts,
                      'base_accounts': bases, 'base_equivalences': row['workload']['base_equivalences'],
                      'qualification': signed['manifest']['evaluation'].get('qualification', {}),
                      'deployment_allowed': False, 'signed_service': evidence}
            final_result(spec, ledger.workspace, result=result)
            RunStore(Path(row['workload']['result_path']).parent).freeze('result.json', result)
        _archive_files(production, [Path(row['workload']['result_path']) for row in group])
        outputs.append({'cohort': cohort, 'run_id': runs[cohort],
                        'verified_accounts': len(service_plan['accounts'])})
    return outputs


def publish(ledger, rows, analyses, *, apply):
    """Register researcher-written six-section reviews through the native task API."""
    ids = {('campaign:' + canonical_hash(row['plan']) + ':' + row['item_id']): row for row in rows}
    require(set(analyses) == set(ids), 'trend_analysis_inventory_incomplete')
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
        reviews.append({'comparison_id': cid, 'report_ref': _bytes_ref(report, content.encode()),
                        'analysis': {name: analysis[name] for name in ANALYSIS_FIELDS},
                        'evidence_refs': [reference(result_path), result['signed_service']['envelope_ref']],
                        'output': result_path.with_name('economic-review.json')})
    if not apply:
        return {'reviews': len(reviews), 'registered': False}
    _archive_files(ledger.store, [Path(row['report_ref']['path']) for row in reviews])
    refs = economic_reviews(ledger, reviews=reviews)
    _archive_files(ledger.store, [Path(row['output']) for row in reviews])
    deliveries = [{'item_id': cid, 'comparison_id': cid,
                   'classification': analyses[cid]['classification'], 'status': 'completed',
                   'result_ref': reference(Path(ids[cid]['workload']['result_path'])),
                   'economic_review_ref': ref}
                  for cid, ref in zip(ids, refs)]
    record_deliveries(ledger, deliveries=deliveries)
    return {'reviews': len(refs), 'registered': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('freeze', 'collect', 'publish'))
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--definition', required=True, type=Path)
    parser.add_argument('--release', required=True, type=Path, help='Installed engineering release directory')
    parser.add_argument('--folder', required=True, type=Path, help='Research round evidence root on NAS')
    parser.add_argument('--workspace', type=Path, default=WORKSPACE)
    parser.add_argument('--instance', help='Engineering service instance for collect')
    parser.add_argument('--runs', type=Path, help='JSON cohort-to-service-run map for collect')
    parser.add_argument('--analysis', type=Path, help='Researcher-authored comparison-to-six-section map')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    args.workspace, args.folder, args.release = (p.resolve() for p in
                                                  (args.workspace, args.folder, args.release))
    require(args.release.is_dir() and (args.release / 'installation.json').is_file(),
            'trend_engineering_release_missing')
    settings = read_json(args.release / 'installation.json')
    require(settings['environment'] == 'engineering', 'trend_release_not_engineering')
    production = CentralStore()
    research_root = (production.archive_root / 'quant_research' / 'research').resolve()
    require(args.folder == research_root or research_root in args.folder.parents,
            'trend_round_expected_central_research_folder')
    archive = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    ledger = MySQLResearchLedger(LANE, workspace=args.workspace, store=production)
    rows = prepare_freeze(ledger, archive, args.release, args.runtime.resolve(),
                          args.definition.resolve(), args.folder)
    if args.action == 'freeze':
        output = freeze(ledger, rows, apply=args.apply)
    elif args.action == 'collect':
        require(args.instance and args.runs and args.runs.is_file(), 'trend_collect_needs_runs_and_instance')
        output = {'cohorts': collect(ledger, archive, production, rows, read_json(args.runs),
                                     args.instance, settings, apply=args.apply)}
    else:
        require(args.analysis and args.analysis.is_file(), 'trend_publish_needs_analysis')
        output = publish(ledger, rows, read_json(args.analysis), apply=args.apply)
    print(json.dumps({'applied': args.apply, **output}, ensure_ascii=False))


if __name__ == '__main__':
    main()
