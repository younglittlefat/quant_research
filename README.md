# Quant Research

A quantitative research and backtesting framework with explicit market accounting, reproducible experiment tracking, and a Rust order execution engine.

## Structure

- `src/` — Core research framework, signal layer, and accounting runtime
- `rust/` — Rust order execution and backtest service
- `ops/` — Service scripts, verification gates, and operational utilities
- `tools/` — Research and audit scripts
- `docs/` — Architecture notes and specifications
- `tests/` — Unit and engineering regression tests

## Setup

Requires Python 3.10+.

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements-replay.txt
./.venv/Scripts/python.exe -m pip install -e ".[test]"
```

Run tests:

```powershell
./.venv/Scripts/python.exe -m pytest -q
```

## License

See [LICENSE.md](LICENSE.md).
