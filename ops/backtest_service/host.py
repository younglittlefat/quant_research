"""Launch the installed engineering service using its versioned, private release."""
import argparse
import json
import os
from pathlib import Path
import sys


WORKER_THREAD_VARS = ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')


def worker_environment(profile):
    if not isinstance(profile, dict) or not set(profile) <= {'PYTHONHASHSEED', *WORKER_THREAD_VARS}:
        raise ValueError('Invalid installed worker environment')
    for name, value in profile.items():
        if not isinstance(value, str) or not value.isascii() or not value.isdigit():
            raise ValueError(f'Invalid installed worker environment value for {name}')
        if not (0 <= int(value) < 2**32 if name == 'PYTHONHASHSEED' else int(value) > 0):
            raise ValueError(f'Invalid installed worker environment value for {name}')
    return profile


def _launch_worker(root, profile):
    command = [sys.executable, '-s', '-B', str(Path(__file__).resolve()), str(root), 'worker', '--worker-child']
    environment = {**os.environ, **profile, 'PYTHONNOUSERSITE': '1', 'PYTHONUTF8': '1'}
    environment.pop('QR_BACKTEST_TOKEN', None)
    if os.name == 'nt':
        from hidden_task_runner import run_hidden

        # The scheduled host owns this job handle. Stopping it also stops the
        # actual worker, which would otherwise escape the outer launcher job.
        return run_hidden(command, sys.stdout, sys.stderr, cwd=root, env=environment, kill_descendants=True)
    os.execve(command[0], command, environment)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("install", type=Path)
    parser.add_argument("action", choices=["serve", "worker", "initialize"])
    parser.add_argument('--worker-child', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    root = args.install.resolve(strict=True)
    install = json.loads((root / "installation.json").read_bytes())
    if args.action == 'worker':
        profile = worker_environment(install.get('worker_environment', {}))
        if profile and not args.worker_child:
            return _launch_worker(root, profile)
        if args.worker_child and (not profile or sys.flags.ignore_environment
                                  or any(os.environ.get(key) != value for key, value in profile.items())):
            raise ValueError('Worker process did not receive its installed startup environment')
    elif args.worker_child:
        parser.error('--worker-child requires worker action')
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
    sys.exit(main())
