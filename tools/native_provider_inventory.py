"""Build a read-only index of frozen native provider provenance.

This indexes saved descriptors. It never imports a provider, queries Central, or
decides whether a period is currently complete or eligible to run.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path


SCOPE_FILES = {
    "definitions": ("native-definition-members.json", "c1aa9a14a2473db6e922574f23440bc6ea0c160a9b70d0d22676de96947d3771", 1026730),
    "periods": ("native-period-members.json", "609d77c178ddc8baaf38de5fdf55fd569454d0804317d0df012419809bd11fc7", 7375296),
    "crosswalk": ("period-catalog-crosswalk.json", "126759f05ed6ab7e3b3a7692a408673e221648479ffb3ecaed142ac2d6c603f7", 77350),
}

REPO_FILES = {
    "aer_routes": ("reports/all-lane-period-coverage-20261006/native-AER209-saved1106-and-conditional513-finite-inventory-static-20261015/original-helper-and-carrier-routing-index.json", "5b25a5879440f4a8161aecf401d2caeb8b289a5dc520588bef2540145d0e5f75", 427786),
    "fire_rows": ("reports/all-lane-period-coverage-20261006/native-FIRE197-next-FIRE72-ten-Pure-static-20261014/native197-eight-cohort-saved-inventory.csv", "a8e0957ec8478b712462ef48c9658765cd718a92e060247b64b8de79e501efd1", 1069149),
    "trend29": ("reports/all-lane-period-coverage-20261006/native-Trend43-344-and29-finite-source-next-static-20261015/exact29-CID-cohort-producer-source-reuse-map.json", "599414bd0fc6c51a9f3801d37be9c4c0ee992dea1628b61fe8a61e04512046cf", 248850),
    "stock36": ("reports/all-lane-period-coverage-20261006/native-Stock36-Source67-original-saved-source-Pure-static-20261015/missing36-exact-current-static-map.json", "d9459264ab70713b94e8bfa0bf68811e775fb438b098a1e1a58aa266b23259cd", 946398),
}

NAS_ROOT = Path(r"\\fnos\backtesting_archive\quant_research\working\all-lane-period-coverage-20261006\storage-nas-first-20261018")
SCOPE_PRESERVATION_MANIFEST = {
    "path": r"\\fnos\backtesting_archive\quant_research\maintenance\worktree-consolidation-20261020\packed-preservation\02-quant-research-period-history-scopes-20261006\all-original-paths.jsonl.gz",
    "sha256": "c8429328c8d6307ec3e4114358f64cf8f4dcf4b5d2a9fb521b22a0461bdbe538",
    "bytes": 2834989,
}


def checked(path: Path, expected_sha: str, expected_bytes: int) -> bytes:
    data = path.read_bytes()
    if len(data) != expected_bytes or hashlib.sha256(data).hexdigest() != expected_sha:
        raise ValueError(f"saved input changed: {path}")
    return data


def ref(path: Path, sha: str, size: int) -> dict:
    return {"path": str(path), "sha256": sha, "bytes": size}


def key(cid: str, cohort: str) -> str:
    return cid + "|" + cohort


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--scope-dir", required=True, type=Path, help="verified three-file restoration from retired scope worktree")
    cli.add_argument("--out", required=True, type=Path, help="new NAS JSON output; existing file is refused")
    args = cli.parse_args()
    repo = Path(__file__).resolve().parent.parent
    if not args.out.resolve().is_relative_to(NAS_ROOT.resolve()):
        raise ValueError("the full inventory output must be under the designated NAS root")
    source_refs = {}
    sources = {}
    for label, (name, sha, size) in SCOPE_FILES.items():
        path = args.scope_dir / name
        sources[label] = json.loads(checked(path, sha, size))
        source_refs[label] = ref(path, sha, size)
    for label, (name, sha, size) in REPO_FILES.items():
        path = repo / name
        raw = checked(path, sha, size)
        sources[label] = list(csv.DictReader(raw.decode("utf-8-sig").splitlines())) if label == "fire_rows" else json.loads(raw)
        source_refs[label] = ref(path, sha, size)

    definitions = sources["definitions"]["members"]
    periods = sources["periods"]["cells"]
    crosswalk = sources["crosswalk"]["rows"]
    if len(definitions) != 480 or len(periods) != 3840:
        raise ValueError("frozen native scope is not 480 definitions / 3840 cells")
    by_cid = {d["candidate_id"]: d for d in definitions}
    if len(by_cid) != 480:
        raise ValueError("definition CID collision")
    catalog = {}
    for lane_row in crosswalk:
        for item in lane_row["native_item_to_id"]:
            cid = item["candidate_id"]
            if cid in catalog or cid not in by_cid or by_cid[cid]["lane"] != lane_row["lane"]:
                raise ValueError("catalog crosswalk mismatch")
            catalog[cid] = {"item": item["item"], "catalog_ref": lane_row["source_ref"]}
    if len(catalog) != 479:  # Recent54 is the one documented native catalog absence.
        raise ValueError("unexpected catalog coverage")

    aer = {x["candidate_id"]: x for x in sources["aer_routes"]["items"]}
    if len(aer) != 204:
        raise ValueError("AER saved original-route count differs from 204")
    fire_by_key = {key(x["candidate_id"], x["cohort"]): x for x in sources["fire_rows"]}
    trend_by_key = {key(x["candidate_id"], x["cohort"]): x for x in sources["trend29"]["rows"]}
    stock_by_key = {key(x["candidate_id"], x["cohort"]): x for x in sources["stock36"]["rows"]}
    if (len(fire_by_key), len(trend_by_key), len(stock_by_key)) != (1576, 29, 36):
        raise ValueError("saved route key collision or count mismatch")

    definitions_out = []
    for d in sorted(definitions, key=lambda x: (x["lane"], x["candidate_id"])):
        cid = d["candidate_id"]
        route = aer.get(cid)
        definitions_out.append({
            "lane": d["lane"], "candidate_id": cid, "aliases": d["aliases"],
            "formula_keys": d["formula_keys"], "catalog": catalog.get(cid),
            "original_aer_roles": route["original_roles"] if route else None,
            "hard_stop": "missing_native_catalog_item" if cid not in catalog else (
                "AER_original_role_projection_absent_read_pinned_catalog_before_dispatch"
                if d["lane"] == "adaptive_etf_rotation" and route is None else None),
        })

    cells_out = []
    counts = Counter()
    route_counts = Counter()
    seen = set()
    for cell in sorted(periods, key=lambda x: (x["lane"], x["candidate_id"], x["cohort"])):
        cid, cohort, lane = cell["candidate_id"], cell["cohort"], cell["lane"]
        member_key = key(cid, cohort)
        if member_key in seen or cid not in by_cid or by_cid[cid]["lane"] != lane:
            raise ValueError("period membership conflict")
        seen.add(member_key)
        counts[lane] += 1
        provider = None
        saved_hard_stop = None
        if lane == "adaptive_etf_rotation" and cid in aer:
            provider = {"kind": "frozen_original_role_routes", "roles": aer[cid]["original_roles"], "evidence_ref": source_refs["aer_routes"]}
        elif lane == "bank_fire_cashflow":
            row = fire_by_key[member_key]
            provider = {"kind": "saved_native197_carrier_proposal", "provider_sha256": row["provider_SHA"], "carrier_sha256": row["carrier_SHA"], "original_plan_sha256": row["original_plan_SHA"], "native_jobs": int(row["native_jobs"]), "logical_roles": int(row["logical_roles"]), "evidence_ref": source_refs["fire_rows"]}
            if row["source_boundary_flags"]:
                saved_hard_stop = row["source_boundary_flags"]
        elif lane == "trend_following" and member_key in trend_by_key:
            row = trend_by_key[member_key]
            provider = {"kind": "saved_original_provider_for_29_gap_cells", "original_provider_ref": row.get("original_provider_ref"), "original_model": row.get("original_model"), "original_roles": [{"role": r["role"], "provider_key": r["provider_key"], "saved_status": r["status"]} for r in row.get("original_period_roles", [])], "evidence_ref": source_refs["trend29"]}
            saved_hard_stop = row.get("gap_category")
        elif lane == "equity_market_neutral" and member_key in stock_by_key:
            row = stock_by_key[member_key]
            provider = {"kind": "saved_original_stock36_route", "original_period_module_ref": sources["stock36"].get("original_period_module_ref"), "original_group_source_ref": row.get("original_group_source_ref"), "round": row.get("round"), "strategy_key": row.get("strategy_key"), "evidence_ref": source_refs["stock36"]}
            saved_hard_stop = row.get("current_static_classification")
        route_counts[provider["kind"] if provider else "catalog_descriptor_only"] += 1
        cells_out.append({
            "lane": lane, "candidate_id": cid, "cohort": cohort, "window": cell["window"],
            "catalog": catalog.get(cid), "provider_provenance": provider,
            "saved_20261013_status": cell["status"], "saved_route_stop": saved_hard_stop,
            "current_binding_verified": False, "current_source_admission_verified": False,
            "funds_authorized": False, "dispatch_authorized": False,
            "hard_stop": "requires_fresh_exact_CID_window_descriptor_runtime_inputs_and_current_binding_check",
        })
    if len(seen) != 3840 or dict(counts) != {
        "adaptive_etf_rotation": 1672, "bank_fire_cashflow": 1576,
        "equity_market_neutral": 120, "financial_sector_tactical_allocation": 128,
        "trend_following": 344,
    }:
        raise ValueError("period set differs from frozen native scope")
    for cid in by_cid:
        if sum(x["candidate_id"] == cid for x in cells_out) != 8:
            raise ValueError("a frozen definition does not have eight canonical periods")

    output = {
        "schema": "native_provider_saved_scope_provenance_v1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "original_native_480_definitions_3840_cells; not current remaining or execution readiness",
        "current_progress_claim_only": {"associated_cells": 2095, "unassociated_cells": 1745, "remaining_by_lane": {"adaptive_etf_rotation": 435, "bank_fire_cashflow": 1246, "trend_following": 28, "equity_market_neutral": 36, "financial_sector_tactical_allocation": 0}, "per_cell_status_proof_attached": False},
        "source_refs": source_refs,
        "scope_preservation_manifest_ref": SCOPE_PRESERVATION_MANIFEST,
        "restored_scope_original_refs": {
            "definitions": {"path": "D:/git/quant-research-period-history-scopes-20261006/reports/all-lane-period-coverage-20261006/native-scope-20261013/native-definition-members.json", "sha256": SCOPE_FILES["definitions"][1], "bytes": SCOPE_FILES["definitions"][2]},
            "periods": {"path": "D:/git/quant-research-period-history-scopes-20261006/reports/all-lane-period-coverage-20261006/native-scope-20261013/native-period-members.json", "sha256": SCOPE_FILES["periods"][1], "bytes": SCOPE_FILES["periods"][2]},
        },
        "provider_route_counts": dict(route_counts), "definitions": definitions_out, "cells": cells_out,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(output, stream, ensure_ascii=False, separators=(",", ":"))
        stream.write("\n")
    print(json.dumps({"out": str(args.out), "definitions": len(definitions_out), "cells": len(cells_out), "route_counts": dict(route_counts)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
