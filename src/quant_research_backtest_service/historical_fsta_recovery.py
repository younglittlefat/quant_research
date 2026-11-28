"""Bind the two original audit views of the registered FSTA10-02 recovery."""

from quant_research.adapters.storage import read_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash
from quant_research.markets.weight_integrity import validate_execution_contract_hash


RUN_ID = 'research-fsta-signal-20261105'
CHILD_COMPARISON = 'campaign:72b05aa3189dd8457c811c2afac80f940449003dca362acff2a5c27f925a7c9c:FSTA10-02'
PARENT_COMPARISON = 'campaign:b3bd59cf5f4054cde10522ea6c629c1e19e405a25d22c5b339b7a88258d1b002:FSTA10-02'
RECOVERY_SHA = '47efb93f4823af211a4217eb57a014d84eb65831d99234f8a56961b819dc3234'
PARENT_FAILURE_SHA = '108fa87706eb9ef28abe2593abe73c742b6d885fe4ae62caf9397c73efc72cc0'
INPUTS = {
    'plan_ref': 'ed996991312436ba5597d284077ba4142742e2e2bcfbcb3afbc67c1caf8a324b',
    'workload_ref': '2cc92dfc935941db4f71be6ee0809153f1abac694a706cf3a59b0e39d902f99d',
    'result_ref': 'fd71d69e4cec78403b0f13e791ea13ec64c861d3add33693598c17d057ccf5e5',
    'economic_review_ref': 'b1bb39f011be1aa2347d7edb99232ea625e1a50858bb7556fdc9e24c257b42c9',
}
SAVED_ROLE = {'candidate': 'candidate', 'control': 'control', 'base:candidate': 'control'}


def _document(ref, expected_sha, workspace):
    require(ref['sha256'] == expected_sha, 'historical FSTA recovery reference differs')
    path = verify_ref(ref, workspace)
    require('bytes' not in ref or path.stat().st_size == ref['bytes'],
            'historical FSTA recovery reference byte count differs')
    return read_json(path)


class OriginalFSTARecovery:
    """The original preserved books carry the full engine audit and the delivery carries N."""

    def __init__(self, execution, plan, workspace, gold):
        require(execution['run_id'] == RUN_ID and execution['cohort'] == 'continuous'
                and execution['comparison_id'] == CHILD_COMPARISON and plan['lane'] == 'financial_sector_tactical_allocation'
                and all(execution[key]['sha256'] == expected for key, expected in INPUTS.items()),
                'historical FSTA recovery is outside the registered comparison')
        recovery = _document(plan['execution_recovery_ref'], RECOVERY_SHA, workspace)
        parent = _document(recovery['failure_ref'], PARENT_FAILURE_SHA, workspace)
        result = _document(execution['result_ref'], INPUTS['result_ref'], workspace)
        review = _document(execution['economic_review_ref'], INPUTS['economic_review_ref'], workspace)
        require(recovery['schema'] == 'native_weight_sell_recovery_v1'
                and parent['delivery_comparison_id'] == PARENT_COMPARISON and parent['status'] == 'blocked'
                and 'UNDECLARED_SHORT_POSITION' in parent['reason']
                and parent['workload_ref'] == recovery['workload_ref']
                and result['delivery_comparison_id'] == review['comparison_id'] == CHILD_COMPARISON
                and result['status'] == 'completed' and review['complete'] is True,
                'historical FSTA recovery differs from the registered parent failure or completed review')
        require(set(recovery['saved_accounts']) == {'candidate', 'control'}
                and result['base_equivalences']['base:candidate']['native_role'] == 'control'
                and gold == {**result['accounts'], **result['base_accounts']},
                'historical FSTA recovery role inventory differs')
        for role, native in SAVED_ROLE.items():
            saved = recovery['saved_accounts'][native]
            observed = gold[role]
            require(observed['identity']['engine'] == 'SignalFSTA'
                    and all(observed[key] == saved[key] for key in ('identity', 'account_id', 'manifest_sha256'))
                    and canonical_hash(saved['identity']) == saved['account_id'],
                    'historical FSTA recovery saved role or manifest differs', role=role)
        self.gold = gold
        self.references = {'original_recovery_proof_sha256': RECOVERY_SHA,
                           'original_parent_comparison_id': PARENT_COMPARISON, 'original_parent_failure_sha256': PARENT_FAILURE_SHA,
                           'original_recovered_comparison_id': CHILD_COMPARISON,
                           'original_recovered_result_sha256': INPUTS['result_ref'],
                           'original_recovered_economic_review_sha256': INPUTS['economic_review_ref']}

    def audit_views(self, role, archived):
        """Validate both original audit representations for an exact preserved role."""
        require(role in SAVED_ROLE, 'unsupported historical FSTA recovery role', role=role)
        original = self.gold[role]
        full = archived['audit']
        engine = full.get('engine_integrity')
        require(isinstance(engine, dict) and engine.get('status') == 'passed' and engine.get('blockers') == [],
                'historical FSTA recovery original in-flight audit failed', role=role)
        contract = engine.get('execution_contract')
        checksum = engine.get('checks', {}).get('execution_contract_hash')
        require(isinstance(contract, dict) and isinstance(checksum, dict) and checksum.get('status') == 'passed'
                and validate_execution_contract_hash(contract) == checksum,
                'historical FSTA recovery original in-flight audit failed', role=role)
        require({key: value for key, value in full.items() if key != 'engine_integrity'} == original['audit'],
                'historical FSTA recovery original persisted audit differs', role=role)
        return {**self.references, 'original_account_manifest_sha256': original['manifest_sha256'],
                'original_full_manifest_audit_sha256': canonical_hash(full),
                'original_persisted_result_audit_sha256': canonical_hash(original['audit']),
                'original_in_flight_audit_sha256': canonical_hash(engine),
                'original_roles': [name for name, native in SAVED_ROLE.items() if native == SAVED_ROLE[role]]}
