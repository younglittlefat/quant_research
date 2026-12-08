"""Cohort-wide stock execution market. Each shard contains at most 64 securities."""

from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import numpy as np


PRICE_FIELDS = ("open", "high", "low", "close", "pre_close", "volume", "adv20", "up_limit", "down_limit")
ROW = np.dtype([(key, "<f8") for key in PRICE_FIELDS] + [("limit_status", "u1"), ("halt_status", "u1")])
# limit_status: missing=0, banded=1, unlimited=2
# halt_status: open=0, timed halt=1, proven full-session halt=2, unknown=3
CHUNK = 64


def file_reference(path):
    with Path(path).open("rb") as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
        return {"bytes": stream.tell(), "sha256": digest.hexdigest()}


def pack_market(
    path,
    *,
    sessions,
    codes,
    instruments,
    read_shard,
    source_ref,
    actions=(),
    action_issues=(),
    delisted=None,
    unlimited_evidence=None,
):
    """Stream the execution union after full-universe formation. read_shard receives column bounds."""
    if len(set(codes)) != len(codes) or not codes or len(instruments) != len(codes):
        raise ValueError("Stock market columns differ from instrument metadata")
    if len(sessions) < 2 or list(sessions) != sorted(set(sessions)):
        raise ValueError("Stock market sessions must be ordered and unique")
    metadata = dict(
        schema="qr-stock-market-v1",
        sessions=list(sessions),
        codes=list(codes),
        instruments=list(instruments),
        actions=list(actions),
        action_issues=list(action_issues),
        delisted=delisted or {},
        source_ref=source_ref,
        unlimited_evidence=unlimited_evidence or {},
    )

    def write(archive, name, data):
        info = ZipInfo(name)
        info.compress_type = ZIP_DEFLATED
        archive.writestr(info, data, compresslevel=1)

    with ZipFile(path, "x") as archive:
        write(
            archive,
            "metadata.json",
            json.dumps(metadata, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(),
        )
        for first in range(0, len(codes), CHUNK):
            end = min(first + CHUNK, len(codes))
            shard = read_shard(first, end)
            if shard.dtype != ROW or shard.shape != (len(sessions), end - first):
                raise ValueError("Stock quote shard layout differs")
            write(archive, f"quotes/{first}.bin", shard.tobytes(order="C"))
    return file_reference(path)


def account_binding(market_ref, scenario, targets, start, end, slots):
    return dict(
        schema="qr-trend-stock-orders-v1",
        market_ref=market_ref,
        scenario=scenario,
        targets=targets,
        start=start,
        end=end,
        slot_limit=slots,
    )
