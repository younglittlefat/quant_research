"""Final adoption measurements, reusing the original/public validation entry.

This contains orchestration only. Recipes and original preparation are shared
with signal_adoption_ab; a frozen manifest chooses the admitted cases. Cost
tracing is a separate run and never contributes performance observations.
"""
import argparse
import json
from pathlib import Path
from statistics import median
import sys
import time
import traceback

from quant_research.adapters.storage import file_hash
from quant_research.continuity.contracts import environment_identity
from quant_research_signal_runtime import adapter
from composition_benchmark import monitored
from composition_cost import Trace
from composition_inventory import ROOT, freeze_json


def harness_identity():
    names = ('signal_adoption', 'signal_adoption_ab', 'signal_adoption_measure',
             'composition_benchmark', 'composition_cost', 'composition_isolated')
    return {name: file_hash(ROOT/'tests/engineering'/(name+'.py')) for name in names}


def summarize_costs(cases, folder):
    import ast
    import hashlib
    from composition_cost_reconcile import qualified_function
    shared = {}
    modules = ('quant_research.lanes.stocks', 'quant_research.lanes.fsta', 'quant_research.lanes.fire_complements',
               'quant_research.adapters.market_inputs')
    for module in modules:
        shared[file_hash(ROOT/'src'/Path(*module.split('.')).with_suffix('.py'))] = module
    def references(value):
        if isinstance(value, dict):
            for name, child in value.items():
                logical = next((module for module in modules if name in
                    (module, '/'.join(module.split('.')[1:])+'.py')), None)
                if logical and isinstance(child, dict) and 'sha256' in child:
                    shared[child['sha256']] = logical
                references(child)
        elif isinstance(value, list):
            for child in value:
                references(child)
    items = {}
    for case in cases:
        contract = json.loads(Path(case['contract']).read_bytes())
        references(contract)
        if case.get('raw_contract'):
            references(json.loads(Path(case['raw_contract']).read_bytes()))
        items[contract['item_id']] = case['case']
    totals = {}
    for side in ('A', 'B'):
        units = {}
        for case in cases:
            for source in json.loads((folder/(case['name']+'-1'+side+'.json')).read_bytes())['units']:
                key = source['source_sha256']+':'+str(source['line'])
                logical = shared.get(source['source_sha256'])
                if logical:
                    content = Path(source['source_path']).read_bytes()
                    assert hashlib.sha256(content).hexdigest() == source['source_sha256']
                    qualified, node = qualified_function(ast.parse(content), source['line'])
                    key = logical+':'+qualified+':'+hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
                if key not in units:
                    units[key] = {**source, 'actual_users': set(), 'source_versions': set()}
                units[key]['actual_users'].update(source['actual_users'])
                units[key]['source_versions'].add(source['source_sha256'])
        costs = {item: {'ast': 0., 'effective_lines': 0., 'private_ast': 0., 'shared_ast': 0.} for item in items}
        for unit in units.values():
            users = unit['actual_users']
            for item in users:
                for metric in ('ast', 'effective_lines'):
                    costs[item][metric] += unit[metric]/len(users)
                costs[item]['private_ast' if len(users) == 1 else 'shared_ast'] += unit['ast']/len(users)
        totals[side] = {'costs': costs, 'unique_ast': sum(u['ast'] for u in units.values()),
            'unique_effective_lines': sum(u['effective_lines'] for u in units.values()),
            'units': [{**u, 'actual_users': sorted(u['actual_users']), 'source_versions': sorted(u['source_versions'])} for u in units.values()]}
        freeze_json(folder/('owned-'+side+'.json'), totals[side])
    rows = [{'item_id': item, 'case': lane, 'A': totals['A']['costs'][item], 'B': totals['B']['costs'][item],
             'ratio': {metric: totals['B']['costs'][item][metric]/totals['A']['costs'][item][metric]
                       for metric in ('ast', 'effective_lines')}} for item, lane in items.items()]
    package = []
    for path in sorted((ROOT/'src/quant_research_signals').glob('*.py')):
        tree = ast.parse(path.read_bytes())
        package.append({'file': path.name, 'bytes': path.stat().st_size,
            'physical_lines': len(path.read_text('utf8').splitlines()),
            'ast': sum(isinstance(n, ast.stmt) and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, str)) for n in ast.walk(tree))})
    freeze_json(folder/'owned-summary.json', {'samples': rows,
        'median_ratio': {metric: median(row['ratio'][metric] for row in rows) for metric in ('ast', 'effective_lines')},
        'unique_totals': {side: {metric: totals[side][metric] for metric in ('unique_ast', 'unique_effective_lines')} for side in totals},
        'whole_new_package': package,
        'engineering_harness_bytes': sum(p.stat().st_size for p in (ROOT/'tests/engineering').glob('*.py') if
            p.name.startswith(('composition_', 'signal_adoption'))),
        'definitions': len(items),
        'median_ratio_by_lane': {lane: {metric: median(row['ratio'][metric] for row in rows if row['case'] == lane)
            for metric in ('ast', 'effective_lines')} for lane in sorted(set(items.values()))},
        'limitations': ['Shared costs amortize only actual definitions in this manifest; distinct cohorts do not enlarge the denominator.',
            'Both account, storage and verifier infrastructure excluded; public validation included on both sides when called.',
            'FIRE original executed top-level checkpoint prefix explicitly charged, including necessary raw preparation.',
            'Old frozen versions of identical shared functions coalesce; separate private provider copies remain distinct.',
            'Production retired code is zero. Harness and package growth are separate costs.']})


