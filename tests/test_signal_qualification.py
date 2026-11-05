"""The migrated qualification still distinguishes description from promotion."""
import pytest

from quant_research_signal_runtime import qualification as q


def test_original_economic_gates_do_not_certify_exposed_history():
    comparisons = {name: {'annual_return_gap': .02, 'volatility_increment': -.001,
        'drawdown_increment': -.001, 'candidate': {'sharpe': .5}, 'control': {'sharpe': .3}}
        for name in q.REQUIRED_COMPARISONS}
    evidence = q.descriptive_evidence(comparisons=comparisons,
        audits={name: {'status': 'passed'} for name in q.NATIVE_ROLES},
        capacity={'adv_coverage': 1., 'max_adv_participation': .01},
        interventions=113, qualified_formations=113, formation_count=113,
        source={'point_in_time_certified': True})
    result = q.assess_native(evidence, expected_policy_sha256=q._policy_identity())
    assert result['economic_gate_passed'] and result['checks']['execution']
    assert not result['eligible'] and not result['deployment_allowed']
    assert not result['checks']['multiplicity'] and not result['checks']['independent_sample']
    comparisons['normal']['annual_return_gap'] = 0.
    assert not q.assess_native(evidence)['economic_gate_passed']
    with pytest.raises(ValueError, match='policy identity changed'):
        q.assess_native(evidence, expected_policy_sha256='0'*64)
    assert not q.qualify({})['checks']['execution']
