"""Audit and archive the R107 O2 account-stage evidence.

This is a small recovery entry point for the already completed O2 study.  It
does not submit work or calculate new portfolio outcomes.  ``audit`` checks
the local receipt/table references and the handoff amendment; ``archive``
freezes the metadata, source, and script evidence and restores it through the
existing CentralStore CAS.
"""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import shutil

from quant_research.adapters.central import CentralStore
from quant_research.adapters.readback import FrozenReadback


TASK_ID = "r107-o2-allocation-design-20261211"
V1_CANDIDATES = ("corr-050", "corr-060", "corr-070", "corr-080", "corr-090")
LOCKED = ("corr-090", "corr-080", "corr-060")
FOLLOW_UP = (("Early", "corr-090"), ("Early", "corr-080"),
             ("Early", "corr-060"), ("Recent", "corr-090"),
             ("Recent", "corr-080"), ("Recent", "corr-060"))

SOURCE_FILES = (
    "src/quant_research_blind_oracle/schema.py",
    "src/quant_research_blind_oracle/oracle.py",
    "src/quant_research_blind_oracle/sandbox.py",
    "src/quant_research_blind_oracle/ledger.py",
    "src/quant_research_blind_oracle/feedback.py",
    "src/quant_research_blind_oracle/evaluator.py",
    "src/quant_research_blind_oracle/panel_cache.py",
    "src/quant_research_blind_oracle/adapters/market.py",
    "src/quant_research_blind_oracle/adapters/aer_etf.py",
    "src/quant_research_blind_oracle/adapters/trend_etf.py",
    "src/quant_research_signals/live/blind_etf_shadow.py",
    "src/quant_research_signals/aer_deployed_components.py",
    "ops/blind_oracle/aer_orders.py",
    "ops/blind_oracle/r107_allocation_targets.py",
    "ops/blind_oracle/r107_o2_account_review.py",
    "ops/blind_oracle/cli.py",
    "ops/backtest_service/admit_research_orders.py",
    "ops/backtest_service/formed_research_orders.py",
    "ops/backtest_service/service_client.py",
    "ops/backtest_service/verify.py",
    "tests/engineering/blind_oracle/test_correlation_allocation.py",
    "tests/engineering/blind_oracle/test_cash_gate.py",
    "tests/engineering/blind_oracle/test_causal_qualification.py",
    "tests/engineering/test_blind_etf_shadow.py",
)


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def file_ref(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_ref(ref, readback=None):
    if readback is not None:
        readback.local_bytes(ref)
        return
    path = Path(ref["path"])
    observed = file_ref(path)
    expected = {"bytes": ref["bytes"], "sha256": ref["sha256"]}
    require(observed == expected, f"table reference differs: {path}")


def check_receipt(path, expected_accounts, expected_roles, readback=None):
    receipt = read_json(path)
    require(receipt.get("scope") == "engineering", f"receipt scope differs: {path}")
    require(receipt.get("formation_authenticated") is True,
            f"formation is not authenticated: {path}")
    accounts = receipt.get("accounts", [])
    require(len(accounts) == expected_accounts and
            receipt.get("verified_accounts") == expected_accounts,
            f"account count differs: {path}")
    observed_roles = {(item["role"], item["scenario"]) for item in accounts}
    require(observed_roles == expected_roles, f"account matrix differs: {path}")
    table_count = 0
    for account in accounts:
        names = {table["name"] for table in account["tables"]}
        require({"daily_equity.parquet", "holding_ledger.parquet",
                 "order_ledger.parquet"} <= names,
                f"ledger table missing: {path}")
        for table in account["tables"]:
            check_ref(table, readback)
            table_count += 1
    return table_count


def audit(evidence_root, protocol_root, handoff_root=None):
    readback = FrozenReadback(lambda ref: ref['path'])
    evidence_root = Path(evidence_root).resolve()
    protocol_root = Path(protocol_root).resolve()
    v1 = evidence_root / "v1"
    follow_up = evidence_root / "follow-up"
    v1_matrix = {(role, scenario) for role in ("candidate", "neighbor", "base")
                 for scenario in ("normal", "cost", "delay")}
    follow_matrix = {(role, "normal") for role in ("candidate", "neighbor", "base")}
    v1_verification = read_json(v1 / "v1-verification.json")
    follow_verification = read_json(follow_up / "early-recent-verification.json")
    require(len(v1_verification["jobs"]) == len(V1_CANDIDATES) and
            {j["candidate_id"] for j in v1_verification["jobs"]} == set(V1_CANDIDATES),
            "V1 candidate receipt set is incomplete")
    require(len(follow_verification["jobs"]) == len(FOLLOW_UP) and
            {(j["label"], j["candidate_id"]) for j in follow_verification["jobs"]} == set(FOLLOW_UP),
            "follow-up receipt set is incomplete")
    v1_tables = 0
    for job in v1_verification["jobs"]:
        require(job["state"] == "succeeded", f"V1 job failed: {job}")
        v1_tables += check_receipt(v1 / job["candidate_id"] /
                                   "verified-receipt.json", 9, v1_matrix, readback)
    follow_tables = 0
    for job in follow_verification["jobs"]:
        require(job["state"] == "succeeded", f"follow-up job failed: {job}")
        follow_tables += check_receipt(
            follow_up / job["label"] / job["candidate_id"] /
            "verified-receipt.json", 3, follow_matrix, readback)
    require(v1_verification["failed_receipts"] == 0 and
            follow_verification["failed_receipts"] == 0,
            "a failed receipt is recorded")

    handoff_root = Path(handoff_root) if handoff_root else evidence_root.parent / "o2-handoff"
    handoff = handoff_root / "locked-candidate-handoff.json"
    amendment = handoff_root / "locked-candidate-handoff-amendment.json"
    amendment_data = read_json(amendment)
    handoff_sha = file_ref(handoff)["sha256"]
    require(amendment_data["base_handoff_sha256"] == handoff_sha,
            "handoff amendment does not bind the original handoff")
    close_ref = read_json(protocol_root / "close-only-targets-ref.json")
    require(amendment_data["v1_control_targets"]["exact_parent_2a089478"]
            ["target_sha256"] == close_ref["parent"]["target_sha256"],
            "parent control target differs")
    require(amendment_data["v1_control_targets"]["broad_liquid_20"]
            ["target_sha256"] == close_ref["base"]["target_sha256"],
            "base control target differs")

    account_paths = list(evidence_root.rglob("*"))
    require(not any("continuous" in str(path).lower() or
                    "2020" in path.name.lower() for path in account_paths),
            "continuous account artifact found in O2 evidence")
    return {
        "task_id": TASK_ID,
        "v1_receipts": len(v1_verification["jobs"]),
        "v1_account_cells": sum(job["verified_accounts"]
                                 for job in v1_verification["jobs"]),
        "early_recent_receipts": len(follow_verification["jobs"]),
        "early_recent_account_cells": sum(job["verified_accounts"]
                                          for job in follow_verification["jobs"]),
        "verified_table_refs": v1_tables + follow_tables,
        "failed_receipts": 0,
        "handoff_sha256": handoff_sha,
        "amendment_sha256": file_ref(amendment)["sha256"],
        "continuous_plans": 0,
        "continuous_outcomes_read": 0,
    }


def add_file(selected, destination, source):
    source = Path(source).resolve()
    require(source.is_file(), f"missing evidence source: {source}")
    selected.append((destination.replace("\\", "/"), source))


def selected_files(evidence_root, protocol_root, repo_root, handoff_root=None):
    selected = []
    v1 = Path(evidence_root) / "v1"
    follow_up = Path(evidence_root) / "follow-up"
    for name in ("v1-plans-frozen.json", "v1-submissions.json",
                 "v1-verification.json", "v1-economic-review.json",
                 "v1-economic-review.md", "v1-shortlist-lock.json"):
        add_file(selected, "account-stage/v1/" + name, v1 / name)
    for candidate in V1_CANDIDATES:
        for name in ("admitted-spec.json", "formation.json", "market.json",
                     "strategy.json", "registration.json",
                     "verified-receipt.json"):
            add_file(selected, f"account-stage/v1/{candidate}/{name}",
                     v1 / candidate / name)
    for name in ("early-recent-plans-frozen.json",
                 "early-recent-submissions.json",
                 "early-recent-verification.json",
                 "early-recent-economic-review.json"):
        add_file(selected, "account-stage/follow-up/" + name, follow_up / name)
    for label, candidate in FOLLOW_UP:
        for name in ("admitted-spec.json", "formation.json", "market.json",
                     "strategy.json", "registration.json",
                     "verified-receipt.json"):
            add_file(selected, f"account-stage/follow-up/{label}/{candidate}/{name}",
                     follow_up / label / candidate / name)

    handoff = Path(handoff_root) if handoff_root else Path(evidence_root).parent / "o2-handoff"
    for name in ("locked-candidate-handoff.json", "locked-candidate-handoff.md",
                 "locked-candidate-handoff-amendment.json"):
        add_file(selected, "handoff/" + name, handoff / name)
    for name in ("freeze.json", "close-only-targets-ref.json",
                 "close-only-evidence.json", "README.md"):
        add_file(selected, "protocol/allocation/" + name,
                 Path(protocol_root) / name)
    add_file(selected, "protocol/root-integration-freeze.json",
             Path(evidence_root).parent / "root-integrated-pre-return" /
             "root-integration-freeze.json")
    add_file(selected, "protocol/root-integrated-archive-receipt.json",
             Path(evidence_root).parent / "root-integrated-archive-receipt.json")
    for relative in SOURCE_FILES:
        add_file(selected, "consumed-source/" + relative, Path(repo_root) / relative)
    return selected


def archive(args):
    source_root = Path(args.archive_source).resolve()
    readback_root = Path(args.readback).resolve()
    receipt_path = Path(args.receipt).resolve()
    require(not source_root.exists() and not readback_root.exists() and
            not receipt_path.exists(), "archive destination already exists")
    summary = audit(args.evidence_root, args.protocol_root, args.handoff_root)
    frozen = read_json(Path(args.evidence_root).parent / "root-integrated-pre-return" /
                       "root-integration-freeze.json")
    for relative, identity in frozen["source_files"].items():
        require(file_ref(Path(args.repo_root) / relative) == identity,
                f"current source is not the frozen account source: {relative}")
    source_root.mkdir(parents=True)
    for relative, source in selected_files(args.evidence_root, args.protocol_root,
                                           args.repo_root, args.handoff_root):
        destination = source_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    store = CentralStore(prefix=args.store_prefix, archive_root=args.archive_root)
    bundle = store.freeze_tree(source_root, io_workers=1)
    restored = store.restore_tree(bundle["sha256"], readback_root)
    manifest = read_json(source_root / "artifact_bundle.json")
    for relative, item in manifest["files"].items():
        restored_file = readback_root / relative
        require(file_ref(restored_file) == {
            "bytes": item["byte_size"], "sha256": item["sha256"]},
                f"readback differs: {relative}")
    receipt = {
        "schema": "archive_readback_v1",
        "purpose": "R107 O2 account-stage metadata, source, and script evidence",
        "task_id": TASK_ID,
        "source_root": str(source_root),
        "archive_bundle": {
            "path": bundle["path"],
            "bytes": Path(bundle["path"]).stat().st_size,
            "sha256": bundle["sha256"],
            "uri": bundle["uri"],
        },
        "files": len(manifest["files"]),
        "readback_root": str(readback_root),
        "restored": restored,
        "audit": summary,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_bytes(json.dumps(receipt, ensure_ascii=False,
                                        sort_keys=True, indent=2).encode("utf-8"))
    print(json.dumps({"archive_bundle_sha256": bundle["sha256"],
                      "files": len(manifest["files"]),
                      "receipt": str(receipt_path),
                      "receipt_sha256": file_ref(receipt_path)["sha256"]},
                     sort_keys=True))


def parser():
    root = ArgumentParser()
    sub = root.add_subparsers(dest="command", required=True)
    audit_parser = sub.add_parser("audit")
    audit_parser.add_argument("--evidence-root", type=Path, required=True)
    audit_parser.add_argument("--protocol-root", type=Path, required=True)
    audit_parser.add_argument("--handoff-root", type=Path)
    audit_parser.add_argument("--output", type=Path)
    archive_parser = sub.add_parser("archive")
    archive_parser.add_argument("--evidence-root", type=Path, required=True)
    archive_parser.add_argument("--protocol-root", type=Path, required=True)
    archive_parser.add_argument("--handoff-root", type=Path)
    archive_parser.add_argument("--repo-root", type=Path, required=True)
    archive_parser.add_argument("--archive-source", type=Path, required=True)
    archive_parser.add_argument("--readback", type=Path, required=True)
    archive_parser.add_argument("--receipt", type=Path, required=True)
    archive_parser.add_argument("--archive-root", type=Path, required=True)
    archive_parser.add_argument("--store-prefix", default="qr_")
    return root


def main():
    args = parser().parse_args()
    if args.command == "audit":
        result = audit(args.evidence_root, args.protocol_root, args.handoff_root)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(json.dumps(result, ensure_ascii=False,
                                                sort_keys=True, indent=2).encode("utf-8"))
        print(json.dumps(result, sort_keys=True))
    else:
        archive(args)


if __name__ == "__main__":
    main()
