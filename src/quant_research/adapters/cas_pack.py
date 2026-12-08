"""Read-only lookup for small CAS objects packed into uncompressed tar volumes."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
import uuid
from threading import Lock


_index_lock = Lock()
_indexes = {}
_verified = {}
_members = set()
_cache_locks = [Lock() for _ in range(32)]


def _stamp(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


def _cache_dir() -> Path:
    custom = os.environ.get('QR_PACK_CACHE_DIR', '').strip()
    if custom:
        return Path(custom)
    return Path(tempfile.gettempdir()) / 'qr_pack_cache'


def cached_packed_path(archive_root, digest):
    """Fast path only for an object found in this archive during this process."""
    cache = _cache_dir() / digest[:2] / digest
    if (archive_root, cache) in _members and verified_cache_identity(cache, digest) is not None:
        return cache
    return None


def verified_cache_identity(path, digest):
    stamp = _verified.get(path)
    if stamp is not None and path.name == digest:
        try:
            if _stamp(path) == stamp:
                return {'sha256': digest, 'bytes': stamp[2]}
        except FileNotFoundError:
            pass
    return None


def resolve_packed_object(archive_root: Path, digest: str) -> Path | None:
    """Return a verified local cached path if digest is stored in objects/packs."""
    packs_dir = Path(archive_root) / 'quant_research' / 'objects' / 'packs'
    index_path = packs_dir / 'index.sqlite'
    cached = _cache_dir() / digest[:2] / digest
    with _cache_locks[int(digest[:2], 16) % len(_cache_locks)]:
        path = _resolve(index_path, cached, digest)
        if path is not None:
            _members.add((archive_root, path))
        return path


def _resolve(index_path, cached, digest):
    with _index_lock:
        try:
            stamp = _stamp(index_path)
        except FileNotFoundError:
            return None
        saved = _indexes.get(index_path)
        if saved is None or saved[0] != stamp:
            if saved:
                saved[1].close()
            posix = index_path.as_posix()
            uri = f"file:////{posix.lstrip('/')}" if posix.startswith("//") else index_path.absolute().as_uri()
            con = sqlite3.connect(uri + "?mode=ro&immutable=1", uri=True, check_same_thread=False)
            _indexes[index_path] = stamp, con
        row = _indexes[index_path][1].execute(
            'SELECT pack_name, data_offset, byte_size FROM pack_object WHERE sha256 = ?', (digest,)
        ).fetchone()
    if row is None:
        return None

    if cached.is_file():
        stamp = _stamp(cached)
        if _verified.get(cached) == stamp or hashlib.sha256(cached.read_bytes()).hexdigest() == digest:
            _verified[cached] = stamp
            return cached

    pack_name, data_offset, byte_size = row
    pack_path = index_path.parent / pack_name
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
        if not cached.is_file() or hashlib.sha256(cached.read_bytes()).hexdigest() != digest:
            raise
    _verified[cached] = _stamp(cached)
    return cached
