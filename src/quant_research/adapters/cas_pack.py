"""Read-only lookup for small CAS objects packed into uncompressed tar volumes."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
import uuid


def _cache_dir() -> Path:
    custom = os.environ.get('QR_PACK_CACHE_DIR', '').strip()
    if custom:
        return Path(custom)
    return Path(tempfile.gettempdir()) / 'qr_pack_cache'


def resolve_packed_object(archive_root: Path, digest: str) -> Path | None:
    """Return a verified local cached path if digest is stored in objects/packs."""
    packs_dir = Path(archive_root) / 'quant_research' / 'objects' / 'packs'
    index_path = packs_dir / 'index.sqlite'
    if not index_path.is_file():
        return None

    cached = _cache_dir() / digest[:2] / digest
    if cached.is_file():
        if hashlib.sha256(cached.read_bytes()).hexdigest() == digest:
            return cached

    posix = index_path.as_posix()
    uri = f"file:///{posix.lstrip('/')}?mode=ro&immutable=1" if not posix.startswith('//') else f"file:////{posix.lstrip('/')}?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True)
    try:
        row = con.execute(
            'SELECT pack_name, data_offset, byte_size FROM pack_object WHERE sha256 = ?',
            (digest,),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        return None

    pack_name, data_offset, byte_size = row
    pack_path = packs_dir / pack_name
    with pack_path.open('rb') as handle:
        handle.seek(data_offset)
        data = handle.read(byte_size)
    if len(data) != byte_size or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f'packed archive object corrupt: {digest} in {pack_name}')

    cached.parent.mkdir(parents=True, exist_ok=True)
    tmp = cached.with_name(f'{digest}.{uuid.uuid4().hex}.tmp')
    tmp.write_bytes(data)
    try:
        os.replace(tmp, cached)
    except OSError:
        tmp.unlink(missing_ok=True)
        if not cached.is_file():
            raise
    return cached
