"""Describe or restore one verified regular file from a retired worktree package.

This is a maintenance reader, not a worktree recreation or research entry point.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import subprocess
import sys
import tarfile
import tempfile


ZSTD = Path(r"D:\miniconda3\Library\bin\zstd.exe")
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)
SHA256 = re.compile(r"[0-9a-fA-F]{64}\Z")


class RestoreError(Exception):
    pass


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(4 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def no_reparse_components(path: Path) -> None:
    # Check parents first so lstat never traverses a known reparse parent.
    for component in [*reversed(path.parents), path]:
        if not os.path.lexists(component):
            continue
        attributes = getattr(os.lstat(component), "st_file_attributes", 0)
        if attributes & REPARSE:
            raise RestoreError(f"reparse path is not followed: {component}")


def relative_name(raw: str) -> str:
    name = raw.replace("/", "\\")
    win = PureWindowsPath(name)
    if (
        not name
        or "\x00" in name
        or ":" in name
        or win.is_absolute()
        or win.drive
        or any(part in ("", ".", "..") for part in name.split("\\"))
    ):
        raise RestoreError("relative-path must name exactly one safe manifest path")
    return name


def manifest_row(manifest: Path, wanted: str) -> dict:
    match = None
    with gzip.open(manifest, "rt", encoding="utf-8") as rows:
        for line in rows:
            row = json.loads(line)
            if row.get("relative_path") == wanted:
                if match is not None:
                    raise RestoreError("duplicate relative path in manifest")
                match = row
    if match is None:
        raise RestoreError("relative path not present in manifest")
    return match


def archive_for_row(manifest: Path, row: dict) -> Path:
    if row.get("type") != "file":
        raise RestoreError("only regular-file rows may be written")
    sha = row.get("sha256")
    member = row.get("object_member")
    size = row.get("bytes")
    if not isinstance(sha, str) or not SHA256.fullmatch(sha) or member != sha:
        raise RestoreError("file SHA or object_member is invalid")
    if type(size) is not int or size < 0:
        raise RestoreError("file byte length is invalid")
    raw_archive = row.get("object_archive")
    if not isinstance(raw_archive, str):
        raise RestoreError("object_archive is absent")
    archive = Path(raw_archive)
    closure = manifest.parent.parent
    if not archive.is_absolute() or archive.name != "objects.tar.zst":
        raise RestoreError("object archive is not an absolute preservation archive")
    no_reparse_components(archive)
    if not archive.is_file() or archive.parent.parent.resolve(strict=True) != closure.resolve(strict=True):
        raise RestoreError("object archive lies outside this packed-preservation closure")
    return archive


def stream_member(archive: Path, row: dict, output: Path) -> tuple[str, int]:
    member_name = row["object_member"]
    expected_size = row["bytes"]
    digest = hashlib.sha256()
    copied = 0
    found = False
    process = subprocess.Popen(
        [str(ZSTD), "-d", "-c", "--no-progress", str(archive)],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        assert process.stdout is not None
        with tarfile.open(fileobj=process.stdout, mode="r|") as members:
            for info in members:
                if info.name != member_name:
                    continue
                if not info.isfile() or info.size != expected_size:
                    raise RestoreError("archive member type or byte length differs from manifest")
                source = members.extractfile(info)
                if source is None:
                    raise RestoreError("regular archive member cannot be read")
                with source, output.open("wb") as sink:
                    for chunk in iter(lambda: source.read(4 * 1024 * 1024), b""):
                        digest.update(chunk)
                        sink.write(chunk)
                        copied += len(chunk)
                found = True
                break
    finally:
        if process.stdout is not None:
            process.stdout.close()
        if process.poll() is None:
            process.terminate()  # Stop after the selected member; do not scan the full package.
        process.wait()
    if not found:
        raise RestoreError("object_member not found in archive")
    if copied != expected_size or digest.hexdigest() != row["sha256"]:
        raise RestoreError("restored member SHA-256 or byte length mismatch")
    return digest.hexdigest(), copied


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, help="one all-original-paths.jsonl.gz")
    parser.add_argument("relative_path", help="exact original relative path")
    parser.add_argument("--manifest-sha256", help="SHA-256 of the raw gzip manifest bytes")
    parser.add_argument("--out", type=Path, help="write one regular file; refuses overwrite")
    args = parser.parse_args()
    try:
        manifest = args.manifest.absolute()
        wanted = relative_name(args.relative_path)
        if manifest.name != "all-original-paths.jsonl.gz" or manifest.parent.parent.name != "packed-preservation":
            raise RestoreError("manifest is not a packed-preservation root manifest")
        no_reparse_components(manifest)
        if not manifest.is_file():
            raise RestoreError("manifest does not exist as a regular file")
        if args.out is not None and args.manifest_sha256 is None:
            raise RestoreError("--out requires --manifest-sha256 from the pinned Git reference")
        authenticated = False
        if args.manifest_sha256 is not None:
            if not SHA256.fullmatch(args.manifest_sha256):
                raise RestoreError("manifest SHA-256 must have 64 hex characters")
            if sha256_file(manifest) != args.manifest_sha256.lower():
                raise RestoreError("raw gzip manifest SHA-256 mismatch")
            authenticated = True
        row = manifest_row(manifest, wanted)
        description = {
            "relative_path": wanted,
            "row_type": row.get("type"),
            "manifest_authenticated": authenticated,
            "restorable_regular_file": row.get("type") == "file",
            "sha256": row.get("sha256") if row.get("type") == "file" else None,
            "bytes": row.get("bytes") if row.get("type") == "file" else None,
            "link_target": row.get("target") if row.get("type") == "link" else None,
        }
        if args.out is None:
            print(json.dumps(description, ensure_ascii=False))
            return 0
        archive = archive_for_row(manifest, row)
        output = args.out.absolute()
        no_reparse_components(output.parent)
        if not output.parent.is_dir() or os.path.lexists(output):
            raise RestoreError("output parent is absent or output already exists")
        temp_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=".retired-restore-", dir=output.parent, delete=False
            ) as temp:
                temp_name = Path(temp.name)
            digest, copied = stream_member(archive, row, temp_name)
            if os.path.lexists(output):
                raise RestoreError("output appeared while reading archive")
            # Windows os.rename refuses an existing destination; never use os.replace.
            os.rename(temp_name, output)
            temp_name = None
            description.update({"out": str(output), "written_sha256": digest, "written_bytes": copied})
            print(json.dumps(description, ensure_ascii=False))
            return 0
        finally:
            if temp_name is not None and os.path.lexists(temp_name):
                os.unlink(temp_name)
    except (OSError, ValueError, tarfile.TarError, RestoreError) as error:
        parser.exit(2, f"restore refused: {error}\n")


if __name__ == "__main__":
    sys.exit(main())
