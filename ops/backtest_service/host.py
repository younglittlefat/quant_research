"""Launch the installed engineering service using its versioned, private release."""
import argparse
import json
import os
from pathlib import Path
import sys


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("install", type=Path)
    parser.add_argument("action", choices=["serve", "worker", "initialize"])
    args = parser.parse_args()
    root = args.install.resolve(strict=True)
    install = json.loads((root / "installation.json").read_bytes())
    os.environ.update(BT_ARCHIVE_ROOT=install["archive_root"], PYTHONNOUSERSITE="1", PYTHONUTF8="1")
    os.environ.pop("QR_BACKTEST_TOKEN", None)
    sys.path.insert(0, str(root / "src"))
    from quant_research_backtest_service.worker import runtime_build_sha256
    if runtime_build_sha256() != install["build_sha256"]:
        raise RuntimeError("Installed service build has changed")
    from quant_research.adapters.central import CentralStore
    from quant_research_backtest_service.cli import configure, dispatch
    commands = argparse.ArgumentParser()
    configure(commands.add_subparsers(required=True))
    argv = ["backtest", args.action, "--config", str(root / "config.json")]
    if args.action == "initialize":
        CentralStore(prefix=install["store_prefix"]).initialize()
    if args.action == "serve":
        argv += ["--port", str(install["port"])]
    if args.action == "worker":
        argv += ["--key-id", install["key_id"], "--private-key-file", install["key_file"],
                 "--work-root", install["work_root"]]
    result = dispatch(commands.parse_args(argv))
    if result is not None:
        print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
