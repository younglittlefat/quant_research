"""Form, submit, and verify the locked R107-C continuous accounts."""

from datetime import datetime, timezone
import argparse
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
SCRATCH = ROOT / "reports/blind-oracle-r107-20261211/scratch/continuous-accounts"
O2_SOURCE = ROOT / "tools/research/blind-oracle-r107-20261211/frozen-o2"
O2_V1 = O2_SOURCE / "account-stage/v1"
FROZEN_MANIFEST = ROOT / "tools/research/blind-oracle-r107-20261211/frozen-o2-manifest.json"
SHARED = SCRATCH / "shared"
TASK = "engineering-r107-c-continuous-20261211"
LANE = "adaptive_etf_rotation"
START = "2020-01-02"
SIGNAL_START = "2018-01-02"
END = "2026-12-07"
BUILD = "3597cc297b6941c14c02634614bb663b548d249f4867448f4fe503c3ae925039"
VAULT_NAME = "V1"
VAULT_EXPOSURE = "contaminated_retest"
CAMPAIGN = "r107-allocation-close-only"
PARENT_DEFINITION = "2a089478"
BASE_POLICY = "broad_liquid_20"
HANDOFF = O2_SOURCE / "handoff/locked-candidate-handoff.json"
AMENDMENT = O2_SOURCE / "handoff/locked-candidate-handoff-amendment.json"
TARGET_REFERENCE = O2_SOURCE / "handoff/close-only-targets-ref.json"
CANDIDATES = {"corr-090": 0.90, "corr-080": 0.80, "corr-060": 0.60}
SCENARIOS = ("normal", "cost", "delay")
MARKET_REF = {"bytes": 23346, "sha256": "e5bb768fffea3840076f3680a102000542d3e3b67cbd4a44c43e00dbdedfd939"}


def json_bytes(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        indent=2,
        allow_nan=False,
        default=lambda item: item.item() if isinstance(item, np.generic) else str(item),
    ).encode("utf-8") + b"\n"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json_bytes(value)
    if path.exists() and path.read_bytes() != raw:
        raise ValueError(f"Refusing to overwrite a different frozen artifact: {path}")
    if not path.exists():
        path.write_bytes(raw)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def load_json(path):
    return json.loads(path.read_bytes())


def file_ref(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def verify_frozen_snapshot():
    manifest = load_json(FROZEN_MANIFEST)
    for relative, expected in manifest["files"].items():
        actual = file_ref(O2_SOURCE / relative)
        if actual != expected:
            raise ValueError(f"Frozen O2 source differs: {relative}")


def configure_paths(root, scratch_dir, market_input_dir=None):
    global ROOT, SCRATCH, O2_SOURCE, O2_V1, FROZEN_MANIFEST, SHARED
    global HANDOFF, AMENDMENT, TARGET_REFERENCE
    ROOT = Path(root).resolve()
    SCRATCH = Path(scratch_dir).resolve()
    O2_SOURCE = ROOT / "tools/research/blind-oracle-r107-20261211/frozen-o2"
    O2_V1 = O2_SOURCE / "account-stage/v1"
    FROZEN_MANIFEST = ROOT / "tools/research/blind-oracle-r107-20261211/frozen-o2-manifest.json"
    SHARED = Path(market_input_dir).resolve() if market_input_dir else SCRATCH / "shared"
    HANDOFF = O2_SOURCE / "handoff/locked-candidate-handoff.json"
    AMENDMENT = O2_SOURCE / "handoff/locked-candidate-handoff-amendment.json"
    TARGET_REFERENCE = O2_SOURCE / "handoff/close-only-targets-ref.json"
    for path in (ROOT, ROOT / "src"):
        if str(path) not in sys.path:
            sys.path.insert(0, str(path))


def load_o2_runtime():
    """Use O2's frozen market implementation with the checked-out AER adapter."""
    source_src = O2_SOURCE / "src"
    current_src = ROOT / "src"
    if str(current_src) not in sys.path:
        sys.path.insert(0, str(current_src))
    for name, path in (
        ("quant_research_blind_oracle.schema", source_src / "quant_research_blind_oracle/schema.py"),
        ("quant_research_blind_oracle.adapters.market", source_src / "quant_research_blind_oracle/adapters/market.py"),
    ):
        spec = spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Cannot load frozen O2 module: {path}")
        module = module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)

    from quant_research_blind_oracle.adapters.aer_etf import AERETF
    from quant_research_blind_oracle.schema import VaultSpec
    from quant_research_signals.live.blind_etf_shadow import scores

    return AERETF, VaultSpec, scores


