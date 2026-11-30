"""Run one scheduled console process without a window.

The task owns its immediate process but its independently launched children
retain the existing detached-owner behavior.
"""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import msvcrt
import os
from pathlib import Path
import subprocess
import sys
import traceback
from datetime import datetime


class BasicLimits(ctypes.Structure):
    _fields_ = [('process_time', ctypes.c_longlong), ('job_time', ctypes.c_longlong),
                ('flags', wintypes.DWORD), ('min_working', ctypes.c_size_t),
                ('max_working', ctypes.c_size_t), ('max_processes', wintypes.DWORD),
                ('affinity', ctypes.c_size_t), ('priority', wintypes.DWORD),
                ('scheduling', wintypes.DWORD)]


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in
                ('reads', 'writes', 'other', 'read_bytes', 'write_bytes', 'other_bytes')]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [('basic', BasicLimits), ('io', IoCounters),
                ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process', ctypes.c_size_t), ('peak_job', ctypes.c_size_t)]


class StartupInfo(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('reserved', wintypes.LPWSTR),
                ('desktop', wintypes.LPWSTR), ('title', wintypes.LPWSTR),
                ('x', wintypes.DWORD), ('y', wintypes.DWORD), ('xsize', wintypes.DWORD),
                ('ysize', wintypes.DWORD), ('xchars', wintypes.DWORD),
                ('ychars', wintypes.DWORD), ('fill', wintypes.DWORD),
                ('flags', wintypes.DWORD), ('show', wintypes.WORD),
                ('reserved_size', wintypes.WORD), ('reserved_ptr', ctypes.c_void_p),
                ('stdin', wintypes.HANDLE), ('stdout', wintypes.HANDLE),
                ('stderr', wintypes.HANDLE)]


class ProcessInfo(ctypes.Structure):
    _fields_ = [('process', wintypes.HANDLE), ('thread', wintypes.HANDLE),
                ('pid', wintypes.DWORD), ('tid', wintypes.DWORD)]


kernel = ctypes.WinDLL('kernel32', use_last_error=True)
kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
kernel.CreateJobObjectW.restype = wintypes.HANDLE
kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
kernel.SetInformationJobObject.restype = wintypes.BOOL
kernel.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p, ctypes.c_void_p,
                                 wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
                                 ctypes.POINTER(StartupInfo), ctypes.POINTER(ProcessInfo)]
kernel.CreateProcessW.restype = wintypes.BOOL
kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
kernel.AssignProcessToJobObject.restype = wintypes.BOOL
kernel.ResumeThread.argtypes = [wintypes.HANDLE]
kernel.ResumeThread.restype = wintypes.DWORD
kernel.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
kernel.TerminateProcess.restype = wintypes.BOOL
kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel.WaitForSingleObject.restype = wintypes.DWORD
kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
kernel.GetExitCodeProcess.restype = wintypes.BOOL
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
kernel.CloseHandle.restype = wintypes.BOOL


def checked(ok):
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


def run_hidden(command, out, err, *, cwd=None, env=None, kill_descendants=False,
               timeout_seconds=None, on_start=None):
    job = kernel.CreateJobObjectW(None, None)
    checked(job)
    info = ProcessInfo()
    resumed = False
    try:
        limits = ExtendedLimits()
        # Kill only the immediate PowerShell process when the scheduler stops
        # the wrapper; the detached research owner may continue as before.
        limits.basic.flags = 0x00002000 if kill_descendants else 0x00002000 | 0x00001000
        checked(kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        with open(os.devnull, 'rb') as null:
            handles = [msvcrt.get_osfhandle(f.fileno()) for f in (null, out, err)]
            for handle in handles:
                os.set_handle_inheritable(handle, True)
            try:
                startup = StartupInfo()
                startup.cb = ctypes.sizeof(startup)
                startup.flags = 0x00000100
                startup.stdin, startup.stdout, startup.stderr = handles
                cmdline = ctypes.create_unicode_buffer(subprocess.list2cmdline(command))
                environment = None
                flags = 0x08000000 | 0x00000004
                if env is not None:
                    entries = (f'{key}={env[key]}' for key in sorted(env, key=str.upper))
                    environment = ctypes.create_unicode_buffer('\0'.join(entries) + '\0\0')
                    flags |= 0x00000400
                # The process is assigned to the job before it can run.
                checked(kernel.CreateProcessW(command[0], cmdline, None, None, True,
                                              flags, environment, str(cwd) if cwd else None,
                                              ctypes.byref(startup), ctypes.byref(info)))
            finally:
                for handle in handles:
                    os.set_handle_inheritable(handle, False)
        checked(kernel.AssignProcessToJobObject(job, info.process))
        if on_start is not None:
            on_start(info.pid)
        if kernel.ResumeThread(info.thread) == 0xFFFFFFFF:
            raise ctypes.WinError(ctypes.get_last_error())
        resumed = True
        timeout_ms = 0xFFFFFFFF if timeout_seconds is None else round(timeout_seconds * 1000)
        waited = kernel.WaitForSingleObject(info.process, timeout_ms)
        if waited == 0x102:
            checked(kernel.TerminateProcess(info.process, 124))
            checked(kernel.WaitForSingleObject(info.process, 10000) == 0)
            raise subprocess.TimeoutExpired(command, timeout_seconds)
        if waited != 0:
            raise ctypes.WinError(ctypes.get_last_error())
        code = wintypes.DWORD()
        checked(kernel.GetExitCodeProcess(info.process, ctypes.byref(code)))
        return code.value
    finally:
        if info.process and not resumed:
            kernel.TerminateProcess(info.process, 1)
            kernel.WaitForSingleObject(info.process, 5000)
        if info.thread:
            kernel.CloseHandle(info.thread)
        if info.process:
            kernel.CloseHandle(info.process)
        kernel.CloseHandle(job)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stdout', required=True)
    parser.add_argument('--stderr', required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--date-log-dir', action='store_true')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command[:1] == ['--']:
        command = command[1:]
    out_path, err_path = Path(args.stdout), Path(args.stderr)
    if args.date_log_dir:
        day = datetime.now().strftime('%Y%m%d')
        out_path = out_path.parent / day / out_path.name
        err_path = err_path.parent / day / err_path.name
        out_path.parent.mkdir(parents=True, exist_ok=True)
        err_path.parent.mkdir(parents=True, exist_ok=True)
    with err_path.open('ab', buffering=0) as err:
        try:
            if not command:
                raise ValueError('A command is required')
            digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            if digest != args.sha256:
                raise ValueError('Hidden runner hash mismatch')
            with out_path.open('ab', buffering=0) as out:
                return run_hidden(command, out, err)
        except Exception:
            err.write(traceback.format_exc().encode('utf-8', 'backslashreplace'))
            return 1


if __name__ == '__main__':
    sys.exit(main())
