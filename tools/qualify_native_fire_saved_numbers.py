"""Compare the frozen FIRE numerical segment with its actual Src entry.

This fixture reads saved accounts only. It neither qualifies the surrounding
full N/PUBLIC chain nor grants permission for production dispatch.
"""
import argparse
import ast
from collections import defaultdict
from datetime import datetime
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
import time
import traceback

import numpy as np
import pandas as pd

from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.stage_context import StageContext
from round13_fixture_storage import fixture_output_root


def read(ref):
    return json.loads(pinned(ref).read_bytes())


def save(path, value):
    path = Path(path)
    assert not path.exists(), str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    return reference(path)


def original_namespace(q):
    original = ast.parse(pinned(q['original_N_ref']).read_bytes())
    utility = ast.parse(pinned(q['original_utility_ref']).read_bytes())
    wanted = {'canonical', 'clean', 'quote_bridge', 'fifo_tax'}
    functions = [n for n in original.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
    assert {n.name for n in functions} == wanted
    helpers = [n for n in utility.body if isinstance(n, ast.FunctionDef)
               and n.name in {'source_fp', 'fees', 'account_numbers'}]
    assert len(helpers) == 3
    namespace = dict(Path=Path, datetime=datetime, defaultdict=defaultdict,
                     np=np, pd=pd, math=__import__('math'), hashlib=hashlib, json=json)
    namespace['h'] = SimpleNamespace(residual=lambda a, b: float(np.max(
        np.abs(np.asarray(a)-np.asarray(b)), initial=0)))
    exec(compile(ast.Module(body=functions+helpers, type_ignores=[]),
                 q['original_N_ref']['path']+'::original_math_namespace', 'exec'), namespace)
    main = next(n for n in original.body if isinstance(n, ast.FunctionDef) and n.name == 'main')
    block = next(n for n in main.body if isinstance(n, ast.Try) and n.lineno == 332)
    nodes = [n for n in block.body if 342 <= n.lineno and n.end_lineno <= 414]
    assert nodes[0].lineno == 342 and nodes[-1].end_lineno == 414
    return namespace, nodes


def original_arm(q, inputs, output):
    namespace, nodes = original_namespace(q)
    allowed = [Path(path).resolve(strict=True) for path in inputs['allowed_input_roots']]
    extra = {str(Path(row['path']).resolve()): row for row in inputs['exact_extra_input_refs']}

    def ref(path):
        path = Path(path).resolve(strict=True)
        return dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(), bytes=path.stat().st_size)

    def checked(value):
        assert set(value) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
        logical = Path(value['path']).resolve()
        exact_extra = str(logical) in extra and all(
            extra[str(logical)][key] == member for key, member in value.items())
        assert any(logical.is_relative_to(root) for root in allowed) or exact_extra
        path = logical if logical.is_file() else (
            verify_ref(value, Path(__file__).resolve().parents[1]).resolve(strict=True)
            if exact_extra else logical)
        assert path.is_file()
        actual = ref(path)
        assert actual['sha256'] == value['sha256']
        assert 'bytes' not in value or value['bytes'] == actual['bytes']
        return path

    def put(name, value):
        save(output/name, namespace['clean'](value))

    output.mkdir()
    env = {**namespace, 'provider': inputs['provider'], 'pc': inputs['pc'],
           'accounts': inputs['accounts'], 'cell_full': inputs['cell_full'],
           'arc': inputs['arc'], 'period_plan': inputs['period_plan'], 'WIN': inputs['window'],
           'ref': ref, 'checked': checked, 'read': lambda value: json.loads(checked(value).read_text('utf-8-sig')),
           'namespace': namespace, 'put': put}
    exec(compile(ast.Module(body=nodes, type_ignores=[]),
                 q['original_N_ref']['path']+'::main.try.342-414', 'exec'), env, env)