def normalize_grid(grid):
    return {
        str(pd.Timestamp(day).date()): {
            str(symbol): float(weight) for symbol, weight in sorted(weights.items())
        }
        for day, weights in grid.items()
    }


def dense(grid, days, codes):
    index = pd.DatetimeIndex(list(grid), name="formation_date")
    frame = pd.DataFrame(list(grid.values()), index=index, columns=codes).fillna(0.0)
    return frame.reindex(pd.DatetimeIndex(days, name="formation_date"), method="ffill").fillna(0.0)


def exact_prefix(actual, frozen):
    actual_frame = pd.DataFrame.from_dict(actual, orient="index").sort_index().fillna(0.0)
    frozen_frame = pd.DataFrame.from_dict(frozen, orient="index").sort_index().fillna(0.0)
    actual_frame = actual_frame.reindex(columns=frozen_frame.columns, fill_value=0.0)
    actual_frame = actual_frame.reindex(frozen_frame.index)
    pd.testing.assert_frame_equal(
        actual_frame,
        frozen_frame,
        check_exact=True,
        check_dtype=False,
        check_index_type=False,
        check_column_type=False,
    )


def form_targets():
    verify_frozen_snapshot()
    AERETF, VaultSpec, parent_scores = load_o2_runtime()
    vault = VaultSpec(VAULT_NAME, VAULT_EXPOSURE)

    class ContinuousAER(AERETF):
        def window(self, selected_vault):
            if selected_vault != vault:
                raise ValueError("R107-C continuous accounts use the original V1 signal origin")
            return SIGNAL_START, END

    adapter = ContinuousAER()
    codes = tuple(sorted(adapter.universe(CAMPAIGN, vault)))
    seed = sha256(b"r107-allocation-close-only-v1").digest()
    features = adapter.features(CAMPAIGN, vault, codes, seed)
    scores = parent_scores(features, PARENT_DEFINITION)
    source_sessions = list(adapter._session.last[0].index)
    source_days = [str(pd.Timestamp(day).date()) for day in source_sessions]
    if source_days[0] != SIGNAL_START or source_days[-1] != END:
        raise ValueError(f"Unexpected C source window: {source_days[0]}..{source_days[-1]}")
    days = [day for day in source_days if START <= day <= END]

    handoff = load_json(HANDOFF)
    amendment = load_json(AMENDMENT)
    target_reference = load_json(TARGET_REFERENCE)
    expected_base = amendment["v1_control_targets"][BASE_POLICY]["target_sha256"]
    expected_parent = amendment["v1_control_targets"]["exact_parent_2a089478"]["target_sha256"]
    target_checks = []
    result = {}
    for candidate_id, limit in CANDIDATES.items():
        construction = dict(
            correlation_limit=limit,
            mode="long_only",
            rebalance_step=10,
            top_k=2,
            volatility_target=0.95,
            weight_cap=0.5,
        )
        targets = adapter.target_weights(
            CAMPAIGN,
            vault,
            codes,
            scores,
            construction,
            base_policy=BASE_POLICY,
        )
        frozen = load_json(O2_V1 / candidate_id / "strategy.json")["grids"]
        candidate = normalize_grid(targets.grid)
        base = normalize_grid(targets.base)
        parent = normalize_grid(targets.neighbor)
        exact_prefix(candidate, frozen["candidate"])
        exact_prefix(base, frozen["base"])
        exact_prefix(parent, frozen["neighbor"])
        if digest({day: candidate[day] for day in frozen["candidate"]}) != amendment["candidate_target_hashes"][candidate_id]:
            raise ValueError(f"Locked candidate prefix digest differs: {candidate_id}")
        if digest({day: base[day] for day in frozen["base"]}) != expected_base:
            raise ValueError(f"Locked Base prefix digest differs: {candidate_id}")
        if digest({day: parent[day] for day in frozen["neighbor"]}) != expected_parent:
            raise ValueError(f"Locked parent prefix digest differs: {candidate_id}")
        target_checks.extend(
            [
                {"candidate_id": candidate_id, "role": "candidate", "prefix_rows": len(frozen["candidate"]), "prefix_exact": True},
                {"candidate_id": candidate_id, "role": "base", "prefix_rows": len(frozen["base"]), "prefix_exact": True},
                {"candidate_id": candidate_id, "role": "parent", "prefix_rows": len(frozen["neighbor"]), "prefix_exact": True},
            ]
        )
        result[candidate_id] = {
            "candidate": candidate,
            "parent": parent,
            "base": base,
            "construction": construction,
            "definition_sha256": amendment["candidate_target_hashes"][candidate_id],
            "candidate_target_sha256": digest(candidate),
            "parent_target_sha256": digest(parent),
            "base_target_sha256": digest(base),
            "locked_candidate_target_sha256": amendment["candidate_target_hashes"][candidate_id],
            "locked_parent_target_sha256": expected_parent,
            "locked_base_target_sha256": expected_base,
            "candidate_formations": len(candidate),
            "parent_formations": len(parent),
            "base_formations": len(base),
        }

    return {
        "adapter": adapter,
        "codes": codes,
        "days": days,
        "targets": result,
        "handoff": handoff,
        "amendment": amendment,
        "target_reference": target_reference,
        "target_checks": target_checks,
        "seed_sha256": sha256(seed).hexdigest(),
        "source_files": {
            "allocation_targets": file_ref(O2_SOURCE / "ops/blind_oracle/r107_allocation_targets.py"),
            "parent_signal": file_ref(O2_SOURCE / "src/quant_research_signals/live/blind_etf_shadow.py"),
            "market": file_ref(O2_SOURCE / "src/quant_research_blind_oracle/adapters/market.py"),
        },
    }


