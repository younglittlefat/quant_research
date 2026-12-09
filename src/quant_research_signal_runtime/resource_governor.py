"""Schedule stock formation within interactive workstation headroom."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
import os
import threading

import psutil
from threadpoolctl import threadpool_limits


GIB = 1 << 30
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")


@dataclass(frozen=True)
class HostResources:
    total_ram_bytes: int
    avail_ram_bytes: int
    logical_cpus: int
    memory_load_pct: float
    cpu_busy_pct: float


def sample_host():
    try:
        ram = psutil.virtual_memory()
        return HostResources(ram.total, ram.available, os.cpu_count(), ram.percent, psutil.cpu_percent(.05))
    except (OSError, psutil.Error):
        return None


def decide_workers(host, count, bytes_per_worker):
    try:
        limit = int(os.environ.get("QR_BACKTEST_MAX_WORKERS", "4"))
    except ValueError:
        limit = 4
    workers, reason, reserve = 1, "telemetry_unavailable_fallback_single", 0
    if (host and host.logical_cpus and host.logical_cpus > 0 and host.total_ram_bytes > 0
            and 0 <= host.avail_ram_bytes <= host.total_ram_bytes
            and host.cpu_busy_pct is not None and 0 <= host.cpu_busy_pct <= 100
            and 0 <= host.memory_load_pct <= 100):
        reserve = max(host.total_ram_bytes // 4, min(8 * GIB, host.total_ram_bytes // 2))
        usable = max(0, host.avail_ram_bytes - reserve)
        if host.memory_load_pct >= 85:
            reason = "high_memory_load"
        elif host.cpu_busy_pct >= 75:
            reason = "high_cpu_busy"
        elif bytes_per_worker <= 0 or usable < bytes_per_worker:
            reason = "ram_reserve_clamped"
        else:
            workers = min(max(1, count), max(1, min(limit, 8)), max(1, host.logical_cpus // 4),
                          1 + usable // bytes_per_worker)
            reason = "within_headroom"
            if host.cpu_busy_pct >= 60:
                workers = min(workers, 2)
                reason = "cpu_busy_throttled"
    return dict(workers=workers, reason=reason, reserve_ram_bytes=reserve, host=asdict(host) if host else None)


def background_worker():
    for key in THREAD_VARS:
        os.environ[key] = "1"
    threadpool_limits(limits=1)
    import pyarrow
    pyarrow.set_cpu_count(1)
    if os.name == "nt":
        psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)


def dispatch_limit(root, stage, remaining, bytes_per_worker, ceiling):
    decision = decide_workers(sample_host(), min(remaining, ceiling), bytes_per_worker)
    with (root / "worker-dispatch.jsonl").open("a", encoding="utf8") as stream:
        print(json.dumps(dict(stage=stage, **decision)), file=stream)
    return decision["workers"]


@contextmanager
def governed_batch(root, stage, count, bytes_per_worker):
    decision = decide_workers(sample_host(), min(count, 4), bytes_per_worker)
    done = threading.Event()
    parent = psutil.Process()
    peak = 0
    peak_cpu = None
    minimum_free = None
    def sample():
        nonlocal peak, peak_cpu, minimum_free
        while True:
            rss = 0
            for process in [parent, *parent.children(recursive=True)]:
                try:
                    rss += process.memory_info().rss
                except (OSError, psutil.Error):
                    continue
            peak = max(peak, rss)
            host = sample_host()
            if host is not None:
                peak_cpu = host.cpu_busy_pct if peak_cpu is None else max(peak_cpu, host.cpu_busy_pct)
                minimum_free = host.avail_ram_bytes if minimum_free is None else min(minimum_free, host.avail_ram_bytes)
            if done.wait(.5):
                break
    thread = threading.Thread(target=sample, daemon=True)
    import pyarrow
    priority = parent.nice()
    cpu_count = pyarrow.cpu_count()
    old_env = {key: os.environ.get(key) for key in THREAD_VARS}
    thread.start()
    try:
        with threadpool_limits(limits=1):
            if os.name == "nt":
                parent.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
            pyarrow.set_cpu_count(1)
            for key in THREAD_VARS:
                os.environ[key] = "1"
            yield decision["workers"]
    finally:
        done.set()
        thread.join()
        for key, old in old_env.items():
            if old is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = old
        if os.name == "nt":
            parent.nice(priority)
        pyarrow.set_cpu_count(cpu_count)
        with (root / "resource-decisions.jsonl").open("a", encoding="utf8") as stream:
            print(json.dumps(dict(stage=stage, peak_tree_rss_bytes=peak, max_cpu_busy_pct=peak_cpu,
                                  min_available_ram_bytes=minimum_free, **decision)), file=stream)
