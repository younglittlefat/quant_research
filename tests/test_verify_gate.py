"""Exercise the Windows commit gate, including its child command selection."""
from pathlib import Path
import os
import shutil
import subprocess
from tempfile import TemporaryDirectory
import time

import pytest


ROOT = Path(__file__).resolve().parents[1]
HOOK = "ops/githooks/pre-commit"
CORE_DOCS = ("AGENTS.md", "docs/README.md", "docs/research-framework/anti-lookahead-governance-requirements.md",
             "docs/research-framework/live-strategy-nomination.md", "tests/engineering/README.md")
FAST = {"anti_lookahead_conformance", "wave1_anti_lookahead", "wave2_execution_and_wealth",
        "wave3_diagnostics_and_precommitment", "performance_anti_patterns", "spiral_errata_shield", "verify_gate"}


def gate(root, *args):
    return subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           "ops/verify_gate.ps1", *args], cwd=root, capture_output=True,
                          text=True, errors="replace")


@pytest.fixture
def scratch(tmp_path):
    with TemporaryDirectory(dir=tmp_path) as work:
        yield Path(work)


def test_docs_only(scratch):
    target = scratch / "target file.txt"
    target.write_bytes(b"a\nb\n")
    doc = scratch / "readme.md"
    doc.write_text("[valid](<target file.txt#L1-L2>) [remote](<//server/share>) "
                   "[thread](t3-thread://local/id) `[example](missing)`", encoding="utf-8")
    start = time.perf_counter()
    result = gate(ROOT, "-Paths", doc)
    assert result.returncode == 0, result.stderr
    assert "[gate] PASS (docs)" in result.stdout
    assert time.perf_counter() - start < 3
    for bad in (b"[broken](missing)", b"[range](target%20file.txt#L999999)", b"\xef\xbb\xbfBOM", b"\xff"):
        doc.write_bytes(bad)
        assert gate(ROOT, "-Paths", doc).returncode != 0


@pytest.fixture
def checkout(scratch, monkeypatch):
    # Record child commands in a disposable checkout so testing the dispatcher
    # from its own pytest stage cannot recursively launch the complete suite.
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    subprocess.run(["git", "init", "-q"], cwd=scratch, check=True)
    ops = scratch / "ops"
    (ops / "backtest_service").mkdir(parents=True)
    for name in ("verify_gate.ps1", "verify_docs.py"):
        shutil.copyfile(ROOT / "ops" / name, ops / name)
    for name in CORE_DOCS:
        doc = scratch / name
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text("# Engineering\n", encoding="utf-8")
    subprocess.run(["git", "add", "."], cwd=scratch, check=True)
    (scratch / "pytest.py").write_text("import sys\nprint('pytest args', *sys.argv[1:])\n")
    continuity = scratch / "src/quant_research/continuity"
    continuity.mkdir(parents=True)
    (continuity / "financial_identity.py").write_text("def financial_runtime(): print('checked inventory')\n")
    (ops / "backtest_service/cargo.cmd").write_text("@echo off\necho cargo args %*\n")
    return scratch


def test_python_paths(checkout):
    result = gate(checkout, "-Paths", "tests/test_changed.py")
    assert result.returncode == 0, result.stderr
    args = next(line for line in result.stdout.splitlines() if line.startswith("pytest args"))
    assert set(args.split()[3:]) == {f"tests/test_{name}.py" for name in FAST | {"changed"}}
    assert "[gate] PASS (python)" in result.stdout


def test_git_hook():
    content = (ROOT / HOOK).read_bytes()
    assert content.startswith(b"#!/bin/sh\n") and b"\r" not in content
    assert b"exec powershell.exe -NoProfile -ExecutionPolicy Bypass -File ops/verify_gate.ps1 -Staged" in content
    value = subprocess.check_output(["git", "config", "--get", "core.hooksPath"], cwd=ROOT, text=True)
    assert value.strip() == "ops/githooks"


def test_full_release_stages(checkout):
    result = gate(checkout, "-Full", "-Staged")
    assert result.returncode == 0, result.stderr
    assert "[gate] PASS (docs, inventory, python, rust)" in result.stdout
    assert "checked inventory" in result.stdout
    args = next(line for line in result.stdout.splitlines() if line.startswith("pytest args"))
    assert set(args.split()[3:]) == {
        f"tests/test_{name}.py" for name in FAST | {"four_lane_order_regression", "submit_orders_client"}} | {
            "tests/engineering/test_dynamic_etf_performance_regressions.py", "tests/engineering/test_dynamic_stock_engine.py",
            "tests/engineering/test_dynamic_stock_round.py", "tests/engineering/test_dynamic_stock_leaders.py",
            "tests/engineering/test_dynamic_stock_performance.py", "tests/engineering/test_dynamic_stock_tier_a.py"}
    assert "cargo args test --offline --locked --manifest-path rust/backtest-service/Cargo.toml\n" in result.stdout


def test_staged_markdown_uses_index(checkout):
    doc = checkout / "AGENTS.md"
    doc.write_text("[broken](missing.md)")
    subprocess.run(["git", "add", "AGENTS.md"], cwd=checkout, check=True)
    doc.write_text("# Fixed only in working tree")
    result = gate(checkout, "-Staged")
    assert result.returncode != 0 and "missing link target" in result.stderr


def test_release_build_stops_at_failed_gate(scratch):
    cargo = scratch / "ops/backtest_service/cargo.cmd"
    cargo.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "ops/backtest_service/cargo.cmd", cargo)
    (scratch / "ops/verify_gate.ps1").write_text(
        "param([switch]$Full)\nif ($Full) { Write-Output 'full gate called' }\nexit 1\n")
    result = subprocess.run([str(cargo), "build", "--release"], cwd=scratch,
                            capture_output=True, text=True)
    assert result.returncode != 0
    assert result.stdout.strip() == "full gate called" and result.stderr == ""
