"""Read original account tables in order, sharing only verified frozen inputs."""

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import pandas as pd

from quant_research.continuity.contracts import require, verify_ref


_FORMATIONS = frozenset(('frozen_targets', 'formation_receipt'))
_DECODE_CACHE_BYTES = 16 * 1024 * 1024
_READ_WORKERS = 4


def _verified_bytes(path, table, ref):
    payload = path.read_bytes()
    require(sha256(payload).hexdigest() == ref['sha256'], 'historical frozen table bytes changed', table=table)
    return payload


def _direct_bytes(folder, table, ref):
    require(Path(ref['file']).name == ref['file'], 'historical table path leaves the account')
    path = folder / ref['file']
    return _verified_bytes(path, table, ref) if path.is_file() else None


def _relocated_bytes(folder, table, ref, workspace):
    path = verify_ref({**ref, 'path': str(folder / ref['file'])}, workspace)
    return _verified_bytes(path, table, ref)


def _checked_schema(frame, table, ref):
    require(len(frame) == ref['rows'] and list(frame.columns) == ref['columns'],
            'historical frozen table schema changed', table=table)
    return frame


class OriginalTables:
    """Attempt-local table reader. Callers consume historical frames read-only."""

    def __init__(self):
        self._formations = OrderedDict()
        self._bytes = 0

    def _decode(self, table, ref, payload):
        if table not in _FORMATIONS:
            return _checked_schema(pd.read_parquet(BytesIO(payload)), table, ref)
        digest = ref['sha256']
        prior = self._formations.get(digest)
        if prior is not None and prior[0] == payload:
            self._formations.move_to_end(digest)
            return _checked_schema(prior[1], table, ref)
        frame = _checked_schema(pd.read_parquet(BytesIO(payload)), table, ref)
        size = len(payload) + int(frame.memory_usage(index=True, deep=True).sum())
        if size <= _DECODE_CACHE_BYTES:
            if prior is not None:
                self._bytes -= self._formations.pop(digest)[2]
            while self._bytes + size > _DECODE_CACHE_BYTES:
                self._bytes -= self._formations.popitem(last=False)[1][2]
            self._formations[digest] = payload, frame, size
            self._bytes += size
        return frame

    def frame(self, folder, manifest, table, workspace):
        ref = manifest['tables'][table]
        payload = _direct_bytes(folder, table, ref)
        if payload is None:
            payload = _relocated_bytes(folder, table, ref, workspace)
        # Preparation receives its own frame; the comparison cache is private.
        return self._decode(table, ref, payload).copy(deep=True)

    def account(self, folder, manifest, workspace):
        roles = list(manifest['tables'].items())
        frames = {}
        with ThreadPoolExecutor(max_workers=_READ_WORKERS, thread_name_prefix='qr-original-table') as pool:
            # Bound payloads in memory and keep catalog resolution on its owner thread.
            # Consume and decode in original manifest order, including on failure.
            for start in range(0, len(roles), _READ_WORKERS):
                batch = roles[start:start + _READ_WORKERS]
                pending = [pool.submit(_direct_bytes, folder, table, ref) for table, ref in batch]
                for (table, ref), loaded in zip(batch, pending):
                    payload = loaded.result()
                    if payload is None:
                        payload = _relocated_bytes(folder, table, ref, workspace)
                    frames[table] = self._decode(table, ref, payload)
        return frames
