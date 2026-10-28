"""Pool scheduling failures must not replay submitted saved-N jobs."""
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
from unittest.mock import patch

from quant_research.continuity.models import period_fire_parallel as pool


class Resource:
    def __init__(self, initially_paused=False):
        self.cap = 0 if initially_paused else 2
        self.waits = 0
        self.dispatched_count = 0
        self.max_pending = 0

    def decision(self, pending):
        self.max_pending = max(self.max_pending, pending)
        return {"cap": self.cap}

    def wait_for_capacity(self):
        self.waits += 1
        self.cap = 2

    def dispatched(self):
        self.dispatched_count += 1


def exercise(*, failures=None, initially_paused=False, fail_submit=False):
    attempts, executors = [], []
    failures = failures or {}
    resource = Resource(initially_paused)

    class Executor:
        def __init__(self, *, max_workers, mp_context):
            self.capacity = max_workers
            self.closed = False
            executors.append(self)

        def submit(self, function, job):
            assert not self.closed
            attempts.append(job)
            error = failures.get(job)
            if error is not None and fail_submit:
                raise error
            result = Future()
            if error is not None:
                result.set_exception(error)
            else:
                result.set_result({"numbers": job})
            return result

        def shutdown(self, *, wait):
            assert wait is True  # Never terminate already-running reads.
            self.closed = True

    rows = []
    with patch.object(pool, "ProcessPoolExecutor", Executor):
        for index, value, error in pool.iter_saved_numbers(
                list(range(5)), max_workers=2, resource=resource):
            rows.append((index, value, error))
            # The owning parent, not the generator, classifies and downshifts.
            if isinstance(error, BrokenProcessPool):
                resource.cap = 1
    assert all(executor.closed for executor in executors)
    assert attempts == list(range(5)), "A submitted or failed cell was retried"
    assert len(rows) == 5 and {row[0] for row in rows} == set(range(5))
    assert resource.max_pending <= 2
    return rows, resource, executors


def test_pressure_pauses_dispatch_until_capacity_recovers():
    rows, resource, _ = exercise(initially_paused=True)
    assert resource.waits == 1
    assert resource.dispatched_count == 5
    assert all(error is None for _, _, error in rows)


def test_one_invalid_cell_does_not_abort_or_replay_other_cells():
    failure = ValueError("saved account has an invalid table")
    rows, _, _ = exercise(failures={1: failure})
    assert [(i, error) for i, _, error in rows if error] == [(1, failure)]
    assert {i for i, value, error in rows if error is None and value == {"numbers": i}} == {0, 2, 3, 4}


def test_broken_worker_is_retained_and_only_unsubmitted_jobs_continue():
    failure = BrokenProcessPool("saved N worker disappeared")
    rows, _, executors = exercise(failures={1: failure})
    assert [(i, error) for i, _, error in rows if error] == [(1, failure)]
    assert len(executors) == 2
    assert [e.capacity for e in executors] == [2, 1]


def test_submit_failure_is_not_silently_retried():
    failure = BrokenProcessPool("pool broke before submit returned")
    rows, resource, executors = exercise(failures={1: failure}, fail_submit=True)
    assert [(i, error) for i, _, error in rows if error] == [(1, failure)]
    assert resource.dispatched_count == 4
    assert [e.capacity for e in executors] == [2, 1]


def test_N_phase_ignores_finished_M_peaks_but_keeps_current_N_and_downshift():
    from datetime import datetime, timezone
    from types import SimpleNamespace
    from quant_research.continuity.resource_control import ResourcePolicy
    gib = 1024 ** 3
    rows = [
        dict(role='python_worker', birth_utc='2020-01-01T00:00:00+00:00',
             peak_working_set_bytes=4*gib),  # old M must not reduce N capacity
        dict(role='python_worker', birth_utc='2099-01-01T00:00:00.1234567+00:00',
             peak_working_set_bytes=int(0.8*gib)),
    ]
    def construct(target, peak, path, events, **kwargs):
        return ResourcePolicy(target, peak, path, events,
            memory=lambda: (32*gib, 10*gib), logical_processors=28, **kwargs)
    control = SimpleNamespace(
        _latest_sample=lambda path, now: dict(external_cpu_mean_cores=2, process_peaks=rows),
        ResourcePolicy=construct)
    ctx = SimpleNamespace(parameters=dict(N_worker_peak_bytes=int(0.615*gib)),
                          module=lambda name: control)
    parent = SimpleNamespace(target=3, sample_path='unused',
                             tier_state_path=None)
    with patch.object(ResourcePolicy, '_event', lambda *a, **k: None):
        resource = pool.phase_resource(ctx, parent, 'unused')
        assert resource.decision(0)['cap'] == 2
        assert resource.peak == int(0.8*gib)
        parent.target = 1
        reduced = pool.phase_resource(ctx, parent, 'unused')
        assert reduced.decision(0)['cap'] == 1
        rows.append(dict(role='python_worker', birth_utc='unknown',
                         peak_working_set_bytes=4*gib))
        conservative = pool.phase_resource(ctx, parent, 'unused')
        assert conservative.decision(0)['cap'] == 0
        assert conservative.peak == 4*gib