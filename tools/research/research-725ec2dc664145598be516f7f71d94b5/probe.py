"""Return-blind native target, lot and direct-parent identity audit."""
from copy import deepcopy
from pathlib import Path
import importlib.util
import json
import sys
import numpy as np
import pandas as pd

ROOT = Path.cwd().resolve()
RUN = "research-725ec2dc664145598be516f7f71d94b5"
ART = ROOT / "artifacts/research-sessions" / RUN
REPORT = ROOT / "reports" / RUN
CODE = ROOT / "tools/research" / RUN
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(CODE))
from quant_research.adapters.storage import Snapshot, read_json, write_json, file_hash
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity import session
from quant_research.lanes import aer_actual
from quant_research.continuity.implementation import prepare_check
from quant_research.adapters.admission import assess_feasibility
from aer_development_evaluation import target_activity, required_sleeve_feasibility
from provider import generate, REQUIRED

ref = session.reference
ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=ROOT)
mandate = read_json(ART / "contract.json")
source = read_json(ART / "source-check.json")
defs = read_json(ART / "frozen-designs.json")
assert file_hash(CODE / "design-definitions.json")
prior = {}
for number, name in ((231, "provider.py"), (230, "provider_v3.py")):
    run = ("research-b6236fd1897e41b797c8c23148980d9f" if number == 231
           else "research-0df4abb9548a4e4192b90a07c4f0f467")
    path = ROOT / "tools/research" / run / name
    spec = importlib.util.spec_from_file_location("aer_prior_" + str(number), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    prior[number] = (path, mod)

with session.session_scope(ledger) as timer, timer.stage("return_blind_target_probe"), Snapshot.reuse_scope():
    ledger.preflight()
    r = pd.read_parquet(source["returns"]["path"]).set_index("trade_date")
    r.index = pd.to_datetime(r.index)
    seen = pd.read_parquet(source["observed"]["path"]).set_index("trade_date")
    seen.index = pd.to_datetime(seen.index)
    amount = pd.read_parquet(ART / "turnover-amount-panel.parquet")
    amount.index = pd.to_datetime(amount.index)
    base_p = aer_actual.prepare({
        "workspace": ROOT, "config": mandate["benchmarks"]["deployed"]["config"],
        "window": defs["window"], "constraints": mandate["constraints"],
        "execution": mandate["execution"]})
    base = base_p["targets"]
    assert len(base) == 609 and len(base.columns) == 44
    rows, parents = [], []
    for d in defs["definitions"]:
        item, kind = d["item_id"], d["kind"]
        targets, receipt = generate(base, r, seen, amount, kind)
        ready = receipt.loc[receipt.risk_ready, "formation_date"]
        assert len(ready) > 0
        start = pd.Timestamp(ready.iloc[0])
        cut = 417
        short, _ = generate(base.iloc[:cut], r, seen, amount, kind)
        folder = ART / "candidates" / item
        roles = {}
        for role, t in targets.items():
            assert t.iloc[:cut].equals(short[role]), "future suffix changed prefix target"
            required = REQUIRED[kind][role]
            details = {
                "decisions": base_p["sessions"], "receipt": receipt,
                "implementation": {"version": 2, "signal_start": start.date().isoformat(),
                                   "required_instruments": list(required), "participation": required}}
            check = prepare_check(base_p["adapter"], t, details, base_p["sessions"], mandate["constraints"])
            write_json(folder / ("prepare-check-" + role + ".json"), check)
            feas = required_sleeve_feasibility(
                t.loc[start:], base_p["adapter"].quotes["close"],
                mandate["execution"]["initial_cash"], list(required))
            write_json(folder / ("lot-check-" + role + ".json"), feas)
            assert feas["passed"], (item, role, feas)
            required_targets = {
                code: {"positive_target_days": int(t.loc[start:, code].gt(0).sum()),
                       "first_positive_date": str(t.loc[start:, code].gt(0).idxmax().date()),
                       "maximum_target_weight": float(t.loc[start:, code].max())}
                for code in required}
            assert all(v["positive_target_days"] > 0 for v in required_targets.values())
            roles[role] = {"prepare_check_ref": ref(folder / ("prepare-check-" + role + ".json")),
                           "capital_feasibility": feas, "required_targets": required_targets,
                           "mean_target_gross": float(t.loc[start:].sum(axis=1).mean())}
        activity = {
            other: target_activity(targets["information"],
                                   base if other == "deployed" else targets["matched"],
                                   mandate["criteria"])
            for other in ("deployed", "matched")}
        diff = float((targets["information"] - targets["matched"]).abs().to_numpy().max())
        assert diff > 1e-6
        receipt.to_parquet(folder / "target-probe-receipt.parquet", index=False)
        row = {"item_id": item, "signal_start": start.date().isoformat(), "roles": roles,
               "target_activity": activity, "maximum_candidate_control_gap": diff,
               "fallback_days": int(receipt.base_fallback.sum()), "prefix_invariant": True,
               "candidate_accounts": 0, "preflight_ref": ref(ART / "source-check.json")}
        write_json(folder / "target-probe.json", row)
        rows.append({"item_id": item, "signal_start": row["signal_start"],
                     "target_probe_ref": ref(folder / "target-probe.json"),
                     "full_receipt_ref": ref(folder / "target-probe-receipt.parquet"),
                     "prepare_check_refs": {role: roles[role]["prepare_check_ref"] for role in roles},
                     "target_events": {k: v["interventions"] for k, v in activity.items()},
                     "required": {role: list(REQUIRED[kind][role]) for role in roles}})
        if kind == "gold_hedge_efficacy":
            path, old = prior[231]
            previous, _ = old.generate(base, r, seen, amount, "drawdown_gold_reserve")
            gap = float(np.abs(targets["matched"].to_numpy() - previous["information"].to_numpy()).max())
            assert gap < 1e-12, (kind, gap)
            parents.append({"item_id": item, "old_kind": "drawdown_gold_reserve",
                            "old_code_ref": ref(path), "cells_compared": int(base.size),
                            "max_abs_weight_gap": gap, "exact_target_identity": True})
        elif kind == "duration_loss_defense":
            path, old = prior[230]
            previous, _ = old.generate(base, r, seen, "duration_ladder")
            gap = float(np.abs(targets["matched"].to_numpy() - previous["information"].to_numpy()).max())
            assert gap < 1e-12, (kind, gap)
            parents.append({"item_id": item, "old_kind": "duration_ladder",
                            "old_code_ref": ref(path), "cells_compared": int(base.size),
                            "max_abs_weight_gap": gap, "exact_target_identity": True})
        plan = read_json(folder / "probe-plan.json")
        direction = read_json(folder / "direction-input.json")
        card = deepcopy(plan["feasibility"])
        card.update(
            decision="proceed_historical",
            effective_events=int(activity["matched"]["interventions"]),
            effective_events_unit="event_blocks_v2 substantive target events versus frozen necessary control; fills and independent power still unknown",
            reason="Actual causal target changes and first-positive lots observed without candidate returns. Native fills and scientific gates remain separate.")
        assert card["effective_events"] > 0
        card = assess_feasibility(card, workspace=ROOT)
        plan["feasibility"] = card
        direction["feasibility"] = card
        plan["data_refs"] += [ref(folder / "target-probe.json"),
                               ref(folder / "target-probe-receipt.parquet"), ref(Path(__file__))]
        write_json(folder / "plan-input.json", plan)
        write_json(folder / "providers-final.json", read_json(folder / "providers.json"))
        write_json(folder / "direction-final.json", direction)
        print(json.dumps({"item": item, "signal_start": row["signal_start"],
                          "target_events": {k: v["interventions"] for k, v in activity.items()},
                          "first_lots_pass": {role: roles[role]["capital_feasibility"]["passed"] for role in roles}},
                         ensure_ascii=False), flush=True)
    write_json(ART / "target-audit-full.json", {"rows": rows, "base_preflight": base_p["source_preflight"],
               "returns_computed": False, "parent_target_checks": parents})
    write_json(REPORT / "receipts/target-audit-summary.json", {
        "full_ref": ref(ART / "target-audit-full.json"),
        "rows": [{"item_id": row["item_id"], "signal_start": row["signal_start"],
                  "target_events": row["target_events"], "required": row["required"]} for row in rows],
        "parent_target_checks": parents,
        "scope": "Detailed prepare_check and full target receipts remain in artifacts/NAS."})
    write_json(ART / "active-designs.json", defs)
