"""Local read-only SQLite projection cache for fast startup and incremental refresh.

Strictly stores disposable projections keyed by immutable content SHA-256 hashes
and source revision tokens. NAS MySQL and NAS CAS remain the sole authority;
deleting this cache file is always safe and simply triggers a clean rebuild.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import threading

SCHEMA_VERSION = 'obs_cache_v2'


def default_cache_path():
    local = os.environ.get('LOCALAPPDATA')
    if local:
        base = Path(local) / 'QuantResearch' / 'ObservatoryCache'
    else:
        base = Path.home() / '.cache' / 'quant_research_observatory'
    return base / 'projection_cache.sqlite3'


def _utc_now():
    return datetime.now(timezone.utc).isoformat()


class ProjectionDiskCache:
    """Thread-safe SQLite cache for immutable result/market projections and last snapshot."""

    def __init__(self, path=None):
        self.path = Path(path) if path is not None else default_cache_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._con = sqlite3.connect(str(self.path), check_same_thread=False, timeout=15.0)
        self._init_schema()

    def _init_schema(self):
        with self._lock:
            cur = self._con.cursor()
            cur.execute('PRAGMA journal_mode=WAL')
            cur.execute('PRAGMA synchronous=NORMAL')
            cur.execute('CREATE TABLE IF NOT EXISTS cache_meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)')
            row = cur.execute("SELECT v FROM cache_meta WHERE k = 'schema_version'").fetchone()
            if not row or row[0] != SCHEMA_VERSION:
                cur.execute('DROP TABLE IF EXISTS result_projections')
                cur.execute('DROP TABLE IF EXISTS market_projections')
                cur.execute('DROP TABLE IF EXISTS snapshot_store')
                cur.execute("INSERT OR REPLACE INTO cache_meta (k, v) VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
            cur.execute(
                'CREATE TABLE IF NOT EXISTS result_projections ('
                'cache_key TEXT PRIMARY KEY, payload_json TEXT NOT NULL, updated_at TEXT NOT NULL)'
            )
            cur.execute(
                'CREATE TABLE IF NOT EXISTS market_projections ('
                'cache_key TEXT PRIMARY KEY, payload_json TEXT NOT NULL, updated_at TEXT NOT NULL)'
            )
            cur.execute(
                'CREATE TABLE IF NOT EXISTS snapshot_store ('
                'slot TEXT PRIMARY KEY, source_revision TEXT, index_token TEXT, '
                'payload_json TEXT NOT NULL, updated_at TEXT NOT NULL)'
            )
            self._con.commit()

    def close(self):
        with self._lock:
            try:
                self._con.close()
            except Exception:
                pass

    def get_results(self, keys):
        keys = [k for k in set(keys or []) if k]
        if not keys:
            return {}
        out = {}
        with self._lock:
            cur = self._con.cursor()
            for i in range(0, len(keys), 500):
                chunk = keys[i:i + 500]
                placeholders = ','.join(['?'] * len(chunk))
                rows = cur.execute(
                    f'SELECT cache_key, payload_json FROM result_projections WHERE cache_key IN ({placeholders})',
                    chunk,
                ).fetchall()
                for k, raw in rows:
                    try:
                        out[k] = json.loads(raw)
                    except Exception:
                        continue
        return out

    def put_results(self, mapping):
        if not mapping:
            return
        ts = _utc_now()
        rows = []
        for k, val in mapping.items():
            if not k or not isinstance(val, dict):
                continue
            rows.append((k, json.dumps(val, ensure_ascii=False, separators=(',', ':')), ts))
        if not rows:
            return
        with self._lock:
            self._con.executemany(
                'INSERT OR REPLACE INTO result_projections (cache_key, payload_json, updated_at) VALUES (?, ?, ?)',
                rows,
            )
            self._con.commit()

    def get_market(self, key):
        if not key:
            return None
        with self._lock:
            row = self._con.execute(
                'SELECT payload_json FROM market_projections WHERE cache_key = ?',
                (key,),
            ).fetchone()
        if not row:
            return None
        try:
            return json.loads(row[0])
        except Exception:
            return None

    def put_market(self, key, items):
        if not key or not items:
            return
        raw = json.dumps(items, ensure_ascii=False, separators=(',', ':'))
        with self._lock:
            self._con.execute(
                'INSERT OR REPLACE INTO market_projections (cache_key, payload_json, updated_at) VALUES (?, ?, ?)',
                (key, raw, _utc_now()),
            )
            self._con.commit()

    def load_snapshot(self, slot='latest'):
        with self._lock:
            row = self._con.execute(
                'SELECT source_revision, index_token, payload_json, updated_at FROM snapshot_store WHERE slot = ?',
                (slot,),
            ).fetchone()
        if not row:
            return None
        try:
            return {
                'source_revision': row[0],
                'index_token': row[1],
                'snapshot': json.loads(row[2]),
                'updated_at': row[3],
            }
        except Exception:
            return None

    def save_snapshot(self, snapshot, index_token=None, slot='latest'):
        if not isinstance(snapshot, dict) or not snapshot.get('source_revision'):
            return
        raw = json.dumps(snapshot, ensure_ascii=False, separators=(',', ':'))
        with self._lock:
            self._con.execute(
                'INSERT OR REPLACE INTO snapshot_store (slot, source_revision, index_token, payload_json, updated_at) '
                'VALUES (?, ?, ?, ?, ?)',
                (slot, snapshot.get('source_revision'), index_token, raw, _utc_now()),
            )
            self._con.commit()
