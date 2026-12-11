"""Archive and independently read back the blocked Round5 EMN acceptance."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import ResearchTiming, file_hash, read_json, write_json


RUN_ID = "round5-emn-acceptance-20260919"
LANE = "equity_market_neutral"
READBACK_ROOT = Path("D:/quant-research-cleanup/20260919")


def safe_fresh_directory(root: Path, name: str) -> Path:
    root = root.resolve()
    destination = (root / name).resolve()
    if (
        not destination.is_relative_to(root)
        or destination.parent != root
        or not destination.name.startswith(RUN_ID + "-readback-")
    ):
        raise RuntimeError("unsafe readback destination")
    root.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        shutil.rmtree(destination)
    return destination


def restore_and_verify(store: CentralStore, bundle: dict, destination: Path) -> dict:
    restored = store.restore_tree(bundle["sha256"], destination)
    manifest = read_json(store.resolve(bundle["sha256"]))
    verified = 0
    for name, row in manifest["files"].items():
        target = destination / name
        if file_hash(target) != row["sha256"]:
            raise RuntimeError("readback hash mismatch: " + name)
        verified += 1
    return {**restored, "verified_files": verified}


def source_name(workspace: Path, path: Path) -> str:
    return "quant-research:" + path.relative_to(workspace).as_posix()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    report = workspace / "reports" / RUN_ID
    artifacts = workspace / "artifacts" / "research-sessions" / RUN_ID
    scripts = workspace / "tools" / "research" / RUN_ID
    audit_receipt = report / "receipts" / "audit.json"
    archive_receipt = report / "receipts" / "archive.json"

    audit = read_json(artifacts / "audit.json")
    coverage = read_json(artifacts / "frontier-full-quote-coverage.json")
    initial_missing = len(audit["frontier_target_feasibility"]["symbols_without_snapshot_quotes"])
    audit_summary = {
        key: audit[key]
        for key in (
            "run_id",
            "lane",
            "observed_at_utc",
            "workspace",
            "checks",
            "published_memory_revision",
            "published_decisions",
            "snapshot",
            "central_ledger_mutations",
            "new_accounts",
            "N",
            "M",
            "R",
            "round_complete",
            "review_coverage",
        )
    }
    audit_summary["frontier"] = {
        key: audit["frontier_target_feasibility"][key]
        for key in ("source_sha256", "rows", "symbols", "formations", "start", "end")
    }
    audit_summary["frontier"].update(
        {
            "quotes_only_initial_missing_count": initial_missing,
            "all_snapshot_missing_count": coverage["all_snapshot_missing_count"],
            "non_mainboard_symbols": coverage["frontier_non_mainboard_count"],
            "quote_supplement_correction": "22 mainboard symbols covered; original quotes-only audit retained",
        }
    )
    audit_summary["full_evidence_bundle"] = "artifacts bundle recorded by receipts/archive.json"
    write_json(audit_receipt, audit_summary)

    timer = ResearchTiming(artifacts / "timing.jsonl", run_id=RUN_ID, lane=LANE)
    task_events = timer._task_events()
    if len(task_events) == 1 and task_events[0]["event"] == "task_started":
        timer.finish_task(status="blocked")
    elif not (len(task_events) == 2 and task_events[-1]["event"] == "task_finished"):
        raise RuntimeError("unexpected task timing state")

    store = CentralStore()
    archive_receipt.unlink(missing_ok=True)
    report_bundle = store.freeze_tree(report)
    artifact_bundle = store.freeze_tree(artifacts)
    report_readback = restore_and_verify(
        store,
        report_bundle,
        safe_fresh_directory(
            READBACK_ROOT, RUN_ID + "-readback-report-" + report_bundle["sha256"][:12]
        ),
    )
    artifact_readback = restore_and_verify(
        store,
        artifact_bundle,
        safe_fresh_directory(
            READBACK_ROOT, RUN_ID + "-readback-artifacts-" + artifact_bundle["sha256"][:12]
        ),
    )

    document_paths = (
        report / "README.md",
        report / "round6-remediation.md",
        report / "candidates" / "README.md",
        audit_receipt,
        report / "artifact_bundle.json",
        artifacts / "artifact_bundle.json",
        workspace / "docs" / "research-efficiency-round5-requirements.md",
        workspace / "docs" / "research-efficiency-round6-equity-market-neutral.md",
        scripts / "audit.py",
        scripts / "archive.py",
    )
    objects = []
    documents = []
    for path in document_paths:
        obj = store.stage_object(path)
        obj["sources"] = [source_name(workspace, path)]
        objects.append(obj)
        documents.append(
            {
                "path": path.relative_to(workspace).as_posix(),
                "sha256": obj["sha256"],
                "lane": LANE,
                "run_id": RUN_ID,
                "status": "historical",
                "purpose": "Round5 independent acceptance evidence or preserved failure",
            }
        )
    store.register_objects(objects)

    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*) FROM {store.prefix}event WHERE stream_key=%s", ("lane:" + LANE,)
        )
        central_lane_events = int(cursor.fetchone()[0])
    if central_lane_events != 0:
        raise RuntimeError("central lane changed during blocked acceptance")

    body = {
        "schema": "round5_lane_acceptance.v1",
        "run_id": RUN_ID,
        "lane": LANE,
        "status": "blocked_before_candidate_registration",
        "research_session_created": False,
        "research_round_complete": False,
        "N": 0,
        "M": 0,
        "R": 0,
        "review_coverage": "undefined: no new candidate account",
        "central_lane_event_count": central_lane_events,
        "central_lane_status": "empty lane ledger; no task or closeout",
        "conclusion": (
            "No certified same-contract executable Base; the native provider is blocked by "
            "duplicate corporate actions, and the historical frontier lacks 213 non-mainboard symbols."
        ),
        "report_bundle": report_bundle,
        "artifact_bundle": artifact_bundle,
        "report_readback": report_readback,
        "artifact_readback": artifact_readback,
        "documents": documents,
        "archive_receipt_path": archive_receipt.relative_to(workspace).as_posix(),
        "production_changes": 0,
        "observed_at_utc": datetime.now(timezone.utc).isoformat(),
        "timing_limitations": "Setup before the explicit clock and unspanned reading remain unknown.",
    }
    revision = store.put("operational_review", RUN_ID, body)
    saved, actual_revision = store.get("operational_review", RUN_ID)
    if saved != body or actual_revision != revision:
        raise RuntimeError("MySQL operational review readback differs")

    receipt = {
        "schema": "round5_emn_archive_readback.v1",
        "run_id": RUN_ID,
        "lane": LANE,
        "status": "archived_and_read_back",
        "report_bundle": report_bundle,
        "artifact_bundle": artifact_bundle,
        "report_readback": report_readback,
        "artifact_readback": artifact_readback,
        "mysql_kind": "operational_review",
        "mysql_key": RUN_ID,
        "mysql_revision": revision,
        "mysql_readback_passed": True,
        "central_lane_event_count": central_lane_events,
        "research_closeout_called": False,
        "research_round_complete": False,
    }
    write_json(archive_receipt, receipt)
    receipt_obj = store.stage_object(archive_receipt)
    receipt_obj["sources"] = [source_name(workspace, archive_receipt)]
    store.register_objects([receipt_obj])
    if file_hash(store.resolve(receipt_obj["sha256"])) != receipt_obj["sha256"]:
        raise RuntimeError("archive receipt NAS readback differs")
    saved, actual_revision = store.get("operational_review", RUN_ID)
    if saved != body or actual_revision != revision:
        raise RuntimeError("final MySQL operational review readback differs")

    print(
        json.dumps(
            {
                **receipt,
                "archive_receipt_sha256": receipt_obj["sha256"],
                "document_count": len(documents),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