def main(path):
    from quant_research.continuity.models import period_fire_numbers, period_fire_numeric
    q = json.loads(path.read_bytes())
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'input-ref.json', reference(path))
    (root/'executed-Root-qualifier.py').write_bytes(Path(__file__).read_bytes())
    _, original_nodes = original_namespace(q)
    candidate = ast.parse(Path(period_fire_numbers.__file__).read_bytes())
    entry = next(n for n in candidate.body if isinstance(n, ast.FunctionDef) and n.name == 'read_saved_numbers')
    expected = [ast.dump(n, include_attributes=False) for n in original_nodes]
    actual = [ast.dump(n, include_attributes=False) for n in entry.body]
    matching = [i for i in range(len(actual)-len(expected)+1) if actual[i:i+len(expected)] == expected]
    assert len(matching) == 1, 'original saved numerical loop AST changed'
    save(root/'original-loop-AST-proof.json', dict(exact=True, statements=len(expected),
        original_ref=q['original_N_ref'], actual_entry_ref=reference(period_fire_numbers.__file__),
        financial_replays=0, scope='Original main.try lines342-414 only; transport separately verified'))
    inputs = read(q['frozen_numeric_inputs_ref'])
    results, seconds = {}, {}
    for arm in q.get('order', 'AB'):
        assert arm in ('A', 'B') and arm not in seconds
        output = root/arm
        tick = time.perf_counter()
        if arm == 'A':
            original_arm(q, inputs, output)
        else:
            request_ref = save(root/'B-request.json', dict(author='/root', financial_replays=0,
                frozen_numeric_inputs_ref=q['frozen_numeric_inputs_ref'], output_root=str(output)))
            stage = dict(module_ref=reference(period_fire_numbers.__file__), request_ref=request_ref,
                function_ref=dict(module=period_fire_numbers.__name__, function='read_saved_numbers',
                                  stage_version=period_fire_numbers.STAGE_VERSION))
            cell = dict(cell_id=q['item']+'-saved-numerical-loop', lane='bank_fire_cashflow',
                        cohort='cash_start_2024', stages=[stage])
            config = dict(purpose='engineering_fixture', parameters=dict(fixture_root=str(root)),
                dependencies=dict(numeric=dict(module_ref=reference(period_fire_numeric.__file__), function='account_numbers')),
                cells=[cell])
            save(root/'B-spec.json', config)
            ctx = StageContext(config, cell, stage)
            value = ctx.callable()(ctx, read(request_ref))
            assert value['logical_roles'] == inputs['expected_logical_roles']
            save(root/'B-stage-result.json', value)
        seconds[arm] = time.perf_counter()-tick
        results[arm] = {name: reference(output/name) for name in (
            'account-numbers.json', 'all-ten-table-read-index.json', 'raw-readback-refs.json')}
        save(root/(arm+'-clock.json'), dict(seconds=seconds[arm], output_refs=results[arm]))
    assert set(seconds) == {'A', 'B'}
    for name in results['A']:
        assert pinned(results['A'][name]).read_bytes() == pinned(results['B'][name]).read_bytes(), name
    historical = read(q['historical_numeric_result_ref'])
    for name, key in [('account-numbers.json','machine_numbers_ref'),
                      ('all-ten-table-read-index.json','all_table_read_index_ref'),
                      ('raw-readback-refs.json','raw_readback_refs_ref')]:
        assert json.dumps(read(results['B'][name]), sort_keys=True, ensure_ascii=False, allow_nan=False) == \
               json.dumps(read(historical[key]), sort_keys=True, ensure_ascii=False, allow_nan=False), key
    ratio = seconds['B']/seconds['A']
    result = dict(status='passed' if ratio <= 1.10 else 'timing_regression_requires_three_pairs',
        scope='Actual frozen saved numerical segment and Src entry only; outer N/M/PUBLIC chain unadmitted.',
        all_fields_and_all_three_payload_bytes_exact=True, historical_full_payloads_typed_exact=True,
        seconds=seconds, B_over_A=ratio, output_refs=results, item=q['item'],
        input_ref=reference(path), actual_entry_ref=reference(period_fire_numbers.__file__),
        financial_replays=0, production_writes=0, normal_samples_added=0)
    save(root/'result.json', result)
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, action='append', required=True)
    inputs = parser.parse_args().input
    assert len(inputs) == len(set(inputs))
    failed = 0
    for path in inputs:
        try:
            main(path)
        except Exception:
            failed += 1
            q = json.loads(path.read_bytes())
            root = fixture_output_root(q['output_root'])
            root.mkdir(parents=True, exist_ok=True)
            stop = dict(status='STOP', input_ref=reference(path), financial_replays=0,
                        production_writes=0, error=traceback.format_exc())
            save(root/'STOP.json', stop)
            print(json.dumps(stop, ensure_ascii=False), flush=True)
    raise SystemExit(1 if failed else 0)
