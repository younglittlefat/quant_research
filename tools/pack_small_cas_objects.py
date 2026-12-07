#!/usr/bin/env python3
"""Pack small loose CAS objects (< max_bytes) into uncompressed tar volumes + SQLite index.

Flow per pack volume (~1.5 GB):
1. Scan objects/sha256/<aa>/<bb>/<sha256> for regular files < max_bytes.
2. Write objects into a temporary .tar file, recording exact (sha256, pack_name, data_offset, byte_size).
3. Verify every packed object by seeking data_offset in the .tar and checking sha256.
4. Commit rows to objects/packs/index.sqlite (UPSERT) and rename .tar into place.
5. Delete verified loose files only when --delete-loose is passed.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import sys
import tarfile
import time

HEX64 = re.compile(r"^[0-9a-f]{64}$")


def init_db(index_path: Path) -> sqlite3.Connection:
    index_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(index_path))
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS pack_object (
            sha256 TEXT PRIMARY KEY,
            pack_name TEXT NOT NULL,
            data_offset INTEGER NOT NULL,
            byte_size INTEGER NOT NULL
        ) WITHOUT ROWID
        """
    )
    con.commit()
    return con


def next_pack_index(packs_dir: Path) -> int:
    existing = []
    for p in packs_dir.glob("pack-*.tar"):
        m = re.match(r"^pack-(\d+)\.tar$", p.name)
        if m:
            existing.append(int(m.group(1)))
    return (max(existing) + 1) if existing else 1


def verify_pack(pack_path: Path, entries: list[tuple[str, int, int, Path]]) -> None:
    with pack_path.open("rb") as handle:
        for digest, offset, size, _ in entries:
            handle.seek(offset)
            data = handle.read(size)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise RuntimeError(f"pack verification failed for {digest} in {pack_path.name}")


def flush_pack(
    packs_dir: Path,
    con: sqlite3.Connection,
    pack_num: int,
    batch: list[tuple[str, Path, int]],
    delete_loose: bool,
) -> tuple[int, int]:
    pack_name = f"pack-{pack_num:04d}.tar"
    tmp_path = packs_dir / f".{pack_name}.tmp"
    final_path = packs_dir / pack_name
    entries: list[tuple[str, int, int, Path]] = []

    with tarfile.open(tmp_path, mode="w", format=tarfile.USTAR_FORMAT) as tf:
        for digest, src_path, size in batch:
            arcname = f"{digest[:2]}/{digest[2:4]}/{digest}"
            ti = tarfile.TarInfo(name=arcname)
            ti.size = size
            ti.mode = 0o644
            data_offset = tf.fileobj.tell() + 512
            with src_path.open("rb") as src_f:
                tf.addfile(ti, src_f)
            entries.append((digest, data_offset, size, src_path))

    verify_pack(tmp_path, entries)
    os.replace(tmp_path, final_path)

    con.executemany(
        "INSERT OR REPLACE INTO pack_object (sha256, pack_name, data_offset, byte_size) VALUES (?, ?, ?, ?)",
        [(d, pack_name, off, sz) for d, off, sz, _ in entries],
    )
    con.commit()

    deleted = 0
    if delete_loose:
        for _, _, _, src_path in entries:
            try:
                src_path.unlink()
                deleted += 1
            except FileNotFoundError:
                pass
    return len(entries), deleted


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--objects-root", required=True, help="Path to quant_research/objects")
    parser.add_argument("--max-bytes", type=int, default=65536, help="Pack files strictly smaller than this size")
    parser.add_argument("--pack-bytes", type=int, default=1500 * 1024 * 1024, help="Target bytes per tar pack")
    parser.add_argument("--delete-loose", action="store_true", help="Delete loose files after pack verification")
    args = parser.parse_args()

    objects_root = Path(args.objects_root)
    sha_root = objects_root / "sha256"
    packs_dir = objects_root / "packs"
    index_path = packs_dir / "index.sqlite"
    if not sha_root.is_dir():
        raise SystemExit(f"sha256 directory not found: {sha_root}")

    con = init_db(index_path)
    pack_num = next_pack_index(packs_dir)
    t0 = time.time()

    batch: list[tuple[str, Path, int]] = []
    batch_bytes = 0
    total_packed = 0
    total_deleted = 0
    total_packs = 0
    skipped_already_indexed = 0

    existing_digests = {row[0] for row in con.execute("SELECT sha256 FROM pack_object")}

    for d1 in sorted(sha_root.iterdir()):
        if not d1.is_dir() or len(d1.name) != 2:
            continue
        for d2 in sorted(d1.iterdir()):
            if not d2.is_dir() or len(d2.name) != 2:
                continue
            for entry in sorted(os.scandir(d2), key=lambda e: e.name):
                name = entry.name
                if not HEX64.match(name) or not entry.is_file(follow_symlinks=False):
                    continue
                st = entry.stat(follow_symlinks=False)
                if st.st_size >= args.max_bytes:
                    continue
                if name in existing_digests:
                    skipped_already_indexed += 1
                    if args.delete_loose:
                        Path(entry.path).unlink(missing_ok=True)
                        total_deleted += 1
                    continue
                batch.append((name, Path(entry.path), st.st_size))
                batch_bytes += st.st_size + 1024  # tar header overhead
                if batch_bytes >= args.pack_bytes:
                    packed, deleted = flush_pack(packs_dir, con, pack_num, batch, args.delete_loose)
                    total_packed += packed
                    total_deleted += deleted
                    total_packs += 1
                    print(
                        f"[{time.strftime('%H:%M:%S')}] pack-{pack_num:04d}.tar: "
                        f"packed={packed} deleted={deleted} total_packed={total_packed}",
                        flush=True,
                    )
                    pack_num += 1
                    batch = []
                    batch_bytes = 0

    if batch:
        packed, deleted = flush_pack(packs_dir, con, pack_num, batch, args.delete_loose)
        total_packed += packed
        total_deleted += deleted
        total_packs += 1
        print(
            f"[{time.strftime('%H:%M:%S')}] pack-{pack_num:04d}.tar: "
            f"packed={packed} deleted={deleted} total_packed={total_packed}",
            flush=True,
        )

    # Switch SQLite back to DELETE journal mode so read-only SMB clients need no -wal/-shm files.
    con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    con.execute("PRAGMA journal_mode=DELETE")
    con.close()
    print(
        f"PACK_DONE packs={total_packs} packed={total_packed} deleted={total_deleted} "
        f"already_indexed={skipped_already_indexed} elapsed={time.time() - t0:.1f}s",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
