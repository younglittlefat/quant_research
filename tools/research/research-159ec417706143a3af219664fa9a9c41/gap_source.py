"""Freeze retained 159919 daily ETF open/close observations before target inspection."""
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = "research-159ec417706143a3af219664fa9a9c41"
ART = ROOT / "artifacts/research-sessions" / RUN
m = read_json(ART / "contract.json")
with Snapshot.reuse_scope():
    q = Snapshot(m["benchmarks"]["deployed"]["config"]["snapshot_root"]).table("etf_quotes")
q = q[(q.ts_code == "159919.SZ") & (q.trade_date >= "2021-07-01") & (q.trade_date <= "2023-12-29")].copy()
q["trade_date"] = pd.to_datetime(q.trade_date)
q = q.sort_values("trade_date")
assert len(q) == 609 and q.observed_quote.all() and q.eligible.all()
for c in ("raw_open", "raw_close", "raw_pre_close"):
    assert np.isfinite(q[c]).all() and q[c].gt(0).all()
cols = ["trade_date", "raw_open", "raw_close", "raw_pre_close"]
path = ART / "gap-quotes.parquet"
q[cols].to_parquet(path, index=False)
write_json(ART / "gap-source.json", {"quote_ref": session.reference(path),
    "code": "159919.SZ", "rows": len(q),
    "unit": "CNY per ETF share; raw_open/raw_close/raw_pre_close are retained same-vintage unadjusted trading prices",
    "clock": "T open and close known at T close; T+1 or T+2 execution only; first-vintage PIT unresolved",
    "first_publication_certified": False, "candidate_targets_computed": False,
    "candidate_returns_computed": False})
print({"rows": len(q), "min_open": float(q.raw_open.min())})