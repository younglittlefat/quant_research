# One-file retired worktree recovery

`restore_retired_worktree_file.py` describes one original path from a verified `all-original-paths.jsonl.gz`. Description is the default and is marked unauthenticated unless `--manifest-sha256` is supplied. For a byte restore, provide `--out` and the manifest SHA-256 pinned in Git references; the tool hashes the raw gzip file before reading any rows. It refuses an existing output, writes only a regular-file row, verifies the selected tar member's SHA-256 and length, and never calls `extractall` or recreates a worktree.

```powershell
python tools/maintenance/restore_retired_worktree_file.py <manifest> .git
python tools/maintenance/restore_retired_worktree_file.py <manifest> .git --manifest-sha256 <pinned-sha256> --out <new-output-file>
```

The `object_archive` must resolve to an `objects.tar.zst` in the same `packed-preservation` closure. Later manifests may reference an object in an earlier root's archive, so **all seven packages must be retained together**. Recorded reparse links are described by target only and are never followed or restored. This utility does not restore a full D: tree, grant run authorization, or run research code. It uses only Python's standard library and the existing `D:\miniconda3\Library\bin\zstd.exe`.
