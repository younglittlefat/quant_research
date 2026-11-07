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


def _cpu_sets():
    """(logical processor, efficiency class) for processor group 0 via GetSystemCpuSetInformation."""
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
        rows.append((group, raw[offset+14], raw[offset+18]))
        offset += size
    groups = {group for group, _, _ in rows}
    if groups != {0}:
        raise OSError(0, f'multiple processor groups {sorted(groups)} are not supported')
    return [(cpu, efficiency) for _, cpu, efficiency in rows]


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
