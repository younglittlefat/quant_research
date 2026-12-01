"""Ordinary per-table Parquet, transferred as one byte stream per NAS file."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from time import perf_counter

import pandas as pd

from .protocol import require


def write_ledger(path, frame, *, mirrors=()):
    """Write exclusive files in a fresh attempt. Return bytes per file and encoding/write seconds."""
    start = perf_counter()
    data = frame.to_parquet(index=False)
    encoded = perf_counter()
    for destination in (path, *mirrors):
        with destination.open("xb") as stream:
            stream.write(data)
    return len(data), encoded - start, perf_counter() - encoded


def _verified_bytes(path, expected_sha):
    data = path.read_bytes()
    if expected_sha is not None:
        require(sha256(data).hexdigest() == expected_sha, "dividend_review_table_digest_differs")
    return data


def read_ledger(path, *, expected_sha=None):
    """Decode the single read, retaining the original bytes for evidence checks."""
    data = _verified_bytes(path, expected_sha)
    return pd.read_parquet(BytesIO(data)), data


def read_verified_tables(members):
    """Fetch one account's signed CAS members with two readers; decode in ledger order."""
    members = tuple(members)
    with ThreadPoolExecutor(max_workers=2, thread_name_prefix='qr-signed-read') as readers:
        raw = readers.map(_verified_bytes, (path for _, path, _ in members), (digest for _, _, digest in members))
        return {name: pd.read_parquet(BytesIO(data)) for (name, _, _), data in zip(members, raw)}


def read_ledgers(path, names):
    """Fetch up to four members of one account concurrently. Decode and raise in ledger order."""
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix="qr-ledger-read") as readers:
        for start in range(0, len(names), 4):
            batch = names[start:start + 4]
            paths = [path / (name + ".parquet") for name in batch]
            for name, raw in zip(batch, readers.map(Path.read_bytes, paths)):
                yield name, pd.read_parquet(BytesIO(raw)), raw
