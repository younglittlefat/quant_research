"""Assemble completed offline provider preparations without preparing or replaying.

Sources may be closed ``--prepare-only`` directories or an explicit completed
checkpoint prefix of a failed preparation.  This tool verifies the saved inputs
and complete oracle accounts, then writes a fresh NAS directory accepted by
``--resume-prepared``.  It never copies account books or changes checkpoints.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from datetime import datetime, timezone
import math
from pathlib import Path
import re

from quant_research.adapters.storage import RunStore, file_hash, json_value, read_json, write_json
from quant_research.continuity.contracts import environment_identity, runtime_identity
from quant_research.continuity.provider_pool import _contract, _validate_job
from quant_research.core.experiment import canonical_hash


WORKSPACE = Path(__file__).resolve().parents[1]
HARNESS = WORKSPACE / "tools/benchmark_native_providers.py"
VARIABLE_PROTOCOL_FIELDS = {"created_at_utc", "inputs", "case_ids"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference(path):
    path = Path(path).absolute()
    return {"path": str(path), "sha256": file_hash(path), "bytes": path.stat().st_size}


def exact(reference_value, verified):
    require(isinstance(reference_value, dict) and set(reference_value) ==
            {"path", "sha256", "bytes"}, "source needs a strict three-key reference")
    path = Path(reference_value["path"])
    require(path.is_absolute() and type(reference_value["bytes"]) is int and
            reference_value["bytes"] >= 0 and isinstance(reference_value["sha256"], str) and
            re.fullmatch(r"[0-9a-f]{64}", reference_value["sha256"]),
            "invalid source reference")
    key = (str(path).casefold(), reference_value["sha256"], reference_value["bytes"])
    if key not in verified:
        require(path.is_file() and path.stat().st_size == reference_value["bytes"] and
                file_hash(path) == reference_value["sha256"],
                "saved source bytes changed: " + str(path))
        verified.add(key)
    return path


def saved(path, value):
    path = Path(path)
    require(not path.exists(), "assembly refuses to overwrite: " + str(path))
    write_json(path, value)
    return reference(path)


def verify_source(root, expected_harness, expected_runtime, expected_environment, verified,
                  checkpoint_cases=None):
    root = Path(root).absolute()
    require(root.is_dir(), "prepared source directory is missing")
    protocol_ref = reference(root / "protocol.json")
    exact(protocol_ref, verified)
    protocol = read_json(Path(protocol_ref["path"]))
    require(protocol["schema"] == "actual_native_provider_ab_protocol_v1" and
            protocol["harness_ref"] == expected_harness and
            protocol["runtime"] == expected_runtime and
            protocol["environment"] == expected_environment,
            "prepared runtime/environment/harness differs from current source")
    require(all(protocol[k] == v for k, v in
                (("paired_blocks", 6), ("replicas_per_case_per_arm", 3), ("max_workers", 3))),
            "prepared A/B count or worker bound differs")
    require(protocol["order"] == ["AB", "BA"] * 3 and
            protocol["hash_seed"] == "20261020", "prepared order/hash seed differs")
    require(isinstance(protocol["inputs"], list) and protocol["inputs"],
            "prepared protocol has no frozen inputs")
    for item in protocol["inputs"]:
        exact(item, verified)
    require(isinstance(protocol["case_ids"], list) and protocol["case_ids"] and
            len(protocol["case_ids"]) == len(set(protocol["case_ids"])),
            "original protocol case IDs are missing or repeated")
    clock_ref = reference(root / "outer-clock.json")
    clock = read_json(exact(clock_ref, verified))
    clock_seconds = clock.get("wall_seconds_including_common_preparation_baseline_and_summary")
    require(type(clock_seconds) in (int, float) and
            math.isfinite(clock_seconds) and clock_seconds >= 0,
            "original preparation clock is not finite and closed")
    if checkpoint_cases is None:
        require(clock.get("status") == "prepared_oracles_only",
                "original preparation did not finish")
        preparation_ref = reference(root / "preparation.json")
        preparation = read_json(exact(preparation_ref, verified))
        require(set(preparation) == {"protocol_ref", "templates", "oracles", "wall_seconds"},
                "unknown original preparation schema")
        require(exact(preparation["protocol_ref"], verified).resolve() ==
                (root / "protocol.json").resolve() and
                preparation["protocol_ref"] == protocol_ref,
                "preparation points to another protocol")
        templates, oracles = preparation["templates"], preparation["oracles"]
        require(isinstance(templates, list) and templates and isinstance(oracles, dict) and
                len(templates) == len(oracles) == len(protocol["case_ids"]),
                "original template/oracle/case inventory differs")
        require(type(preparation["wall_seconds"]) in (int, float) and
                math.isfinite(preparation["wall_seconds"]) and
                preparation["wall_seconds"] >= 0,
                "original common preparation clock invalid")
        old_keys = [job["model_key"] for job in templates]
        require(old_keys == ["model_" + str(i) for i in range(1, len(old_keys) + 1)] and
                set(oracles) == set(old_keys),
                "original completed model keys or oracles repeat")
        selected = list(zip(old_keys, templates))
        source_kind = "complete_prepare_only"
        excluded_case_ids = []
    else:
        require(clock.get("status") == "failed" and not (root / "preparation.json").exists(),
                "checkpoint source must preserve an incomplete failed preparation")
        require(isinstance(checkpoint_cases, list) and checkpoint_cases and
                len(checkpoint_cases) < len(protocol["case_ids"]) and
                checkpoint_cases == ["model_" + str(i) for i in range(1, len(checkpoint_cases) + 1)],
                "explicit failed checkpoints must be a completed contiguous prefix")
        selected = []
        for old_key in checkpoint_cases:
            checkpoint = read_json(exact(reference(root / "prepared-cases" / (old_key + ".json")),
                                         verified))
            selected.append((old_key, checkpoint["template"]))
        preparation_ref = None
        preparation = None
        oracles = None
        source_kind = "failed_preparation_completed_checkpoint_prefix"
        excluded_case_ids = protocol["case_ids"][len(checkpoint_cases):]
        require(not (root / "prepared-cases" /
                     ("model_" + str(len(checkpoint_cases) + 1) + ".json")).exists(),
                "failed checkpoint prefix extends beyond explicit selection")
    entries = []
    for position, (old_key, job) in enumerate(selected):
        require(job["model_key"] == old_key, "checkpoint model key differs")
        checkpoint_ref = reference(root / "prepared-cases" / (old_key + ".json"))
        checkpoint = read_json(exact(checkpoint_ref, verified))
        oracle_ref = checkpoint.get("oracle_ref")
        if oracles is not None:
            require(oracle_ref == oracles[old_key], "completed preparation oracle differs")
        require(checkpoint.get("template") == job and
                checkpoint.get("reuse") is False and
                isinstance(checkpoint.get("execution_contract"), dict),
                "original prepared-case checkpoint differs")
        case_id = protocol["case_ids"][position]
        oracle_path = exact(oracle_ref, verified)
        oracle = read_json(oracle_path)
        require(oracle.get("case_id") == case_id and isinstance(oracle.get("accounts"), dict) and
                oracle["accounts"], "oracle case/scenarios are incomplete")
        require(Path(oracle["root"]).resolve() == (root / "oracles" / old_key).resolve(),
                "oracle account root leaves its original checkpoint")
        require(job["provider_sha256"] == canonical_hash(job["provider"]) and
                job["financial_contract_sha256"] == canonical_hash(_contract(job)),
                "original job provider/financial hash changed")
        authorization = {"provider_sha256": [job["provider_sha256"]],
                         "financial_contract_sha256": [job["financial_contract_sha256"]]}
        core = {"purpose": "engineering_fixture", "runtime": protocol["runtime"],
                "environment": protocol["environment"],
                "approved_models": {old_key: {"lane": job["lane"],
                                              "execution_contract": checkpoint["execution_contract"]}}}
        _validate_job(job, core, authorization, rehash_inputs=False)
        for item in job["input_refs"]:
            exact(item, verified)
        for item in oracle.get("source_refs", []):
            exact(item, verified)
        require(oracle.get("source_refs") == job["input_refs"],
                "oracle frozen source graph differs from checkpoint job")
        require(len({scenario["name"] for scenario in job["scenarios"]}) ==
                len(job["scenarios"]) and
                set(oracle["accounts"]) == {scenario["name"] for scenario in job["scenarios"]},
                "complete scenario NI inventory differs from oracle accounts")
        store = RunStore(Path(oracle["root"]))
        table_count = row_count = 0
        for scenario in job["scenarios"]:
            name = scenario["name"]
            account = oracle["accounts"][name]
            identity = scenario["expected_identity"]
            require(json_value(account["identity"]) == json_value(identity) and
                    account["account_id"] == canonical_hash(identity) and
                    account["audit"].get("status") == "passed" and
                    account["reused"] is False and account["cache_origin"] == "computed",
                    "oracle full expected NI/audit/cache origin differs: " + name)
            manifest_path = store.root / "accounts" / account["account_id"] / "manifest.json"
            require(file_hash(manifest_path) == account["manifest_sha256"],
                    "physical account manifest differs: " + name)
            tables, manifest = store.load_account(account["account_id"], identity, required=True)
            require(json_value(manifest["audit"]) == json_value(account["audit"]) and
                    set(tables) == set(manifest["tables"]),
                    "oracle account readback/audit differs: " + name)
            table_count += len(tables)
            row_count += sum(len(frame) for frame in tables.values())
        entries.append({"case_id": case_id, "job": job, "oracle_ref": oracle_ref,
                        "checkpoint_ref": checkpoint_ref,
                        "execution_contract": checkpoint["execution_contract"],
                        "verified_tables": table_count, "verified_rows": row_count})
    return {"root": str(root), "protocol": protocol, "protocol_ref": protocol_ref,
            "preparation_ref": preparation_ref, "outer_clock_ref": clock_ref,
            "source_kind": source_kind, "original_clock_seconds": clock_seconds,
            "original_preparation_seconds": preparation["wall_seconds"] if preparation else None,
            "excluded_case_ids": excluded_case_ids,
            "entries": entries}


def assemble(sources, output, *, checkpoint_root=None, checkpoint_cases=None, require_nas=True):
    output = Path(output).absolute()
    require(not output.exists() and output.is_absolute(), "a fresh output directory is required")
    if require_nas:
        require(str(output).startswith("\\\\"), "assembled output must be NAS UNC")
    require(sources or checkpoint_root, "at least one prepared source is required")
    roots = ([checkpoint_root] if checkpoint_root else []) + list(sources)
    require(len({str(Path(source).absolute()).casefold() for source in roots}) == len(roots),
            "source preparation roots must be explicit and distinct")
    require((checkpoint_root is None and checkpoint_cases is None) or
            (checkpoint_root is not None and checkpoint_cases is not None),
            "checkpoint root and explicit case prefix are required together")
    require(all(not output.is_relative_to(Path(source).absolute()) for source in roots),
            "assembly output cannot be inside an original preparation")
    verified = set()
    harness = reference(HARNESS)
    runtime, environment = runtime_identity(), environment_identity()
    prepared = []
    if checkpoint_root:
        prepared.append(verify_source(checkpoint_root, harness, runtime, environment, verified,
                                      checkpoint_cases))
    prepared.extend(verify_source(source, harness, runtime, environment, verified)
                    for source in sources)
    base = prepared[0]["protocol"]
    common = {key: value for key, value in base.items() if key not in VARIABLE_PROTOCOL_FIELDS}
    for source in prepared[1:]:
        protocol = source["protocol"]
        require(set(protocol) == set(base) and
                {key: value for key, value in protocol.items()
                 if key not in VARIABLE_PROTOCOL_FIELDS} == common,
                "closed protocols have different runtime, clock, acceptance, or A/B rules")
    case_ids = [entry["case_id"] for source in prepared for entry in source["entries"]]
    require(len(case_ids) == len(set(case_ids)), "merged original case IDs repeat")
    merged_protocol = deepcopy(base)
    merged_protocol["created_at_utc"] = datetime.now(timezone.utc).isoformat()
    merged_protocol["inputs"] = [item for source in prepared for item in source["protocol"]["inputs"]]
    merged_protocol["case_ids"] = case_ids
    merged_protocol["source_protocol_refs"] = [source["protocol_ref"] for source in prepared]
    merged_protocol["source_preparation_refs"] = [source["preparation_ref"] for source in prepared
                                                   if source["preparation_ref"] is not None]
    merged_protocol["source_outer_clock_refs"] = [source["outer_clock_ref"] for source in prepared]
    merged_protocol["source_preparation_provenance"] = [
        {"source_kind": source["source_kind"], "protocol_ref": source["protocol_ref"],
         "preparation_ref": source["preparation_ref"],
         "outer_clock_ref": source["outer_clock_ref"],
         "selected_checkpoint_refs": [entry["checkpoint_ref"] for entry in source["entries"]],
         "excluded_incomplete_case_ids": source["excluded_case_ids"],
         "original_outer_clock_seconds": source["original_clock_seconds"],
         "original_common_preparation_seconds": source["original_preparation_seconds"]}
        for source in prepared]
    merged_protocol["assembly_tool_ref"] = reference(__file__)
    merged_protocol["assembly_only_no_replay"] = True
    # Rebase only administrative model/job labels.  The original financial
    # contract remains byte-for-byte identical after canonical hashing.
    templates, oracles, checkpoints, verification = [], {}, {}, {}
    staged = []
    for number, (source, entry) in enumerate(
            ((source, entry) for source in prepared for entry in source["entries"]), start=1):
        key = "model_" + str(number)
        job = deepcopy(entry["job"])
        job["model_key"] = key
        job["job_id"] = key + "-oracle"
        require(job["financial_contract_sha256"] == canonical_hash(_contract(job)),
                "model-key rebasing changed a financial contract")
        staged.append((key, job, source, entry))
        templates.append(job)
        oracles[key] = entry["oracle_ref"]
        checkpoints[key] = entry["checkpoint_ref"]
        verification[key] = {"case_id": entry["case_id"],
                             "physical_tables_sha_and_load_account_verified": entry["verified_tables"],
                             "readback_rows": entry["verified_rows"]}
    output.mkdir(parents=True)
    protocol_ref = saved(output / "protocol.json", merged_protocol)
    for key, job, source, entry in staged:
        saved(output / "prepared-cases" / (key + ".json"),
              {"template": job, "oracle_ref": entry["oracle_ref"],
               "execution_contract": entry["execution_contract"], "reuse": False,
               "original_checkpoint_ref": entry["checkpoint_ref"],
               "original_preparation_ref": source["preparation_ref"],
               "original_protocol_ref": source["protocol_ref"]})
    known_closed_seconds = sum(source["original_preparation_seconds"] for source in prepared
                               if source["original_preparation_seconds"] is not None)
    preparation = {"protocol_ref": protocol_ref, "templates": templates, "oracles": oracles,
                   "wall_seconds": known_closed_seconds if all(
                       source["original_preparation_seconds"] is not None for source in prepared)
                       else None,
                   "known_closed_preparation_seconds": known_closed_seconds,
                   "source_preparation_refs": [source["preparation_ref"] for source in prepared
                                               if source["preparation_ref"] is not None],
                   "source_protocol_refs": [source["protocol_ref"] for source in prepared],
                   "source_outer_clock_refs": [source["outer_clock_ref"] for source in prepared],
                   "source_preparation_provenance": merged_protocol["source_preparation_provenance"],
                   "original_checkpoint_refs": checkpoints,
                   "verified_original_oracle_accounts": verification,
                   "assembly_tool_ref": reference(__file__), "account_replay_calls": 0,
                   "source_wall_seconds_are_separate_original_clocks": True,
                   "failed_source_outer_clock_excluded_from_merged_common_preparation_seconds": True}
    preparation_ref = saved(output / "preparation.json", preparation)
    return {"protocol_ref": protocol_ref, "preparation_ref": preparation_ref,
            "models": len(templates), "verified_strict_refs": len(verified),
            "verified_original_account_tables": sum(row["physical_tables_sha_and_load_account_verified"]
                                                    for row in verification.values()),
            "account_replay_calls": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepared", type=Path, action="append", default=[],
                        help="one closed prepare-only benchmark directory; repeat in desired model order")
    parser.add_argument("--checkpoint-root", type=Path,
                        help="one failed original preparation with an explicit completed checkpoint prefix")
    parser.add_argument("--case", action="append", dest="checkpoint_cases",
                        help="completed model_N from --checkpoint-root, in original order; repeat")
    parser.add_argument("--out", type=Path, required=True, help="fresh NAS UNC output directory")
    args = parser.parse_args()
    print(assemble(args.prepared, args.out, checkpoint_root=args.checkpoint_root,
                   checkpoint_cases=args.checkpoint_cases))


if __name__ == "__main__":
    main()
