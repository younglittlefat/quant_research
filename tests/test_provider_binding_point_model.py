"""Point-admission policy boundaries, using the frozen actual Base contract.

These are synthetic control tests, never account/financial admission evidence.
The finite contract input is explicitly supplied; no production writes occur.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_research.adapters.performance_gate import PerformanceGate
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity import provider_binding as b
from quant_research.core.experiment import EvidenceError


@pytest.fixture
def point_case(tmp_path):
    source = os.environ.get('QR_TEST_POINT_BASE_CONTRACT')
    if not source:
        pytest.skip('finite actual Base contract not supplied')
    contract = json.loads(Path(source).read_bytes())
    model = 'AER2024_true_Base3_054ad8556b'
    lane, version, key = 'adaptive_etf_rotation', 'b' * 64, model + '_original_first5'

    def save(name, value):
        path = tmp_path / (name + '.json')
        write_json(path, value)
        return b.reference(path)

    original = save('actual-contract-input', contract)
    validation = save('synthetic-control-validation', dict(
        schema='native_point_model_validation_v1', model_key=model, contract_ref=original,
        all_fields_exact=True, timing_gate_passed=True, all_downstream_prewrite_passed=True,
        **{name: save(name, dict(status='passed', synthetic_control_test_only=True))
           for name in ('exact_result_ref', 'timing_result_ref', 'downstream_result_ref')}))
    acceptance = save('synthetic-control-acceptance', dict(
        schema='performance_gate_acceptance_v1', lane=lane, comparable_key=key,
        entry_version=version, stage='compute', max_inflight=3,
        status='passed', correctness_passed=True, point_model_validation_ref=validation))
    group = dict(lane=lane, comparable_key=key, stage='compute', acceptance_ref=acceptance,
                 baseline_ref=None)
    gate = PerformanceGate(tmp_path / 'gate', require_nas=False)
    gate.register(lane, key, version, acceptance, stage='compute', max_inflight=3)
    old = SimpleNamespace(core=dict(approved_models={'native': {'original': True}}),
                          envelope=dict(groups={'native': {'comparable_key': 'old'}}))
    pool = SimpleNamespace(core=dict(approved_models={**deepcopy(old.core['approved_models']),
        model: dict(lane=lane, execution_contract=contract['execution_contract'])}, max_workers=3),
        envelope=dict(groups={**old.envelope['groups'], model: group}), gate=gate, entry_version=version)
    authorization = dict(schema='round13_point_model_admission_user_authorization',
        author='/root', model_key=model, user_answer='授权独立 Base 定点准入')
    packet = dict(schema='native_provider_point_model_admission_v1', author='/root',
        model_key=model, authorization_ref=save('synthetic-authorization', authorization),
        contract_ref=original, new_group_ref=save('new-group', group), validation_ref=validation)
    return packet, old, pool, save, authorization


def test_exact_point_control_accepts_unused_new_group(point_case, tmp_path):
    packet, old, pool, save, _ = point_case
    assert b._point_model_admission(save('packet', packet), old, pool, tmp_path) == packet['model_key']


@pytest.mark.parametrize('change', ['wrong_model', 'no_authorization', 'old_model_changed', 'old_model_type_changed',
    'extra_model', 'old_key_reused', 'lost_exact', 'unrelated_acceptance', 'nonzero_history'])
def test_point_control_rejects_scope_or_history_changes(point_case, tmp_path, change):
    packet, old, pool, save, authorization = point_case
    model = packet['model_key']
    if change == 'wrong_model':
        packet['model_key'] = 'other_Base'
    elif change == 'no_authorization':
        packet['authorization_ref'] = save('denied', {**authorization, 'user_answer': 'no'})
    elif change == 'old_model_changed':
        pool.core['approved_models']['native'] = {'original': False}
    elif change == 'old_model_type_changed':
        pool.core['approved_models']['native'] = {'original': 1}
    elif change == 'extra_model':
        pool.core['approved_models']['other'] = pool.core['approved_models'][model]
    elif change == 'old_key_reused':
        pool.envelope['groups'][model]['comparable_key'] = 'old'
        packet['new_group_ref'] = save('reused-group', pool.envelope['groups'][model])
    elif change == 'lost_exact':
        value = read_json(packet['validation_ref']['path'])
        packet['validation_ref'] = save('not-exact', {**value, 'all_fields_exact': False})
    elif change == 'unrelated_acceptance':
        value = read_json(packet['validation_ref']['path'])
        packet['validation_ref'] = save('unrelated-validation', value)
    elif change == 'nonzero_history':
        group = pool.envelope['groups'][model]
        reserved = pool.gate.reserve(group['lane'], group['comparable_key'], 'failed-unit-cell',
                                     pool.entry_version, cell_id='failed-unit-cell', pilot=True)
        values = dict(status='failed', wall_seconds=1., correctness_passed=False,
                      observation_complete=True, failure_code='synthetic-control-only')
        observed = save('unit-failed-observation', dict(schema='performance_gate_observation_v1',
            **reserved, stage='compute', entry_version=pool.entry_version, **values))
        pool.gate.observe(reserved, evidence_ref=observed, **values)
    with pytest.raises(EvidenceError):
        b._point_model_admission(save('bad-packet', packet), old, pool, tmp_path)
