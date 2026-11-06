"""Count an unchanged shared function once across frozen module file versions.

The raw trace uses file SHA/line for provenance. A change elsewhere in a shared
module must not duplicate its unchanged functions in the maintenance baseline.
Only the same logical shared module, qualified function and exact AST coalesce;
private copies in distinct research providers remain distinct maintained copies.
No financial calculation or performance measurement is rerun here.
"""
import ast
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from quant_research.adapters.storage import file_hash
from quant_research_signal_runtime import adapter
from composition_inventory import OUT, ROOT, freeze_json


def qualified_function(tree, line, prefix=''):
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            name = prefix+node.name
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and min([node.lineno]+[d.lineno for d in node.decorator_list]) == line:
                return name, node
            result = qualified_function(node, line, name+'.')
        else:
            result = qualified_function(node, line, prefix)
        if result:
            return result
    return None


def main(*, cost_root=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', default='owned')
    args = parser.parse_args()
    cost_root = OUT/'cost' if cost_root is None else cost_root
    destination = cost_root/args.run
    destination.mkdir(exist_ok=False)
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    shared = {}
    for sample in samples:
        contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
        for path, ref in contract.get('shared_source_refs', {}).items():
            if path in ('lanes/stocks.py', 'lanes/fsta.py', 'lanes/fire_complements.py'):
                shared[ref['sha256']] = 'quant_research.'+path[:-3].replace('/', '.')
    for module in ('quant_research.lanes.stocks', 'quant_research.lanes.fsta', 'quant_research.lanes.fire_complements'):
        if module in sys.modules:
            shared[file_hash(Path(sys.modules[module].__file__))] = module
    totals = {}
    for side in ('A', 'B'):
        raw = json.loads((cost_root/(side+'.json')).read_bytes())
        units, excluded_dependencies = {}, []
        for unit in raw['units']:
            # The first trace's broad /tools/ match also caught pandas/core/tools.
            # Preserve those raw records, but library code is not project debt.
            if '/site-packages/' in unit['source_path'].replace('\\', '/').lower():
                excluded_dependencies.append(unit)
                continue
            key = unit['source_sha256']+':'+str(unit['line'])
            logical = shared.get(unit['source_sha256'])
            if logical:
                source = Path(unit['source_path']).read_bytes()
                assert hashlib.sha256(source).hexdigest() == unit['source_sha256']
                qualified, node = qualified_function(ast.parse(source), unit['line'])
                function_sha = hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()
                key = logical+'.'+qualified+':'+function_sha
            variant = {k: unit[k] for k in ('source_sha256', 'source_path', 'function', 'line')}
            if key not in units:
                units[key] = {**unit, 'logical_shared_module': logical, 'variants': [variant]}
            else:
                old = units[key]
                assert old['ast'] == unit['ast'] and old['effective_lines'] == unit['effective_lines']
                old['actual_users'] = sorted(set(old['actual_users']) | set(unit['actual_users']))
                old['variants'].append(variant)
        costs = {s['item_id']: {'ast': 0., 'effective_lines': 0., 'private_ast': 0., 'shared_ast': 0.} for s in samples}
        for unit in units.values():
            users = unit['actual_users']
            for item in users:
                for metric in ('ast', 'effective_lines'):
                    costs[item][metric] += unit[metric]/len(users)
                costs[item]['private_ast' if len(users) == 1 else 'shared_ast'] += unit['ast']/len(users)
        totals[side] = {'costs': costs, 'units': list(units.values()), 'unique_ast': sum(u['ast'] for u in units.values()),
                        'raw_unique_ast': raw['unique_ast'], 'coalesced_units': len(raw['units'])-len(units)-len(excluded_dependencies),
                        'excluded_dependency_units': excluded_dependencies,
                        'raw_evidence_sha256': file_hash(cost_root/(side+'.json'))}
        assert abs(sum(c['ast'] for c in costs.values())-totals[side]['unique_ast']) < 1e-8
        freeze_json(destination/(side+'.json'), totals[side])
    rows = []
    for sample in samples:
        item = sample['item_id']; a, b = totals['A']['costs'][item], totals['B']['costs'][item]
        rows.append({'item_id': item, 'lane': sample['lane'], 'holdout': sample['holdout'], 'A': a, 'B': b,
                     'ratio': {key: b[key]/a[key] for key in ('ast', 'effective_lines')}})
    result = json.loads((cost_root/'summary.json').read_bytes())
    result.update(samples=rows,
        median_ratio_by_lane={lane: {key: median(r['ratio'][key] for r in rows if r['lane'] == lane)
            for key in ('ast', 'effective_lines')} for lane in dict.fromkeys(s['lane'] for s in samples)},
        total_median_ratio={key: median(r['ratio'][key] for r in rows) for key in ('ast', 'effective_lines')},
        engineering_harness_bytes=sum(p.stat().st_size for p in (ROOT/'tests/engineering').glob('composition_*.py')),
        shared_function_rule='same logical shared module + qualified function + exact AST counts once across file versions; actual users unioned',
        coalesced={side: {'units': t['coalesced_units'], 'excluded_dependency_units': len(t['excluded_dependency_units']),
            'excluded_dependency_ast': sum(u['ast'] for u in t['excluded_dependency_units']),
            'raw_ast': t['raw_unique_ast'], 'unique_ast': t['unique_ast']} for side,t in totals.items()})
    freeze_json(destination/'summary.json', result)
    print(json.dumps({key: result[key] for key in ('median_ratio_by_lane','total_median_ratio','coalesced')},indent=2))


if __name__ == '__main__':
    adapter.source_identity(shared_preparation=True)
    main()
