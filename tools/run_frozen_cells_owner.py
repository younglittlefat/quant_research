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
            from quant_research.continuity.cell_spec import pinned
            preparation = run_cells(incoming['preparation_spec_ref'], root/'preparation-pipeline')
            if len(preparation['stage_records']) != 1:
                raise ValueError('Exactly one saved-stage preparation required')
            prepared = json.loads(pinned(preparation['stage_records'][0]['result_ref']).read_bytes())
            if prepared['status'] != 'prepared_original_saved_stage_spec' or prepared['actual_owner_PID'] != os.getpid():
                raise ValueError('Wrong prepared owner or stage')
            print(json.dumps({'Root_owner_PID': os.getpid(), 'prepared_spec_ref': prepared['spec_ref'],
                              'waiting_for_Root_prepared_spec_read': True, 'financial_calls': 0}), flush=True)
            incoming = json.loads(input())
            if incoming != {'spec_ref': prepared['spec_ref']}:
                raise ValueError('Root must read and return the exact prepared spec')
            write_json(root/'Root-prepared-stage-input.json', incoming)
        if set(incoming) != {'spec_ref'}:
            raise ValueError('Only a frozen spec or preparation reference is accepted')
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
