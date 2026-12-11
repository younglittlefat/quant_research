from pathlib import Path
import json
import sys

from quant_research.adapters.storage import read_json

root = Path.cwd().resolve()
run = "research-725ec2dc664145598be516f7f71d94b5"
item = read_json(root / "artifacts/research-sessions" / run / "active-designs.json")["definitions"][int(sys.argv[1])-1]["item_id"]
out = root / "artifacts/research-sessions" / run / "candidates" / item / "evaluation"
review = read_json(out / "development-review.json")
result = read_json(out / "result.json")
compact = {"item": item, "roles": {}, "gaps_pp": {}, "gates": {}, "bad_windows": review["bad_windows"],
           "full_asset_pnl": {}, "new_rule": {}}
for key, v in review["roles"].items():
    m = v["metrics"]
    compact["roles"][key] = {"ret_pct": round(100*m["annual_return"], 3),
        "vol_pct": round(100*m["annual_volatility"], 3),
        "mdd_pct": round(100*m["max_drawdown"], 3),
        "fees": round(v["fees_cny"], 2),
        "cash_pct": round(100*v["mean_cash_weight"], 3), "orders": v["filled_orders"]}
for key, v in review["comparisons"].items():
    compact["gaps_pp"][key] = {"return": round(100*v["annual_return_gap"], 3),
      "vol": round(100*v["volatility_increment"], 3),
      "mdd_abs": round(100*v["drawdown_increment"], 3)}
for key, v in result["gates"].items():
    e = v["evidence"]
    compact["gates"][key] = {"target": e["interventions"], "filled": e["effective_interventions"],
      "activity": e["active_days"], "power_pct": round(100*e["power_planning"]["power_for_1pp"], 3)
      if e["power_planning"]["power_for_1pp"] is not None else None, "passed": v["passed"]}
for role in ("information", "matched", "deployed"):
    sections = review["account_summary"]["roles"][role + ":normal"]["periods"]
    compact["full_asset_pnl"][role] = {k: round(v, 2) for k, v in sections["full_cohort"]["asset_pnl_cny"].items()}
    p = sections["new_rule"]
    compact["new_rule"][role] = {"start": p["start"], "sessions": p["sessions"],
      "cash_pct": round(100*p["mean_cash_weight"], 3), "fees": round(p["native_flow_totals"].get("commission_cny",0), 2),
      "weights_pct": {k: round(100*v,3) for k,v in p["mean_asset_weights"].items()},
      "asset_pnl": {k: round(v,2) for k,v in p["asset_pnl_cny"].items()}}
print(json.dumps(compact, ensure_ascii=False, indent=2))