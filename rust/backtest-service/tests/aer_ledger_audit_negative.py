"""Verify a modified NAV is rejected even with an updated file digest.

Uses copies of an existing engineering book. No account is executed and no
original ledger is changed.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

import pyarrow as pa
import pyarrow.parquet as pq

from quant_research.adapters.central import CentralStore


def ref(path):
    data = path.read_bytes()
    return {"path":str(path), "sha256":hashlib.sha256(data).hexdigest(), "bytes":len(data)}


root = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
source = root / "proofs/aer-real-tables-f0ffa29826ca44598b825f43291fa638/tables"
folder = root / "proofs" / ("aer-ledger-negative-" + uuid.uuid4().hex)
folder.mkdir(exist_ok=False)
tables = folder / "tables"
tables.mkdir()
for p in source.glob("*.parquet"):
    shutil.copyfile(p, tables / p.name)
receipt = json.loads((source / "receipt.json").read_bytes())
daily = pq.read_table(tables / "daily_equity.parquet")
index = daily.schema.get_field_index("nav_cny")
values = daily.column(index).to_pylist()
values[500] += 1.0
daily = daily.set_column(index, daily.schema.field(index), pa.array(values, type=daily.schema.field(index).type))
pq.write_table(daily, tables / "daily_equity.parquet", compression="snappy")
changed = ref(tables / "daily_equity.parquet")
receipt["tables"]["daily_equity"] = {"sha256":changed["sha256"], "bytes":changed["bytes"]}
(tables / "receipt.json").write_text(json.dumps(receipt, sort_keys=True, separators=(",", ":")), encoding="utf8")
env = dict(os.environ)
env.update(QR_AER_AUDIT_TABLE_ROOT=str(tables), QR_AER_AUDIT_RECEIPT_SHA=ref(tables / "receipt.json")["sha256"],
           QR_AER_AUDIT_OUTPUT=str(folder / "unexpected-success.json"))
proc = subprocess.run([os.environ["QR_AER_AUDIT_BINARY"], "audit_frozen_aer_ledger", "--ignored", "--exact", "--nocapture"],
    env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
(folder / "stdout.log").write_bytes(proc.stdout)
(folder / "stderr.log").write_bytes(proc.stderr)
passed = proc.returncode != 0 and b"aer_audit_financial_mismatch" in proc.stderr and not (folder / "unexpected-success.json").exists()
proof = {"schema":"qr-aer-ledger-negative-v1", "status":"passed" if passed else "failed",
         "scope":"altered NAV with matching new digest must fail independent accounting audit",
         "original_receipt_sha256":ref(source / "receipt.json")["sha256"], "modified_receipt":ref(tables / "receipt.json"),
         "modified_table":changed, "returncode":proc.returncode}
(folder / "proof.json").write_text(json.dumps(proof, sort_keys=True, indent=2) + "\n", encoding="utf8")
refs = [ref(p) for p in folder.rglob("*") if p.is_file()] + [ref(Path(__file__).resolve())]
store = CentralStore(prefix="qr_bt_eng_rust_mig_", archive_root=root)
store.archive_evidence([{"path":x["path"], "sha256":x["sha256"]} for x in refs], Path(__file__).resolve().parents[3])
for item in refs:
    checked = ref(store.resolve(item["sha256"]))
    assert checked["sha256"] == item["sha256"] and checked["bytes"] == item["bytes"]
print("negative audit",proof["status"],"proof_sha256",ref(folder / "proof.json")["sha256"])
sys.exit(0 if passed else 1)
