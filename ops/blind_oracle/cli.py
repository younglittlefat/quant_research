"""Trusted operator entry points. Only the launcher chooses the injected lane bindings."""
import argparse
from importlib import import_module
import json
import os
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0,str(Path(__file__).resolve().parents[2]))

DEFAULT_FACTORY = "ops.blind_oracle.cli:make_oracle"


def make_oracle(*, ledger=None, evaluator=None, master_key=None, adapters=None):
    from quant_research_blind_oracle import BlindOracle, Ledger, Registry
    from quant_research_blind_oracle.adapters.trend_mainboard import TrendMainboard
    from quant_research_blind_oracle.adapters.trend_etf import TrendETF
    from quant_research_blind_oracle.adapters.aer_etf import AERETF
    from quant_research_blind_oracle.evaluator import RustEvaluator
    if ledger is None:
        from ops.backtest_service.admit_research_orders import store_for
        from quant_research_backtest_service.daily import daily_release
        ledger = Ledger(store_for(json.loads((daily_release()/"installation.json").read_bytes())))
    if master_key is None:
        master_key = Path(os.environ["BLIND_ORACLE_KEY_FILE"]).read_bytes()
    if adapters is None:
        lanes = [TrendMainboard(os.getenv("BLIND_ORACLE_SUPPLEMENT_REF")),TrendETF(),AERETF()]
        adapters = Registry({lane.name:lane for lane in lanes})
    return BlindOracle(ledger, adapters, evaluator or RustEvaluator(), master_key)


def load_oracle(factory):
    module, function = factory.split(":", 1)
    return getattr(import_module(module), function)()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", default=DEFAULT_FACTORY, metavar="MODULE:FUNCTION")
    parser.add_argument("--campaign", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-campaign").add_argument("frozen_config", type=Path)
    for name in ("budget-status", "seal-finalists", "unseal-v3", "audit-export"):
        commands.add_parser(name)
    commands.add_parser("break-glass").add_argument("reason")
    disqualify = commands.add_parser("disqualify-definition", help="Exclude a technical defect from finalist qualification")
    disqualify.add_argument("definition", help="Frozen definition digest from audit-export")
    disqualify.add_argument("--reason", required=True)
    disqualify.add_argument("--evidence-ref", required=True)
    args = parser.parse_args()
    oracle = load_oracle(args.factory)
    cid = args.campaign
    if args.command == "init-campaign":
        config = json.loads(args.frozen_config.read_text(encoding="utf8"))
        if args.factory == DEFAULT_FACTORY:
            adapter = oracle.adapters.resolve(config.pop("adapter"))
            config = adapter.config(**config)
        result = oracle.init_campaign(cid, **config)
    else:
        actions = {"budget-status": oracle.budget_status, "seal-finalists": oracle.seal_finalists,
                   "unseal-v3": oracle.unseal_v3, "audit-export": oracle.ledger.audit,
                   "break-glass": lambda campaign: oracle.ledger.break_glass(campaign, args.reason),
                   "disqualify-definition": lambda campaign: oracle.ledger.disqualify_definition(
                       campaign, args.definition, args.reason, args.evidence_ref)}
        result = actions[args.command](cid)
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