def form_one(store, release, binary, shared_market, codes, days, candidate_id, record):
    from ops.backtest_service.admit_research_orders import archive_order_inputs, publish_spec
    from ops.backtest_service.formed_research_orders import check_etf_targets
    from ops.blind_oracle.aer_orders import account_market
    from ops.blind_oracle.etf_orders import EngineeringInputs
    from quant_research_signal_runtime.dynamic_stock_execution import file_reference

    order_trial = f"r107c-{candidate_id}-continuous-20261211"
    folder = SCRATCH / order_trial
    folder.mkdir(parents=True, exist_ok=True)
    inputs = EngineeringInputs(folder)
    market_account = account_market(inputs, shared_market, days, list(codes))
    role_bindings = []
    rows = []
    role_refs = {}
    for role in ("candidate", "parent", "base"):
        grid = {day: weights for day, weights in record[role].items() if START <= day <= END}
        frame = dense(grid, days, codes)
        event_days = sorted(day for day in grid if START <= day <= END)
        receipt = pd.DataFrame(
            {"risk_ready": frame.index.strftime("%Y-%m-%d").isin(event_days)},
            index=frame.index,
        )
        target_path = folder / f"{role}-frozen_targets.parquet"
        receipt_path = folder / f"{role}-formation_receipt.parquet"
        frame.reset_index().to_parquet(target_path, index=False)
        receipt.reset_index().to_parquet(receipt_path, index=False)
        role_refs[role] = {
            "frozen_targets": {"file": target_path.name, "ref": inputs.pin(target_path)},
            "formation_receipt": {"file": receipt_path.name, "ref": inputs.pin(receipt_path)},
        }
        for scenario in SCENARIOS:
            account = dict(
                market_account,
                item_id=role,
                targets=frame.to_numpy().tolist(),
                target_event_dates=event_days,
                execution_lag=2 if scenario == "delay" else 1,
                cost_bps=10 if scenario == "cost" else 5,
            )
            if scenario == "cost":
                account["execution_policy"] = {"commission_rate": 0.0006, "min_fee": 5.0}
            check_etf_targets(account, frame, event_days=event_days)
            input_ref = inputs.save(
                f"{role}-{scenario}",
                {"schema": "qr-etf-formed-orders-v1", "account": account},
            )
            order_request = json.loads(
                subprocess.check_output(
                    [str(binary), "form-target-orders", str(inputs.resolve(input_ref)), input_ref["sha256"]]
                )
            )
            orders_ref = inputs.save(f"{role}-{scenario}-orders", order_request)
            axes = {"role": role, "cohort": "continuous", "scenario": scenario}
            role_bindings.append(
                {
                    **axes,
                    "account_rule": "etf_formed_cash_v1",
                    "input_ref": input_ref,
                    "orders_ref": orders_ref,
                }
            )
            rows.append({**axes, "input_sha256": input_ref["sha256"], "orders_ref": orders_ref})

    source_record = {
        "o2_handoff": file_ref(HANDOFF),
        "o2_amendment": file_ref(AMENDMENT),
        "close_only_target_reference": file_ref(TARGET_REFERENCE),
        "candidate_id": candidate_id,
        "locked_v1_candidate_target_sha256": record["locked_candidate_target_sha256"],
        "locked_v1_parent_target_sha256": record["locked_parent_target_sha256"],
        "locked_v1_base_target_sha256": record["locked_base_target_sha256"],
        "target_reconstruction": {
            "source_window": [SIGNAL_START, END],
            "account_window": [START, END],
            "candidate_target_sha256": record["candidate_target_sha256"],
            "parent_target_sha256": record["parent_target_sha256"],
            "base_target_sha256": record["base_target_sha256"],
            "prefix_checks_exact": True,
            "candidate_formations": record["candidate_formations"],
            "parent_formations": record["parent_formations"],
            "base_formations": record["base_formations"],
        },
    }
    strategy = inputs.save(
        "strategy",
        {
            "schema": "r107-c-continuous-account-strategy-v1",
            "campaign_id": CAMPAIGN,
            "candidate_id": candidate_id,
            "candidate_definition": candidate_id,
            "candidate_definition_sha256": record["locked_candidate_target_sha256"],
            "parent_definition_sha256": "2a0894783bfbc052db4ffed7a7b2de1d53faffb9ff320d1aacefcceb6aa4b425",
            "construction": record["construction"],
            "base_policy": BASE_POLICY,
            "signal_origin": SIGNAL_START,
            "account_window": [START, END],
            "exposure_status": VAULT_EXPOSURE,
            "roles": ["candidate", "parent", "base"],
            "scenarios": {
                "normal": {"execution_lag": 1, "cost_bps": 5},
                "cost": {"execution_lag": 1, "cost_bps": 10, "commission_rate": 0.0006, "minimum_fee_cny": 5},
                "delay": {"execution_lag": 2, "cost_bps": 5},
            },
            "o2_locked_candidate_id": candidate_id,
            "source_record": source_record,
            "rust_build_sha256": BUILD,
        },
    )
    formation = inputs.save(
        "formation",
        {
            "schema": "qr-order-aer-formation-v1",
            "roles": role_refs,
            "members": {
                f"{role}-{name}.parquet": item["ref"]
                for role, role_items in role_refs.items()
                for name, item in role_items.items()
            },
            "order_formation_build": file_reference(binary)["sha256"],
            "source_check": source_record,
        },
    )
    admission = {
        "schema": "qr-research-order-admission-v2",
        "trial_id": order_trial,
        "task_id": TASK,
        "lane": LANE,
        "principal": "research",
        "build_sha256": BUILD,
        "strategy_ref": strategy,
        "market_ref": MARKET_REF,
        "formation_ref": formation,
        "accounts": role_bindings,
        "formation_contract": "aer_reconstruction",
        "clock": {"information_cutoff": END, "execution_phase": "open", "timezone": "Asia/Shanghai"},
    }
    with store.batch_connections():
        archive_order_inputs(store, {path: digest_value for digest_value, path in inputs.paths.items()}, io_workers=4)
    spec_path = publish_spec(release, folder, admission, rows)
    return {
        "trial_id": order_trial,
        "folder": str(folder),
        "spec_path": str(spec_path),
        "strategy_ref": strategy,
        "formation_ref": formation,
        "market_ref": MARKET_REF,
        "roles": ["candidate", "parent", "base"],
        "account_count": len(rows),
    }


