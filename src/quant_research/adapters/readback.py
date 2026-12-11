"""Scoped single-flight reads of frozen JSON, NAV and market-panel objects."""
from concurrent.futures import Future, ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from threading import Lock

import pyarrow.parquet as parquet


def prefetch_refs(resolve_fn, refs, max_workers=4):
    """One future per digest. A failed reference is reported by its own consumer."""
    unique = {ref["sha256"]: ref for ref in refs}
    with ThreadPoolExecutor(max_workers=min(4, max_workers)) as pool:
        return {key: pool.submit(resolve_fn, ref) for key, ref in unique.items()}


class FrozenReadback:
    """Reuse immutable bytes or Arrow tables. Every caller owns its mutable projection."""

    def __init__(self, resolve, *, original_path=None):
        self.resolve = resolve
        self.original_path = original_path
        self._entries = {}
        self._lock = Lock()

    def _once(self, key, load):
        with self._lock:
            future = self._entries.get(key)
            owner = future is None
            if owner:
                future = self._entries[key] = Future()
        if owner:
            try:
                future.set_result(load())
            except BaseException as exc:
                future.set_exception(exc)
                with self._lock:
                    del self._entries[key]
        return future.result()

    def _bytes(self, ref, limit=None):
        def read(path):
            with path.open("rb") as stream:
                raw = stream.read() if limit is None else stream.read(limit + 1)
            if limit is not None and len(raw) > limit:
                raise ValueError("reference exceeds bounded JSON detail size")
            return raw

        if self.original_path and ref.get("path"):
            path = self.original_path(ref)
            if path.is_file() and (limit is None or path.stat().st_size <= limit):
                raw = read(path)
                if sha256(raw).hexdigest() == ref["sha256"]:
                    return raw
        raw = read(Path(self.resolve(ref)))
        if sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("readback SHA256 differs")
        return raw

    def _json_bytes(self, ref, max_bytes):
        raw = self._once(("json", ref["sha256"]), lambda: self._bytes(ref, max_bytes))
        if len(raw) > max_bytes:
            raise ValueError("reference exceeds bounded JSON detail size")
        return raw

    def warm_json(self, ref, max_bytes=32 * 1024 * 1024):
        return len(self._json_bytes(ref, max_bytes))

    def json(self, ref, max_bytes=32 * 1024 * 1024):
        return json.loads(self._json_bytes(ref, max_bytes).decode("utf-8-sig"))

    def table(self, ref):
        def load():
            return parquet.read_table(BytesIO(self._bytes(ref)), use_threads=False)
        return self._once(("table", ref["sha256"]), load)

    def local_bytes(self, ref):
        """Verify each declared local copy once within this read-only operation.

        Unlike CAS resolution, a second path must not borrow another copy's
        successful check. New operations must create a new reader.
        """
        path = Path(ref['path']).absolute()
        key = ('local-bytes', str(path), ref['sha256'], ref['bytes'])
        def load():
            raw = path.read_bytes()
            if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
                raise ValueError('local readback SHA256 or bytes differs')
            return raw
        return self._once(key, load)

    def local_table(self, ref):
        key = ('local-table', str(Path(ref['path']).absolute()), ref['sha256'], ref['bytes'])
        return self._once(key, lambda: parquet.read_table(BytesIO(self.local_bytes(ref)), use_threads=False))

    def market_panel(self, ref, *, date_column, start, end):
        """A fresh pandas view of a frozen inclusive date range for each signal probe."""
        def select():
            import pyarrow as pa
            import pyarrow.compute as pc
            table = self.table(ref)
            dates = table[date_column]
            first, last = (pa.scalar(value).cast(dates.type) for value in (start, end))
            return table.filter(pc.and_(pc.greater_equal(dates, first), pc.less_equal(dates, last)))
        panel = self._once(("panel", ref["sha256"], date_column, start, end), select)
        return panel.to_pandas(use_threads=False)
