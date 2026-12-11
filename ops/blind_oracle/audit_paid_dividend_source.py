"""Bounded, no-account audit of the two already frozen main-board source packets.

This is evidence inspection, not a feature builder or PIT admission certificate.
It neither queries vendor data nor enumerates NAS catalogs. Run with this checkout
on PYTHONPATH and an explicit D-drive output; --archive uses the existing API.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import pandas as pd

from quant_research.adapters.central import CentralStore, artifact_file_identity
from quant_research_blind_oracle.adapters.market import verified, WINDOWS
from quant_research_blind_oracle.adapters.trend_mainboard import STOCK, SUPPLEMENT, main_directory


def ref(data):
    return {"sha256": sha256(data).hexdigest(), "bytes": len(data)}


def rows(frame):
    return json.loads(frame.to_json(orient="records"))


def dates(values):
    values = values.dropna().astype(str)
    values = values[values.ne("")]
    return {"nonnull": len(values), "min": min(values) if len(values) else None,
            "max": max(values) if len(values) else None}


def event_summary(frame):
    frame = frame.copy()
    for name in ("ann_date", "imp_ann_date", "pay_date", "record_date", "ex_date", "div_listdate"):
        frame[name] = frame[name].astype("string")
    positive = pd.to_numeric(frame.cash_div_tax, errors="coerce").gt(0)
    share = frame[["stk_div", "stk_bo_rate", "stk_co_rate"]].gt(0).any(axis=1)
    masks = {
        "cash_positive": positive,
        "cash_unknown": frame.cash_div_tax.isna(),
        "cash_explicit_zero": frame.cash_div_tax.eq(0),
        "positive_cash_pay_missing": positive & frame.pay_date.isna(),
        "positive_cash_record_missing": positive & frame.record_date.isna(),
        "positive_cash_ex_missing": positive & frame.ex_date.isna(),
        "share_positive_unlock_missing": share & frame.div_listdate.isna(),
        "positive_cash_future_payment_after_cutoff": positive & frame.pay_date.gt("20261207"),
        "implementation_after_proposal": frame.imp_ann_date.gt(frame.ann_date),
        "implementation_at_or_after_payment": positive & frame.imp_ann_date.ge(frame.pay_date),
        "implementation_clock_missing": frame.imp_ann_date.isna(),
    }
    if "overlapping_implementation" in frame:
        masks["overlapping_implementation"] = frame.overlapping_implementation.eq(True)
    return {"rows": len(frame), "columns": list(frame),
            "dates": {k: dates(frame[k]) for k in ("ann_date", "imp_ann_date", "pay_date", "ex_date")},
            "counts": {k: int(v.sum()) for k, v in masks.items()},
            "examples": {k: rows(frame[v].head(2)) for k, v in masks.items() if k != "cash_positive"}}


def audit_packet(digest):
    path = verified(digest)  # actual source bytes, not a filename assertion
    evidence = {"source": {"sha256": digest, "bytes": path.stat().st_size}, "members": {}}
    raw_rows, pages, empty_codes, payloads = [], [], [], {}
    with ZipFile(path) as packet:
        hashes = json.loads(packet.read("member_hashes.json"))

        def read(name):
            data = packet.read(name)
            identity = ref(data)
            assert hashes[name] == identity, name
            evidence["members"][name] = identity
            return data

        metadata = json.loads(read("metadata.json"))
        evidence["metadata"] = {k: metadata[k] for k in
                                ("schema", "start", "cutoff", "clock", "limitations", "corporate_actions")
                                if k in metadata}
        read("directory.json")
        directory = main_directory(packet)
        frame = pd.read_parquet(BytesIO(read("implemented_dividends.parquet")))
        frame = frame[frame.entity_id.isin(directory)]
        evidence["normalized"] = event_summary(frame)
        evidence["normalized"]["known_at_equals_imp_ann_date"] = bool(frame.known_at.eq(frame.imp_ann_date).all())
        evidence["directory"] = {"reconciled_mainboard_entities": len(directory),
            "with_delisting_boundary": sum(bool(r["delisting_exclusive"]) for r in directory.values()),
            "without_normalized_events": len(set(directory) - set(frame.entity_id)),
            "without_normalized_events_examples": sorted(set(directory) - set(frame.entity_id))[:5]}
        raw_names = sorted(n for n in packet.namelist() if re.fullmatch(
            r"raw/dividend/(?:60\d{4}\.SH|00\d{4}\.SZ)\.zip", n))
        for name in raw_names:
            with ZipFile(BytesIO(read(name))) as raw:
                manifest = json.loads(raw.read("pages.json"))
                total = 0
                for page in manifest:
                    data = raw.read(page["member"])
                    assert ref(data) == {"sha256": page["sha256"], "bytes": page["bytes"]}, name
                    response = json.loads(data)
                    assert response["code"] == 0
                    fields, items = response["data"]["fields"], response["data"]["items"]
                    assert len(items) == page["rows"]
                    total += len(items)
                    pages.append({"member": name, **page})
                    payloads[name + "/" + page["member"]] = sha256(json.dumps(
                        response["data"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
                    for i, item in enumerate(items):
                        row = dict(zip(fields, item))
                        row.update(raw_member=name, page=page["member"], row_index=i,
                                   page_sha256=page["sha256"], captured_at=page["fetched_at"])
                        raw_rows.append(row)
                if not total:
                    empty_codes.append(name)
        evidence["raw_pages"] = pages
        evidence["raw_empty_responses"] = empty_codes
        # These other frozen notices are retained as references, not assumed to
        # establish dividend publication clocks. No new URL retrieval occurs.
        evidence["notice_members"] = [n for n in packet.namelist() if n.startswith("raw/notices/")]
    raw = pd.DataFrame(raw_rows)
    implemented = raw[raw.div_proc.eq("实施")]
    evidence["raw"] = event_summary(implemented)
    evidence["raw"].update(all_state_rows=len(raw), packets=len(raw_names), pages=len(pages),
        capture_min=min(p["fetched_at"] for p in pages), capture_max=max(p["fetched_at"] for p in pages),
        max_page_rows=max(p["rows"] for p in pages),
        at_declared_limit=sum(p["rows"] >= p["params"]["limit"] for p in pages),
        fields=sorted(set().union(*(set(p["fields"]) for p in pages))),
        states=dict(Counter(raw.div_proc)))
    positive = implemented.cash_div_tax.gt(0)
    evidence["raw"]["early_warmup"] = {}
    for label, first in (("one_year", "20090104"), ("three_year", "20070104")):
        warm = implemented[positive & implemented.pay_date.ge(first) & implemented.pay_date.lt("20100104")]
        evidence["raw"]["early_warmup"][label] = {"rows": len(warm), "source_codes": warm.ts_code.nunique(),
                                                    "examples": rows(warm.head(2))}
    return evidence, payloads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    assert args.output.resolve().drive.upper() == "D:"
    root = Path(__file__).resolve().parents[2]
    evidence = {"schema": "r107-paid-dividend-feasibility-inspection-v1",
        "started_at": datetime.now(timezone.utc).isoformat(), "admitted": False,
        "scope": "Two fixed packets only; no vendor request, NAS catalog census, campaign, or account run.",
        "environment": {"python": sys.executable, "repo": str(root), "temp": os.environ.get("TEMP"),
                        "tmp": os.environ.get("TMP")},
        "windows": {**WINDOWS, "V3-Early-with-supplement": ("2010-01-04", "2017-12-29")},
        "sources": {}}
    payloads = {}
    for label, digest in (("stock", STOCK), ("early", SUPPLEMENT)):
        evidence["sources"][label], payloads[label] = audit_packet(digest)
        print(label, evidence["sources"][label]["raw"]["rows"], "implemented raw rows", flush=True)
    common = sorted(payloads["stock"].keys() & payloads["early"].keys())
    changed = [n for n in common if payloads["stock"][n] != payloads["early"][n]]
    evidence["capture_comparison"] = {"common_pages": len(common), "changed_data_pages": len(changed),
                                      "changed_examples": changed[:10],
                                      "meaning": "Two late snapshots are not a historical release chain."}
    evidence["inspected_code"] = {str(p.relative_to(root)).replace("\\", "/"): artifact_file_identity(p)
        for p in [Path(__file__).resolve(), *(root / name for name in (
            "src/quant_research/adapters/stock_source_freeze.py", "src/quant_research_signals/fire.py",
            "src/quant_research_blind_oracle/adapters/trend_mainboard.py",
            "src/quant_research_blind_oracle/adapters/market.py", "src/quant_research_blind_oracle/oracle.py",
            "src/quant_research_blind_oracle/schema.py"))]}
    evidence["finished_at"] = datetime.now(timezone.utc).isoformat()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")
    identity = artifact_file_identity(args.output)
    if args.archive:
        store = CentralStore()
        # Verify existing catalog shape without creating or migrating tables.
        with store.connection() as con, con.cursor() as cursor:
            cursor.execute("SHOW COLUMNS FROM qr_object")
            assert [r[0] for r in cursor.fetchall()] == ["sha256", "byte_size", "uri"]
        counts = store.archive_evidence([dict(identity, path=str(args.output))], args.output.parent)
        restored = store.resolve(identity["sha256"])
        assert artifact_file_identity(restored) == identity
        print(json.dumps({"evidence_ref": identity, "archive": counts, "readback": str(restored)}))
    else:
        print(json.dumps({"evidence_ref": identity, "archived": False}))


if __name__ == "__main__":
    main()
