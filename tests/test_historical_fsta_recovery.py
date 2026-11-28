from copy import deepcopy
from hashlib import sha256
import json

import pytest

from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.markets.weight_integrity import canonical_payload_hash, validate_execution_contract_hash
from quant_research_backtest_service import historical_fsta_recovery as recovery
from quant_research_backtest_service.historical_replay import _checked_account_audit


def approved_recovery(tmp_path, monkeypatch, defect=None):
    def ref(name, value):
        path = tmp_path / (name + '.json')
        payload = json.dumps(value).encode()
        path.write_bytes(payload)
        return {'path': str(path), 'sha256': sha256(payload).hexdigest(), 'bytes': len(payload)}

    original = {}
    for role in ('candidate', 'control'):
        identity = {'engine': 'SignalFSTA', 'target': role}
        original[role] = {'identity': identity, 'account_id': canonical_hash(identity),
                          'manifest_sha256': canonical_hash({'manifest': role}), 'audit': {'status': 'passed', 'orders': 2}}
    saved = {role: {key: value for key, value in info.items() if key != 'audit'}
             for role, info in original.items()}
    if defect == 'wrong_role':
        saved['candidate'] = saved['control']
    if defect == 'wrong_manifest':
        saved['candidate']['manifest_sha256'] = 'c' * 64
    parent_work = ref('parent-workload', {'original': True})
    failure = ref('failure', {'delivery_comparison_id': 'alternate' if defect == 'wrong_parent' else recovery.PARENT_COMPARISON,
                              'status': 'blocked', 'reason': 'UNDECLARED_SHORT_POSITION', 'workload_ref': parent_work})
    monkeypatch.setattr(recovery, 'PARENT_FAILURE_SHA', failure['sha256'])
    proof = ref('proof', {'failure_ref': failure, 'workload_ref': parent_work, 'saved_accounts': saved,
                         'schema': 'native_weight_sell_recovery_v1'})
    monkeypatch.setattr(recovery, 'RECOVERY_SHA', proof['sha256'])
    result = ref('result', {'delivery_comparison_id': recovery.CHILD_COMPARISON, 'status': 'completed',
                            'accounts': original, 'base_accounts': {'base:candidate': original['control']},
                            'base_equivalences': {'base:candidate': {'native_role': 'control'}}})
    review = ref('review', {'comparison_id': 'other' if defect == 'wrong_review' else recovery.CHILD_COMPARISON,
                            'complete': True})
    plan = {'lane': 'financial_sector_tactical_allocation', 'execution_recovery_ref': proof}
    refs = {'plan_ref': ref('plan', plan), 'workload_ref': ref('workload', {'new': True}),
            'result_ref': result, 'economic_review_ref': review}
    monkeypatch.setattr(recovery, 'INPUTS', {key: val['sha256'] for key, val in refs.items()})
    execution = {'run_id': recovery.RUN_ID, 'cohort': 'continuous', 'comparison_id': recovery.CHILD_COMPARISON, **refs}
    gold = {**original, 'base:candidate': deepcopy(original['control'])}
    return recovery.OriginalFSTARecovery(execution, plan, tmp_path, gold)


def archived_full():
    contract = {'clock': 'frozen'}
    contract['contract_hash'] = canonical_payload_hash(contract)
    engine = {'status': 'passed', 'blockers': [], 'orders_checked': 2, 'execution_contract': contract,
              'checks': {'execution_contract_hash': validate_execution_contract_hash(contract)}}
    return {'status': 'passed', 'orders': 2, 'engine_integrity': engine}


@pytest.mark.parametrize(('defect', 'reason'), [
    ('wrong_parent', 'registered parent failure'),
    ('wrong_role', 'saved role or manifest differs'),
    ('wrong_manifest', 'saved role or manifest differs'),
    ('wrong_review', 'registered parent failure or completed review'),
])
def test_fsta_recovery_formal_role_and_parent_scope(tmp_path, monkeypatch, defect, reason):
    with pytest.raises(EvidenceError, match=reason):
        approved_recovery(tmp_path, monkeypatch, defect)


def test_fsta_recovery_binds_both_views_and_alias_and_checks_current_independent_n(tmp_path, monkeypatch):
    right = approved_recovery(tmp_path, monkeypatch)
    full = archived_full()
    projected = {'status': 'passed', 'orders': 2}
    witness = right.audit_views('base:candidate', {'audit': full})
    assert witness['original_roles'] == ['control', 'base:candidate']
    assert witness['original_in_flight_audit_sha256'] == canonical_hash(full['engine_integrity'])
    assert witness['original_full_manifest_audit_sha256'] == canonical_hash(full)
    assert witness['original_persisted_result_audit_sha256'] == canonical_hash(projected)
    assert witness['original_parent_comparison_id'] == recovery.PARENT_COMPARISON
    assert _checked_account_audit('financial_sector_tactical_allocation', projected, full, full, 'control')

    updated = deepcopy(full)
    updated['engine_integrity']['orders_checked'] = 3
    with pytest.raises(EvidenceError, match='replay audit differs'):
        _checked_account_audit('financial_sector_tactical_allocation', projected, updated, full, 'control')
    with pytest.raises(EvidenceError, match='independent persisted account audit differs'):
        _checked_account_audit('financial_sector_tactical_allocation', {**projected, 'orders': 3}, full, full, 'control')
    with pytest.raises(EvidenceError, match='original persisted audit differs'):
        right.audit_views('control', {'audit': {**full, 'orders': 3}})
    updated = deepcopy(full)
    updated['engine_integrity']['execution_contract']['clock'] = 'future'
    with pytest.raises(EvidenceError, match='original in-flight audit failed'):
        right.audit_views('control', {'audit': updated})
    with pytest.raises(EvidenceError, match='unsupported historical FSTA recovery role'):
        right.audit_views('different-role', {'audit': full})
