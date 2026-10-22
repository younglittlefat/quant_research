"""Saved PUBLIC arms; no financial replay or production write capability.

Called by the existing benchmark owner. Producer paths are canonical NAS test
paths; measurements and code snapshots have separate per-arm directories.
"""
from pathlib import Path
from datetime import datetime, timezone
import json
import sys
import time
import traceback


def run_arm(args):
    from benchmark_round13_stages import saved_public_arm, reference, read, save
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.models import period_aer
    output = nas_output(args.output)
    canonical = nas_output(args.canonical_root)
    assert canonical.parts[-3:] == ('combined-paired-canonical', args.case, 'PUBLIC')
    assert output.parent == canonical.parents[2] and not output.exists() and not canonical.exists()
    output.mkdir()
    canonical.parent.mkdir(parents=True, exist_ok=True)
    protocol_ref = reference(args.protocol)
    protocol = read(protocol_ref)
    assert protocol['src_PUBLIC_for_both_arms'] is True
    assert args.read_reuse_arm in ('A', 'B') and args.case in ('AER244-01', 'AER244-02')
    workspace = Path.cwd()
    snapshots = output/'executed-code'
    snapshots.mkdir()
    code = []
    for relative in ('src/quant_research/continuity/session.py',
                     'src/quant_research/continuity/delivery.py',
                     'src/quant_research/continuity/models/period_aer.py',
                     'src/quant_research/continuity/models/period_aer_binder.py',
                     'tools/benchmark_round13_stages.py',
                     'tools/benchmark_period_read_reuse.py'):
        path = workspace/relative
        if not path.exists():
            assert args.read_reuse_arm == 'A' and path.name == 'period_aer_binder.py'
            continue
        before = reference(path)
        target = snapshots/relative.replace('/', '__')
        target.write_bytes(path.read_bytes())
        assert reference(target)['sha256'] == before['sha256']
        code.append(dict(actual_ref=before, snapshot_ref=reference(target)))
    assert period_aer.STAGE_VERSION == (8 if args.read_reuse_arm == 'A' else 9)
    save(output/'arm-input.json', dict(protocol_ref=protocol_ref, arm=args.read_reuse_arm,
         item=args.case, canonical_root=str(canonical), source_snapshots=code,
         guard_receipt_ref=reference(args.guard_receipt), N_input_ref=reference(args.N_arm_result),
         producer_times_and_PID='Frozen original fixture metadata; real timing is separate',
         started_UTC=datetime.now(timezone.utc).isoformat()))
    tick = time.perf_counter()
    try:
        result = saved_public_arm(protocol, args.read_reuse_arm, canonical, args.case,
            reference(args.guard_receipt), args.current_profiles, reference(args.N_arm_result),
            structural_root=canonical)
        result.update(benchmark_ref=reference(workspace/'tools/benchmark_round13_stages.py'),
            driver_ref=reference(__file__), executed_source_snapshots=code,
            input_protocol_ref=protocol_ref,
            command_wall_seconds_including_preparation=time.perf_counter()-tick)
        for row in code:
            assert reference(row['actual_ref']['path']) == row['actual_ref'], 'Code changed during arm'
        save(output/'measurement.json', result)
        print(json.dumps(dict(status=result['status'], arm=args.read_reuse_arm, item=args.case,
            wall_seconds=result['wall_seconds'], CPU_seconds=result['CPU_seconds'],
            measurement_ref=reference(output/'measurement.json'))), flush=True)
    except BaseException:
        save(output/'failure.json', dict(traceback=traceback.format_exc(),
            preparation_and_failed_command_seconds=time.perf_counter()-tick,
            automatic_retry=False, production_writes=0, financial_replays=0))
        raise
