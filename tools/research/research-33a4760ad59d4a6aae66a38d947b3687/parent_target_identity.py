from pathlib import Path
import importlib.util
import json

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import session
from quant_research.lanes import aer_actual

ROOT = Path.cwd().resolve()
RUN = "research-33a4760ad59d4a6aae66a38d947b3687"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
CODE = ROOT / "tools/research" / RUN

def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result

old_path = ROOT / "tools/research/research-aee5a528de5740fd88718f5b67d62df8/provider_extension.py"
old = module(old_path, "aer224_frozen_parent")
new = module(CODE / "provider.py", "aer225_provider")
source = read_json(ART / "source-check.json")
mandate = read_json(ART / "contract.json")
def panel(key):
    f = pd.read_parquet(source[key]["path"])
    f.trade_date = pd.to_datetime(f.trade_date)
    return f.set_index("trade_date")
returns = panel("returns")
observed = panel("observed")
base = aer_actual.prepare({"workspace": ROOT, "config": mandate["benchmarks"]["deployed"]["config"],
                           "window": {"start": "2021-07-01", "end": "2023-12-29"},
                           "constraints": mandate["constraints"], "execution": mandate["execution"]})["targets"]
rows = []
for item, new_kind, old_kind, parent in [
    ("AER225-01", "breadth_quiet", "opportunity_quiet", "AER224-06"),
    ("AER225-02", "loss_averse_hysteresis", "friction_leader", "AER224-02"),
]:
    fresh, _ = new.generate(base, returns, observed, new_kind)
    prior, _ = old.generate(base, returns, observed, old_kind)
    pd.testing.assert_frame_equal(fresh["matched"], prior["information"])
    differing = int((fresh["information"] - fresh["matched"]).abs().sum(axis=1).gt(1e-9).sum())
    rows.append({"item_id": item, "direct_parent": parent, "source_kind": old_kind,
                 "all_609x44_parent_targets_equal": True, "candidate_differing_sessions": differing,
                 "parent_provider_ref": session.reference(old_path)})
REPORT.joinpath("receipts").mkdir(parents=True, exist_ok=True)
write_json(REPORT / "receipts/direct-parent-target-identity.json",
           {"rows": rows, "scope": "Pure frozen generate functions; no account outcome or old account replay."})
print(json.dumps(rows, ensure_ascii=False))