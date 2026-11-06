"""Derive acceptance from frozen measurements; unknown gates cannot pass."""
from statistics import median
import json
import xml.etree.ElementTree as ET

from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import adapter
from composition_inventory import OUT, freeze_json
from composition_release import verify_core
from composition_benchmark import LANES


def read(name):
    return json.loads((OUT/name).read_bytes())


def matrix(run):
    rows = {}
    protocol = read('benchmark/'+run+'/protocol.json')
    for lane in LANES:
        pairs = []
        for pair in (1, 2, 3):
            stem = 'benchmark/'+run+'/'+lane+'-'+str(pair)
            a, b = read(stem+'A.json'), read(stem+'B.json')
            am, bm = read(stem+'A.memory.json'), read(stem+'B.memory.json')
            assert a['status'] == b['status'] == 'passed' and a['signatures'] == b['signatures']
            assert a['environment'] == b['environment'] == protocol['environment']
            assert a['code_files'] == b['code_files'] == protocol['code_files'] == adapter.source_identity(shared_preparation=True)
            assert a['inventory_sha256'] == b['inventory_sha256'] == file_hash(OUT/'inventory.json')
            if run == 'batched':
                assert a['harness_files'] == b['harness_files'] == protocol['harness_files']
            pairs.append({'pair': pair, 'A_seconds': a['wall_seconds'], 'B_seconds': b['wall_seconds'],
                'wall_ratio': b['wall_seconds']/a['wall_seconds'],
                'A_cpu_seconds': a['cpu_seconds'], 'B_cpu_seconds': b['cpu_seconds'],
                'A_startup_inclusive_seconds': am['wall_with_startup_seconds'],
                'B_startup_inclusive_seconds': bm['wall_with_startup_seconds'],
                'A_rss_bytes': am['simultaneous_parent_children_peak_rss_bytes'],
                'B_rss_bytes': bm['simultaneous_parent_children_peak_rss_bytes'],
                'rss_ratio': bm['simultaneous_parent_children_peak_rss_bytes']/am['simultaneous_parent_children_peak_rss_bytes'],
                'outputs_exact': True})
        rows[lane] = {'pairs': pairs, 'A_median_seconds': median(p['A_seconds'] for p in pairs),
            'B_median_seconds': median(p['B_seconds'] for p in pairs),
            'median_wall_ratio': median(p['wall_ratio'] for p in pairs),
            'max_wall_ratio': max(p['wall_ratio'] for p in pairs),
            'median_rss_ratio': median(p['rss_ratio'] for p in pairs),
            'max_rss_ratio': max(p['rss_ratio'] for p in pairs),
            'time_pass': median(p['wall_ratio'] for p in pairs) <= .95 and max(p['wall_ratio'] for p in pairs) <= 1.10,
            'memory_pass': max(p['rss_ratio'] for p in pairs) <= 1.10}
    return rows


def main():
    verify_core()
    samples = read('inventory.json')['samples']
    rows = []
    for sample in samples:
        family = sample['family']
        kind = 'native' if family.startswith(('emn', 'fire', 'fsta')) else 'macro'
        run = 'holdout' if sample['holdout'] else 'closure-fixed' if family == 'fire48' else 'initial'
        name = kind+'/'+run+'/'+family+'/'+sample['item_id']+'.json'
        record = read(name)
        assert record['status'] == 'passed' and record['checks']
        rows.append({'item_id': sample['item_id'], 'lane': sample['lane'], 'holdout': sample['holdout'],
                     'role_outputs': len(record['checks']), 'evidence': name, 'sha256': file_hash(OUT/name)})
    isolated = read('isolated-batched.json')
    assert isolated['status'] == 'passed' and isolated['definitions'] == 50 and isolated['legacy_executions'] == 0
    assert isolated['code_files'] == adapter.source_identity(shared_preparation=True)
    measured = {}
    for lane in LANES:
        measured.update(read('benchmark/batched/'+lane+'-1B.json')['signatures'])
    extracted = {}
    for row in isolated['records']:
        if row['original_role'] == 'all':
            extracted.update({row['item_id']+'/'+role: signature for role, signature in row['signatures'].items()})
        else:
            assert len(row['signatures']) == 1
            extracted[row['item_id']+'/'+row['original_role']] = next(iter(row['signatures'].values()))
    assert extracted == measured, 'source-only output differs from measured final path'
    metadata = read('golden-metadata-identity.json')
    cost, accounts = read('cost/owned/summary.json'), read('accounts/json-scalars/summary.json')
    suites = [s for name in ('tests-final-fixed.xml', 'tests-cost-ownership.xml') for s in ET.parse(OUT/name).getroot().iter('testsuite')]
    tests = {key: sum(int(s.attrib.get(key, 0)) for s in suites) for key in ('tests', 'failures', 'errors', 'skipped')}
    regression = read('previous-native-regression/summary.json')
    performance = matrix('batched')
    gates = {'calculation_and_saved_targets_receipts': len(rows) == 50 and len(extracted) == sum(r['role_outputs'] for r in rows),
        'complete_saved_metadata': metadata['status'] == 'passed',
        'zero_tools': isolated['legacy_executions'] == 0,
        'holdout_core_unchanged': sum(r['holdout'] for r in rows) == 10,
        'time': all(x['time_pass'] for x in performance.values()),
        'memory': all(x['memory_pass'] for x in performance.values()),
        'maintenance': all(v <= .50 for metrics in [*cost['median_ratio_by_lane'].values(), cost['total_median_ratio']] for v in metrics.values()),
        'complete_account_N': accounts['unique_accounts'] == accounts['passed_unique_accounts'],
        'boundary_and_state_tests': tests['tests'] == 73 and tests['failures'] == tests['errors'] == tests['skipped'] == 0,
        'previous_native_api': regression['definitions'] == 48 and regression['same_as_previous_evidence'],
        'manual_steps_reduction': None, 'duplicate_responsibility_reduction': None,
        'handoff': read('handoff.json')['status'] == 'passed'}
    result = {'schema': 1, 'samples': rows, 'definitions': len(rows), 'role_outputs': len(extracted),
        'first_matrix': matrix('final'), 'batched_matrix': performance,
        'maintenance': {k: cost[k] for k in ('median_ratio_by_lane', 'total_median_ratio', 'whole_new_package',
                                           'engineering_harness_bytes', 'configuration_bytes', 'metric_limitations')},
        'accounts': {k: accounts[k] for k in ('unique_accounts', 'passed_unique_accounts', 'account_replays')},
        'saved_metadata': {k: metadata[k] for k in ('decisions_exact', 'implementation_exact_or_empty', 'implementation_unbound', 'known_value_mismatches')},
        'tests': tests, 'previous_native_regression': regression,
        'gates': gates, 'engineering_accepted': all(value is True for value in gates.values()),
        'production_installed': False, 'production_adopted': False, 'production_tools_retired': 0,
        'unmeasured': ['Real human time and necessary manual edit/command reduction',
                       'Repository-wide duplicate financial responsibility reduction', 'End-to-end new research and backtest execution speedup'],
        'code_files': adapter.source_identity(shared_preparation=True), 'inventory_sha256': file_hash(OUT/'inventory.json')}
    freeze_json(OUT/'summary-owned.json', result)
    print(json.dumps({k: result[k] for k in ('definitions', 'role_outputs', 'accounts', 'gates', 'engineering_accepted')}, indent=2))
    # A completed measurement is not an acceptance. A caller must handle failure.
    raise SystemExit(0 if result['engineering_accepted'] else 1)


if __name__ == '__main__':
    main()
