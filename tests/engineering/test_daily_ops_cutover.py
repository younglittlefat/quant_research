"""Exercise migration boundaries without broker access or production writes."""
import json
import hashlib
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest


OPS = Path(__file__).resolve().parents[2] / "ops/daily"
sys.path.insert(0, str(OPS))
from migrate_cron import partition
from run import run
import run as daily_ops


def test_cron_preserves_unrelated_lines():
    unrelated = b"SHELL=/bin/bash\n0 1 * * * /bin/example\n"
    owned = b"30 22 * * 1-5 /mnt/g/r/scripts/ops/run_wsl_daily_signal_refresh.sh # backtesting_daily_signal_refresh\n"
    assert partition(unrelated + owned) == (unrelated, [owned])
    with pytest.raises(ValueError):
        partition(owned.split(b" #")[0])
    with pytest.raises(ValueError):
        partition(b"0 1 * * * /bin/example # backtesting_daily_signal_refresh\n")


def test_trade_dry_run_uses_same_configuration_and_never_executes(monkeypatch):
    calls = []
    monkeypatch.setattr("subprocess.call", lambda cmd, **kw: calls.append(cmd) or 0)
    assert run("trade", False) == 0
    assert "--execute" not in calls[0]
    assert "--check-config" in calls[0]
    assert calls[0][calls[0].index("--today-orders-source") + 1] == "broker"


def test_trade_worker_timeout_preserves_logs_and_stops_owned_processes(tmp_path, monkeypatch):
    worker = tmp_path / "mock_worker.py"
    worker.write_text(
        "import json, os, subprocess, sys, time\n"
        "from pathlib import Path\n"
        "if '--record-worker-exit' in sys.argv:\n"
        "    Path('exit_record.json').write_text(json.dumps(sys.argv[1:]))\n"
        "else:\n"
        "    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']).pid if sys.platform == 'win32' else os.getpid()\n"
        "    print(json.dumps({'child': child, 'args': sys.argv[1:]}), flush=True)\n"
        "    print('broker UI waiting', file=sys.stderr, flush=True)\n"
        "    time.sleep(30)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(daily_ops, "ENGINE", tmp_path)
    monkeypatch.setitem(daily_ops.CONFIG["jobs"]["trade"], "worker_limit_minutes", 0.03)
    result = daily_ops.run_trade_worker(
        [sys.executable, "-B", str(worker)], os.environ.copy(),
        started_at=datetime(2026, 11, 30, 13, 5, tzinfo=timezone(timedelta(hours=8))),
    )
    assert result == 124
    logs = list((tmp_path / "results/evidence/ths_trader/auto_trade_workers").iterdir())
    assert len(logs) == 1
    observed = json.loads((logs[0] / "stdout.log").read_text(encoding="utf-8"))
    assert observed["args"][:2] == ["--execute", "--resume-incomplete"]
    assert observed["args"][2] == "--traceback-after-seconds"
    assert (logs[0] / "stderr.log").read_text(encoding="utf-8").strip() == "broker UI waiting"
    receipt_args = json.loads((tmp_path / "exit_record.json").read_text(encoding="utf-8"))
    assert "--worker-timed-out" in receipt_args
    assert receipt_args[receipt_args.index("--worker-evidence-dir") + 1] == logs[0].as_posix()
    if sys.platform == "win32":
        import pywintypes
        import win32api
        import win32con
        import win32process

        try:
            handle = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION, False, observed["child"])
        except pywintypes.error as error:
            assert error.winerror == 87  # Process object is already gone.
        else:
            try:
                assert win32process.GetExitCodeProcess(handle) != 259  # STILL_ACTIVE
            finally:
                handle.Close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows hidden launcher")
def test_trade_launcher_stores_logs_under_the_session_day(tmp_path, monkeypatch):
    sys.path.insert(0, str(OPS.parents[1] / "tools"))
    import hidden_task_runner

    runner_path = Path(hidden_task_runner.__file__)
    already = datetime.now().strftime("%Y%m%d")
    monkeypatch.setattr(sys, "argv", [
        str(runner_path), "--stdout", str(tmp_path / "trade.out.log"), "--stderr",
        str(tmp_path / "trade.err.log"), "--sha256", hashlib.sha256(runner_path.read_bytes()).hexdigest(),
        "--date-log-dir", "--", sys.executable, "-B", "-c", "print('fixture')",
    ])
    assert hidden_task_runner.main() == 0
    assert (tmp_path / already / "trade.out.log").read_text(encoding="utf-8").strip() == "fixture"
    assert (tmp_path / already / "trade.err.log").is_file()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows local-session event transport")
def test_dry_probe_does_not_wake_and_live_dispatch_returns_worker_result():
    from quant_daily_events import ScheduledWindow, dispatch

    job = "test-" + uuid.uuid4().hex
    zone = timezone.utc
    now = datetime.now(zone)
    calls = []
    worker = ScheduledWindow(job, lambda: calls.append(1), zone, now.strftime("%H:%M"), 1, 30)
    # One deterministic tick, using the real cross-thread event transport.
    worker.run_window = worker.tick
    worker.start()
    try:
        dispatch(job, dry_run=True, timeout_minutes=1)
        assert calls == []
        dispatch(job, dry_run=False, timeout_minutes=1)
        assert calls == [1]
        worker.run_window = lambda: (_ for _ in ()).throw(ValueError("fixture failed"))
        with pytest.raises(RuntimeError):
            dispatch(job, dry_run=False, timeout_minutes=1)
    finally:
        worker.stop()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows local-session event transport")
def test_late_window_does_not_run_the_engine():
    from quant_daily_events import ScheduledWindow

    zone = timezone.utc
    earlier = datetime.now(zone) - timedelta(hours=1)
    worker = ScheduledWindow("test-" + uuid.uuid4().hex, pytest.fail, zone, earlier.strftime("%H:%M"), 1, 30)
    with pytest.raises(RuntimeError, match="Missed configured"):
        worker.run_window()
