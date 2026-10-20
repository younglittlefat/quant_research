"""Research controller rejects local outputs before any store or preparation."""
from types import SimpleNamespace
from pathlib import Path
from uuid import uuid4

import pytest

from quant_research import runner


class _Ledger:
    def __init__(self, purpose):
        self.purpose = purpose
        self.status_calls = 0

    def status(self):
        self.status_calls += 1
        return {"state": {"active_version": 0, "versions": [
            {"mandate": {"purpose": self.purpose}}]}}


def _unexpected(*args, **kwargs):
    pytest.fail("campaign reached RunStore or _run_campaign before the NAS refusal")


def test_research_local_parent_refused_before_store_or_prepare(tmp_path, monkeypatch):
    ledger = _Ledger("research")
    monkeypatch.setattr(runner, "RunStore", _unexpected)
    monkeypatch.setattr(runner, "_run_campaign", _unexpected)
    # tmp_path can be a real NAS directory in the production test runner.
    # No directory is created: the sentinels reject all work before the guard.
    local = Path("D:/clean up/native-provider-write-guard-probes") / uuid4().hex
    output = local / "local-output"
    adapter = SimpleNamespace(lane="trend_following")
    with pytest.raises(Exception, match="NAS"):
        runner.run_campaign(adapter, output, _ledger=ledger,
                            account_cache=local / "local-cache")
    assert ledger.status_calls == 1
    assert not output.exists()
    assert not (local / "local-cache").exists()


def test_nonresearch_bound_ledger_keeps_existing_entry(tmp_path, monkeypatch):
    ledger = _Ledger("engineering_fixture")
    marker = object()
    monkeypatch.setattr(runner, "_run_campaign", lambda *a, **k: marker)
    adapter = SimpleNamespace(lane="trend_following")
    assert runner.run_campaign(adapter, tmp_path / "local-output", _ledger=ledger,
                               account_cache=tmp_path / "local-cache") is marker
    assert ledger.status_calls == 1


def test_explicit_standalone_fixture_keeps_existing_entry(tmp_path, monkeypatch):
    marker = object()
    monkeypatch.setattr(runner, "_run_campaign", lambda *a, **k: marker)
    adapter = SimpleNamespace(lane="trend_following")
    assert runner.run_campaign(adapter, tmp_path / "local-output",
                               engineering_fixture=True) is marker


# The existing provider-binding NAS tests cover physical UNC and a D link
# resolving to UNC; do not replace those with a mocked path check.
