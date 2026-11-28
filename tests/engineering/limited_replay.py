"""Launch an engineering replay inside a Windows memory limit."""
from __future__ import annotations

import argparse
import ctypes
from decimal import Decimal
import json
from pathlib import Path
import runpy
import subprocess
import sys


class InsufficientMemory(RuntimeError):
    """The available physical memory failed the launch condition."""


def _job_cpu(guard):
    if guard.status != 'applied':
        return None
    from ctypes import wintypes

    class Accounting(ctypes.Structure):
        _fields_ = [(name, ctypes.c_int64) for name in ('user', 'kernel', 'period_user', 'period_kernel')] + [
            (name, wintypes.DWORD) for name in ('page_faults', 'processes', 'active_processes', 'terminated_on_limit')]

    accounting = Accounting()
    if not guard._kernel.QueryInformationJobObject(guard._job, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None):
        return None
    return {'user_seconds': accounting.user / 10**7, 'kernel_seconds': accounting.kernel / 10**7,
            'processes': accounting.processes, 'active_at_readback': accounting.active_processes}


def run_limited(script, script_args, *, limit_bytes: int, minimum_available_bytes: int, receipt_path) -> int:
    """Wait for the replay and write its job peak and sampled system memory."""
    from quant_research.adapters.placement import MemoryGuard
    from quant_research.continuity.resource_control import _physical_memory

    if limit_bytes <= 0 or minimum_available_bytes < 0:
        raise ValueError("memory limit must be positive and available-memory minimum must be nonnegative")
    _, initial = _physical_memory()
    if initial < minimum_available_bytes:
        raise InsufficientMemory(f"available physical memory is {initial} bytes, required {minimum_available_bytes} bytes")
    destination = Path(receipt_path)
    if destination.exists():
        raise FileExistsError(destination)
    target = Path(script).resolve(strict=True)
    guard = MemoryGuard(limit_bytes)
    minimum = initial
    samples = 1
    exit_code = None
    try:
        with subprocess.Popen([sys.executable, "-B", __file__, "--_guarded-worker", str(target), *script_args],
                              stdin=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW) as child:
            try:
                # The worker blocks before loading target code or its numerical stack.
                guard.add(child.pid)
                if guard.status != "applied":
                    raise RuntimeError(f"memory guard unavailable: {guard.record()}")
                child.stdin.write(b"\n")
                child.stdin.close()
                while True:
                    try:
                        exit_code = child.wait(timeout=1)
                        break
                    except subprocess.TimeoutExpired:
                        _, available = _physical_memory()
                        minimum = min(minimum, available)
                        samples += 1
            except BaseException:
                if child.poll() is None:
                    child.terminate()
                raise
    finally:
        cpu = _job_cpu(guard)
        guard.close()
        _, final = _physical_memory()
        memory = {**guard.record(), "exit_code": exit_code, "physical_available_before_bytes": initial,
                  "physical_available_after_bytes": final, "physical_available_min_sampled_bytes": min(minimum, final),
                  "physical_available_sample_count": samples + 1, "sample_interval_seconds": 1, "job_cpu": cpu}
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as output:
            json.dump(memory, output, indent=2)
            output.write("\n")
    return exit_code


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--_guarded-worker":
        if not sys.stdin.readline():
            raise RuntimeError("replay worker was not admitted to the memory guard")
        sys.argv = sys.argv[2:]
        sys.path.insert(0, str(Path(sys.argv[0]).parent))
        runpy.run_path(sys.argv[0], run_name="__main__")
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--memory-limit-gib", required=True, type=Decimal)
    parser.add_argument("--minimum-available-gib", default=0, type=Decimal)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("script", type=Path)
    parser.add_argument("script_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    script_args = args.script_args[1:] if args.script_args[:1] == ["--"] else args.script_args
    try:
        status = run_limited(args.script, script_args, limit_bytes=int(args.memory_limit_gib * 1024**3),
                             minimum_available_bytes=int(args.minimum_available_gib * 1024**3),
                             receipt_path=args.receipt)
    except InsufficientMemory as exc:
        parser.exit(2, f"{exc}\n")
    raise SystemExit(status)


if __name__ == "__main__":
    main()