def worker(args, record):
    from signal_adoption import load_contract, load_fire_raw, signatures_for
    from signal_adoption_ab import run_side
    contract_path = Path(record['contract'])
    contract = load_contract(contract_path, Path(record['receipt']))
    raw = load_fire_raw(contract_path, Path(record['raw_contract']), Path(record['raw_receipt'])) if record.get('raw_contract') else None
    trace = Trace([contract['item_id']]) if args.trace else None
    if args.profile:
        import cProfile
        profiler = cProfile.Profile()
        profiler.enable()
    try:
        if trace:
            sys.setprofile(trace)
        wall, cpu = time.perf_counter(), time.process_time()
        result = run_side(record['case'], contract, args.side, require_full_path=True, fire_raw=raw)
        wall, cpu = time.perf_counter()-wall, time.process_time()-cpu
        sys.setprofile(None)
        output = {'status': 'passed', 'wall_seconds': wall, 'cpu_seconds': cpu,
                  'signatures': signatures_for(result['outputs'])}
    except Exception:
        sys.setprofile(None)
        output = {'status': 'failed', 'error': traceback.format_exc()}
    if args.profile:
        profiler.disable()
        profiler.dump_stats(str(args.out.with_suffix('.pstats')))
    if trace:
        output['units'] = [{**value, 'actual_users': sorted(trace.members[key])} for key, value in trace.units.items()]
        # FIRE's original source preparation is top-level code. It is already
        # frozen and truncated at the first write by the common A entry; trace
        # excludes module frames, so explicitly charge that executed prefix.
        if raw and args.side == 'A':
            import ast
            tree = ast.parse(Path(raw['checkpoint']['path']).read_bytes())
            stop = next(i for i, node in enumerate(tree.body) if isinstance(node, ast.Expr) and
                isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Attribute) and
                isinstance(node.value.func.value, ast.Name) and node.value.func.value.id == 'OUT' and
                node.value.func.attr == 'mkdir')
            prefix = ast.Module(body=tree.body[:stop], type_ignores=[])
            from composition_cost import statements
            nodes = list(statements(prefix))
            lines = set()
            text = Path(raw['checkpoint']['path']).read_text('utf8').splitlines()
            for node in nodes:
                end = node.lineno if isinstance(node, (ast.FunctionDef, ast.ClassDef)) else node.end_lineno
                lines.update(i for i in range(node.lineno, end+1) if text[i-1].strip() and not text[i-1].lstrip().startswith('#'))
            output['units'].append({'source_sha256': raw['checkpoint']['sha256'],
                'source_path': raw['checkpoint']['path'], 'function': '<executed-prefix>', 'line': 1,
                'ast': len(nodes), 'effective_lines': len(lines), 'actual_users': [contract['item_id']]})
    output.update(case=record['name'], side=args.side, traced=bool(trace), profiled=args.profile,
                  contract_sha256=file_hash(contract_path), raw_contract_sha256=file_hash(record['raw_contract']) if raw else None,
                  code_files=adapter.source_identity(shared_preparation=True), harness_files=harness_identity(),
                  environment=environment_identity(), account_replays=0)
    freeze_json(args.out, output)
    print(record['name'], args.side, output['status'], output.get('wall_seconds'), flush=True)
    return output['status'] == 'passed'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--name')
    parser.add_argument('--side', choices=('A', 'B'))
    diagnostic = parser.add_mutually_exclusive_group()
    diagnostic.add_argument('--trace', action='store_true')
    diagnostic.add_argument('--profile', action='store_true')
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to(args.manifest.resolve().parent):
        parser.error('measurement output must remain in the frozen independent engineering root')
    cases = json.loads(args.manifest.read_bytes())['cases']
    for case in cases:
        for key, digest in case['file_hashes'].items():
            if file_hash(Path(case[key])) != digest:
                raise ValueError('frozen measurement input changed: '+case['name']+'/'+key)
    if args.worker:
        if args.out.exists() or args.out.with_suffix('.pstats').exists():
            parser.error('measurement output already exists')
        raise SystemExit(0 if worker(args, next(c for c in cases if c['name'] == args.name)) else 1)
    args.out.mkdir(parents=True, exist_ok=False)
    protocol = {'manifest_sha256': file_hash(args.manifest), 'code_files': adapter.source_identity(shared_preparation=True),
        'harness_files': harness_identity(), 'environment': environment_identity(),
        'order': ['AB'] if args.trace or args.profile else ['AB', 'BA', 'AB'],
        'traced': args.trace, 'profiled': args.profile,
        'scope': 'frozen raw input read + preparation + public output for all original signal roles; no NAV; signature outside timing',
        'thresholds': {'median_wall_ratio': .95, 'any_pair_wall_ratio': 1.10, 'any_pair_rss_ratio': 1.10}}
    freeze_json(args.out/'protocol.json', protocol)
    rows, failures = [], []
    for record in cases:
        observations = []
        for pair, order in enumerate(protocol['order'], 1):
            outputs, memory = {}, {}
            for side in order:
                output = args.out/(record['name']+'-'+str(pair)+side+'.json')
                command = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker',
                    '--manifest', str(args.manifest), '--out', str(output), '--name', record['name'], '--side', side]
                if args.trace:
                    command.append('--trace')
                if args.profile:
                    command.append('--profile')
                memory[side] = monitored(command, output.with_suffix('.log'))
                freeze_json(output.with_suffix('.memory.json'), memory[side])
                outputs[side] = json.loads(output.read_bytes())
                for field in ('code_files', 'harness_files', 'environment'):
                    if outputs[side][field] != protocol[field]:
                        raise AssertionError('measurement identity changed: '+field)
                print(record['name'], pair, side, outputs[side]['status'], round(outputs[side].get('wall_seconds', -1), 3), flush=True)
            same = (outputs['A']['status'] == outputs['B']['status'] == 'passed' and
                    outputs['A']['signatures'] == outputs['B']['signatures'])
            comparison = {'case': record['name'], 'pair': pair, 'outputs_exact': same}
            if same:
                comparison.update(wall_ratio=outputs['B']['wall_seconds']/outputs['A']['wall_seconds'],
                    cpu_ratio=outputs['B']['cpu_seconds']/outputs['A']['cpu_seconds'],
                    rss_ratio=memory['B']['simultaneous_parent_children_peak_rss_bytes']/memory['A']['simultaneous_parent_children_peak_rss_bytes'],
                    A_seconds=outputs['A']['wall_seconds'], B_seconds=outputs['B']['wall_seconds'])
            else:
                failures.append(comparison)
            observations.append(comparison)
            freeze_json(args.out/(record['name']+'-'+str(pair)+'-comparison.json'), comparison)
        exact = all(row['outputs_exact'] for row in observations)
        summary = {'name': record['name'], 'case': record['case'], 'outputs_exact': exact, 'pairs': observations}
        if exact and not (args.trace or args.profile):
            summary.update(median_A_seconds=median(row['A_seconds'] for row in observations),
                median_B_seconds=median(row['B_seconds'] for row in observations),
                median_wall_ratio=median(row['wall_ratio'] for row in observations),
                max_wall_ratio=max(row['wall_ratio'] for row in observations),
                max_rss_ratio=max(row['rss_ratio'] for row in observations))
            summary['performance_passed'] = summary['median_wall_ratio'] <= .95 and summary['max_wall_ratio'] <= 1.10
            summary['memory_passed'] = summary['max_rss_ratio'] <= 1.10
        rows.append(summary)
    freeze_json(args.out/'summary.json', {'cases': rows, 'failures': failures, 'traced': args.trace, 'profiled': args.profile,
        'code_files': protocol['code_files'], 'account_replays': 0})
    if args.trace and not failures:
        summarize_costs(cases, args.out)
    raise SystemExit(1 if failures else 0)


if __name__ == '__main__':
    main()
