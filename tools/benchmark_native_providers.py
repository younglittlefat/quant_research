"""Finite offline A/B of actual frozen providers through the shared dispatcher.

Every repetition is an engineering replica, never a new research delivery.
The financial oracle calls the original adapter replay/audit and compares every
persisted table exactly.  No Central constructor or network call is permitted.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import statistics
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.core.experiment import canonical_hash
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.execution import prepare
from quant_research.continuity.provider_pool import (ProviderPool, _engineering_offline,
                                                    _validate_job, derive_execution_contract)
from quant_research.runner import account_identity, computation_identity, execute_account


WORKSPACE = Path(__file__).resolve().parents[1]


def ref(path):
    path = Path(path).absolute()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def save(path, value):
    if Path(path).exists():
        raise FileExistsError(path)
    write_json(path, value)
    return ref(path)


def exact_file(reference):
    path = Path(reference['path'])
    if set(reference) != {'path', 'sha256', 'bytes'} or path.stat().st_size != reference['bytes'] or file_hash(path) != reference['sha256']:
        raise ValueError('Frozen benchmark input changed: ' + str(path))
    return path


def _unique_refs(values):
    result = {}
    for value in values:
        path = Path(value['path']).absolute()
        r = {'path': str(path), 'sha256': value['sha256'], 'bytes': path.stat().st_size}
        exact_file(r)
        key = str(path).casefold()
        if key in result and result[key] != r:
            raise ValueError('Conflicting file identity in complete provider input graph')
        result[key] = r
    return list(result.values())


def _contract_refs(value):
    if isinstance(value, dict):
        if {'path', 'sha256'} <= value.keys():
            yield value
        for child in value.values():
            yield from _contract_refs(child)
    elif isinstance(value, list):
        for child in value:
            yield from _contract_refs(child)


def _cases(input_paths):
    result = []
    for input_path in input_paths:
        manifest_ref = ref(input_path)
        manifest = read_json(input_path)
        for case in manifest['cases']:
            case = dict(case)
            case['provider'] = {'entrypoint': manifest['bridge_ref'], 'function': 'prepare',
                'config': {'case_id': case['case_id'], 'inputs_manifest_ref': manifest_ref},
                'dependencies': []}
            case['_manifest_ref'] = manifest_ref
            result.append(case)
    if len({c['case_id'] for c in result}) != len(result):
        raise ValueError('Repeated native case identity')
    return result


def prepare_experiment(root, input_paths, *, pairs, replicas, workers):
    """Freeze protocol first, then generate exact original financial oracles."""
    cases = _cases(input_paths)
    protocol = {'schema': 'actual_native_provider_ab_protocol_v1',
        'created_at_utc': datetime.now(timezone.utc).isoformat(),
        'runtime': runtime_identity(), 'environment': environment_identity(),
        'harness_ref': ref(__file__), 'inputs': [ref(p) for p in input_paths],
        'case_ids': [c['case_id'] for c in cases], 'paired_blocks': pairs,
        'replicas_per_case_per_arm': replicas, 'max_workers': workers,
        'baseline_policy': 'first five successful replicas explicitly calibrate under the same accepted concurrency; subsequent samples use fixed baseline; no extra baseline replays',
        'layout': 'each native model separately: six alternating AB/BA pairs, three complete replicas per arm',
        'order': ['AB' if i % 2 == 0 else 'BA' for i in range(pairs)],
        'A': 'new spawned process per complete provider job, serial',
        'B': 'persistent spawned processes, at most selected worker count',
        'acceptance': {'exact_full_NI_audit_and_all_tables': True,
            'median_paired_speedup_at_least': 1.20, 'bootstrap95_lower_above': 1.0,
            'B_p90_no_more_than_A_multiple': 1.05},
        'clock': 'entire ProviderPool.run, includes full input SHA, gates, startup, original replay/audit, NAS write/readback, independent exact comparison, shutdown',
        'exclusions_recorded_separately': ['common restoration/preparation/oracles', 'frozen job/profile JSON creation'],
        'no_research_coverage_credit': True, 'Central_writes': 0,
        'hash_seed': os.environ['PYTHONHASHSEED'],
        'threads': {n: os.environ.get(n) for n in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS']}}
    protocol_ref = save(root/'protocol.json', protocol)
    started = time.perf_counter()
    templates, oracles = [], {}
    for number, case in enumerate(cases):
        model_key = 'model_' + str(number + 1)
        # The bridge imports its exact original financial factory.  A small
        # engineering request adds no authority and no new financial defaults.
        manifest = read_json(exact_file(case['_manifest_ref']))
        cohort = case.get('cohort') if isinstance(case.get('cohort'), dict) else {}
        window = case.get('window') or case.get('native_request', {}).get('window') or cohort.get('window')
        if window is None and {'start_date', 'end_date'} <= cohort.keys():
            window = {'start': cohort['start_date'], 'end': cohort['end_date']}
        if window is None:
            raise ValueError('Original complete native cohort window is missing')
        probe = {'lane': case['lane'], 'window': window,
                 'execution': {'initial_cash': case.get('capital', case.get('initial_cash', 1.))},
                 'constraints': {'max_gross': 1.}, 'mandate': {'purpose': 'engineering_fixture'},
                 'runtime': protocol['runtime'], 'environment': protocol['environment'],
                 'require_dependency_modules': True}
        # Capital/calendar are read from the frozen native adapter, not chosen
        # by the generic ETF/Stock registry.  This call only prepares inputs.
        from quant_research.continuity.execution import provider_call
        with _engineering_offline():
            raw = provider_call(case['provider'], probe, WORKSPACE)
        adapter = raw['adapter']
        request = {**probe, 'execution': {'initial_cash': adapter.initial_cash},
                   'window': {'start': str(pd.Timestamp(raw['sessions'][0]).date()),
                              'end': str(pd.Timestamp(raw['sessions'][-1]).date())}}
        with _engineering_offline():
            p = prepare(case['provider'], request, WORKSPACE)
        scenarios = getattr(p['adapter'], 'scenarios', None)
        if scenarios is None:
            raise ValueError('Actual provider must declare its original scenario combinations')
        scenarios = [dict(s) for s in scenarios]
        for s in scenarios:
            if set(s) != {'name', 'cost', 'delay', 'withdrawal'}:
                raise ValueError('Native bridge must freeze exact original scenario combinations')
            s['expected_identity'] = json_value(account_identity(p['adapter'], p['targets'], p['details'],
                cost=s['cost'], delay=s['delay'], withdrawal=s['withdrawal'],
                computation_files=computation_identity(p['adapter'])))
        sources = p.get('source_refs')
        if not sources:
            raise ValueError('Actual provider must supply its complete frozen input graph')
        input_refs = _unique_refs([*sources, case['_manifest_ref'], case['provider']['entrypoint']])
        job = {'schema': 'provider_pool_job_v1', 'job_id': model_key+'-oracle',
               'cell_id': 'engineering:' + case['case_id'] + ':oracle',
               'model_key': model_key, 'lane': case['lane'], 'provider': case['provider'],
               'provider_sha256': canonical_hash(case['provider']), 'request': request,
               'selection': None, 'scenarios': scenarios, 'computation_mode': 'native',
               'financial_contract_sha256': None, 'input_refs': input_refs}
        job['financial_contract_sha256'] = canonical_hash({k: job[k] for k in
            ['provider','request','selection','scenarios','computation_mode']})
        job['input_refs'] = _unique_refs([*input_refs, *_contract_refs(job['provider']),
                                        *_contract_refs(job['request']), *_contract_refs(scenarios)])
        execution_contract = derive_execution_contract(p, job, ['execution_rules'])
        authorization = {'provider_sha256': [job['provider_sha256']],
                         'financial_contract_sha256': [job['financial_contract_sha256']]}
        _validate_job(job, {'purpose': 'engineering_fixture', 'runtime': protocol['runtime'],
            'environment': protocol['environment'], 'approved_models': {model_key: {
                'lane': job['lane'], 'execution_contract': execution_contract}}}, authorization, rehash_inputs=True)
        store = RunStore(root/'oracles'/model_key)
        account_refs = {}
        begin = time.perf_counter()
        with _engineering_offline():
            for s in scenarios:
                identity = s['expected_identity']
                _, account_refs[s['name']] = execute_account(p['adapter'], store, store,
                    canonical_hash(identity), identity, p['targets'], p['details'],
                    cost=s['cost'], delay=s['delay'], withdrawal=s['withdrawal'])
                if account_refs[s['name']]['audit'].get('status') != 'passed':
                    raise AssertionError('Original financial oracle audit did not pass')
        oracle_ref = save(store.root/'oracle.json', {'case_id': case['case_id'],
            'accounts': account_refs, 'source_refs': input_refs, 'root': str(store.root),
            'wall_seconds': time.perf_counter() - begin,
            'identity_scope': 'new explicit transport/bundle NI; original per-role NI witnesses retained inside full books'})
        oracles[model_key] = oracle_ref
        templates.append(job)
        save(root/'prepared-cases'/(model_key+'.json'), {'template': job, 'oracle_ref': oracle_ref,
            'execution_contract': execution_contract, 'reuse': False})
        print(json.dumps({'event': 'oracle_complete', 'case_id': case['case_id'],
                          'scenarios': len(scenarios), 'oracle_ref': oracle_ref}), flush=True)
    prep_ref = save(root/'preparation.json', {'protocol_ref': protocol_ref, 'templates': templates,
        'oracles': oracles, 'wall_seconds': time.perf_counter() - started})
    return protocol, templates, oracles, prep_ref


def validator(root, oracle_refs):
    def validate(outcome):
        result = read_json(exact_file(outcome['result_ref']))
        oracle = read_json(exact_file(oracle_refs[result['model_key']]))
        source = RunStore(Path(outcome['result_ref']['path']).parent)
        expected = RunStore(oracle['root'])
        if set(result['accounts']) != set(oracle['accounts']):
            raise AssertionError('Original scenario inventory differs')
        tables_count = rows = 0
        for name, actual in result['accounts'].items():
            original = oracle['accounts'][name]
            for field in ('account_id','identity','audit','manifest_sha256'):
                if actual[field] != original[field]:
                    raise AssertionError('Full original account '+field+' differs: '+name)
            if actual['audit'].get('status') != 'passed' or original['audit'].get('status') != 'passed':
                raise AssertionError('Matching failed audits cannot pass correctness')
            for store, saved in ((source, actual), (expected, original)):
                if file_hash(store.root/'accounts'/saved['account_id']/'manifest.json') != saved['manifest_sha256']:
                    raise AssertionError('Physical account manifest changed after its saved receipt')
            if actual['reused'] or actual['cache_origin'] != 'computed':
                raise AssertionError('Engineering A/B cannot reuse an account result')
            actual_tables, _ = source.load_account(actual['account_id'], actual['identity'], required=True)
            oracle_tables, _ = expected.load_account(original['account_id'], original['identity'], required=True)
            if actual_tables.keys() != oracle_tables.keys():
                raise AssertionError('Full original table inventory differs')
            for table_name, frame in actual_tables.items():
                pd.testing.assert_frame_equal(frame, oracle_tables[table_name], check_exact=True)
                tables_count += 1
                rows += len(frame)
        proof = save(source.root/'independent-exact-validation.json', {
            'status': 'passed', 'oracle_ref': oracle_refs[result['model_key']],
            'result_ref': outcome['result_ref'], 'table_comparison_slots': tables_count,
            'row_comparison_slots': rows, 'full_NI_audit_manifest_and_tables_exact': True})
        return {'correctness_passed': True, 'observation_complete': True, 'validation_ref': proof}
    return validate


def run_experiment(root, protocol, templates, oracles, prep_ref):
    models = {j['model_key']: {'lane': j['lane'], 'execution_contract':
        read_json(root/'prepared-cases'/(j['model_key']+'.json'))['execution_contract']} for j in templates}
    authorizations = {j['model_key']: {'provider_sha256': [j['provider_sha256']],
        'financial_contract_sha256': [j['financial_contract_sha256']]} for j in templates}
    profiles = {}
    for arm in 'AB':
        bound = 1 if arm == 'A' else protocol['max_workers']
        core = {'schema': 'provider_pool_execution_v2', 'purpose': 'engineering_fixture',
                'runtime': protocol['runtime'], 'environment': protocol['environment'],
                'max_workers': bound, 'approved_models': models}
        core_ref = save(root/('execution-'+arm+'.json'), core)
        groups = {}
        for job in templates:
            key = job['model_key']
            comparable_key = 'actual-native-' + key + '-' + arm + '-same-complete-cohort-and-all-controls'
            accepted = {'schema': 'performance_gate_acceptance_v1', 'lane': job['lane'],
                'comparable_key': comparable_key, 'stage': 'compute', 'entry_version': core_ref['sha256'],
                'max_inflight': bound, 'status': 'passed', 'correctness_passed': True,
                'parallel_pilot': arm == 'B' and bound > 1,
                'scope': 'finite offline engineering A/B only; no research authorization',
                'financial_oracle_ref': oracles[key], 'protocol_ref': ref(root/'protocol.json')}
            groups[key] = {'lane': job['lane'], 'comparable_key': comparable_key, 'stage': 'compute',
                'acceptance_ref': save(root/'acceptance'/(key+'-'+arm+'.json'), accepted), 'baseline_ref': None}
        profiles[arm] = save(root/('profile-'+arm+'.json'), {'schema': 'provider_pool_profile_v2',
            'execution_ref': core_ref, 'gate_root': str(root/('gates-'+arm)), 'groups': groups,
            'output_root': str(root/('computed-'+arm)), 'parent_writer_authority_ref': None,
            'authorizations': authorizations})
    validate = validator(root, oracles)

    def jobs(prefix, repetitions, selected):
        refs = []
        for repetition in range(repetitions):
            for template in selected:
                identity = prefix+'-'+template['model_key']+'-'+str(repetition)
                job = {**template, 'job_id': identity,
                       'cell_id': 'engineering:'+identity+':same-original-cohort-replica'}
                refs.append(save(root/'jobs'/(identity+'.json'), job))
        return refs

    observations, model_summaries = [], {}
    for template in templates:
        key = template['model_key']
        model_rows = []
        for pair, order in enumerate(protocol['order']):
            row = {'model_key': key, 'pair': pair, 'order': order, 'arms': {}}
            for arm in order:
                prefix = key+'-pair'+str(pair)+'-'+arm
                job_refs = jobs(prefix, protocol['replicas_per_case_per_arm'], [template])
                started = time.perf_counter()
                result = ProviderPool(profiles[arm], WORKSPACE, fresh=(arm == 'A')).run(job_refs,
                    validate=validate, pilot=(pair * protocol['replicas_per_case_per_arm'] < 5))
                elapsed = time.perf_counter() - started
                outcome = {'arm': arm, 'wall_seconds': elapsed,
                           'result_ref': save(root/'arms'/(prefix+'.json'), result)}
                row['arms'][arm] = outcome
                print(json.dumps({'event': 'arm_complete', 'model_key': key, 'pair': pair, **outcome}), flush=True)
                if (result['submitted'] != result['requested'] or result.get('dispatch_stopped_reason') or
                        any(r['status'] != 'completed' or not r['gate_decision']['allowed'] for r in result['results'])):
                    save(root/'stopped-experiment.json', {'completed_pairs': observations, 'current_pair': row,
                        'failure': 'dispatch stopped or correctness failed; no automatic retry'})
                    raise RuntimeError('Dispatcher stopped the finite experiment; inspect original failure')
            row['paired_speedup'] = row['arms']['A']['wall_seconds']/row['arms']['B']['wall_seconds']
            observations.append(row)
            model_rows.append(row)
            save(root/'pairs'/(key+'-pair'+str(pair)+'.json'), row)
        model_summaries[key] = {'case_id': read_json(exact_file(oracles[key]))['case_id'],
                                **paired_summary(model_rows)}
        save(root/'model-results'/(key+'.json'), model_summaries[key])
    totals = []
    for pair in range(protocol['paired_blocks']):
        totals.append({'paired_speedup': None, 'arms': {arm: {'wall_seconds': sum(
            r['arms'][arm]['wall_seconds'] for r in observations if r['pair'] == pair)} for arm in 'AB'}})
        totals[-1]['paired_speedup'] = totals[-1]['arms']['A']['wall_seconds']/totals[-1]['arms']['B']['wall_seconds']
    summary = {'schema': 'actual_native_provider_ab_result_v1', 'protocol_ref': ref(root/'protocol.json'),
        'preparation_ref': prep_ref, 'profile_refs': profiles, 'baseline_policy': protocol['baseline_policy'],
        'pairs': observations, 'per_model': model_summaries, **paired_summary(totals),
        'correctness_differences': 0, 'Central_writes': 0, 'new_research_cells': 0,
        'full_research_remains_paused': True}
    summary['all_models_performance_passed'] = all(r['performance_passed'] for r in model_summaries.values())
    save(root/'result.json', summary)
    return summary


def paired_summary(observations):
    ratios = np.array([r['paired_speedup'] for r in observations])
    rng = np.random.default_rng(20261020)
    samples = np.median(rng.choice(ratios, size=(10000, len(ratios)), replace=True), axis=1)
    low, high = np.quantile(samples, [.025, .975])
    a = [r['arms']['A']['wall_seconds'] for r in observations]
    b = [r['arms']['B']['wall_seconds'] for r in observations]
    return {'A_median_seconds': statistics.median(a),
        'B_median_seconds': statistics.median(b), 'median_paired_speedup': float(np.median(ratios)),
        'bootstrap95': [float(low), float(high)], 'A_p90_seconds': float(np.quantile(a, .9)),
        'B_p90_seconds': float(np.quantile(b, .9)), 'correctness_differences': 0,
        'Central_writes': 0, 'new_research_cells': 0, 'full_research_remains_paused': True,
        'performance_passed': bool(np.median(ratios) >= 1.2 and low > 1 and np.quantile(b, .9) <= 1.05*np.quantile(a, .9))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, action='append')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--pairs', type=int, default=6)
    parser.add_argument('--replicas', type=int, default=3)
    parser.add_argument('--workers', type=int, default=3)
    phases = parser.add_mutually_exclusive_group()
    phases.add_argument('--prepare-only', action='store_true')
    phases.add_argument('--resume-prepared', action='store_true')
    args = parser.parse_args()
    if not str(args.out.resolve()).startswith('\\\\') or (args.out.exists() != args.resume_prepared):
        raise ValueError('A fresh NAS output directory is required; no local fallback')
    if os.environ.get('PYTHONHASHSEED') != '20261020' or not (args.pairs == 6 and args.replicas == 3 and args.workers == 3):
        raise ValueError('Frozen hash seed and bounded experimental scope required')
    if not args.resume_prepared:
        if not args.inputs:
            raise ValueError('Frozen actual provider inputs required')
        args.out.mkdir(parents=True)
    started = time.perf_counter()
    status = 'failed'
    try:
        if args.resume_prepared:
            prep_ref = ref(args.out/'preparation.json')
            prepared = read_json(exact_file(prep_ref))
            protocol = read_json(exact_file(prepared['protocol_ref']))
            if (protocol['runtime'] != runtime_identity() or protocol['environment'] != environment_identity() or
                    protocol['harness_ref'] != ref(__file__)):
                raise ValueError('Prepared protocol/code identity changed; no silent continuation')
            for r in protocol['inputs']:
                exact_file(r)
            templates, oracles = prepared['templates'], prepared['oracles']
        else:
            protocol, templates, oracles, prep_ref = prepare_experiment(args.out, args.inputs,
                pairs=args.pairs, replicas=args.replicas, workers=args.workers)
        if args.prepare_only:
            status = 'prepared_oracles_only'
            print(json.dumps({'event': status, 'preparation_ref': prep_ref}), flush=True)
        else:
            summary = run_experiment(args.out, protocol, templates, oracles, prep_ref)
            status = 'passed' if summary['performance_passed'] and summary['all_models_performance_passed'] else 'performance_failed'
            print(json.dumps({'event': 'finished', 'status': status, 'result_ref': ref(args.out/'result.json')}), flush=True)
    finally:
        write_json(args.out/('benchmark-outer-clock.json' if args.resume_prepared else 'outer-clock.json'), {'status': status,
            'wall_seconds_including_common_preparation_baseline_and_summary': time.perf_counter() - started,
            'finished_at_utc': datetime.now(timezone.utc).isoformat()})


if __name__ == '__main__':
    main()
