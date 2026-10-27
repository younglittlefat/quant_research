"""Exclusive owner handle; no process discovery, PID checks or allowlists."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path


class OwnerAlreadyRunning(RuntimeError):
    pass


@contextmanager
def exclusive_owner(path, *, metadata):
    """The OS releases the byte lock on normal exit or owner death.

    The retained JSON is advisory history. Its PID never decides whether an
    owner is alive; only the exclusive file handle does. Existing ledger CAS
    and pending/lease checks still apply after acquiring this handle.
    """
    import msvcrt
    from .cell_spec import nas_output
    path = nas_output(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR | os.O_BINARY, 0o600)
    acquired = False
    try:
        try:
            os.lseek(descriptor, 0, os.SEEK_SET)
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
            acquired = True
        except OSError as error:
            raise OwnerAlreadyRunning('Another owner holds the research owner lock: '+str(path)) from error
        identity = dict(schema='quant_research_single_owner_v1', pid=os.getpid(),
            started_at=datetime.now(timezone.utc).isoformat(), metadata=metadata,
            liveness_authority='exclusive OS handle; never scan processes')
        payload = (json.dumps(identity, ensure_ascii=False, allow_nan=False)+'\n').encode('utf8')
        os.ftruncate(descriptor, 0)
        os.lseek(descriptor, 0, os.SEEK_SET)
        assert os.write(descriptor, payload) == len(payload)
        os.fsync(descriptor)
        yield identity
    finally:
        if acquired:
            os.lseek(descriptor, 0, os.SEEK_SET)
            msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
        os.close(descriptor)
