"""Conservative, actual-caller amortisation of maintained calculation functions.

Counts entire called function bodies, not just executed branches. Existing shared
functions count once per side; each unit is divided among its actual sample users.
Old account/storage/harness infrastructure is excluded rather than inflating A.
New public validation, preparation and mechanisms are included. Whole package
growth and configuration bytes are reported separately.
"""
import ast
from collections import defaultdict
import hashlib
import json
from pathlib import Path
from statistics import median
import sys

from quant_research.adapters.central import CentralStore
from quant_research_signal_runtime import adapter
from composition_inventory import OUT, ROOT, freeze_json
from composition_validate import LIMITS
from composition_native import old_module, recipe
from composition_macro import aer_pair, trend_pair
from composition_release import verify_core
from composition_batches import admitted_groups, definitions
from composition_isolated import source_violation


def maintained_source(module, path):
    """Use the tested legacy classifier; pandas.core.tools is a dependency."""
    return (module.startswith('quant_research_signals') or
            module in ('quant_research.lanes.stocks', 'quant_research.lanes.fsta', 'quant_research.lanes.fire_complements',
                       'quant_research.adapters.market_inputs') or
            source_violation(path, module, str(ROOT)) == 'legacy source execution forbidden')


def statements(node):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.stmt) and not (isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant)
                                               and isinstance(child.value.value, str)):
            yield child
        if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield from statements(child)


