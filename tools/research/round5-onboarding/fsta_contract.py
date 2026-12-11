"""Build and validate the FSTA central onboarding drafts without mutation."""
import argparse
from datetime import datetime, timezone
import importlib.util
from pathlib import Path
import sys

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import validate_mandate
from quant_research.core.experiment import canonical_hash
from quant_research.lanes.fsta import FSTAResearch
from quant_research.lanes.fsta_definitions import POLICY

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import check_base_readiness


LANE = "financial_sector_tactical_allocation"
BASE_ID = "fsta_nonbank_equal_weight_control_v1"
WINDOW = {"start": "2017-01-03", "end": "2026-06-09"}
PUBLISHED_ITEMS = [f"FSTA02-{number:02d}" for number in range(1, 16)]
NATIVE_TABLES = ["daily_equity", "holdings", "trade_ledger", "frozen_targets", "formation_receipt"]


def reference(workspace, relative):
    workspace = Path(workspace).resolve()
    path = (workspace / relative).resolve()
    if not path.is_relative_to(workspace) or not path.is_file():
        raise FileNotFoundError(path)
    return {"path": path.relative_to(workspace).as_posix(), "sha256": file_hash(path)}


def _load_provider(workspace):
    path = Path(workspace) / "tools/research/round5-onboarding/provider.py"
    spec = importlib.util.spec_from_file_location("round5_fsta_provider", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inspect_base(workspace, snapshot_root):
    module = _load_provider(workspace)
    prepared = module.prepare({
        "lane": LANE,
        "config": {
            "lane": LANE,
            "snapshot_root": str(Path(snapshot_root).resolve()),
            "strategy_id": BASE_ID,
            "source_identity": "1847067567812d81242b8d5871308f0ebffa5bdec258baa2d8c61ae95ec08433",
        },
        "execution": {"initial_cash": 100_000_000},
        "window": WINDOW,
    })
    targets = prepared["targets"]
    manifest = Path(snapshot_root).resolve() / "fsta/manifest.json"
    return {
        "assets": sorted(targets.ts_code.unique().tolist()),
        "sessions": len(prepared["sessions"]),
        "first_session": str(prepared["sessions"][0].date()),
        "last_session": str(prepared["sessions"][-1].date()),
        "formations": len(prepared["details"]["decisions"]),
        "target_rows": len(targets),
        "max_gross": float(targets.groupby("formation_date").target_weight.sum().max()),
        "source_identities": prepared["adapter"].sources,
        "snapshot_manifest": {"path": str(manifest), "sha256": file_hash(manifest)},
        "account_replays": 0,
    }


def build_mandate(workspace, snapshot_root, base):
    workspace = Path(workspace).resolve()
    provider_ref = reference(workspace, "tools/research/round5-onboarding/provider.py")
    qualification_ref = reference(workspace, "tools/research/round5-onboarding/fsta_qualification.py")
    policy_ref = reference(workspace, "src/quant_research/lanes/fsta_definitions.py")
    role_refs = [
        reference(workspace, "reports/research-efficiency-round5-onboarding/audits/central-readback/financial_sector_tactical_allocation/01-method_contract.json"),
        reference(workspace, "reports/research-efficiency-round5-onboarding/audits/central-readback/financial_sector_tactical_allocation/02-summary.json"),
        reference(workspace, "reports/research-efficiency-round5-onboarding/audits/central-readback/financial_sector_tactical_allocation/03-decision_index.json"),
        reference(workspace, "reports/research-efficiency-round5-onboarding/audits/readiness.json"),
        reference(workspace, "reports/fsta-round02/research_contract.json"),
    ]
    provider = {
        "entrypoint": provider_ref,
        "function": "prepare",
        "dependencies": [],
        "config": {
            "lane": LANE,
            "snapshot_root": str(Path(snapshot_root).resolve()),
            "strategy_id": BASE_ID,
            "source_identity": base["source_identities"]["fsta"],
        },
        "strategy_id": BASE_ID,
        "reference_refs": role_refs,
    }
    qualification = {
        "entrypoint": qualification_ref,
        "function": "qualify",
        "dependencies": [policy_ref],
        "dependency_modules": {"quant_research.lanes.fsta_definitions": policy_ref},
        "config": {
            "policy_sha256": canonical_hash(POLICY),
            "required_roles": [row[0] for row in FSTAResearch.account_jobs],
            "evidence_status": "descriptive_exploratory_until_a_separately_preregistered_family_and_future_sample_exist",
        },
    }
    return {
        "lane": LANE,
        "purpose": "research",
        "target": "research_base",
        "objective": "继续寻找可替代历史FSTA研究Base的收益风险改善；新候选只作描述性探索，原15项和全历史曝光不得清零或重标为确认样本。",
        "benchmarks": {"research_base": provider},
        "qualification": qualification,
        "constraints": {
            "assets": base["assets"],
            "holding_sessions": [21, 21],
            "max_gross": 1.0,
            "tushare_points": 8000,
            "window": WINDOW,
            "data_before_design": "每个新方向须先有精确历史、来源资格和可执行输入；15个旧公式及其失败保持关闭。",
            "model_boundary": POLICY["evidence_scope"],
        },
        "execution": {
            "initial_cash": 100_000_000,
            "cost_multiple": 1.0,
            "stress_cost_multiple": 2.5,
            "delay_sessions": 1,
            "stress_delay_sessions": 2,
            "description": "历史月末权重账户，形成收盘决策、T+1下一可交易复权开盘执行；正常单边20bps，压力50bps；连续份额研究模型，无提款。",
            "cost_ladder_bps": [5, 10, 20, 50],
            "native_account_roles": [row[0] for row in FSTAResearch.account_jobs],
            "native_tables": NATIVE_TABLES,
            "withdrawal": False,
            "deployment_allowed": False,
        },
        "criteria": {
            "min_annual_return_gap": 0.01,
            "min_sharpe_gap": 0.1,
            "max_volatility_increment": 0.0,
            "max_drawdown_increment": 0.0,
            "min_stress_return_gap": 0.0,
            "cost50_gap_positive": True,
            "delayed_gap_positive": True,
            "recent_2y_gap_positive": True,
            "fixed_split": "2017-2019 / 2020-2022 / 2023-end; last split improves and at least 2 of 3 improve",
            "negative_controls": "candidate beats reverse and seeded within-subindustry random ranks",
            "adv20_participation_max": 0.02,
        },
        "statistics": {
            "block_sessions": 20,
            "bootstrap_draws": 2000,
            "min_sessions": base["sessions"],
            "max_confirmations": 1,
            "alpha": 0.05,
            "seed": 731,
            "legacy_exposed_family_size": 15,
            "round5_family_status": "descriptive_exploratory; not inserted into the old family and not a new confirmatory family",
            "sample_policy": "2017-01-03 through 2026-06-09 and all old FSTA02 outcomes are fully viewed. A future confirmation needs a separately frozen family and start/end before observation and may be tested once.",
        },
        "budget": {name: None for name in ("trials", "attempts", "seconds", "data_calls", "storage_bytes")},
        "history_note": "FSTA02-01 through FSTA02-15 are published close_exact_design decisions on the fully viewed historical sample; the legacy campaign, repairs, failures, exposure and unknown unclassified usage remain cumulative. The Base is a research comparator only, with no deployed/research-champion identity.",
        "requirements_ref": reference(workspace, "docs/research-efficiency-round5-requirements.md"),
        "historical_model_ref": reference(workspace, "reports/fsta-round02/next-contracts.md"),
        "authorization": "Round5 parent adjudication permits the evidence-backed historical research Base as a comparison role; it does not authorize deployment, role promotion, central mutation by this builder, or relaxation of qualification.",
    }


def build_history(workspace):
    readback = read_json(Path(workspace) /
        "reports/research-efficiency-round5-onboarding/audits/history-readback.json")
    decisions = readback["lanes"][LANE]
    if [row.get("item_id") for row in decisions] != PUBLISHED_ITEMS or any(
            row.get("decision") != "close_exact_design" or row.get("deployment_allowed") is not False
            for row in decisions):
        raise ValueError("FSTA published history differs from the frozen fifteen closed decisions")
    refs = [
        reference(workspace, "reports/research-efficiency-round5-onboarding/audits/history-readback.json"),
        reference(workspace, "reports/fsta-round02/decision_index.json"),
        reference(workspace, "reports/fsta-round02/research_summary.json"),
    ]
    return {
        "import_history": {
            "last_round": 2,
            "reason": "Preserve the legacy campaign and all fifteen FSTA02 decisions without fabricating unknown per-attempt resource usage.",
            "evidence_refs": refs,
            "attempts": [],
        },
        "published_items": PUBLISHED_ITEMS,
        "published_decisions": 15,
        "historical_window_exposed": WINDOW,
        "unknown_usage_preserved": True,
        "note": "Ledger creation already imports published decisions and conservatively marks all prior time exposed; the empty attempt list must not be read as zero historical work.",
    }


def build_validation(workspace, snapshot_root, mandate, base, representative_ref=None):
    receipt = {key: value for key, value in base.items() if key != "assets"}
    receipt["asset_count"] = len(base["assets"])
    receipt["assets_sha256"] = canonical_hash(base["assets"])
    readiness = check_base_readiness(mandate, workspace, representative_ref=representative_ref)
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "central_mutations": 0,
        "account_replays": 0,
        "mandate_sha256": canonical_hash(mandate),
        "base_receipt": receipt,
        "base_readiness": readiness,
        "ready": readiness['ready'],
        "expected": {
            "target_role": "research_base",
            "strategy_id": BASE_ID,
            "published_decisions": 15,
            "native_roles": [row[0] for row in FSTAResearch.account_jobs],
            "native_tables": NATIVE_TABLES,
            "deployment_allowed": False,
            "budgets": "explicitly_unlimited_with_usage_recorded",
        },
        "initialization_preconditions": [
            "merge the complete Round5 runtime to main, then regenerate and validate the mandate so runtime identity is final",
            "read current central state; initialize only if empty, otherwise revise/continue the existing contract without resetting history",
            "confirm the restored snapshot root or project the same manifest identity to a durable main artifact path",
            "use the native fourteen-role campaign; the generic three-variant path cannot pass the frozen qualification bridge",
            "all four Base readiness checks must pass, including a real representative receipt bound to this Base and cohort",
        ],
        "snapshot_root_reviewed": str(Path(snapshot_root).resolve()),
    }


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--snapshot-root", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--representative", help="Existing seven-step representative receipt for this exact Base/cohort")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    workspace = Path(args.workspace).resolve()
    output = Path(args.output).resolve()
    base = inspect_base(workspace, args.snapshot_root)
    mandate = build_mandate(workspace, args.snapshot_root, base)
    validate_mandate(mandate, workspace)
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "mandate.json", mandate)
    write_json(output / "history.json", build_history(workspace))
    representative_ref = ({'path': str(Path(args.representative).resolve()), 'sha256': file_hash(args.representative)}
                          if args.representative else None)
    validation = build_validation(workspace, args.snapshot_root, mandate, base, representative_ref)
    write_json(output / "validation.json", validation)
    print(f"FSTA draft {canonical_hash(mandate)}; ready={validation['ready']}; central mutations=0; account replays=0")


if __name__ == "__main__":
    main()
