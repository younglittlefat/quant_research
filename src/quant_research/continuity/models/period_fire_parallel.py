"""Independent FIRE per-cell numerical-read process pool.

Numbers are produced by the original, spec-pinned stage. This module neither
opens a CentralStore nor writes financial/central records. Each job's original
numeric request owns a different NAS output directory.
"""
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
import multiprocessing
import time

STAGE_VERSION = 1


def execute_saved_numbers(job):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.stage_context import StageContext
    def identity():
        return dict(financial=runner.code_identity(), runtime=runtime_identity(),
                    environment=environment_identity())
    assert identity() == job['attestation'], 'N worker code/environment changed'
    ctx = StageContext(job['spec'], job['cell'], job['stage'])
    assert ctx.stage_ref == ctx.ref('numbers')
    assert ctx.stage['function_ref']['function'] == 'read_saved_numbers'
    tick = time.perf_counter()
    result = ctx.callable()(ctx, job['request'])
    elapsed = time.perf_counter() - tick
    assert identity() == job['attestation'], 'N worker code/environment changed'
    return dict(numbers=result, numeric_wall_seconds=elapsed)


def iter_saved_numbers(jobs, *, max_workers, resource):
    """Yield original input indices and isolated results/errors; never retry.

    The parent alone classifies errors and downshifts, once per failed cell.
    A broken pool is drained and replaced only for still-unsubmitted cells.
    The parent freezes requests before calling this generator and retains all
    central reads and output assembly. Running jobs drain before resizing;
    resource pressure only limits new submissions, never kills a worker.
    """
    assert 1 <= max_workers <= 2
    pending, index = {}, 0
    executor, executor_limit, broken = None, 0, False
    context = multiprocessing.get_context('spawn')
    try:
        while index < len(jobs) or pending:
            cap = min(max_workers, resource.decision(len(pending))['cap'])
            if not pending and (broken or cap != executor_limit):
                if executor is not None:
                    executor.shutdown(wait=True)
                    executor, executor_limit, broken = None, 0, False
                    cap = min(max_workers, resource.decision(0)['cap'])
                if cap:
                    executor = ProcessPoolExecutor(max_workers=cap, mp_context=context)
                    executor_limit = cap
            if (index < len(jobs) and not broken and executor is not None
                    and len(pending) < min(cap, executor_limit)):
                current = index
                index += 1
                try:
                    future = executor.submit(execute_saved_numbers, jobs[current])
                    pending[future] = current
                    resource.dispatched()
                except Exception as error:
                    broken = broken or isinstance(error, BrokenProcessPool)
                    yield current, None, error
                continue
            if pending:
                done, _ = wait(pending, timeout=5, return_when=FIRST_COMPLETED)
                for future in done:
                    current = pending.pop(future)
                    try:
                        value = future.result()
                    except Exception as error:
                        broken = broken or isinstance(error, BrokenProcessPool)
                        yield current, None, error
                    else:
                        yield current, value, None
            elif index < len(jobs):
                resource.wait_for_capacity()
    finally:
        if executor is not None:
            executor.shutdown(wait=True)


def phase_resource(ctx, parent, output):
    """Keep N's measured peak separate from already-finished M workers.

    This changes only the resource estimate for new N dispatches. All physical
    memory, CPU, hysteresis and error/downshift rules remain the original
    ResourcePolicy; its persistent tier is shared with the parent. Historical
    M-worker peaks in the same sampler must not masquerade as N measurements.
    Unparseable birth times remain conservative rather than being discarded.
    """
    from datetime import datetime, timezone
    from pathlib import Path
    import re
    module = ctx.module('resource_control')
    peak = ctx.parameters['N_worker_peak_bytes']
    assert type(peak) is int and peak > 0
    started = datetime.now(timezone.utc)

    def sample(path, now):
        value = dict(module._latest_sample(path, now))
        rows = []
        for row in value.get('process_peaks', []):
            if row.get('role') == 'owner':
                rows.append(row)
                continue
            try:
                literal = row['birth_utc'].replace('Z', '+00:00')
                literal = re.sub(r'(\.\d{6})\d+(?=[+-]\d{2}:\d{2}$)', r'\1', literal)
                born = datetime.fromisoformat(literal)
                if born < started:
                    continue
            except (KeyError, TypeError, ValueError, AttributeError):
                pass
            rows.append(row)
        value['process_peaks'] = rows
        return value

    return module.ResourcePolicy(min(2, parent.target), peak, parent.sample_path,
        Path(output)/'N-resource-dispatch-events.jsonl', sample_reader=sample,
        tier_state_path=parent.tier_state_path, phase='N')