def unit(path, line):
    source = Path(path).read_bytes()
    tree = ast.parse(source)
    nodes = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
             and min([n.lineno]+[d.lineno for d in n.decorator_list]) == line]
    if not nodes:
        return None
    node = min(nodes, key=lambda n: n.end_lineno-n.lineno)
    body = list(statements(node))
    lines = set()
    text = source.decode('utf8').splitlines()
    for statement in body:
        end = statement.lineno if isinstance(statement, (ast.FunctionDef, ast.ClassDef)) else statement.end_lineno
        lines.update(i for i in range(statement.lineno, end+1) if text[i-1].strip() and not text[i-1].lstrip().startswith('#'))
    # A compound statement spans nested definitions in source. Their bodies are
    # separate units only if actually called, never counted again in the parent.
    for nested in ast.walk(node):
        if nested is not node and isinstance(nested, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            lines.difference_update(range(nested.body[0].lineno, nested.end_lineno+1))
    digest = hashlib.sha256(source).hexdigest()
    return digest+':'+str(line), {'source_sha256': digest, 'source_path': path, 'function': node.name,
                                'line': line, 'ast': len(body), 'effective_lines': len(lines)}


class Trace:
    def __init__(self, owners):
        self.owners = list(owners)
        self.group = list(owners)
        self.cache, self.code_refs, self.units, self.members = {}, {}, {}, defaultdict(set)
        self.in_calculation = False

    def __call__(self, frame, event, arg):
        if event not in ('call', 'return'):
            return
        module = frame.f_globals.get('__name__', '')
        if module == 'quant_research_signals.adapter' and frame.f_code.co_name == '_calculate':
            if event == 'call':
                definition = frame.f_locals['spec'].definition
                self.owners = [definition.get('experiment', definition)['item_id']]
                self.in_calculation = True
            elif event == 'return':
                self.owners, self.in_calculation = self.group, False
        if event != 'call' or frame.f_code.co_name.startswith('<'):
            return
        code = frame.f_code
        identity = id(code)
        if identity not in self.cache:
            self.code_refs[identity] = code
            path = code.co_filename.replace('\\', '/')
            wanted = maintained_source(module, path)
            self.cache[identity] = unit(code.co_filename, code.co_firstlineno) if wanted and Path(code.co_filename).is_file() else None
        record = self.cache[identity]
        if record is not None:
            key, value = record
            self.units[key] = value
            self.members[key].update(self.owners)


def main(*, destination=None, frozen_code=None):
    if frozen_code is None:
        verify_core()
    else:
        assert adapter.source_identity(shared_preparation=True) == frozen_code, 'new cost source freeze differs'
    destination = OUT/'cost' if destination is None else destination
    destination.mkdir(parents=True, exist_ok=False)
    freeze_json(destination/'protocol.json', {'metric': 'whole actual-called function body; AST and effective lines; allocation by distinct actual sample users',
        'old_harness_account_storage_excluded': True, 'new_public_boundary_included': True,
        'same_reader_counted_for_both': True, 'dead_branches_within_called_function_counted': True,
        'criteria': 'per-lane and total median B/A <= .50', 'code_files': adapter.source_identity(shared_preparation=True),
        'inventory_sha256': hashlib.sha256((OUT/'inventory.json').read_bytes()).hexdigest()})
    samples = json.loads((OUT/'inventory.json').read_bytes())['samples']
    store, totals = CentralStore(), {}
    for side in ('A', 'B'):
        merged_units, merged_members = {}, defaultdict(set)
        groups = ([{'samples': [s for s in samples if s['family'] == family]} for family in
                   dict.fromkeys(s['family'] for s in samples)] if side == 'A' else admitted_groups(samples))
        for admitted in groups:
            group = admitted['samples']
            family = group[0]['family']
            contracts = {s['item_id']: json.loads((OUT/'inputs'/s['item_id']/'contract.json').read_bytes()) for s in group}
            trace = Trace([s['item_id'] for s in group])
            sys.setprofile(trace)
            try:
                if side == 'B':
                    view = adapter.read_inputs(admitted['references'], admitted['formats'], LIMITS)
                    pairs = definitions(admitted, view)
                    bundles = adapter.build_signals([s for _, _, s in pairs], view)
                    for (_, _, definition), bundle in zip(pairs, bundles):
                        trace.owners = [definition.definition.get('experiment', definition.definition)['item_id']]
                        for role in definition.roles:
                            adapter.legacy_output(bundle, role)
                elif family.startswith(('emn', 'fire', 'fsta')):
                    contract = contracts[group[0]['item_id']]
                    view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
                    with old_module(store, group[0], contract, view.values) as (_, target, _):
                        for sample in group:
                            trace.owners = [sample['item_id']]
                            for direction in contracts[sample['item_id']]['roles'].values():
                                target(contracts[sample['item_id']]['key'], direction)
                else:
                    call = aer_pair if family == 'aer' else trend_pair
                    for sample in group:
                        trace.owners = trace.group = [sample['item_id']]
                        contract = contracts[sample['item_id']]
                        view = adapter.read_inputs(contract['references'], contract['formats'], LIMITS)
                        call(sample, contract, view, side, store if side == 'A' else None)
            finally:
                sys.setprofile(None)
            merged_units.update(trace.units)
            for key, members in trace.members.items():
                merged_members[key].update(members)
            print(side, family, len(trace.units), 'actual function units', flush=True)
        costs = {s['item_id']: {'ast': 0., 'effective_lines': 0., 'private_ast': 0, 'shared_ast': 0.} for s in samples}
        for key, members in merged_members.items():
            for item in members:
                for metric in ('ast', 'effective_lines'):
                    costs[item][metric] += merged_units[key][metric]/len(members)
                costs[item]['private_ast' if len(members) == 1 else 'shared_ast'] += merged_units[key]['ast']/len(members)
        totals[side] = {'costs': costs, 'units': [{**value, 'actual_users': sorted(merged_members[key])} for key, value in merged_units.items()],
                        'unique_ast': sum(u['ast'] for u in merged_units.values())}
        freeze_json(destination/(side+'.json'), totals[side])
    rows = []
    for sample in samples:
        item = sample['item_id']
        a, b = totals['A']['costs'][item], totals['B']['costs'][item]
        rows.append({'item_id': item, 'lane': sample['lane'], 'holdout': sample['holdout'], 'A': a, 'B': b,
                     'ratio': {k: b[k]/a[k] for k in ('ast', 'effective_lines')}})
    lanes = {lane: {k: median(r['ratio'][k] for r in rows if r['lane'] == lane) for k in ('ast', 'effective_lines')}
             for lane in dict.fromkeys(s['lane'] for s in samples)}
    package = []
    for path in sorted((ROOT/'src/quant_research_signals').glob('*.py')):
        tree = ast.parse(path.read_bytes())
        package.append({'file': path.name, 'ast': sum(isinstance(n, ast.stmt) and not
            (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)) for n in ast.walk(tree)),
            'bytes': path.stat().st_size, 'physical_lines': len(path.read_text('utf8').splitlines())})
    freeze_json(destination/'summary.json', {'samples': rows, 'median_ratio_by_lane': lanes,
        'total_median_ratio': {k: median(r['ratio'][k] for r in rows) for k in ('ast', 'effective_lines')},
        'whole_new_package': package, 'code_files': adapter.source_identity(shared_preparation=True),
        'engineering_harness_bytes': sum(p.stat().st_size for p in (ROOT/'tests/engineering').glob('composition_*.py')),
        'configuration_bytes': (OUT/'specifications-batched.json').stat().st_size,
        'metric_limitations': ['Source function costs exclude both engineering harnesses, account and storage infrastructure.',
            'A seed fixture reconstructs quotes outside the historical source closure; those harness transformations are excluded, conservatively understating A.',
            'Production tools have not been retired; a smaller supported-route closure would not prove repository-wide debt removal.']})
    if frozen_code is not None:
        assert adapter.source_identity(shared_preparation=True) == frozen_code, 'cost source changed during measurement'


if __name__ == '__main__':
    main()
