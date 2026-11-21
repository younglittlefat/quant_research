"""Exercise migration boundaries without broker access or production writes."""
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest


OPS = Path(__file__).resolve().parents[2] / "ops/daily"
sys.path.insert(0, str(OPS))
from migrate_cron import partition
from run import run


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
