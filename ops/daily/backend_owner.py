"""Select the external clock without rewriting the user's strategy configuration."""
import argparse
import os
import sysconfig
from pathlib import Path
from tempfile import NamedTemporaryFile

import yaml

from run import ENGINE, HERE


def select(external):
    config = ENGINE / "config/local/daily_signal_scheduler.yaml"
    raw = config.read_bytes()
    eol = b"\r\n" if b"\r\n" in raw else b"\n"
    anchor = b"daily_signal_scheduler:" + eol
    flag = b"  windows_tasks: true" + eol
    old = yaml.safe_load(raw)["daily_signal_scheduler"]
    pth = Path(sysconfig.get_path("purelib")) / "quant_research_daily_ops.pth"
    path_line = str(HERE) + "\n"
    if pth.exists() and pth.read_text().strip() != str(HERE):
        raise RuntimeError("A different daily ops runtime is installed")
    if external and not pth.exists():
        with pth.open("x") as f:
            f.write(path_line)
    if raw.count(anchor) != 1:
        raise RuntimeError("Unexpected scheduler YAML structure")
    if "windows_tasks" in old and (old["windows_tasks"] is not True or raw.count(flag) != 1):
        raise RuntimeError("Unexpected external clock setting")
    updated = raw.replace(flag, b"")
    if external:
        updated = updated.replace(anchor, anchor + flag)
    parsed = yaml.safe_load(updated)["daily_signal_scheduler"]
    if {k: v for k, v in parsed.items() if k != "windows_tasks"} != {
        k: v for k, v in old.items() if k != "windows_tasks"
    }:
        raise RuntimeError("Unexpected strategy configuration change")
    if updated != raw:
        with NamedTemporaryFile(dir=config.parent, delete=False) as temp:
            temp.write(updated)
        try:
            os.replace(temp.name, config)
        finally:
            Path(temp.name).unlink(missing_ok=True)
    if not external:
        pth.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("owner", choices=("windows", "backend"))
    select(parser.parse_args().owner == "windows")
