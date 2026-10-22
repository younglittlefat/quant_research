"""One Root owner freezes and executes one existing src saved N or PUBLIC stage.

No replay, implicit recovery, new gate key, automatic retry or next-cell loop.
PUBLIC retains its real stdin context-read/signature barrier in this owner.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Strict reference to Root dispatch JSON')
    args = parser.parse_args()
    if args.input is None:
        print('DEFAULT STOP: no saved N, PUBLIC, funds, recovery or next cell')
        return
    from quant_research.adapters.storage import write_json
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity.cell_pipeline import reference, run_cells
    from quant_research.continuity.cell_spec import load_spec, nas_output, pinned
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext

    def read(ref):
        return json.loads(pinned(ref).read_bytes())
    authority_ref = json.loads(args.input.read_bytes())
    authority = read(authority_ref)
    assert authority['schema'] == 'Root_Round13_one_saved_tail_dispatch_v1'
    assert authority['author'] == '/root' and authority['phase'] in ('N', 'PUBLIC')
    assert authority['funding_authorized'] is authority['automatic_retry'] is False
    assert authority['one_existing_saved_stage_authorized'] is True
    source_ref = reference(model.__file__)
    assert __debug__ and sys.flags.dont_write_bytecode and not sys.flags.optimize
    workspace = Path(model.__file__).resolve().parents[4]
    assert Path.cwd().resolve() == workspace and Path(os.environ['PYTHONPATH']).resolve() == workspace/'src'
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in
        ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    config = deepcopy(load_spec(authority['validated_context_spec_ref']))
    assert len(config['cells']) == len(config['cells'][0]['stages']) == 1
    cell = config['cells'][0]
    stage = cell['stages'][0]
    assert stage['name'] == authority['phase'] and stage['module_ref'] == source_ref
    config['purpose'] = 'research'
    parameters = config['parameters']
    assert not parameters.get('saved_output_identity_ref') and not parameters.get('saved_output_identity_refs')
    parameters['technical_continuation_ref'] = authority['technical_continuation_ref']
    parameters['working_root'] = str(nas_output(authority['working_root']))
    parameters['gate_root'] = str(nas_output(authority['gate_root']))
    parameters['owner_command_marker'] = 'tools/run_round13_saved_tail.py'
    ctx = StageContext(config, cell, stage)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(authority['guard_receipt_ref'])
    guard.no_financial_process()
    profile = read(authority['performance_profile_ref'])
    assert profile['reader_ref'] == source_ref and profile['entry_version'] == source_ref['sha256']
    assert Path(profile['gate_root']).resolve() == Path(parameters['gate_root']).resolve()
    decision = PerformanceGate(profile['gate_root']).check(
        profile['lane'], profile['comparable_key'], profile['entry_version'])
    assert decision['allowed'] is True and decision['pending_count'] == 0, (
        'Original performance STOP/recover must finish before saved dispatch', decision)
    output = nas_output(authority['owner_output_root'])
    assert not output.exists()
    output.mkdir()
    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)
    save('Root-input.json', dict(authority_ref=authority_ref, actual_owner_PID=os.getpid(),
        source_ref=source_ref, guard_receipt_ref=authority['guard_receipt_ref']))
    preparation = deepcopy(authority['preparation_request'])
    assert preparation['phase'] == authority['phase']
    preparation.update(author='/root', actual_owner_PID=os.getpid(), funding_authorized=False,
        automatic_retry=False, guard_receipt_ref=authority['guard_receipt_ref'],
        performance_profile_ref=authority['performance_profile_ref'], output_root=str(output/'prepared'))
    tick, cpu = time.perf_counter(), time.process_time()
    prepared = model.prepare_saved_spec(ctx, preparation)
    save('preparation-clock.json', dict(wall_seconds=time.perf_counter()-tick,
        CPU_seconds=time.process_time()-cpu, scope='Actual same-owner saved-spec preparation only'))
    save('preparation-result.json', prepared)
    guard.no_financial_process()
    result = run_cells(prepared['spec_ref'], output/'pipeline')
    save('result.json', result)
    print(json.dumps(reference(output/'result.json')), flush=True)


if __name__ == '__main__':
    main()
