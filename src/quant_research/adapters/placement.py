"""EP-1: run research computation on the machine's performance cores without power throttling.

On hybrid CPUs Windows may schedule a background process on efficiency cores and throttle it
(EcoQoS). The same FSTA account measured 32.9 s on a performance core and 55.6 s on an
efficiency core, so every computing entry places its own process before work starts and the
placement is recorded with the measurement. Results never depend on placement.
"""
import ctypes
import os
import sys
from ctypes import wintypes

_STATE = {}


def _cpu_sets(*, cores=False):
    """(logical processor, efficiency class[, core index]) for processor group 0 via GetSystemCpuSetInformation."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    needed = wintypes.ULONG(0)
    kernel.GetSystemCpuSetInformation(None, 0, ctypes.byref(needed), None, 0)
    buffer = (ctypes.c_ubyte * needed.value)()
    if not kernel.GetSystemCpuSetInformation(buffer, needed, ctypes.byref(needed), None, 0):
        raise OSError(ctypes.get_last_error(), 'GetSystemCpuSetInformation failed')
    raw, offset, rows = bytes(buffer), 0, []
    while offset < needed.value:
        size = int.from_bytes(raw[offset:offset+4], 'little')
        # SYSTEM_CPU_SET_INFORMATION: Size, Type, Id, Group(2), LogicalProcessorIndex, CoreIndex,
        # LastLevelCacheIndex, NumaNodeIndex, EfficiencyClass, ...
        group = int.from_bytes(raw[offset+12:offset+14], 'little')
        rows.append((group, raw[offset+14], raw[offset+18], raw[offset+15]))
        offset += size
    groups = {row[0] for row in rows}
    if groups != {0}:
        raise OSError(0, f'multiple processor groups {sorted(groups)} are not supported')
    return [(cpu, efficiency, core) if cores else (cpu, efficiency) for _, cpu, efficiency, core in rows]


class _PowerThrottling(ctypes.Structure):
    _fields_ = [('Version', wintypes.ULONG), ('ControlMask', wintypes.ULONG), ('StateMask', wintypes.ULONG)]


def apply(*, environ=os.environ):
    """Pin this process to the highest efficiency class and opt out of execution-speed throttling.

    Idempotent per process. Returns the record that callers store with their measurement:
    status is applied, homogeneous (nothing to pin), disabled (QR_PLACEMENT=off), unsupported
    (not Windows) or failed (the error is kept; work continues unplaced and is so recorded)."""
    if _STATE.get('pid') == os.getpid():
        return dict(_STATE['record'])
    record = {'schema': 'execution_placement_v1', 'pid': os.getpid(), 'policy': 'highest_efficiency_class'}
    if environ.get('QR_PLACEMENT', '').lower() == 'off':
        record['status'] = 'disabled'
    elif sys.platform != 'win32':
        record['status'] = 'unsupported'
    else:
        try:
            kernel = ctypes.WinDLL('kernel32', use_last_error=True)
            kernel.GetCurrentProcess.restype = wintypes.HANDLE
            handle = kernel.GetCurrentProcess()
            cpus = _cpu_sets()
            best = max(efficiency for _, efficiency in cpus)
            chosen = sorted(cpu for cpu, efficiency in cpus if efficiency == best)
            process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
            kernel.GetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t),
                                                      ctypes.POINTER(ctypes.c_size_t)]
            if not kernel.GetProcessAffinityMask(handle, ctypes.byref(process_mask), ctypes.byref(system_mask)):
                raise OSError(ctypes.get_last_error(), 'GetProcessAffinityMask failed')
            mask = sum(1 << cpu for cpu in chosen) & process_mask.value
            record.update(efficiency_classes=sorted({e for _, e in cpus}), previous_mask=hex(process_mask.value),
                          cpus=[cpu for cpu in chosen if mask >> cpu & 1])
            if len({e for _, e in cpus}) == 1:
                record['status'] = 'homogeneous'
            else:
                if not mask:
                    raise OSError(0, 'inherited affinity excludes every performance core')
                kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
                if not kernel.SetProcessAffinityMask(handle, mask):
                    raise OSError(ctypes.get_last_error(), 'SetProcessAffinityMask failed')
                record.update(status='applied', affinity_mask=hex(mask))
            # PROCESS_POWER_THROTTLING_EXECUTION_SPEED in ControlMask with a clear StateMask: never EcoQoS.
            state = _PowerThrottling(1, 1, 0)
            kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
            record['eco_qos_disabled'] = bool(kernel.SetProcessInformation(handle, 4, ctypes.byref(state),
                                                                           ctypes.sizeof(state)))
        except OSError as error:
            record.update(status='failed', error=str(error))
    _STATE.update(pid=os.getpid(), record=record)
    return dict(record)


def performance_cores():
    """Physical cores of the highest efficiency class, the EP-5 cap on computing processes.

    Hyper-threaded siblings share a core: the EP phase 2 probe measured one trend account at about
    3 s alone and about 6 s with nine processes on eight such cores (record section 8.3)."""
    if sys.platform != 'win32':
        return os.cpu_count() or 1
    rows = _cpu_sets(cores=True)
    best = max(efficiency for _, efficiency, _ in rows)
    return len({core for _, efficiency, core in rows if efficiency == best})


class _MemoryCounters(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('faults', wintypes.DWORD)]+[(name, ctypes.c_size_t) for name in
        ('peak_ws', 'ws', 'peak_paged', 'paged', 'peak_nonpaged', 'nonpaged', 'commit', 'peak_commit')]


def process_memory(pid):
    """Working set and committed private memory of one process, now and at its peak, in bytes (Windows), else None."""
    if sys.platform != 'win32':
        return None
    kernel, psapi = ctypes.WinDLL('kernel32', use_last_error=True), ctypes.WinDLL('psapi', use_last_error=True)
    kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    handle = kernel.OpenProcess(0x1000 | 0x0010, False, pid)  # QUERY_LIMITED_INFORMATION | VM_READ
    if not handle:
        return None
    try:
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return {'working_set': counters.ws, 'commit': counters.commit,
                'peak_working_set': counters.peak_ws, 'peak_commit': counters.peak_commit}
    finally:
        kernel.CloseHandle(handle)


class _BasicLimits(ctypes.Structure):
    _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]


class _IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in ('ReadOperationCount', 'WriteOperationCount', 'OtherOperationCount',
                                                       'ReadTransferCount', 'WriteTransferCount', 'OtherTransferCount')]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [('BasicLimitInformation', _BasicLimits), ('IoInfo', _IoCounters), ('ProcessMemoryLimit', ctypes.c_size_t),
                ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t),
                ('PeakJobMemoryUsed', ctypes.c_size_t)]


class MemoryGuard:
    """EP-5 safety net: account workers share one job object with a committed-memory limit.

    A worker that would pass the limit fails its allocation and the campaign stops with that
    error, instead of the machine paging. Closing the guard after the workers have exited ends the
    job; workers still alive then are terminated with it. Without job objects the status says so
    and the campaign runs unguarded; the status is recorded with the measurement."""

    def __init__(self, limit_bytes):
        self.limit, self.members, self.status, self.peak, self._job = int(limit_bytes), set(), 'unsupported', None, None
        if sys.platform != 'win32':
            return
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.CreateJobObjectW.restype = wintypes.HANDLE
        kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        kernel.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                                     ctypes.c_void_p]
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        self._kernel, self._job = kernel, kernel.CreateJobObjectW(None, None)
        if not self._job:
            self.status = 'failed: CreateJobObject error '+str(ctypes.get_last_error())
            return
        info = _ExtendedLimits()
        info.BasicLimitInformation.LimitFlags = 0x200 | 0x2000  # JOB_MEMORY | KILL_ON_JOB_CLOSE
        info.JobMemoryLimit = self.limit
        if not kernel.SetInformationJobObject(self._job, 9, ctypes.byref(info), ctypes.sizeof(info)):
            self.status = 'failed: SetInformationJobObject error '+str(ctypes.get_last_error())
            return
        self.status = 'applied'

    def add(self, pid):
        if self.status != 'applied' or pid in self.members:
            return
        handle = self._kernel.OpenProcess(0x0100 | 0x0001, False, pid)  # SET_QUOTA | TERMINATE
        if not handle or not self._kernel.AssignProcessToJobObject(self._job, handle):
            self.status = f'failed: assign {pid} error '+str(ctypes.get_last_error())
        else:
            self.members.add(pid)
        if handle:
            self._kernel.CloseHandle(handle)

    def close(self):
        if self._job:
            info = _ExtendedLimits()
            if self._kernel.QueryInformationJobObject(self._job, 9, ctypes.byref(info), ctypes.sizeof(info), None):
                self.peak = info.PeakJobMemoryUsed
            self._kernel.CloseHandle(self._job)
            self._job = None

    def record(self):
        return {'status': self.status, 'limit_bytes': self.limit, 'members': len(self.members),
                'peak_job_commit_bytes': self.peak}
