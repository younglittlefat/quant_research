"""Compare the actual Src cohort model-matching AST on frozen NAS inputs.

This checks only the metadata matching segment. The complete private cohort
transition and all downstream readers remain separate production prerequisites.
"""
import argparse
import ast
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import time

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.contracts import require
from quant_research.core.experiment import canonical_hash


def read(ref):
    return read_json(pinned(ref))


def segment(path):
    tree = ast.parse(Path(path).read_text('utf-8-sig'))
    fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
        and node.name == 'transition_cohort_binding')
    selected = []
    for node in fn.body:
        if isinstance(node, ast.FunctionDef) and node.name in ('financial_mechanics', 'selected_mechanics'):
            selected.append(node)
        if isinstance(node, ast.Assign) and any(isinstance(v, ast.Name)
                and v.id in ('originals', 'old_keys') for v in node.targets):
            selected.append(node)
        if isinstance(node, ast.For) and isinstance(node.target, ast.Tuple) and [v.id for v in node.target.elts] == ['key', 'model']:
            selected.append(node)
    assert len(selected) == 5
    return compile(ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[])), str(path), 'exec')


def inputs(ref):
    transition = read(ref)
    def pool(key):
        binding = read(transition[key])
        envelope = read(binding['profile_ref'])
        core = read(envelope['execution_ref'])
        return SimpleNamespace(core=core, envelope=envelope)
    old, new = pool('previous_binding_ref'), pool('next_binding_ref')
    selection = read(transition['selection_migration_ref'])
    assert selection['status'] == 'passed' and selection['all_fields_exact']
    assert selection['financial_calls'] == selection['production_writes'] == 0
    for key in ('selector_ref', 'legacy_selector_ref', 'actual_comparison_ref'):
        pinned(selection[key])
    return dict(selection=selection, old_pool=old, pool=new,
        old_groups=list(old.envelope['groups'].values()), state=dict(lane='adaptive_etf_rotation'))


def evaluate(code, data):
    ns = dict(require=require, canonical_hash=canonical_hash, **data)
    try:
        exec(code, ns)
        return dict(status='passed', originals=sorted(ns['originals']), old_keys=sorted(ns['old_keys']))
    except Exception as error:
        return dict(status='STOP', error_type=type(error).__name__, error=str(error))


def main(path):
    q = read_json(path)
    root = nas_output(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    (root/'executed-qualifier.py').write_bytes(Path(__file__).read_bytes())
    old_path, new_path = pinned(q['original_ref']), pinned(q['candidate_ref'])
    (root/'candidate-provider_binding.py').write_bytes(new_path.read_bytes())
    a, b = segment(old_path), segment(new_path)
    rows = []
    for case in q['cases']:
        tick = time.perf_counter()
        left = evaluate(a, inputs(case['transition_ref']))
        seconds_a = time.perf_counter()-tick
        tick = time.perf_counter()
        data = inputs(case['transition_ref'])
        right = evaluate(b, data)
        seconds_b = time.perf_counter()-tick
        if case['original_passed']:
            assert left['status'] == 'passed' and left == right
        else:
            assert left['status'] == 'STOP' and right['status'] == 'passed'
        negative = deepcopy(data)
        first = next(iter(negative['pool'].core['approved_models'].values()))
        first['execution_contract']['unapproved_financial_change'] = 1
        assert evaluate(b, negative)['status'] == 'STOP'
        unknown = deepcopy(data)
        first = next(iter(unknown['old_pool'].core['approved_models'].values()))
        first['execution_contract']['provider_code']['entrypoint_sha256'] = 'unapproved-selector'
        assert evaluate(b, unknown)['status'] == 'STOP'
        rows.append(dict(name=case['name'], A=left, B=right, A_seconds=seconds_a, B_seconds=seconds_b,
            B_over_A=seconds_b/seconds_a, original_passed=case['original_passed'],
            previous_success_fields_exact=left == right, financial_mutation_STOP=True, unknown_old_selector_STOP=True))
    assert any(row['original_passed'] for row in rows)
    passed = all(row['B_over_A'] <= 1.10 for row in rows if row['original_passed'])
    result = dict(status='passed' if passed else 'timing_regression_requires_three_pairs', cases=rows,
        original_ref=q['original_ref'], candidate_ref=q['candidate_ref'],
        scope='Actual model-matching segment only; no complete-cohort timing claim or production adoption.',
        all_saved_success_fields_exact=True, financial_calls=0, production_writes=0)
    write_json(root/'result.json', result)
    print(result, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
