"""The default regression suite exercises explicit offline engineering fixtures."""
import pytest


@pytest.fixture(autouse=True)
def offline_storage(monkeypatch):
    monkeypatch.setenv('QR_STORAGE_BACKEND','offline')
