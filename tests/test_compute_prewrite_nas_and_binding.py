"""Writing/prepare sentinels; no ledger, accounts or financial positive."""
from copy import deepcopy
from pathlib import Path
from uuid import uuid4
import os
import pytest
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.continuity import execution, provider_binding

class ReachedOriginalStore(Exception):
    pass

def request(monkeypatch, purpose='research', policy=None, binding=None):
    monkeypatch.setattr(execution, 'runtime_identity', lambda: {'unit': 'runtime'})
    monkeypatch.setattr(execution, 'environment_identity', lambda: {'unit': 'environment'})
    mandate = {'purpose': purpose, **(policy or {})}
    value = {'runtime': {'unit': 'runtime'}, 'environment': {'unit': 'environment'},
             'mandate': mandate, 'mandate_sha256': canonical_hash(mandate),
             'trial': {'resources': {'data_calls': 0}}, 'data_refs': []}
    if binding is not None:
        value['provider_execution_ref'] = binding
    return value

def no_prepare(*a, **k):
    pytest.fail('sentinel test reached prepare or provider definitions')

def block_store(monkeypatch, hits):
    def store(root):
        hits.append(root)
        raise ReachedOriginalStore()
    monkeypatch.setattr(execution, 'RunStore', store)
    monkeypatch.setattr(execution, 'prepare', no_prepare)
    monkeypatch.setattr(execution, 'definitions', no_prepare)

def test_research_missing_binding_local_root_rejected_before_store(tmp_path, monkeypatch):
    value = request(monkeypatch, policy={'efficiency_policy': {'require_provider_pool': True}})
    hits = []
    block_store(monkeypatch, hits)
    output = (Path('D:/clean up/native-provider-write-guard-probes') / uuid4().hex
              if os.name == 'nt' else tmp_path / 'must-not-create')
    with pytest.raises(EvidenceError, match='NAS'):
        execution.compute(value, output, tmp_path)
    assert hits == [] and not output.exists()

@pytest.mark.parametrize('policy', [
    {'efficiency_policy': {'require_provider_pool': True}},
    {'period_coverage_policy': {'registered': True}},
])
def test_required_pool_missing_binding_unc_stops_before_store(monkeypatch, policy):
    value = request(monkeypatch, policy=policy)
    hits, checks = [], []
    block_store(monkeypatch, hits)
    monkeypatch.setattr(provider_binding, 'require_native_pool_account_storage',
                        lambda *args: checks.append(args))
    # UNC resolution/device-path correctness is tested separately. This sentinel
    # stubs that filesystem predicate to avoid actual NAS access.
    output = Path('//fnos/backtesting_archive/unit-not-created')
    with pytest.raises(EvidenceError, match='binding is required'):
        execution.compute(value, output, Path('.'))
    assert len(checks) == 1 and hits == []

def test_present_binding_passes_only_new_presence_gate_then_original_store(monkeypatch):
    binding = {'path': '//fnos/backtesting_archive/not-read.json', 'sha256': 'a'*64, 'bytes': 1}
    value = request(monkeypatch, policy={'period_coverage_policy': {'registered': True}}, binding=binding)
    hits, checks = [], []
    block_store(monkeypatch, hits)
    monkeypatch.setattr(provider_binding, 'require_native_pool_account_storage',
                        lambda *args: checks.append(args))
    with pytest.raises(ReachedOriginalStore):
        execution.compute(value, Path('//fnos/backtesting_archive/unit-not-created'), Path('.'))
    assert len(checks) == 1 and len(hits) == 1
    # Placeholder binding was never loaded/accepted. No later session/source/NI
    # or original representative gate was bypassed; store sentinel stops here.

def test_engineering_keeps_original_store_path_and_does_not_use_research_guards(tmp_path, monkeypatch):
    value = request(monkeypatch, purpose='engineering_fixture')
    hits = []
    block_store(monkeypatch, hits)
    monkeypatch.setattr(provider_binding, 'require_native_pool_account_storage',
                        lambda *a: pytest.fail('engineering invoked new research guard'))
    output = tmp_path / 'never-created-by-fake-store'
    with pytest.raises(ReachedOriginalStore):
        execution.compute(value, output, tmp_path)
    assert hits == [output] and not output.exists()
