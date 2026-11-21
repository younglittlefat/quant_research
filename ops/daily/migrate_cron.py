"""Retire only the two daily-ops cron entries; keep an exact recovery copy."""
import argparse
from pathlib import Path
import subprocess

from run import CONFIG


MARKERS = {
    b"# backtesting_daily_signal_refresh": b"/scripts/ops/run_wsl_daily_signal_refresh.sh",
    b"# backtesting_trend_pcf_daily_capture": b"/scripts/ops/run_wsl_trend_pcf_daily_capture.sh",
}


def partition(content):
    keep, owned = [], []
    for line in content.splitlines(keepends=True):
        command = line.strip()
        matches = [script for marker, script in MARKERS.items() if command.endswith(marker)]
        if matches and matches[0] not in command:
            raise ValueError("Unrecognized command with a daily-ops marker")
        if not matches and not command.startswith(b"#") and any(script in command for script in MARKERS.values()):
            raise ValueError("Unmarked daily-ops job needs review")
        (owned if matches else keep).append(line)
    return b"".join(keep), owned


def change(mode, backup):
    cron = ["wsl.exe", "-d", CONFIG["distro"], "-u", CONFIG["linux_user"], "--exec", "crontab"]
    current = subprocess.check_output(cron + ["-l"])
    keep, owned = partition(current)
    if mode == "retire":
        if not owned:
            return
        if backup.exists():
            if backup.read_bytes() != current:
                raise ValueError("A different pre-cutover crontab already exists")
        else:
            with backup.open("xb") as stream:
                stream.write(current)
        updated = keep
    else:
        previous = backup.read_bytes()
        if current == previous:
            return
        if current != partition(previous)[0]:
            raise ValueError("Crontab changed after cutover; merge the backup manually")
        updated = previous
    subprocess.run(cron + ["-"], input=updated, check=True)
    if subprocess.check_output(cron + ["-l"]) != updated:
        raise RuntimeError("Crontab readback mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("retire", "restore"))
    parser.add_argument("backup", type=Path)
    args = parser.parse_args()
    change(args.mode, args.backup)
