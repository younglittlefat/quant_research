"""Read-only execution and process-tree observations for the research entry."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import sys
from contextlib import contextmanager
import threading
import time


class ProcessMemory:
    """Read-only Windows monitor of this process and its actual descendants."""
    class Entry(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('usage', wintypes.DWORD), ('pid', wintypes.DWORD),
                    ('heap', ctypes.c_size_t), ('module', wintypes.DWORD), ('threads', wintypes.DWORD),
                    ('parent', wintypes.DWORD), ('priority', wintypes.LONG), ('flags', wintypes.DWORD),
                    ('name', wintypes.WCHAR*260)]
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)]+[(name, ctypes.c_size_t) for name in
            ('peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'pagefile', 'peak_pagefile')]

    def __init__(self):
        assert os.name == 'nt', 'this measured environment requires Windows native process counters'
        self.kernel, self.psapi = ctypes.windll.kernel32, ctypes.windll.psapi
        self.kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        self.kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        for name in ('Process32FirstW', 'Process32NextW'):
            getattr(self.kernel, name).argtypes = [wintypes.HANDLE, ctypes.POINTER(self.Entry)]
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(self.Counters), wintypes.DWORD]

    def read(self):
        snapshot = self.kernel.CreateToolhelp32Snapshot(2, 0)
        if snapshot == ctypes.c_void_p(-1).value:
            raise OSError('process snapshot failed')
        entry, parents = self.Entry(), {}
        entry.size = ctypes.sizeof(entry)
        try:
            found = self.kernel.Process32FirstW(snapshot, ctypes.byref(entry))
            while found:
                parents[entry.pid] = entry.parent
                found = self.kernel.Process32NextW(snapshot, ctypes.byref(entry))
        finally:
            self.kernel.CloseHandle(snapshot)
        owned = {os.getpid()}
        while True:
            extended = owned | {pid for pid, parent in parents.items() if parent in owned}
            if extended == owned:
                break
            owned = extended
        self.last_owned = owned
        total = 0
        for pid in owned:
            handle = self.kernel.OpenProcess(0x0400 | 0x0010, False, pid)
            if not handle:
                continue  # A child can exit between the snapshot and this read.
            try:
                counters = self.Counters()
                counters.cb = ctypes.sizeof(counters)
                if not self.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                    raise OSError('owned process memory read failed')
                total += counters.ws
            finally:
                self.kernel.CloseHandle(handle)
        return total, len(owned)-1



class Guard:
    def __init__(self, provider):
        self.allowed = {provider['entrypoint']['sha256'], *[r['sha256'] for r in provider['dependency_modules'].values()]}
        self.files, self.rejected = set(), []

    def check(self, filename):
        path = filename.replace('\\', '/').lower()
        if ('/tools/' in path and '/site-packages/' not in path) or (
                '/objects/sha256/' in path and Path(path).name not in self.allowed):
            self.rejected.append(path)
            raise AssertionError('undeclared legacy source execution')
        if not path.startswith('<'):
            self.files.add(filename)

    def __call__(self, event, args):
        if event == 'exec':
            self.check(args[0].co_filename)

    def install(self):
        # No preloaded legacy module can evade the execution audit hook.
        for module in tuple(sys.modules.values()):
            if getattr(module, '__file__', None): self.check(module.__file__)
        sys.addaudithook(self)



@contextmanager
def observe_process(*, output=None):
    monitor = ProcessMemory()
    finished = threading.Event()
    observations, errors = [monitor.read()[0]], []
    result = {'peak_process_tree_rss_bytes': observations[0], 'memory_samples': 1,
              'observation_errors': errors}
    started, cpu_started = time.perf_counter(), time.process_time()

    def sample():
        while not finished.is_set():
            try:
                observations.append(monitor.read()[0])
                result['peak_process_tree_rss_bytes'] = max(result['peak_process_tree_rss_bytes'], observations[-1])
                result['memory_samples'] = len(observations)
            except Exception as error:
                errors.append(str(error))
                return
            finished.wait(.2)

    worker = threading.Thread(target=sample, daemon=True)
    worker.start()
    try:
        yield result
        result['status'] = 'completed'
    except BaseException:
        import traceback
        result.update(status='failed', error=traceback.format_exc())
        raise
    finally:
        finished.set()
        worker.join()
        result.update(wall_seconds=time.perf_counter()-started,
                      parent_cpu_seconds=time.process_time()-cpu_started,
                      peak_process_tree_rss_bytes=max(observations, default=0),
                      memory_samples=len(observations), observation_errors=errors)
        if output is not None:
            from quant_research.adapters.storage import RunStore
            path = Path(output)
            RunStore(path.parent).freeze(path.name, result)
