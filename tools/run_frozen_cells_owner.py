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
        if set(incoming) != {'spec_ref'}:
            raise ValueError('Only a frozen spec reference is accepted')
        write_json(root/'Root-input.json', incoming)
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
