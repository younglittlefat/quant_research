"""The default regression suite exercises explicit offline engineering fixtures."""
from pathlib import Path

import pytest


def pytest_configure(config):
    # Pytest creates basetemp itself, but not a fresh NAS run's parent directory.
    # Keep that recurring setup failure out of the actual fixture results.
    if config.option.basetemp:
        Path(config.option.basetemp).parent.mkdir(parents=True, exist_ok=True)


@pytest.fixture(autouse=True)
def offline_storage(monkeypatch):
    monkeypatch.setenv('QR_STORAGE_BACKEND','offline')
    # Fixture target generation can also emit events into an inherited live clock.
    monkeypatch.delenv('QR_RESEARCH_CONTEXT', raising=False)
