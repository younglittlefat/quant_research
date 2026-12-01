"""Ordinary per-table Parquet, transferred as one byte stream per NAS file."""
from hashlib import sha256
from io import BytesIO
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


def read_ledger(path, *, expected_sha=None):
    """Decode the single read, retaining the original bytes for evidence checks."""
    data = path.read_bytes()
    if expected_sha is not None:
        require(sha256(data).hexdigest() == expected_sha, "dividend_review_table_digest_differs")
    return pd.read_parquet(BytesIO(data)), data
