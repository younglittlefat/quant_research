"""Recover the fixed engineering input set using verified NAS objects and API."""
import argparse
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash

OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")
SNAPSHOTS = {
    "etf": "88947b64aeb64d71990415f15ce7cf911f3c52bc3a7efec3ca5dd90eeebaabe7",
    "stocks": "db7d26b003297567a66585ab93f8e32b60f26dc6b968832db1f181c645a75ca4",
    "fire": "f91b55411da8343b2ca6f012fed17689a9d80a622e247491e9f6459a362cdff7",
    "fsta": "85c53e4eaa905736d0f26f6046076ca04720f9fb77c91a6443e0096f78cd3af0",
    "aer_execution": "14d2752b5260c207d6e4f856de71f0d18b473a4100c3d0fef0b2f787fffe5d25",
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--only', choices=list(SNAPSHOTS))
    args = parser.parse_args()
    store = CentralStore()
    manifest = json.loads((OUT / "inventory.json").read_bytes())
    digests = {t["sha256"] for s in manifest["samples"] for a in s["accounts"].values()
               for t in a["tables"].values()}
    if not args.only:
        paths = store.resolve_many(digests)
        table_receipt = {"objects": len(paths), "bytes": sum(p.stat().st_size for p in paths.values()),
                         "inventory_sha256": file_hash(OUT/"inventory.json")}
        (OUT/"original-table-verification.json").write_text(json.dumps(table_receipt, indent=2), encoding="utf-8")
        print("original account tables verified", table_receipt, flush=True)
    receipt_path = OUT / 'materialization.json'
    receipts = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else {}
    for name, digest in SNAPSHOTS.items():
        if args.only and name != args.only:
            continue
        source = store.resolve(digest)
        raw = json.loads(source.read_bytes())
        entries = raw["entries"]
        resolved = store.resolve_many(e["sha256"] for e in entries.values())
        total = sum(p.stat().st_size for p in resolved.values())
        if total > 4 * 1024**3:
            raise ValueError("snapshot exceeds frozen read budget")
        root = OUT / "inputs" / name
        root.mkdir(parents=True, exist_ok=True)
        for entry in entries.values():
            dest = (root / entry["file"]).resolve()
            if not dest.is_relative_to(root.resolve()):
                raise ValueError("unsafe snapshot member")
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.copyfile(resolved[entry["sha256"]], dest)
            if file_hash(dest) != entry["sha256"]:
                raise ValueError("snapshot restoration changed bytes")
        if not (root / "manifest.json").exists():
            shutil.copyfile(source, root / "manifest.json")
        snap = Snapshot(root)
        # Snapshot.__init__(verify=True) verifies every member; there is no verify().
        bundle = store.freeze_tree(root)
        receipts[name] = {"original_manifest_sha256": digest, "identity": snap.identity,
                          "bundle": bundle, "files": len(entries), "bytes": total}
        print(name, "verified", len(entries), total, flush=True)
    # Keep the input inventory immutable; engineering receipts do not change it.
    (OUT / "materialization.json").write_text(json.dumps(receipts, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
