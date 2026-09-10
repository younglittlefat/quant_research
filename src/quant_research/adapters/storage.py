from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import time
import shutil
import uuid
from typing import Any

import numpy as np
import pandas as pd

from quant_research.core.experiment import EvidenceError, canonical_hash


def json_value(value: Any):
    if isinstance(value, dict):
        return {str(k): json_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, pd.Index, np.ndarray)):
        return [json_value(v) for v in value]
    if isinstance(value, (np.integer, np.bool_)):
        return value.item()
    if isinstance(value, (float, np.floating)):
        return float(value) if np.isfinite(value) else None
    if isinstance(value, (pd.Timestamp, datetime, Path)):
        return str(value)
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def write_json(path: Path, value: Any):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix+".writing")
    temporary.write_text(json.dumps(json_value(value), ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_hash(path: Path) -> str:
    h = sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda: f.read(1024*1024), b""):
            h.update(block)
    return h.hexdigest()


class Snapshot:
    def __init__(self, root: Path, *, verify=True):
        self.root = Path(root)
        self.manifest = read_json(self.root/"manifest.json")
        self.identity = canonical_hash(self.manifest)
        self.frames = {}
        if verify:
            for name, entry in self.manifest["entries"].items():
                path = (self.root/entry["file"]).resolve()
                if not path.is_relative_to(self.root.resolve()):
                    raise EvidenceError("source", "snapshot path leaves root", entry=name)
                if file_hash(path) != entry["sha256"]:
                    raise EvidenceError("source", "snapshot hash mismatch", entry=name, file=str(path))

    def table(self, name: str) -> pd.DataFrame:
        if name not in self.frames:
            self.frames[name] = pd.read_parquet(self.root/self.manifest["entries"][name]["file"])
        return self.frames[name]


class RunStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def freeze(self, name: str, payload: dict):
        path = self.root/name
        value = json_value(payload)
        if path.exists() and read_json(path) != value:
            raise EvidenceError("identity", "attempt to overwrite frozen definition", file=str(path))
        if not path.exists():
            write_json(path, value)
        return canonical_hash(value)

    def event(self, phase: str, **payload):
        row = {"at": datetime.now(timezone.utc).isoformat(), "phase": phase, **payload}
        with (self.root/"events.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(json_value(row), ensure_ascii=False, allow_nan=False)+"\n")

    @contextmanager
    def timed(self, stage: str, **payload):
        begin = time.perf_counter()
        self.event("started", stage=stage, **payload)
        try:
            yield
        except Exception as exc:
            self.event("failed", stage=stage, elapsed_seconds=time.perf_counter()-begin,
                       error_type=type(exc).__name__, error=str(exc), **payload)
            raise
        else:
            self.event("completed", stage=stage, elapsed_seconds=time.perf_counter()-begin, **payload)

    def save_account(self, name: str, tables: dict[str, pd.DataFrame], identity: dict, audit: dict):
        folder = self.root/"accounts"/name
        if not folder.resolve().is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        if (folder/'manifest.json').exists():
            raise EvidenceError('identity','refuse overwriting completed account; use a new run or verified checkpoint',account=name)
        folder.mkdir(parents=True, exist_ok=True)
        manifest = {"identity": identity, "audit": audit, "tables": {}}
        for key, frame in tables.items():
            if not isinstance(frame, pd.DataFrame):
                continue
            target = folder/(key+".parquet")
            temporary = target.with_suffix(".parquet.writing")
            frame.to_parquet(temporary, index=False)
            temporary.replace(target)
            manifest["tables"][key] = {"file": target.name, "sha256": file_hash(target), "rows": len(frame), "columns": list(frame.columns)}
        write_json(folder/"manifest.json", manifest)
        return manifest

    def load_account(self, name: str, identity: dict | None = None, *, required=False):
        folder = self.root/"accounts"/name
        if not folder.resolve().is_relative_to((self.root/'accounts').resolve()):
            raise EvidenceError('persistence', 'account path leaves root', account=name)
        path = folder/"manifest.json"
        if not path.exists():
            if required:
                raise EvidenceError('persistence', 'completed account manifest missing', account=name)
            return None
        manifest = read_json(path)
        if identity is not None and manifest["identity"] != json_value(identity):
            raise EvidenceError("identity", "account checkpoint differs from request", account=name)
        if not isinstance(manifest.get('tables'), dict) or not manifest['tables']:
            raise EvidenceError('persistence', 'empty account table manifest', account=name)
        tables = {}
        for key, ref in manifest["tables"].items():
            table_path = (folder/ref['file']).resolve()
            if not table_path.is_relative_to(folder.resolve()):
                raise EvidenceError('persistence', 'table path leaves account', account=name, table=key)
            if not table_path.is_file():
                raise EvidenceError('persistence', 'completed account table missing', account=name, table=key)
            if file_hash(table_path) != ref["sha256"]:
                raise EvidenceError("persistence", "account table corrupted", account=name, table=key)
            tables[key] = pd.read_parquet(table_path)
            if len(tables[key]) != ref['rows'] or list(tables[key].columns) != ref['columns']:
                raise EvidenceError('persistence', 'account schema or row count differs', account=name, table=key)
        return tables, manifest

    def copy_account_from(self, source: 'RunStore', name: str, identity: dict):
        """Publish an independent copy atomically. A competing writer fails closed."""
        if canonical_hash(identity) != name:
            raise EvidenceError('identity', 'shared account address differs from identity')
        loaded = source.load_account(name, identity, required=True)
        manifest = loaded[1]
        del loaded
        accounts = self.root/'accounts'
        accounts.mkdir(parents=True, exist_ok=True)
        destination = accounts/name
        lock = accounts/(name+'.lock')
        try:
            handle = lock.open('x', encoding='utf-8')
        except FileExistsError as exc:
            raise EvidenceError('persistence', 'shared account writer already active', account=name) from exc
        temporary = accounts/(name+'.copy-'+uuid.uuid4().hex)
        try:
            with handle:
                if destination.exists():
                    self.load_account(name, identity, required=True)
                    if file_hash(destination/'manifest.json') != file_hash(source.root/'accounts'/name/'manifest.json'):
                        raise EvidenceError('identity', 'same account identity has different durable content', account=name)
                    return
                temporary.mkdir()
                for ref in manifest['tables'].values():
                    shutil.copy2(source.root/'accounts'/name/ref['file'], temporary/ref['file'])
                shutil.copy2(source.root/'accounts'/name/'manifest.json', temporary/'manifest.json')
                # Validate the copied bytes before making the manifest discoverable.
                for ref in manifest['tables'].values():
                    if file_hash(temporary/ref['file']) != ref['sha256']:
                        raise EvidenceError('persistence', 'shared account copy corrupted', account=name)
                temporary.rename(destination)
        finally:
            if temporary.exists() and temporary.resolve().is_relative_to(accounts.resolve()):
                shutil.rmtree(temporary)
            lock.unlink(missing_ok=True)
