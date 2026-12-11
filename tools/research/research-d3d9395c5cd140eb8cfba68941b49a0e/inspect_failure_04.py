"""Summarize the preserved AER243-04 partial native books and central blocked state."""
from pathlib import Path
import json

from quant_research.adapters.storage import RunStore, read_json, write_json
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.implementation import inspect_participation
from quant_research.continuity import session
from quant_research.core.evaluation import metrics

root = Path.cwd().resolve()
run = "research-d3d9395c5cd140eb8cfba68941b49a0e"
folder = root / "artifacts/research-sessions" / run / "candidates/AER243-04"
out = folder / "evaluation"
account_map = read_json(out / "accounts.json")
failed_id = "e79a62a360f9e42981bc4c85e80f9c57661812196fcadafdb00716410af46aea"
assert sorted(account_map) == [
    "deployed:cost", "deployed:delay", "deployed:normal",
    "information:cost", "information:delay", "information:normal",
]
store = RunStore(out / "run")
rows = []
for role, aid in [*((k, v["account_id"]) for k, v in sorted(account_map.items())),
                  ("matched:normal", failed_id)]:
    tables, manifest = store.load_account(aid, required=True)
    daily = tables["daily_equity"]
    orders = tables["order_ledger"]
    row = {
        "role": role, "account_id": aid, "sessions": len(daily),
        "metrics": metrics(daily.daily_return.to_numpy(float)),
        "fees_cny": float(daily.commission_cny.sum()),
        "mean_cash_weight": float(daily.cash_weight.mean()),
        "filled_orders": int(orders.filled_shares.gt(0).sum()),
        "manifest_ref": session.reference(out / "run/accounts" / aid / "manifest.json"),
        "implementation_declaration": manifest["identity"].get("implementation_check", {}).get("declaration"),
    }
    if role.startswith("information:") or role == "matched:normal":
        row["participation"] = inspect_participation(
            tables, manifest["identity"]["implementation_check"], manifest["identity"]["delay"]
        )
    rows.append(row)
assert len(rows) == 7 and all(r["sessions"] == 609 for r in rows)
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=root)
state = ledger.status()["state"]
trial = state["trials"]["AER243-EQUITY_SHOCK_DURATION-DEVELOPMENT"]
summary = {
    "trial_id": trial["trial_id"], "trial_status": trial["status"],
    "outcome_status": trial.get("outcome", {}).get("status"),
    "lease": state["lease"], "partial_native_paths": len(rows),
    "failure_role": "matched:normal", "failure_account_id": failed_id,
    "rows": rows,
    "scope": "Six completed paths plus the preserved failed matched-normal account; no full comparison or qualification."
}
write_json(root / "reports" / run / "candidates/AER243-04/partial-native-summary.json", summary)
print(json.dumps({
    "trial_status": summary["trial_status"], "outcome": summary["outcome_status"],
    "lease": summary["lease"], "roles": [r["role"] for r in rows],
    "failed_participation": rows[-1]["participation"]["required_instruments"],
}, ensure_ascii=False))
