"""Read-only discovery of the actual tools calculations; no research execution."""
import argparse
import json
from pathlib import Path

from quant_research.adapters.central import CentralStore

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(r"\\FNOS\backtesting_archive\quant_research\tests\signal-composition-20261101")
RUNS = {
    "emn55": ("equity_market_neutral", "research-3eb15588c5a74c969b83dd79908c5d3d"),
    "emn56": ("equity_market_neutral", "research-a15990824c1c409788a4a6307d573541"),
    "fire48": ("bank_fire_cashflow", "research-b57aa1af112048ba8b0798143f370c4f"),
    "fire49": ("bank_fire_cashflow", "research-0d4f356739444377a9715bd929d3f4c9"),
    "fsta08": ("financial_sector_tactical_allocation", "research-da4585f7dd864c5c93b0c113bb91b053"),
    "fsta09": ("financial_sector_tactical_allocation", "research-0569e0df063a4635a2c1510dca665e11"),
    "trend05": ("trend_following", "research-e95c0f500c7c4071bcb04c102fc1939e"),
    "trend08": ("trend_following", "research-b76c3de5d36341a5af23b060435b9749"),
}
HOLDOUTS = {"EMN55-05", "EMN56-05", "FIRE48-05", "FIRE49-05", "FSTA08-05", "FSTA09-05",
            "TREND-R5-STRENGTH-BUDGET", "TREND-R8-BREADTH-BUDGET", "A205-01", "A206-01"}


def read(store, ref):
    return json.loads(store.resolve(ref["sha256"]).read_bytes())


def freeze_json(path, value):
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    if path.exists():
        if path.read_bytes() != payload:
            raise ValueError(f"immutable engineering evidence differs: {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)


def discover():
    store = CentralStore()
    with store.batch_connections():
        for family, (lane, run) in RUNS.items():
            dest = OUT / "discovery" / (family + ".json")
            if dest.exists():
                print(family, "already discovered", flush=True)
                continue
            session, revision = store.get("research_session", lane + "/" + run)
            review, review_revision = store.get("operational_review", lane + "/" + run)
            result = read(store, review["result_ref"])
            refs = result["evidence_refs"]
            selected = [r for r in refs if any(r["path"].replace("\\", "/").endswith(x)
                        for x in (".py", "designs.json", "plan.json", "mandate.json", "manifest.json"))]
            deliveries = {d["item_id"]: d for d in result["deliveries"]
                          if not d["item_id"].endswith(":review")}
            freeze_json(dest, {"family": family, "lane": lane, "run_id": run,
                "session_revision": revision, "review_revision": review_revision,
                "result_ref": review["result_ref"], "session": session,
                "evidence_refs": refs, "deliveries": deliveries})
            print(family, "deliveries", list(deliveries), flush=True)
            print("calculation/input reference count", len(selected), flush=True)


def inventory():
    store = CentralStore()
    samples = []
    with store.batch_connections():
        for family, (lane, run) in RUNS.items():
            discovery = json.loads((OUT / "discovery" / (family + ".json")).read_bytes())
            for key, delivery in discovery["deliveries"].items():
                if not ((key.startswith("campaign:") and key.count(":") == 2) or
                        (key.startswith("TREND-") and "correction" not in key)):
                    continue
                item = key.rsplit(":", 1)[-1]
                result = read(store, delivery["result_ref"])
                if family.startswith("trend"):
                    bundle_ref = result["artifact_manifest_ref"]
                    files = read(store, bundle_ref)["files"]
                    request = read(store, files["request.json"])
                    accounts = read(store, files["accounts.json"])["accounts"]
                    definition = request["experiment"]
                    additional = {"request": request, "bundle_ref": bundle_ref, "files": files}
                else:
                    definition = result["design"]
                    accounts = result["accounts"]
                    additional = {"base_accounts": result["base_accounts"]}
                frozen_accounts = {}
                for role, account in accounts.items():
                    digest = account.get("manifest_sha256")
                    if not digest:
                        found = [ref for ref in discovery["evidence_refs"]
                                 if ref["path"].replace("\\", "/").endswith("/"+account["account_id"]+"/manifest.json")]
                        digests = {r["sha256"] for r in found}
                        if len(digests) != 1:
                            raise ValueError(f"ambiguous saved account: {item}/{role}")
                        digest = digests.pop()
                    manifest = read(store, {"sha256": digest})
                    frozen_accounts[role] = {**account, "manifest_sha256": digest, "tables": manifest["tables"]}
                samples.append({"item_id": item, "family": family, "lane": lane,
                    "holdout": item in HOLDOUTS, "definition": definition,
                    "result_ref": delivery["result_ref"], "accounts": frozen_accounts, **additional})
                print(item, len(accounts), "saved roles", flush=True)
        for number in [200, 202, 203, 204, 205, 206, 207, 208, 209, 210]:
            item = f"A{number}-01"
            folder = "c9" if number <= 206 else "c18"
            suffix = "" if number <= 206 else "-v2"
            path = ROOT / f"reports/all-lane-period-coverage-20261006/pilot-aer/{folder}/{item}/evidence-map{suffix}.json"
            evidence = json.loads(path.read_bytes())
            material_ref = evidence["cells"][0]["material_ref"] if number <= 206 else evidence["material_ref"]
            material = read(store, material_ref)
            cell = material["cells"][0]
            result_ref = next(r for r in cell["source_refs"] if r["path"].endswith("result.json"))
            result = read(store, result_ref)
            accounts = {}
            for role, account in result["accounts"].items():
                manifest = read(store, {"sha256": account["manifest_sha256"]})
                accounts[role] = {**account, "tables": manifest["tables"]}
            samples.append({"item_id": item, "family": "aer", "lane": "adaptive_etf_rotation",
                "holdout": item in HOLDOUTS, "definition": material["original_definition"],
                "cohort": cell["cohort"], "material_ref": material_ref,
                "base_targets_ref": material["base_targets_ref"], "accounts": accounts,
                "result_ref": result_ref, "base_accounts": result["base_accounts"]})
            print(item, len(accounts), "saved roles", flush=True)
    assert len(samples) == 50 and len({s["item_id"] for s in samples}) == 50
    freeze_json(OUT / "inventory.json", {"schema": 1, "baseline_commit": "45d8f346c",
        "holdouts": sorted(HOLDOUTS), "samples": samples,
        "status": "selection and historical evidence frozen; effective inputs and dependency recovery pending"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["discover", "inventory"])
    args = parser.parse_args()
    globals()[args.stage]()
