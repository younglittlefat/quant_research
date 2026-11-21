"""Local-session triggers for work that must share the backend's locks and job registry."""
import logging
import threading
from datetime import datetime, timedelta

import win32api
import win32con
import win32event
import winerror


def event_name(job, kind):
    return rf"Local\QuantResearch.DailyOps.{job}.{kind}"


class ScheduledWindow:
    """Windows starts the polling window. The engine still owns its calendar and deduplication."""

    def __init__(self, job, tick, zone, hhmm, minutes, poll):
        self.tick, self.zone, self.hhmm = tick, zone, hhmm
        self.minutes, self.poll = minutes, poll
        self.events = {}
        for kind in ("request", "done", "error"):
            handle = win32event.CreateEvent(None, kind != "request", False, event_name(job, kind))
            if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
                raise RuntimeError(f"Duplicate backend for {job}")
            self.events[kind] = handle
        self.shutdown = win32event.CreateEvent(None, True, False, None)
        self.thread = threading.Thread(target=self.serve, name=f"windows-{job}", daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        win32event.SetEvent(self.shutdown)
        self.thread.join(5)

    def serve(self):
        while win32event.WaitForMultipleObjects(
            [self.shutdown, self.events["request"]], False, win32event.INFINITE
        ) == win32event.WAIT_OBJECT_0 + 1:
            try:
                self.run_window()
            except Exception:
                logging.exception("Windows scheduled window failed")
                win32event.SetEvent(self.events["error"])
            else:
                win32event.SetEvent(self.events["done"])

    def run_window(self):
        now = datetime.now(self.zone)
        hour, minute = map(int, self.hhmm.split(":"))
        start = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        end = start + timedelta(minutes=self.minutes)
        if not start <= now <= end:
            raise RuntimeError(f"Missed configured {self.hhmm} window")
        last_error = None
        while datetime.now(self.zone) <= end:
            try:
                self.tick()
                last_error = None
            except Exception as exc:
                logging.exception("Scheduled tick failed")
                last_error = exc
            remaining = (end - datetime.now(self.zone)).total_seconds()
            if remaining <= 0:
                break
            if win32event.WaitForSingleObject(self.shutdown, int(1000 * min(self.poll, remaining + .01))) == 0:
                raise RuntimeError("Backend stopped during scheduled window")
        if last_error:
            raise last_error


def dispatch(job, *, dry_run, timeout_minutes):
    handles = {}
    for kind in ("request", "done", "error"):
        handles[kind] = win32event.OpenEvent(
            win32con.EVENT_MODIFY_STATE | win32con.SYNCHRONIZE, False, event_name(job, kind)
        )
    if dry_run:
        return
    for kind in ("done", "error"):
        win32event.ResetEvent(handles[kind])
    win32event.SetEvent(handles["request"])
    result = win32event.WaitForMultipleObjects(
        [handles["done"], handles["error"]], False, timeout_minutes * 60_000
    )
    if result != win32event.WAIT_OBJECT_0:
        raise RuntimeError(f"No successful completion from backend for {job}: {result}")
