"""Write-once plan publication and approved input readback."""

from hashlib import sha256
import os
import uuid


def publish_once(path, raw):
    """Atomically expose complete bytes and refuse different bytes at the same path."""
    temporary = path.with_name(f".{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(raw)
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_bytes() != raw:
                raise
    finally:
        temporary.unlink(missing_ok=True)


def archive_approved_bytes(store, raw):
    digest = sha256(raw).hexdigest()
    directory = store.archive_root / "approved-inputs"
    directory.mkdir(exist_ok=True)
    path = directory / (digest + ".json")
    if not path.is_file():
        temporary = directory / f".{digest}-{uuid.uuid4().hex}.tmp"
        try:
            temporary.write_bytes(raw)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    item = store.stage_object(path, digest)
    store.register_objects([item])
    if store.resolve(digest).read_bytes() != raw:
        raise ValueError("Archived input differs on readback")
    return {"sha256": digest, "bytes": len(raw)}
