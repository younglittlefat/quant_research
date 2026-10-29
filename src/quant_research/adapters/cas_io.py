"""Bounded Windows/SMB rename waits; no account, catalog or validation logic."""
import os
import time


def replace_staged_object(temporary, target, measurements, *, timeout_seconds=10.0):
    """Retry only transient sharing/lock violations on this verified copy.

    A failed copy stays available for diagnosis. Persistent sharing errors and
    all other errors propagate unchanged; no cleanup can mask the cause.
    The caller still verifies the final target's complete content hash.
    """
    deadline = time.monotonic()+timeout_seconds
    delay = .05
    while True:
        try:
            os.replace(temporary, target)
            return
        except OSError as error:
            if getattr(error, 'winerror', None) in (32, 33):
                measurements.setdefault('cas_sharing_events', []).append(dict(
                    temporary_path=str(temporary), target_path=str(target), winerror=error.winerror,
                    unix_time=time.time()))
            remaining = deadline-time.monotonic()
            if getattr(error, 'winerror', None) not in (32, 33) or remaining <= 0:
                raise
            pause = min(delay, remaining)
            measurements['cas_sharing_waits'] = measurements.get('cas_sharing_waits', 0)+1
            began = time.monotonic()
            time.sleep(pause)
            measurements['cas_sharing_wait_seconds'] = measurements.get('cas_sharing_wait_seconds', 0.)+time.monotonic()-began
            delay = min(delay*2, 1.)
