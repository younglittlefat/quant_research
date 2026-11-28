from hashlib import sha256
import json

import pytest

from ops.backtest_service.admit import historical_process_environment


def _observed(tmp_path, **changes):
    account = {'role': 'base:candidate', 'scenario': 'normal', 'original_computation_id': '1' * 64}
    stage = str(tmp_path / 'isolated')
    archive = {'path': str(tmp_path / 'catalog.json'), 'sha256': 'a' * 64}
    execution = {'workspace': stage, 'archive_catalog_ref': archive}
    proof = {'workspace': stage, 'catalog_ref': archive, 'original_environment_recorded': False,
             'credential_free': True, 'home_free': True, 'funded_replays': 0, 'logical_roles': 1,
             'matched_roles': [account], 'observed_environment': {
                 'process': {'python_hash_seed': '0', 'numeric_threads': {'MKL_NUM_THREADS': None}}}, **changes}
    path = tmp_path / 'preflight.json'
    raw = json.dumps(proof).encode()
    path.write_bytes(raw)
    ref = {'path': str(path), 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
    row = {'environment': {}, 'matrix': [{**account, 'cohort': 'cash_start_2020'}], 'catalog_preflight_ref': ref}
    return row, execution


def test_admission_pins_independently_observed_zero_seed_without_changing_history(tmp_path):
    row, execution = _observed(tmp_path)
    historical_process_environment(row, execution)
    assert row['environment'] == {}
    assert execution['process_environment'] == {'PYTHONHASHSEED': '0'}
    assert execution['process_environment_preflight_ref'] == row['catalog_preflight_ref']


@pytest.mark.parametrize('changes', [
    {'provisional_catalog_ref': {'sha256': '3' * 64}},
    {'credential_free': False},
    {'workspace': 'an unrelated exact CI record'},
    {'matched_roles': [{'role': 'base:candidate', 'scenario': 'normal', 'original_computation_id': '2' * 64}]},
    {'observed_environment': {'process': {'python_hash_seed': '42', 'numeric_threads': {}}}},
])
def test_insufficient_or_wrong_preflight_does_not_add_a_seed(tmp_path, changes):
    row, execution = _observed(tmp_path, **changes)
    historical_process_environment(row, execution)
    assert execution['process_environment'] == {'PYTHONHASHSEED': None}
    assert 'process_environment_preflight_ref' not in execution


def test_changed_or_absent_seed_evidence_never_overrides_original_process(tmp_path):
    row, execution = _observed(tmp_path)
    row['catalog_preflight_ref']['sha256'] = 'f' * 64
    historical_process_environment(row, execution)
    assert execution['process_environment'] == {'PYTHONHASHSEED': None}
    row['environment'] = {'process': {'python_hash_seed': '123', 'numeric_threads': {'OMP_NUM_THREADS': '1'}}}
    _, known = _observed(tmp_path)
    historical_process_environment(row, known)
    assert known['process_environment'] == {'PYTHONHASHSEED': '123', 'OMP_NUM_THREADS': '1'}
    known['process_environment'] = {'PYTHONHASHSEED': '456'}
    historical_process_environment(row, known)
    assert known['process_environment'] == {'PYTHONHASHSEED': '456'}
