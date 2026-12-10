"""Trusted operator entry points. Only the launcher chooses the injected lane bindings."""
import argparse
from importlib import import_module
import json
from pathlib import Path


def load_oracle(factory):
    module, function = factory.split(":", 1)
    return getattr(import_module(module), function)()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factory", required=True, metavar="MODULE:FUNCTION")
    parser.add_argument("--campaign", required=True)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init-campaign").add_argument("frozen_config", type=Path)
    for name in ("budget-status", "seal-finalists", "unseal-v3", "audit-export"):
        commands.add_parser(name)
    commands.add_parser("break-glass").add_argument("reason")
    args = parser.parse_args()
    oracle = load_oracle(args.factory)
    cid = args.campaign
    if args.command == "init-campaign":
        result = oracle.init_campaign(cid, **json.loads(args.frozen_config.read_text(encoding="utf8")))
    else:
        actions = {"budget-status": oracle.budget_status, "seal-finalists": oracle.seal_finalists,
                   "unseal-v3": oracle.unseal_v3, "audit-export": oracle.ledger.audit,
                   "break-glass": lambda campaign: oracle.ledger.break_glass(campaign, args.reason)}
        result = actions[args.command](cid)
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == "__main__":
    main()
