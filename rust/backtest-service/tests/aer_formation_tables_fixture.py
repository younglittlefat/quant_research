"""Compare AER formation Parquet. Usage: OUTPUT SNAPSHOT [TEST_EXECUTABLE]."""
import hashlib
import json
from pathlib import Path
import sys

import pyarrow.parquet as pq

from aer_account_fixture import old_receipt
from trend_base_tables_fixture import compare
from quant_research.adapters.central import CentralStore


def ref(path):
    data = Path(path).read_bytes()
    return {"path":str(path), "sha256":hashlib.sha256(data).hexdigest(), "bytes":len(data)}


root = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
folder = Path(sys.argv[1]).resolve(strict=True)
assert folder.is_relative_to(root.resolve(strict=True))
snapshot = Path(sys.argv[2]).resolve(strict=True)
store = CentralStore(prefix="qr_bt_eng_rust_mig_", archive_root=root)
if len(sys.argv) == 4:
    test_exe = Path(sys.argv[3]).resolve(strict=True)
elif len(sys.argv) == 3 and folder == root / "proofs/aer-formation-tables-f17f0fa1e1344a99886ba89149132d12":
    test_exe = store.resolve("87b3744cab82c30d8dc74eef2f4d43f64d0c3eb0edf75c301d579685eda39097")
else:
    raise SystemExit("Pass the test executable used to generate these tables as the third argument")
old, plan, signed, account = old_receipt()
formation_ref = plan["execution"]["formation_ref"]
raw = Path(formation_ref["path"]).read_bytes()
assert len(raw) == formation_ref["bytes"] and hashlib.sha256(raw).hexdigest() == formation_ref["sha256"]
formation = json.loads(raw)
manifest = json.loads((folder / "tables/manifest.json").read_bytes())
results = {}
for role in ("candidate", "matched", "fixed_dividend"):
    for name, key in (("targets", "targets_ref"), ("receipt", "receipt_ref")):
        actual = folder / "tables" / role / (name + ".parquet")
        identity = ref(actual)
        assert identity["sha256"] == manifest["roles"][role][name]["sha256"]
        assert identity["bytes"] == manifest["roles"][role][name]["bytes"]
        reference = formation["roles"][role][key]
        original = Path(reference["path"])
        original_ref = ref(original)
        assert (original_ref["sha256"], original_ref["bytes"]) == (reference["sha256"], reference["bytes"])
        result = compare(actual, original)
        a, e = pq.ParquetFile(actual).schema, pq.ParquetFile(original).schema
        desc = lambda s: [(s.column(i).name, s.column(i).physical_type, str(s.column(i).logical_type),
                           s.column(i).max_definition_level) for i in range(len(s))]
        if desc(a) != desc(e):
            result["mismatches"].append({"field":"parquet_physical_schema", "actual":str(desc(a)), "expected":str(desc(e))})
        results[role + "/" + name] = result
passed = all(not result["mismatches"] for result in results.values())
proof = {"schema":"qr-aer-formation-tables-comparison-v1", "environment":"engineering",
         "status":"passed" if passed else "different", "original_run_id":signed["run_id"],
         "original_artifact_sha256":signed["artifact_ref"]["sha256"],
         "scope":"three formed roles, targets and signal receipts; no account execution", "results":results}
path = folder / "comparison.json"
with path.open("x", encoding="utf8", newline="\n") as out:
    json.dump(proof, out, ensure_ascii=False, sort_keys=True, indent=2)
    out.write("\n")
files = [path, folder / "test.log", folder / "tables/manifest.json", snapshot / "source-manifest.json", Path(__file__).resolve()]
files += list((folder / "tables").glob("*/*.parquet"))
files += list((snapshot / "rust/backtest-service/src").glob("*.rs"))
files += [snapshot / "rust/backtest-service/tests/aer_formation_tables_check.rs",
          snapshot / "rust/backtest-service/Cargo.toml", snapshot / "rust/backtest-service/Cargo.lock",
          Path(__file__).with_name("trend_base_tables_fixture.py"), Path(__file__).with_name("aer_account_fixture.py")]
files.append(test_exe)
refs = [ref(p) for p in files]
store.archive_evidence([{"path":x["path"], "sha256":x["sha256"]} for x in refs], snapshot)
for item in refs:
    checked = ref(store.resolve(item["sha256"]))
    assert checked["sha256"] == item["sha256"] and checked["bytes"] == item["bytes"]
print("status", proof["status"], "proof_sha256", ref(path)["sha256"],
      "mismatches", {k:len(v["mismatches"]) for k,v in results.items()},
      "cells", sum(v["cells_checked"] for v in results.values()))
sys.exit(0 if passed else 1)
