"""Prepare a frozen trend suite for the daily Rust order service."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import mkdtemp

from ops.backtest_service.admit import _checked_trend_source_refs
from ops.backtest_service.admit_research_orders import store_for, trend_sources
from ops.backtest_service.admit_trend_suite import _freeze_provider, transport_manifest
from ops.backtest_service.form_trend_orders import form
from ops.backtest_service.formed_research_orders import study_matrix
from ops.backtest_service.publish_trend_round import (
    COHORT_ORDER, LANE, WORKSPACE, _archive_files, _retain_exact, _service_plans,
)
from quant_research.adapters.central import CentralStore
from quant_research.adapters.order_timing import stage, task_timer
from quant_research.adapters.storage import file_hash
from quant_research.continuity.provider_binding import reference
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.daily import daily_release
from quant_research_backtest_service.protocol import (
    PlanRegistry, RESULT_SCHEMA, canonical_bytes, parse_json, plan_filename, receipt_identity,
)
from quant_research_backtest_service.trend_opening_policy import POLICY
from quant_research_backtest_service.trend_order_contract import financial_execution
from quant_research_backtest_service.trend_round import (
    LIVE_DAILY_COST, computation_files, matrix, suite_roles,
)
from quant_research_signal_runtime.trend_spiral import MECHANISMS


def read(path):
    return parse_json(path.read_bytes())


def cas_ref(path):
    return {key: value for key, value in reference(path).items() if key != 'path'}


def keep(path, value):
    _retain_exact(path, canonical_bytes(value))
    return path


def study_inputs(round_dir, source_round, runtime_path):
    strategy_path = round_dir / 'definition-v1.json'
    definition = read(strategy_path)
    task_id, number = definition['task_id'], definition['round_number']
    if (type(number) is not int or number < 1 or round_dir.parent.name != task_id
            or round_dir.name != f'round{number}' or definition['candidate_id'] != f'TS{number}-batch'):
        raise ValueError('Select the declared research folder matching the frozen round and strategy')
    candidates, _ = suite_roles(definition, definition['candidate_id'])
    unknown = {item['mechanism'] for role, item in definition['roles'].items()
               if role != 'family_mix'} - MECHANISMS.keys()
    if unknown:
        raise ValueError(f'Unregistered trend mechanisms: {sorted(unknown)}')
    runtime = read(runtime_path)
    runtime_ref = cas_ref(runtime_path)
    if (definition['runtime_ref'] != runtime_ref or definition['source_identity'] != canonical_hash(runtime)
            or runtime['initial_cash'] != definition['initial_cash'] or definition['initial_cash'] != 100_000):
        raise ValueError('Runtime bytes or starting capital differ from the frozen definition')
    release = Path(read(source_round / 'release-path.json')['path'])
    transport = read(source_round / 'service-transport-v1.json')
    old = read(release / 'installation.json')
    if (receipt_identity(old) != receipt_identity(transport)
            or any(old[key] != transport[key] for key in ('archive_root', 'store_prefix', 'build_sha256'))):
        raise ValueError('Market source installation differs from the admitted transport')
    source = store_for(old)
    _checked_trend_source_refs(runtime, definition, source, file_hash)
    sources = trend_sources(source, runtime)
    return strategy_path, definition, candidates, sources


def declaration(directory, execution, task, trial, candidate_roles, target, binary):
    study_path = directory / 'formed-study.json'
    if study_path.is_file():
        study = read(study_path)
        if study['source_execution'] != execution or study['task_id'] != task:
            raise ValueError('Existing study declaration does not match the frozen cohort')
        return study_path
    # Keep an incomplete attempt for diagnosis and reuse a complete formation on retry.
    complete = sorted(directory.glob('form-*/formed/spec.json'))
    if len(complete) > 1:
        raise ValueError('Multiple completed order formations for the same cohort')
    if complete:
        formed = complete[0].parent
    else:
        formed = Path(mkdtemp(dir=directory, prefix='form-')) / 'formed'
        timer = task_timer(task, LANE, trial)
        with stage(timer, 'order_form'):
            form(execution, target, binary, formed, task=task, trial=trial)
    rows = read(formed / 'spec.json')['accounts']
    bindings = read(formed / 'bindings.json')
    matrix_rows = [{key: row[key] for key in ('role', 'cohort', 'scenario')} for row in rows]
    matrix_path = keep(formed / 'matrix.json', matrix_rows)
    proof = formed / 'formation.json'
    materials = {matrix_path, proof, *formed.rglob('*.parquet')}
    for index, (row, binding) in enumerate(zip(rows, bindings, strict=True)):
        input_file = formed / row['input_file']
        order_file = keep(formed / f'orders-{index:03}.json', row['orders'])
        if (cas_ref(order_file) != binding['orders_ref'] or cas_ref(input_file) != binding['input_ref']
                or row['account_identity'] != binding['account_identity']):
            raise ValueError('Formed order, input or account identity differs from its declared reference')
        materials.update((input_file, order_file))
    study = dict(schema='qr-formed-research-study-v1', task_id=task, lane=LANE,
                 formation_contract='trend_round', matrix_ref=cas_ref(matrix_path),
                 strategy_ref=execution['definition_ref'], market_ref=execution['runtime_ref'],
                 formation_ref=cas_ref(proof), accounts=bindings, source_execution=execution,
                 candidate_roles=sorted(candidate_roles), base_roles=['family_mix'],
                 control_roles=sorted({row['role'] for row in rows} - candidate_roles - {'family_mix'}))
    study_matrix(study, matrix_rows)
    _archive_files(target, materials)
    return keep(study_path, study)


def admit(directory, study, release, trial, *, source_release=None):
    specs = sorted(directory.glob('admit-*/admission/formation/admitted-spec.json'))
    if len(specs) > 1:
        raise ValueError('Multiple completed operator admissions for the same cohort')
    if not specs:
        output = Path(mkdtemp(dir=directory, prefix='admit-')) / 'admission'
        subprocess.run(
            [sys.executable, '-s', '-B', '-m', 'ops.backtest_service.admit_research_orders',
             '--release', release, '--source-release', source_release or release, '--formed-study-sha256',
             file_hash(study), '--order-trial', trial, '--output', output],
            cwd=WORKSPACE, check=True,
        )
        specs = [output / 'formation' / 'admitted-spec.json']
    client_env = dict(os.environ, QR_BACKTEST_RELEASE_NAME=release.name)
    client_env.pop('QR_BACKTEST_INSTANCE', None)
    response = parse_json(subprocess.check_output(
        ['pwsh', '-NoProfile', '-File', WORKSPACE / 'ops/backtest_service/client.ps1',
         'prepare-orders', '--spec', specs[0]], cwd=WORKSPACE, env=client_env,
    ))
    if response['trial_id'] != trial:
        raise ValueError('Rust service registered a different trial')
    return release / 'plans' / plan_filename(trial, response['definition_sha256'])


def apply(round_dir, prior, formation_root, runtime_path, release, settings, strategy_path,
          definition, candidate_roles, sources):
    if os.environ.get('PYTHONHASHSEED') != '0':
        raise ValueError('Start Python with the frozen trend process seed PYTHONHASHSEED=0')
    formation_root.mkdir(parents=True, exist_ok=True)
    target = store_for(settings)
    binary = release / 'qr-backtest.exe'
    task = definition['task_id']
    formation_source = {
        'task_id': task, 'strategy_ref': reference(strategy_path), 'runtime_ref': reference(runtime_path),
        'rust_build_sha256': settings['build_sha256'], 'computation_files': computation_files(),
        'formation_code': [reference(path) for path in (
            Path(__file__), WORKSPACE / 'ops/backtest_service/form_trend_orders.py',
            WORKSPACE / 'ops/backtest_service/formed_research_orders.py',
            WORKSPACE / 'ops/backtest_service/admit_research_orders.py')],
    }
    formation_manifest = keep(formation_root / 'formation-source.json', formation_source)
    provider, provider_sources = _freeze_provider(round_dir, prior / 'provider.json', WORKSPACE,
                                                 runtime_path, strategy_path)
    source_refs = [reference(formation_manifest), *formation_source['formation_code']]
    for name, digest in formation_source['computation_files'].items():
        if name in provider['dependency_modules']:
            path = provider['dependency_modules'][name]['path']
        else:
            relative = ('quant_research/' + name if name.startswith('markets/') else
                        name.replace('.', '/') + '.py')
            path = str(WORKSPACE / 'src' / relative)
        source_refs.append({'path': path, 'sha256': digest})
    CentralStore().archive_evidence(source_refs, WORKSPACE, io_workers=4)

    original_plans = {}
    for path in (release / 'plans').glob('*.json'):
        plan = read(path)
        if plan.get('task_id') == task:
            cohort = financial_execution(plan)['cohort']
            if cohort in original_plans:
                raise ValueError(f'Multiple plans already registered for {cohort}')
            original_plans[cohort] = path
    if not set(original_plans) <= set(COHORT_ORDER):
        raise ValueError('Unexpected cohort already registered for this task')
    _archive_files(target, [*sources.values(), strategy_path, runtime_path])
    plans = {}
    for cohort in COHORT_ORDER:
        trial = f"{definition['candidate_id']}-Rust-{cohort.replace('_', '-')}"
        execution = dict(schema='trend_round_v1', runtime_ref=cas_ref(runtime_path),
                         definition_ref=cas_ref(strategy_path), cohort=cohort,
                         candidate=definition['candidate_id'], initial_cash=100_000,
                         opening_policy=POLICY, cost_policy=LIVE_DAILY_COST)
        directory = formation_root / cohort
        directory.mkdir(exist_ok=True)
        path = original_plans.get(cohort)
        if path is None:
            study = declaration(directory, execution, task, trial, candidate_roles, target, binary)
            _archive_files(target, [study])
            path = admit(directory, study, release, trial)
        plan = read(path)
        PlanRegistry([plan])
        if (plan['runner'] != 'historical' or plan['trial_id'] != trial or plan['task_id'] != task
                or plan['build_sha256'] != settings['build_sha256'] or plan['lane'] != LANE
                or plan['accounts'] != matrix(execution, definition) or financial_execution(plan) != execution
                or path.name != plan_filename(trial, plan['definition_sha256'])):
            raise ValueError(f'Registered Rust plan differs from the frozen cohort {cohort}')
        plans[cohort] = reference(path)
        receipt = keep(directory / 'prepared.json', {
            'task_id': task, 'lane': LANE, 'cohort': cohort, 'trial_id': trial,
            'definition_sha256': plan['definition_sha256'], 'plan_ref': plans[cohort],
            'admission_ref': plan['execution']['admission_ref'], 'build_sha256': settings['build_sha256'],
            'accounts': len(plan['accounts']),
        })
        _archive_files(target, [receipt, path])
        print(f"Prepared {cohort}: {trial} {plan['definition_sha256']}", flush=True)
    _service_plans(release, task, file_hash(runtime_path), file_hash(strategy_path), definition['candidate_id'])
    transport = keep(round_dir / 'service-transport-v1.json',
                     transport_manifest(task, settings, provider, plans))
    launch = keep(round_dir / 'release-path.json',
                  {'path': str(release), 'build_sha256': settings['build_sha256']})
    _archive_files(target, [transport, launch, round_dir / 'provider.json', *provider_sources,
                            formation_manifest])
    return reference(transport)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--round-dir', type=Path, required=True)
    parser.add_argument('--prior-round-dir', type=Path, required=True,
                        help='Completed prior round providing the inherited Base provider')
    parser.add_argument('--source-round-dir', type=Path, required=True,
                        help='Admitted market source round providing the installation and transport anchor')
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--formation-root', type=Path, required=True)
    parser.add_argument('--apply', action='store_true', help='Form and register plans without queueing them')
    args = parser.parse_args()
    if Path.cwd().resolve() != WORKSPACE:
        parser.error('Run from the current quant-research checkout')
    round_dir = args.round_dir.resolve(strict=True)
    prior = args.prior_round_dir.resolve(strict=True)
    source_round = args.source_round_dir.resolve(strict=True)
    runtime_path = args.runtime.resolve(strict=True)
    release = daily_release()
    settings = read(release / 'installation.json')
    if (receipt_identity(settings) != {'receipt_schema': RESULT_SCHEMA}
            or file_hash(release / 'qr-backtest.exe') != settings['build_sha256']):
        raise ValueError('Default Rust release differs from the keyless installation')
    strategy_path, definition, candidates, sources = study_inputs(round_dir, source_round, runtime_path)
    result = {'task_id': definition['task_id'], 'candidate': definition['candidate_id'],
              'cohorts': COHORT_ORDER, 'roles': len(definition['roles']), 'sources': len(sources),
              'build_sha256': settings['build_sha256']}
    if args.apply:
        result['transport_ref'] = apply(round_dir, prior, args.formation_root.resolve(), runtime_path,
                                       release, settings, strategy_path, definition, set(candidates.values()), sources)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
