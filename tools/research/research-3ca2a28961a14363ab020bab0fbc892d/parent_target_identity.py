"""Compare target-only direct parents without historical account replay."""
from pathlib import Path
import importlib.util
import json
import sys
import pandas as pd
from quant_research.adapters.storage import read_json, write_json, Snapshot
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = "research-3ca2a28961a14363ab020bab0fbc892d"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
CODE = ROOT / "tools/research" / RUN
sys.path.insert(0, str(CODE))
from provider import generate as current_generate

source = read_json(ART / "source-check.json")
mandate = read_json(ART / "contract.json")
returns = pd.read_parquet(source["returns"]["path"]).set_index("trade_date")
observed = pd.read_parquet(source["observed"]["path"]).set_index("trade_date")
returns.index = pd.to_datetime(returns.index)
observed.index = pd.to_datetime(observed.index)
with Snapshot.reuse_scope():
    base = aer_actual.prepare({
        "workspace": ROOT, "config": mandate["benchmarks"]["deployed"]["config"],
        "window": {"start": "2021-07-01", "end": "2023-12-29"},
        "constraints": mandate["constraints"], "execution": mandate["execution"],
    })["targets"]
rows = []
parents = [
    ("AER226-01", "conditional_min_variance", "AER224-05", "covariance_mix",
     ROOT / "tools/research/research-aee5a528de5740fd88718f5b67d62df8/provider.py"),
    ("AER226-02", "bond_tail_veto", "AER223-05", "duration_minvol",
     ROOT / "tools/research/research-1a74de7e680c4d6797bff8270c237f8c/provider.py"),
]
for item, kind, old_item, old_kind, path in parents:
    spec = importlib.util.spec_from_file_location("parent_" + item, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fresh, _ = current_generate(base, returns, observed, kind)
    old, _ = module.generate(base, returns, observed, old_kind)
    pd.testing.assert_frame_equal(fresh["matched"], old["information"])
    rows.append({"candidate": item, "direct_parent": old_item,
                 "matched_equals_frozen_parent_609x44": True,
                 "original_provider": session.reference(path),
                 "parent_kind": old_kind, "account_replays": 0})
write_json(REPORT / "receipts/direct-parent-target-identity.json", {"rows": rows})
print(json.dumps(rows, ensure_ascii=False))