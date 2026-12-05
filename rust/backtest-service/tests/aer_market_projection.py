"""Freeze the old AER adapter's market inputs; never execute an account."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot
from quant_research.core.experiment import canonical_hash
from quant_research_backtest_service.jobs import MySQLJobs
from quant_research_backtest_service.protocol import PlanRegistry, verify_attestation


def digest_panel(arrays, flags=None):
    h = hashlib.sha256()
    shape = arrays[0].shape
    for row in range(shape[0]):
        for col in range(shape[1]):
            if flags is not None:
                h.update(b"\x01" if bool(flags[row, col]) else b"\x00")
            for array in arrays:
                value = float(array[row, col])
                h.update(b"\x01" + struct.pack("<d", value) if math.isfinite(value) else b"\x00")
    return h.hexdigest()


def main():
    started = time.monotonic()
    release = Path(os.environ["LOCALAPPDATA"]) / "QuantResearch/BacktestEngineering/releases/aer-reconstruction-02"
    settings = json.loads((release / "installation.json").read_bytes())
    store = CentralStore(prefix=settings["store_prefix"], archive_root=settings["archive_root"])
    job = MySQLJobs(store, "engineering").get("b6127b04957746dab2d999dcf69525ee")
    plan = PlanRegistry([], plan_dir=release / "plans").get(job["trial_id"], job["definition_sha256"], "research")
    assert canonical_hash(plan) == job["plan_sha256"] == "f585d0f05e025ecef1a8ec712cf693fddf96a788bd2ff9603d90ce09bc4baa3e"
    receipt = verify_attestation(job["attestation"], {settings["key_id"]: settings["public_key_hex"]},
        environment="engineering", run_id=job["run_id"], trial_id=plan["trial_id"], task_id=plan["task_id"],
        lane=plan["lane"], definition_sha256=plan["definition_sha256"], plan_revision=plan["plan_revision"],
        build_sha256=settings["build_sha256"], plan_sha256=job["plan_sha256"], expected_accounts=plan["accounts"],
        resolve_many=store.resolve_many,
        resolve_expected=lambda sizes: store.resolve_many(sizes, expected_sizes=sizes, io_workers=4))
    market_ref = plan["execution"]["market_plan_ref"]
    data = Path(market_ref["path"]).read_bytes()
    assert len(data) == market_ref["bytes"] and hashlib.sha256(data).hexdigest() == market_ref["sha256"]
    market = json.loads(data)["execution"]
    def read_pinned(ref):
        raw = Path(ref["path"]).read_bytes()
        assert len(raw) == ref["bytes"] and hashlib.sha256(raw).hexdigest() == ref["sha256"]
        return raw
    formation = json.loads(read_pinned(plan["execution"]["formation_ref"]))
    source = json.loads(read_pinned(market["aer_inputs_ref"]))
    catalog = json.loads(read_pinned(formation["market_catalog_ref"]))
    assert source["snapshot_identity"] == catalog["snapshot_identity"] and not catalog.get("exact_original_representative", False)
    snap = Snapshot(Path(source["snapshot_root"]))
    assert snap.identity == source["snapshot_identity"]
    engine_ref = source["engine_ref"]
    read_pinned(engine_ref)
    assert engine_ref["sha256"] == market["aer_account_source_sha256"]
    for name, expected in {
        "lanes/aer_deployed.py": "cd17fd7920410146a1a1035744deedbb7f4c8a92c0cfd5ab0b1610256b55b3dd",
        "lanes/etf.py": "7e7f361ab9a7a22ed1fcda47032367749348fecd6be7b467bd7763d61afd19cf",
        "markets/etf_account.py": "d2726fab1b8602be20280af2775d280d03c7987ee4cdaca57a9f378ed738f7b2",
    }.items():
        assert hashlib.sha256((Path(__file__).resolve().parents[3] / "src/quant_research" / name).read_bytes()).hexdigest() == expected
    spec = importlib.util.spec_from_file_location("frozen_aer_market", engine_ref["path"])
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    target_ref = formation["roles"]["deployed"]["targets_ref"]
    read_pinned(target_ref)
    targets = pd.read_parquet(target_ref["path"]).set_index("formation_date").rename_axis(None)
    adapter = module.ActualDailyETF(snap, targets, 50000., {"catalog": formation["market_catalog_ref"]})
    mark_rows = snap.table("execution_marks").copy()
    mark_rows.trade_date = pd.to_datetime(mark_rows.trade_date)
    def panel(name):
        return mark_rows.pivot(index="trade_date", columns="ts_code", values=name).reindex(index=targets.index, columns=targets.columns)
    adapter.session = {"clock": "first_tradable_print", "eligible": panel("eligible").eq(True),
                       "valuation_open": panel("valuation_open"), "valuation_close": panel("valuation_close")}
    codes = targets.columns.tolist()
    dates = [str(x.date()) for x in targets.index]
    quotes = [adapter.quotes[key].loc[targets.index, codes].to_numpy()
              for key in ("open", "close", "pre_close", "volume")]
    flags = adapter.session["eligible"].loc[targets.index, codes].to_numpy()
    marks = [adapter.session[key].loc[targets.index, codes].to_numpy()
             for key in ("valuation_open", "valuation_close")]
    result = {"schema": "qr-aer-old-market-projection-v1", "environment": "engineering",
              "scope": "read-only source projection; no account execution",
              "run_id": job["run_id"], "signed_artifact_sha256": receipt["artifact_ref"]["sha256"],
              "plan_sha256": job["plan_sha256"], "dates": dates, "codes": codes,
              "quotes_sha256": digest_panel(quotes), "marks_sha256": digest_panel(marks, flags),
              "dividends": [{k: (float(row[k]) if k == "cash_per_share" else
                  str(pd.Timestamp(row[k]).date()) if k in ("record_date", "ex_date", "pay_date") else row[k]) for k in
                  ("event_id", "ts_code", "record_date", "ex_date", "pay_date", "cash_per_share", "status", "action_type")}
                  for _, row in adapter.dividends.iterrows()],
              "split_events": [{**{k: e[k] for k in ("event_id", "ts_code", "record_date", "effective_date",
                  "known_date", "status", "source_uri", "source_sha256", "ratio")},
                  "rounding": None if e.get("rounding") == "exact_integer" else e.get("rounding")}
                  for e in adapter.splits],
              "dividend_basis": {key: {"ts_code": event["ts_code"], "record_date": event["record_date"],
                  "ratio": event["ratio"], "rounding": event.get("rounding")} for key, event in adapter.basis.items()},
              "target_event_dates": dates,
              "clock": adapter.session["clock"], "numpy": np.__version__, "pandas": pd.__version__,
              "seconds": time.monotonic() - started}
    path = Path(sys.argv[1])
    with path.open("x", encoding="utf8", newline="\n") as out:
        json.dump(result, out, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        out.write("\n")
    print("market projection", len(dates), "sessions", len(codes), "codes", len(result["dividends"]),
          "dividends", len(result["split_events"]), "splits", "sha256", hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
