"""Immutable local derived panels. Only the trusted adapter opens these files."""
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .schema import require


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def entry(kind, *identity):
    root = os.getenv("BLIND_ORACLE_CACHE_DIR") or Path(os.getenv("LOCALAPPDATA", ".")) / "QuantResearch/BlindOracleCache"
    return Path(root) / kind / digest([1, kind, *identity])


def file_hash(stream):
    h = sha256()
    while block := stream.read(1024 * 1024):
        h.update(block)
    return h.hexdigest()


def load(path):
    if not path.exists():
        return None
    manifest = json.loads((path / "manifest.json").read_bytes())
    with (path / "panel.npz").open("rb") as stream:
        require(manifest == {"key": path.name, "sha256": file_hash(stream)}, "SOURCE_DIFFERS")
        stream.seek(0)
        with np.load(stream, allow_pickle=False) as packet:
            # Immutable backing even when a caller tries to reset the writeable flag.
            arrays = {}
            for k in packet.files:
                value = packet[k]
                order = "F" if value.flags.f_contiguous else "C"
                arrays[k] = np.frombuffer(value.tobytes(order), value.dtype).reshape(value.shape, order=order)
    return arrays


def publish(path, arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "entry"
        staged.mkdir()
        np.savez(staged / "panel.npz", **arrays)
        with (staged / "panel.npz").open("rb") as stream:
            manifest = {"key": path.name, "sha256": file_hash(stream)}
        (staged / "manifest.json").write_text(json.dumps(manifest), encoding="ascii")
        for member in staged.iterdir():
            member.chmod(0o444)
        try:
            staged.rename(path)
        except OSError:
            # Concurrent builders can only publish the same immutable input.
            if not path.is_dir():
                raise
            require(json.loads((path / "manifest.json").read_bytes()) == manifest, "SOURCE_DIFFERS")
