"""Prepare and archive a TREND62 Source85 scalar-conversion engineering check.

This is a standalone test fixture, not a financial runner. It reads the
SHA-pinned frozen data and code, launches the separately built Rust comparator,
and archives all test evidence under an isolated CentralStore prefix/root.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import time
import traceback
import uuid

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore

ENGINEERING = Path(r"\\FNOS\backtesting_archive\quant_research\tests\rust-backtest-migration-20261205")
PRODUCTION = Path(r"\\FNOS\backtesting_archive")
PREFIX = "qr_bt_eng_rust_mig_"
WORKSPACE = Path(__file__).resolve().parents[3]
PACKET = Path(r"\\FNOS\backtesting_archive\quant_research\research\research-trend-disagreement-20261118\frozen-v1\TREND62-CONSENSUS-TRANSFER\packet.json")
FROZEN_SRC = PACKET.parent / "src"
EXPECTED_PACKET = "4b5b4c7663631ba122a65e9b61004b909d9b3a501b7b23191ab9428c7aa17eb6"
EXPECTED_BINARY = "57318da654dce9ab67ee067b22b4ee482620de03b4873dc1bbf00d2c5b8f0d84"
EXPECTED_DRIVER = "b9bdadbfecf032b1cf5a71a3dc007cd0303810952d0d2b21ffeafa0444c78ea9"
EXPECTED_CSV = "7693a19cc377bb67179e0a7c9fc86d30318b1e0e313926ca9e5e7bd1d8173585"
FROZEN_HASHES = {
    "quant_research_signal_runtime.trend_deployed": "2a1555e50da38e4a9c6b2b2e1600470984d62f9facf14e0a73434986e24c7ffa",
    "quant_research_signals.trend_deployed": "9bee93edfa515b42e3a56a03889a1a8ca1b17eac266e2d0641f8e11186c9e817",
    "quant_research_signals.trend_components": "1626d6be9f7829228648ce2fd5baf70f5299730b4d9071209a8c7e95f11d5fd6",
}


def identity(path: Path) -> dict:
    digest = hashlib.sha256()
    count = 0
    with path.open("rb") as stream:
        while block := stream.read(1024 * 1024):
            digest.update(block)
            count += len(block)
    return {"path": str(path), "sha256": digest.hexdigest(), "bytes": count}


def write_json(path: Path, value: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")


def main() -> int:
    root = ENGINEERING.resolve(strict=True)
    prod = PRODUCTION.resolve(strict=True)
    if root == prod or not root.is_relative_to(prod / "quant_research" / "tests"):
        raise RuntimeError("engineering root is not isolated")
    store = CentralStore(prefix=PREFIX, archive_root=root)
    eng_objects = (root / "quant_research" / "objects" / "sha256").resolve()
    prod_objects = (prod / "quant_research" / "objects" / "sha256").resolve()
    if eng_objects == prod_objects or not eng_objects.is_relative_to(root):
        raise RuntimeError("engineering object root overlaps production")
    with store.connection() as con, con.cursor() as cur:
        cur.execute("SHOW COLUMNS FROM qr_bt_eng_rust_mig_object")
        if [row[0] for row in cur.fetchall()] != ["sha256", "byte_size", "uri"]:
            raise RuntimeError("engineering object catalog schema differs")

    packet_id = identity(PACKET)
    if packet_id["sha256"] != EXPECTED_PACKET or packet_id["bytes"] != 1354365:
        raise RuntimeError("frozen provider packet differs")
    packet = json.loads(PACKET.read_bytes())
    cohort = packet["cohorts"]["continuous"]
    quote_ref = cohort["references"]["quotes"]
    quote_path = Path(quote_ref["path"])
    quote_id = identity(quote_path)
    if quote_id["sha256"] != quote_ref["sha256"] or quote_id["bytes"] != quote_ref["bytes"]:
        raise RuntimeError("frozen quote identity differs")

    rust_driver = WORKSPACE / "rust/backtest-service/tests/trend_signal_csv_check.rs"
    rust_csv = WORKSPACE / "rust/backtest-service/src/trend_signal_csv.rs"
    binary = root / "trend62-csv-check.exe"
    refs = [identity(Path(__file__).resolve()), identity(rust_driver), identity(rust_csv), identity(binary)]
    if [item["sha256"] for item in refs[1:]] != [EXPECTED_DRIVER, EXPECTED_CSV, EXPECTED_BINARY]:
        raise RuntimeError("Rust source or built executable identity differs")
    if refs[3]["bytes"] != 182784:
        raise RuntimeError("Rust executable byte size differs")
    # Rust executable was independently catalogued by Root; do not just trust
    # a same-named file. Reading it validates archive SHA and byte_size as well.
    if identity(store.resolve(EXPECTED_BINARY))["sha256"] != EXPECTED_BINARY:
        raise RuntimeError("Rust executable archive readback differs")

    sys.path.insert(0, str(FROZEN_SRC))
    from quant_research_signal_runtime import trend_deployed as bridge
    from quant_research_signals import trend_components, trend_deployed

    modules = (bridge, trend_deployed, trend_components)
    frozen_refs = []
    for module in modules:
        path = Path(module.__file__).resolve()
        if not path.is_relative_to(FROZEN_SRC.resolve()):
            raise RuntimeError("loaded signal module is not the frozen source")
        item = identity(path)
        if item["sha256"] != FROZEN_HASHES[module.__name__]:
            raise RuntimeError("frozen signal module hash differs")
        frozen_refs.append(item)

    run_id = uuid.uuid4().hex
    folder = root / "proofs" / f"trend62-csv-scalar-{run_id}"
    folder.mkdir(parents=True, exist_ok=False)
    input_path, output_path = folder / "input.bin", folder / "result.json"
    log_path, proof_path = folder / "run.log", folder / "proof.json"
    start = time.perf_counter()
    try:
        quotes = pd.read_parquet(quote_path)
        quotes = quotes.loc[quotes.source_admitted]
        symbols = cohort["base_policy"]["assets"]
        market = bridge.prepare_market(quotes, symbols)
        records = bytearray(b"QR62CSV1" + b"\0" * 8)
        offsets = []
        count = 0
        fields = ("open", "high", "low", "close", "raw_open", "raw_high", "raw_low",
                  "raw_close", "volume", "amount", "adj_factor")
        for symbol in symbols:
            if symbol not in market.frames:
                continue
            frame = market.frames[symbol]
            rows = quotes.loc[(quotes.ts_code == symbol) & quotes.observed_close.notna()].sort_values(
                "trade_date").set_index("trade_date").reindex(frame.index)
            if len(rows) != len(frame) or rows.observed_close.isna().any():
                raise RuntimeError("prepared observed rows do not match frozen frame")
            for field in fields:
                if field in ("open", "high", "low", "close"):
                    source = rows["observed_" + field].to_numpy()
                    factor = rows.observed_adj_factor.to_numpy()
                elif field.startswith("raw_"):
                    source = rows["observed_" + field[4:]].to_numpy()
                    factor = np.ones(len(rows))
                elif field == "volume":
                    source, factor = rows.observed_vol.to_numpy(), np.full(len(rows), 100.0)
                elif field == "amount":
                    source, factor = rows.observed_amount.to_numpy(), np.full(len(rows), 1000.0)
                else:
                    source, factor = rows.observed_adj_factor.to_numpy(), np.ones(len(rows))
                expected = frame[field].to_numpy()
                if not (np.isfinite(source).all() and np.isfinite(factor).all() and np.isfinite(expected).all()):
                    raise RuntimeError("non-finite scalar in restricted CSV fixture")
                offsets.append({"symbol": symbol, "field": field, "start": count, "count": len(rows)})
                for left, right, result in zip(source, factor, expected, strict=True):
                    records.extend(struct.pack("<ddd", float(left), float(right), float(result)))
                count += len(rows)
        if count != 323081:
            raise RuntimeError(f"unexpected source85 record count: {count}")
        struct.pack_into("<Q", records, 8, count)
        with input_path.open("xb") as stream:
            stream.write(records)
        if identity(quote_path) != quote_id:
            raise RuntimeError("frozen source changed during preparation")

        input_id = identity(input_path)
        store.archive_evidence([{"path": r["path"], "sha256": r["sha256"]}
                                for r in [*refs, *frozen_refs, input_id]], WORKSPACE)
        archived_input = store.resolve(input_id["sha256"])
        if identity(archived_input)["bytes"] != input_id["bytes"]:
            raise RuntimeError("input archive readback differs")
        launch = time.perf_counter()
        completed = subprocess.run([str(binary), str(archived_input), str(output_path)],
                                   cwd=WORKSPACE, capture_output=True, text=True, check=False)
        elapsed = time.perf_counter() - launch
        log_path.write_text(json.dumps({"returncode": completed.returncode, "stdout": completed.stdout,
                                       "stderr": completed.stderr}, ensure_ascii=False, indent=2) + "\n",
                            encoding="utf-8")
        result = json.loads(output_path.read_bytes()) if output_path.is_file() else None
        accepted = (completed.returncode == 0 and result is not None
                    and result.get("schema") == "qr-trend-csv-scalar-check-v1"
                    and result.get("records") == count and result.get("mismatches") == 0
                    and result.get("errors") == 0 and result.get("status") == "passed")
        proof = {
            "schema": "qr-trend-source85-csv-engineering-proof-v1", "run_id": run_id,
            "status": "passed" if accepted else "failed", "environment": "engineering",
            "engineering_archive_root": str(root), "engineering_prefix": PREFIX,
            "source_packet": packet_id, "quotes": quote_id, "frozen_modules": frozen_refs,
            "rust_driver": refs[1], "rust_csv": refs[2], "rust_executable": refs[3],
            "generator": refs[0], "input": input_id, "result": result,
            "result_ref": identity(output_path) if output_path.is_file() else None,
            "run_log": identity(log_path), "field_offsets": offsets,
            "record_count": count, "subprocess_returncode": completed.returncode,
            "conversion_wall_seconds": elapsed, "total_wall_seconds": time.perf_counter() - start,
            "platform": platform.platform(), "python": sys.version, "python_executable": sys.executable,
            "pandas": pd.__version__, "numpy": np.__version__,
            "scope": "observed Source85 CSV scalar conversion only; no signal eligibility or financial account replay",
            "limitations": cohort["limitations"],
        }
        write_json(proof_path, proof)
        artifacts = [identity(log_path), identity(proof_path)]
        if output_path.is_file():
            artifacts.append(identity(output_path))
        store.archive_evidence([{"path": r["path"], "sha256": r["sha256"]} for r in artifacts], WORKSPACE)
        for ref in artifacts:
            readback = identity(store.resolve(ref["sha256"]))
            if readback["bytes"] != ref["bytes"]:
                raise RuntimeError("engineering result archive byte count differs")
        print(json.dumps({"run_id": run_id, "status": proof["status"], "records": count,
                          "result": result, "input_sha256": input_id["sha256"],
                          "proof": identity(proof_path), "archive_readback": True}, ensure_ascii=False))
        return 0 if accepted else 1
    except Exception:
        # Preserve the exception within the independent engineering root. A
        # failed archive remains an explicit error rather than local fallback.
        if not log_path.exists():
            log_path.write_text(traceback.format_exc(), encoding="utf-8")
            log_ref = identity(log_path)
            store.archive_evidence([{"path": log_ref["path"], "sha256": log_ref["sha256"]}], WORKSPACE)
        raise


if __name__ == "__main__":
    raise SystemExit(main())
