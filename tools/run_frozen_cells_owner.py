"""One Root process waits for a pinned spec, then uses the fixed cells pipeline.

The caller observes this actual PID before freezing legacy requests. No spec,
financial authority, process exception, retry or stage success is synthesized.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import os
import sys
import time
import traceback


def check_saved_profile(phase, profile):
    if phase == 'PUBLIC' and set(profile) != {
            'schema', 'lane', 'stage', 'comparable_key', 'entry_version',
            'max_inflight', 'parallel_pilot', 'baseline_ref', 'reader_ref',
            'Source_version', 'code_identity', 'runtime_identity',
            'environment_identity', 'gate_root', 'acceptance_ref'}:
        raise ValueError('PUBLIC profile must match its original strict schema')


def check_saved_preparation(spec, owner, *, read_request):
    """Reject mislabeled saved-stage inputs before any provider or Central read."""
    for cell in spec['cells']:
        for stage in cell['stages']:
            if stage.get('function_ref', {}).get('function') != 'prepare_saved_spec':
                continue
            request = read_request(stage['request_ref'])
            if (len(spec['cells']) != 1 or len(cell['stages']) != 1 or
                    request.get('phase') not in ('N', 'PUBLIC') or
                    stage['name'] != request['phase'] or
                    request.get('actual_owner_PID') != owner or
                    request.get('funding_authorized') is not False or
                    request.get('automatic_retry') is not False or
                    stage['accepted_status'] != 'prepared_original_saved_stage_spec'):
                raise ValueError('Saved preparation phase, owner or authority mismatch')
            check_saved_profile(request['phase'], read_request(request['performance_profile_ref']))


def check_prepared_owner(prepared, owner, *, read_spec, read_request):
    if prepared['status'] == 'prepared_original_saved_stage_spec':
        if prepared['actual_owner_PID'] != owner:
            raise ValueError('Wrong prepared owner or stage')
        return
    # Existing src prepare_spec returns this distinct M-preparation shape.
    # Accepting its spec grants no funds: the unchanged M still stops for a
    # separately read fresh context and a separate Root money signature.
    if (prepared['status'] != 'passed' or
            prepared.get('migrated_scope') != 'spec preparation only' or
            prepared.get('funds_authorized') is not False):
        raise ValueError('Wrong prepared owner or stage')
    spec = read_spec(prepared['spec_ref'])
    if len(spec['cells']) != 1 or len(spec['cells'][0]['stages']) != 1:
        raise ValueError('One prepared M required')
    stage = spec['cells'][0]['stages'][0]
    request = read_request(stage['request_ref'])
    if spec['schema'] == 'research_cell_batch_v2':
        function = stage.get('function_ref', {})
        if (function.get('module') != 'quant_research.continuity.models.period_aer' or
                function.get('function') != 'run_m' or stage.get('call_style') != 'context'):
            raise ValueError('Prepared src M must use the admitted AER stage')
        entry_ref = stage['module_ref']
    else:
        entry_ref = stage['entrypoint_ref']
    if (stage['name'] != 'M' or request['actual_owner_PID'] != owner or
            request['helper_ref'] != entry_ref or
            request['schema'] != 'Root_AER_original_one_M_read_only_bootstrap_v1' or
            any(request[key] is not False for key in
                ('financial_calls_authorized', 'N_PUBLIC_authorized', 'automatic_retry'))):
        raise ValueError('Prepared M cannot supply financial authority or another owner')


def main():
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.cell_pipeline import run_cells
    from quant_research.continuity.cell_spec import nas_output
    root = nas_output(sys.argv[1])
    if root.exists():
        raise ValueError('Exclusive Root owner directory required')
    root.mkdir(parents=True)
    started, tick = datetime.now(timezone.utc).isoformat(), time.perf_counter()
    print(json.dumps({'Root_owner_PID': os.getpid(), 'executable': sys.executable,
                      'waiting_for_frozen_spec': True, 'financial_calls': 0}), flush=True)
    try:
        incoming = json.loads(input())
        write_json(root/'Root-input.json', incoming)
        if set(incoming) == {'preparation_spec_ref'}:
            # Preparation runs in this same PID. No extra Python process runs
            # beside a guarded owner, and preparation never dispatches a stage.
            from quant_research.continuity.cell_spec import pinned, load_spec
            check_saved_preparation(json.loads(pinned(incoming['preparation_spec_ref']).read_bytes()),
                os.getpid(), read_request=lambda ref: json.loads(pinned(ref).read_bytes()))
            preparation = run_cells(incoming['preparation_spec_ref'], root/'preparation-pipeline')
            if len(preparation['stage_records']) != 1:
                raise ValueError('Exactly one saved-stage preparation required')
            prepared = json.loads(pinned(preparation['stage_records'][0]['result_ref']).read_bytes())
            check_prepared_owner(prepared, os.getpid(), read_spec=load_spec,
                read_request=lambda ref: json.loads(pinned(ref).read_bytes()))
            print(json.dumps({'Root_owner_PID': os.getpid(), 'prepared_spec_ref': prepared['spec_ref'],
                              'waiting_for_Root_prepared_spec_read': True, 'financial_calls': 0}), flush=True)
            incoming = json.loads(input())
            if incoming != {'spec_ref': prepared['spec_ref']}:
                raise ValueError('Root must read and return the exact prepared spec')
            write_json(root/'Root-prepared-stage-input.json', incoming)
        if set(incoming) != {'spec_ref'}:
            raise ValueError('Only a frozen spec or preparation reference is accepted')
        from quant_research.continuity.cell_spec import load_spec
        description = load_spec(incoming['spec_ref'])
        if description['purpose'] == 'engineering_fixture':
            # Provider scopes restore Python modules, while Arrow's native
            # extension registry persists. Reuse the already validated fixture
            # initialization before entering any such scope.
            from round13_fixture_storage import prepare_parquet_runtime
            prepare_parquet_runtime()
        result = run_cells(incoming['spec_ref'], root/'pipeline')
        write_json(root/'result.json', result)
        print(json.dumps({'status': result['status'], 'stage_count': len(result['stage_records']),
                          'research_coverage_credit': False}), flush=True)
    except BaseException:
        write_json(root/'failure.json', {'traceback': traceback.format_exc(), 'automatic_retry': False})
        raise
    finally:
        write_json(root/'clock.json', {'started_UTC': started, 'finished_UTC': datetime.now(timezone.utc).isoformat(),
            'wall_seconds': time.perf_counter()-tick, 'human_seconds': None,
            'includes_Root_wait': True, 'Root_owner_PID': os.getpid()})


if __name__ == '__main__':
    main()
