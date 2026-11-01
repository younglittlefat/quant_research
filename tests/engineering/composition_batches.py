"""Batch only compatible admitted readers; no financial transforms live here.

Two views may share a batch only if every overlapping input name has the same
bytes and reader. Distinct risk panels therefore remain distinct. The public
SignalSpec binds the full resulting view, including unused admitted sources.
"""
import json
import time

from quant_research.continuity.contracts import environment_identity
from quant_research_signals import adapter
from composition_inventory import OUT
from composition_validate import LIMITS, spec
from composition_native import recipe
from composition_macro import AER, trend_specs


def admitted_groups(samples):
    groups = []
    for sample in samples:
        contract = json.loads((OUT/'inputs'/sample['item_id']/'contract.json').read_bytes())
        for group in groups:
            if group['samples'][0]['lane'] != sample['lane']:
                continue
            overlap = set(group['references']) & set(contract['references'])
            compatible = all(group['references'][k]['sha256'] == contract['references'][k]['sha256'] and
                             group['formats'][k] == contract['formats'][k] for k in overlap)
            if compatible:
                break
        else:
            group = {'samples': [], 'contracts': {}, 'references': {}, 'formats': {}}
            groups.append(group)
        group['samples'].append(sample)
        group['contracts'][sample['item_id']] = contract
        group['references'].update(contract['references'])
        group['formats'].update(contract['formats'])
    return groups


def binding(view, *, shared):
    return {'input_hashes': {**{k: r['sha256'] for k, r in view.references.items()},
                            'prepared_values': adapter.fingerprint(view.values)},
            'code_files': adapter.source_identity(shared_preparation=shared), 'environment': environment_identity()}


def definitions(group, view):
    bound = binding(view, shared=any(s['family'].startswith(('emn', 'fire', 'fsta')) for s in group['samples']))
    pairs = []
    for sample in group['samples']:
        contract = group['contracts'][sample['item_id']]
        if sample['family'].startswith('trend'):
            selected = trend_specs(sample, contract, view, binding=bound)
        elif sample['family'] == 'aer':
            selected = [('all', spec(sample, contract, view, AER[sample['item_id']][0], contract['roles'], binding=bound))]
        else:
            selected = [('all', recipe(sample, contract, view, binding=bound))]
        pairs.extend((sample['item_id'], role, definition) for role, definition in selected)
    return pairs


def calculate_batched(samples):
    from composition_benchmark import signature
    signatures, segments = {}, []
    for group in admitted_groups(samples):
        wall, cpu = time.perf_counter(), time.process_time()
        view = adapter.read_inputs(group['references'], group['formats'], LIMITS)
        specs = definitions(group, view)
        bundles = adapter.build_signals([s for _, _, s in specs], view)
        outputs = {}
        for (item, original_role, definition), bundle in zip(specs, bundles):
            if original_role == 'all':
                for role in definition.roles:
                    outputs[item+'/'+role] = adapter.legacy_output(bundle, role)
            else:
                outputs[item+'/'+original_role] = adapter.legacy_output(bundle, definition.roles[0])
        segments.append({'families': sorted({s['family'] for s in group['samples']}),
                         'definitions': [s['item_id'] for s in group['samples']],
                         'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu,
                         'references': {k: v['sha256'] for k, v in group['references'].items()}})
        signatures.update({key: signature(value) for key, value in outputs.items()})
        del bundles, view, outputs
    return {'signatures': signatures, 'segments': segments,
            'wall_seconds': sum(s['wall_seconds'] for s in segments),
            'cpu_seconds': sum(s['cpu_seconds'] for s in segments)}
