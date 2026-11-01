"""Read-only historical discovery; write only this experiment's engineering evidence.

Run directly with the worktree's src on PYTHONPATH. No research task, account or
publication is created. This inventory is deliberately separate from production.
"""
from __future__ import annotations

import json
from pathlib import Path

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-layer-20261101")
SELECTION = {
    "adaptive_etf_rotation": ("A196", [1, 2, 3, 4, 5, 8, 10, 12]),
    "trend_following": ("T42", [1, 2, 3, 4, 5, 6, 7, 8, 13, 15]),
    "bank_fire_cashflow": ("F40", [1, 2, 3, 4, 5, 6, 7, 8, 13, 15]),
    "equity_market_neutral": ("E53", [1, 2, 3, 4, 5, 6, 7, 8, 13, 15]),
    "financial_sector_tactical_allocation": ("FSTA02", [1, 2, 3, 4, 6, 8, 10, 11, 13, 15]),
}
HOLDOUTS = ["T42-13", "FSTA02-15"]


def source(store, name):
    versions = store.source_versions("quant-research:" + name)
    if len(versions) != 1:
        raise ValueError(f"expected one immutable source: {name}, found {len(versions)}")
    return versions[0]


def read(store, digest):
    return json.loads(store.resolve(digest).read_bytes())


def main():
    store = CentralStore()
    samples = []
    with store.batch_connections():
        for lane, (prefix, numbers) in SELECTION.items():
            run = "fsta-round02" if prefix == "FSTA02" else "initial-v2"
            plan_ref = source(store, f"artifacts/runs/{run}/{lane}/plan.json")
            plan = read(store, plan_ref["sha256"])
            definitions = {x["item_id"]: x for x in plan["experiments"]}
            for number in numbers:
                item = f"{prefix}-{number:02d}"
                ref = source(store, f"artifacts/runs/{run}/{lane}/items/{item}/result.json")
                result = read(store, ref["sha256"])
                accounts = {}
                for role, account in result["accounts"].items():
                    aid = account["account_id"]
                    with store.connection() as con, con.cursor() as cur:
                        cur.execute("SELECT source_path,sha256 FROM qr_source WHERE source_path LIKE %s",
                                    (f"%/{aid}/manifest.json",))
                        found = cur.fetchall()
                    digests = sorted({r[1] for r in found})
                    if len(digests) != 1:
                        raise ValueError(f"ambiguous/missing original account {item}/{role}: {digests}")
                    manifest = read(store, digests[0])
                    accounts[role] = {"account_id": aid, "manifest_sha256": digests[0],
                                      "tables": manifest["tables"], "identity": manifest["identity"],
                                      "audit": manifest["audit"]}
                samples.append({"item_id": item, "lane": lane, "definition": definitions[item],
                                "holdout": item in HOLDOUTS, "result_ref": ref,
                                "plan_ref": plan_ref, "accounts": accounts})
                print(item, "roles", len(accounts), flush=True)
        for item in ["A208-01", "A211-01"]:
            local = ROOT / f"reports/all-lane-period-coverage-20261006/pilot-aer/c18/{item}/evidence-map-v2.json"
            evidence = json.loads(local.read_bytes())
            material = read(store, evidence["material_ref"]["sha256"])
            comparison = evidence["comparisons"][0]
            accounts = {}
            for role, account in comparison["roles"].items():
                digest = account["manifest_ref"]["sha256"]
                manifest = read(store, digest)
                accounts[role] = {"account_id": account["account_id"], "manifest_sha256": digest,
                                  "tables": manifest["tables"], "identity": manifest["identity"],
                                  "audit": manifest["audit"]}
            samples.append({"item_id": item, "lane": "adaptive_etf_rotation", "holdout": False,
                            "cohort": comparison["cohort"], "definition": material["original_definition"],
                            "base_targets_ref": material["base_targets_ref"], "accounts": accounts,
                            "evidence_ref": {"path": str(local), "sha256": file_hash(local)},
                            "material_ref": evidence["material_ref"]})
            print(item, "roles", len(accounts), flush=True)
    assert len(samples) == 50
    destination = OUT / "inventory.json"
    payload = json.dumps({"schema": 1, "samples": samples}, ensure_ascii=False, indent=2)
    if destination.exists() and destination.read_text(encoding="utf-8") != payload:
        raise ValueError("frozen inventory differs; retain original and investigate")
    destination.write_text(payload, encoding="utf-8")
    print("inventory", destination, file_hash(destination))


if __name__ == "__main__":
    main()