def main():
    SCRATCH.mkdir(parents=True, exist_ok=True)
    formed = form_targets()
    from ops.backtest_service.admit_research_orders import store_for
    from ops.backtest_service.service_client import ServiceClient
    from quant_research_backtest_service.admission import archive_approved_bytes
    from quant_research_backtest_service.daily import daily_release
    from quant_research_signal_runtime.dynamic_stock_execution import file_reference

    release = daily_release()
    settings = load_json(release / "installation.json")
    if settings["build_sha256"] != BUILD:
        raise ValueError("Active Rust release build differs from the frozen R107 receipts")
    binary = release / "qr-backtest.exe"
    if file_reference(binary)["sha256"] != BUILD:
        raise ValueError("Installed Rust binary differs from the frozen R107 account build")
    store = store_for(settings)
    shared_market = load_json(SHARED / "continuous-market.json")
    if shared_market.get("sessions", [None])[0] != START or shared_market.get("sessions", [None])[-1] != END:
        raise ValueError("Shared R107 market does not cover the required continuous window")
    prepared = []
    for candidate_id in CANDIDATES:
        prepared.append(
            form_one(
                store,
                release,
                binary,
                shared_market,
                formed["codes"],
                formed["days"],
                candidate_id,
                formed["targets"][candidate_id],
            )
        )
    manifest = {
        "schema": "r107-c-continuous-prepared-v1",
        "task_id": TASK,
        "lane": LANE,
        "source_window": [SIGNAL_START, END],
        "account_window": [START, END],
        "exposure_status": VAULT_EXPOSURE,
        "initial_cash_cny": 50000,
        "cohort": "continuous",
        "build_sha256": BUILD,
        "market_ref": MARKET_REF,
        "seed_sha256": formed["seed_sha256"],
        "source_files": formed["source_files"],
        "target_checks": formed["target_checks"],
        "prepared": prepared,
        "status": "prepared",
    }
    write_json(SCRATCH / "c-prepared.json", manifest)
    prepared_ref = archive_approved_bytes(store, (SCRATCH / "c-prepared.json").read_bytes())
    if store.resolve(prepared_ref["sha256"]).read_bytes() != (SCRATCH / "c-prepared.json").read_bytes():
        raise ValueError("C prepared manifest CAS readback differs")

    with ServiceClient(release) as client:
        for item in prepared:
            folder = Path(item["folder"])
            submitted_path = folder / "service-run.json"
            if submitted_path.exists():
                prior = load_json(submitted_path)
                run_id, plan = prior["run_id"], prior["plan"]
            else:
                plan = client.prepare_orders(item["spec_path"])
                job = client.submit(plan)
                run_id = job["run_id"]
                write_json(
                    submitted_path,
                    {
                        "run_id": run_id,
                        "plan": plan,
                        "job": job,
                        "trial_id": plan["trial_id"],
                        "definition_sha256": plan["definition_sha256"],
                    },
                )
            client.poll_until_done(run_id)
            receipt = client.verify(
                run_id,
                plan["trial_id"],
                plan["definition_sha256"],
                tables=True,
                include_plan=True,
            )
            write_json(folder / "verified.json", receipt)
            print(
                json.dumps(
                    {
                        "verified": item["trial_id"],
                        "run_id": run_id,
                        "artifact": receipt["artifact"],
                        "accounts": receipt["verified_accounts"],
                        "tables": sum(len(account["tables"]) for account in receipt["accounts"]),
                    },
                    indent=2,
                ),
                flush=True,
            )
    print(json.dumps({"status": "verified", "prepared_ref": prepared_ref, "finalists": len(prepared)}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3],
                        help="repository root containing src, ops, and the frozen-o2 directory")
    parser.add_argument("--scratch-dir", type=Path,
                        default=Path(__file__).resolve().parents[3] / "reports/blind-oracle-r107-20261211/scratch/continuous-accounts",
                        help="directory for newly prepared continuous-account files")
    parser.add_argument("--market-input-dir", type=Path,
                        default=Path(__file__).resolve().parents[3] / "reports/blind-oracle-r107-20261211/validation/small-inputs/continuous-accounts/shared",
                        help="directory containing continuous-market.json")
    options = parser.parse_args()
    configure_paths(options.root, options.scratch_dir, options.market_input_dir)
    main()
