"""Windows Task Scheduler entry point. Manual calls default to a read-only preflight."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime
from urllib.request import urlopen
from uuid import uuid4


HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "schedule.json").read_text(encoding="utf-8"))
ENGINE = Path(CONFIG["engine_root"])
DB_ENV = ("MYSQL_HOST", "MYSQL_PORT", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE", "MYSQL_CHARSET")


def run_trade_worker(cmd, env, *, started_at):
    supervisor = ENGINE / "results/evidence/ths_trader/auto_trade_workers"
    evidence = supervisor / f"{started_at:%Y%m%d_%H%M%S}_{uuid4().hex[:8]}"
    evidence.mkdir(parents=True)
    stdout_path, stderr_path = evidence / "stdout.log", evidence / "stderr.log"
    worker_args = cmd + ["--execute"]
    if started_at.hour >= 13:
        worker_args.append("--resume-incomplete")
    worker_limit = CONFIG["jobs"]["trade"]["worker_limit_minutes"] * 60
    worker_args.extend(["--traceback-after-seconds", str(max(worker_limit - 10, 0.1))])
    worker_env = {**env, "BT_THS_WORKER_EVIDENCE_DIR": evidence.as_posix()}
    timed_out = False
    worker_pid = None

    def started(pid):
        nonlocal worker_pid
        worker_pid = pid
        print(f"trade worker pid={pid} evidence={evidence.as_posix()}", flush=True)

    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        try:
            if sys.platform == "win32":
                sys.path.insert(0, str(HERE.parents[1] / "tools"))
                from hidden_task_runner import run_hidden

                returncode = run_hidden(
                    worker_args, stdout, stderr, cwd=ENGINE, env=worker_env, kill_descendants=True,
                    timeout_seconds=worker_limit, on_start=started,
                )
            else:
                process = subprocess.Popen(worker_args, cwd=ENGINE, env=worker_env, stdout=stdout, stderr=stderr)
                started(process.pid)
                try:
                    returncode = process.wait(timeout=worker_limit)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
                    raise
        except subprocess.TimeoutExpired:
            timed_out = True
            returncode = 124

    stdout, stderr = stdout_path.read_bytes(), stderr_path.read_bytes()
    sys.stdout.buffer.write(stdout)
    sys.stderr.buffer.write(stderr)
    if returncode and worker_pid is not None:
        record_cmd = cmd + [
            "--record-worker-exit", str(worker_pid), "--worker-evidence-dir", evidence.as_posix(),
        ]
        if timed_out:
            record_cmd.append("--worker-timed-out")
        try:
            subprocess.run(record_cmd, cwd=ENGINE, env=env, timeout=15, check=True)
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
            print(f"trade worker exit receipt interrupted ({type(exc).__name__})", file=sys.stderr, flush=True)
    if timed_out:
        print(f"trade worker pid={worker_pid} terminated after {worker_limit:g}s", file=sys.stderr, flush=True)
        return 124
    if returncode == 2:
        try:
            report = json.loads(stdout)
        except ValueError:
            return returncode
        if report.get("status") == "blocked" and any(
            b.get("code") == "not_ashare_trading_day" for b in report.get("blockers", [])
        ):
            return 0
    return returncode


def wsl_path(path):
    return f"/mnt/{path.drive[0].lower()}{path.as_posix()[2:]}"


def wsl_job(job, apply, env):
    # WSLENV transfers values outside argv and works when Task Scheduler starts a cold distro.
    for key in DB_ENV:
        if not env.get(key):
            raise ValueError(f"Missing {key} for data runtime")
    env["BACKTESTING_ROOT"] = CONFIG["linux_engine_root"]
    inherited = [entry for entry in env.get("WSLENV", "").split(":") if entry]
    keys = (*DB_ENV, "BACKTESTING_ROOT")
    env["WSLENV"] = ":".join([entry for entry in inherited if entry.split("/")[0] not in keys] + list(keys))
    shell = ["wsl.exe", "-d", CONFIG["distro"], "-u", CONFIG["linux_user"], "--cd", env["BACKTESTING_ROOT"], "--exec"]
    script = wsl_path(HERE / f"{job}.sh")
    if apply:
        return subprocess.call(shell + ["bash", script], env=env)
    subprocess.run(shell + ["bash", "-n", script], env=env, check=True)
    # Use the actual sparse WSL runtime, verify authentication and resolve the worker CLI.
    python = f"/home/{CONFIG['linux_user']}/miniforge3/envs/backtesting/bin/python"
    subprocess.run(shell + [python, "-B", wsl_path(HERE / "data_probe.py"), job], env=env, check=True)
    if job == "refresh":
        probe = ["scripts.ops.daily_signal_strategy_data_dependencies", "plan", "--date",
                 datetime.now().strftime("%Y%m%d"), "--config-path", "config/local/daily_signal_scheduler.yaml"]
    else:
        return 0
    return subprocess.call(shell + [python, "-B", "-m", *probe], env=env)


def run(job, apply):
    env = os.environ.copy()
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8")
    if job in ("pcf", "refresh"):
        return wsl_job(job, apply, env)
    if job in ("signals", "after-close"):
        from quant_daily_events import dispatch
        dispatch(job, dry_run=not apply, timeout_minutes=CONFIG["jobs"][job]["limit_minutes"] - 1)
        return 0
    env["QUANT_RESEARCH_ROOT"] = CONFIG["signal_source_root"]
    if job == "backend":
        if not apply:
            with urlopen("http://127.0.0.1:8000/api/health", timeout=8) as response:
                return int(json.load(response).get("status") != "ok")
        cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
               str(ENGINE / "scripts/ops/dev_restart_windows.ps1"), "-Root", str(ENGINE), "-SkipHistoryApiCheck"]
    elif job == "wake":
        cmd = ["wscript.exe", "//B", "//NoLogo", str(HERE / "hold_daily_ops_wake.vbs"), "5400" if apply else "0"]
    elif job == "trade":
        cmd = [CONFIG["python"], "-B", "-m", "automation.ths_trader.scripts.auto_trade_daily_signals",
               "--scheduler-config", "config/local/daily_signal_scheduler.yaml",
               "--config", "signal_generator/config/easytrader.runtime.json", "--positions-source", "broker",
               "--today-orders-source", "broker", "--grid-strategy", "copy", "--fail-on-warning"]
        if not apply:
            # Even the broker's non-executing mode persists status. Probe without touching today's report.
            return subprocess.call(cmd + ["--check-config"], cwd=ENGINE, env=env)
        return run_trade_worker(cmd, env, started_at=datetime.now().astimezone())
    else:
        raise ValueError(job)
    return subprocess.call(cmd, cwd=ENGINE, env=env)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", choices=CONFIG["jobs"])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(datetime.now().astimezone().isoformat(), args.job, "apply" if args.apply else "dry-run", flush=True)
    sys.exit(run(args.job, args.apply))
