"""Same frozen original FIRE job; five cell groups of three jobs in each arm.

A keeps the original per-call three-worker lifetime; B reuses three workers.
Both use identical original finance, NAS I/O, validation, and fixture Gates.
No research/Central mutation or completed-native-cell credit.
"""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
from statistics import median
import argparse
import importlib.util
import json
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.provider_pool import ProviderPool
from quant_research.continuity.provider_pool import _contract, _engineering_offline, _selected_original_implementation_check, derive_execution_contract
from quant_research.continuity.contracts import runtime_identity, environment_identity
from quant_research.continuity.execution import prepare
from quant_research.runner import account_identity, computation_identity
from quant_research.adapters.storage import json_value

P = Path(__file__).resolve().parents[1]


def run(root, original_preparation):
    sp = importlib.util.spec_from_file_location('round12_original_benchmark', P/'tools/benchmark_native_providers.py')
    bench = importlib.util.module_from_spec(sp); sp.loader.exec_module(bench)
    root = Path(root); root.mkdir(parents=True, exist_ok=False)
    prep_ref = bench.ref(original_preparation)
    prep = read_json(bench.exact_file(prep_ref))
    assert len(prep['templates']) == len(prep['oracles']) == 1
    template = deepcopy(prep['templates'][0]); key = template['model_key']
    original = Path(original_preparation).parent
    model = read_json(original/'prepared-cases'/(key+'.json'))
    execution = read_json(original/'execution-B.json')
    old_runtime = deepcopy(template['request']['runtime'])
    template['request']['runtime'] = execution['runtime'] = runtime_identity()
    template['request']['environment'] = execution['environment'] = environment_identity()
    template['financial_contract_sha256'] = bench.canonical_hash(_contract(template))
    assert len(template['scenarios']) == 5 and execution['max_workers'] == 3
    protocol = {'schema': 'round12_cross_cell_pool_AB_v1', 'preparation_ref': prep_ref,
        'order': ['AB', 'BA', 'AB'], 'cells_per_arm': 5, 'jobs_per_cell': 3,
        'max_workers_both_arms': 3, 'new_native_cells': 0, 'Central_writes': 0,
        'A': 'original Pool.run lifetime, three workers per cell group',
        'B': 'same Pool.run and Gates inside one five-cell worker batch',
        'acceptance': {'paired_median_min': 1.10, 'all_pairs_B_faster': True},
        'scope': 'candidate-only engineering replicas of one frozen FIRE2024 five-scenario job; not five new strategies or whole research',
        'clock': 'all five original Pool.run calls, validation and final executor shutdown; common job/profile preparation separate'}
    bench.save(root/'protocol.json', protocol)
    # Bind current infrastructure explicitly while keeping every original NI.
    # No oracle or successful research account is replayed in preparation.
    with _engineering_offline():
        prepared = prepare(template['provider'], template['request'], P)
        adapter = prepared['adapter']
        choice = template['selection']
        targets, details = adapter.targets(choice['key'], choice['direction'])
        adapter.preflight(targets, details)
        details = _selected_original_implementation_check(prepared, template, targets, details)
        for scenario in template['scenarios']:
            actual = account_identity(adapter, targets, details, cost=scenario['cost'],
                delay=scenario['delay'], withdrawal=scenario['withdrawal'],
                computation_files=computation_identity(adapter))
            assert json_value(actual) == scenario['expected_identity']
        contract = json_value(derive_execution_contract({**prepared, 'targets': targets, 'details': details},
                                                        template, ['execution_rules']))
        assert contract == execution['approved_models'][key]['execution_contract']
    bench.save(root/'current-runtime-original-NI-preflight.json', {
        'status': 'passed', 'old_runtime': old_runtime, 'current_runtime': execution['runtime'],
        'complete_original_NIs_exact': len(template['scenarios']), 'execution_contract_exact': True,
        'financial_calls': 0, 'Base_replays': 0})
    profiles = {}
    for arm in 'AB':
        core = deepcopy(execution)
        core['max_workers'] = 3
        core_ref = bench.save(root/('execution-'+arm+'.json'), core)
        comparable = 'Round12-fixture-same-FIRE-five-scenarios-'+arm
        acceptance = bench.save(root/('acceptance-'+arm+'.json'), {
            'schema': 'performance_gate_acceptance_v1', 'lane': template['lane'],
            'comparable_key': comparable, 'stage': 'compute', 'entry_version': core_ref['sha256'],
            'max_inflight': 3, 'status': 'passed', 'correctness_passed': True, 'parallel_pilot': True})
        profiles[arm] = bench.save(root/('profile-'+arm+'.json'), {
            'schema': 'provider_pool_profile_v2', 'execution_ref': core_ref,
            'gate_root': str(root/('fixture-gates-'+arm)), 'output_root': str(root/('accounts-'+arm)),
            'parent_writer_authority_ref': None,
            'groups': {key: {'lane': template['lane'], 'comparable_key': comparable, 'stage': 'compute',
                             'acceptance_ref': acceptance, 'baseline_ref': None}},
            'authorizations': {key: {'provider_sha256': [template['provider_sha256']],
                                    'financial_contract_sha256': [template['financial_contract_sha256']]}}})
    validator = bench.validator(root, prep['oracles'])
    samples = []
    for pair, order in enumerate(protocol['order']):
        for arm in order:
            groups = []
            for cell in range(5):
                jobs = []
                for n in range(3):
                    job = deepcopy(template); job['job_id'] = f'r12p{pair}{arm}c{cell}j{n}'
                    job['cell_id'] = 'engineering:'+job['job_id']
                    jobs.append(bench.save(root/'jobs'/(job['job_id']+'.json'), job))
                groups.append(jobs)
            pool = ProviderPool(profiles[arm], P)
            tick = time.perf_counter(); results = []
            with pool.batch() if arm == 'B' else nullcontext(pool):
                for jobs in groups:
                    result = pool.run(jobs, validate=validator, pilot=True)
                    results.append(result)
                    assert result['submitted'] == result['requested'] == 3 and not result['dispatch_stopped_reason']
                    assert all(r['status'] == 'completed' and r['gate_decision']['allowed'] for r in result['results'])
            elapsed = time.perf_counter()-tick
            pids = {}
            for result in results:
                for row in result['results']:
                    worker = read_json(Path(row['result_ref']['path']).parent/'clock.json')['worker_PID']
                    pids[str(worker)] = pids.get(str(worker), 0)+1
            assert sum(pids.values()) == 15
            if arm == 'B': assert len(pids) <= 3 and max(pids.values()) >= 5
            sample = {'pair': pair, 'arm': arm, 'wall_seconds': elapsed, 'actual_PID_job_counts': pids,
                      'results': results, 'complete_NI_audit_manifest_all_ten_tables_exact': True}
            bench.save(root/f'pair{pair}-{arm}.json', sample)
            samples.append(sample)
            print(json.dumps({k: sample[k] for k in ('pair','arm','wall_seconds','actual_PID_job_counts')}), flush=True)
    ratios = [next(s['wall_seconds'] for s in samples if s['pair']==i and s['arm']=='A') /
              next(s['wall_seconds'] for s in samples if s['pair']==i and s['arm']=='B') for i in range(3)]
    result = {'schema': 'round12_pool_AB_result_v1', 'status': 'passed_correctness',
        'A_median_seconds': median(s['wall_seconds'] for s in samples if s['arm']=='A'),
        'B_median_seconds': median(s['wall_seconds'] for s in samples if s['arm']=='B'),
        'paired_ratios': ratios, 'paired_median_ratio': median(ratios),
        'performance_passed': median(ratios)>=1.10 and min(ratios)>1,
        'financial_differences': [], 'new_research_cells': 0, 'normal_research_baseline_samples': 0,
        'whole_research_speedup': None, 'samples': samples}
    bench.save(root/'result.json', result)
    print(json.dumps({k:v for k,v in result.items() if k!='samples'}), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--preparation', type=Path, required=True)
    a = parser.parse_args(); run(a.out, a.preparation)
