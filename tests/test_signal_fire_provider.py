"""The public FIRE boundary preserves the native household job contract."""
import copy

import pytest
import pandas as pd

from quant_research.core.experiment import EvidenceError
from quant_research.core.fire_evaluation import REQUIRED_ROLES, assess_native, fire_household_v1
from quant_research_signal_runtime.fire_provider import SignalFire, _scope
from quant_research_signal_runtime import fire_provider
from quant_research_signals.fire import goodwill_balance
from quant_research_signals.model import SignalError


def test_household_jobs_preserve_five_cases_and_one_reverse():
    roles = ['candidate', 'deployed', 'control:control', 'control:parent', 'control:extra', 'control:reverse']
    jobs = SignalFire.required_account_jobs(roles)
    assert len(jobs) == 26
    assert len({name for name, *_ in jobs}) == 26
    assert [job for job in jobs if job[1] == 'control:reverse'] == [
        ('control:reverse:normal', 'control:reverse', 1., 1, False)]
    for role in roles[:-1]:
        assert [(cost, delay, withdrawal) for _, actual, cost, delay, withdrawal in jobs if actual == role] == [
            (1., 1, False), (2., 1, False), (1., 2, False), (1., 1, True), (2., 1, True)]


@pytest.mark.parametrize('roles', [['candidate', 'deployed'], ['candidate', 'control:reverse'],
                                  ['deployed', 'control:reverse']])
def test_household_jobs_reject_missing_required_roles(roles):
    with pytest.raises(EvidenceError, match='requires candidate'):
        SignalFire.required_account_jobs(roles)


def test_household_evaluator_refuses_missing_withdrawal_before_reading_books():
    roles = ['candidate', 'deployed', 'control:control', 'control:reverse']
    item = {'context': {'roles': roles, 'initial_cash': 1e6, 'mandate': {'target': 'deployed'}},
            'accounts': {name: {} for name, *_ in SignalFire.required_account_jobs(roles)}}
    del item['accounts']['deployed:withdrawal_cost']
    with pytest.raises(EvidenceError, match='scenarios differ'):
        fire_household_v1(item)


def test_household_jobs_reject_changed_request_execution():
    with pytest.raises(EvidenceError, match='execution variants differ'):
        SignalFire.required_account_jobs(['candidate', 'deployed', 'control:reverse'],
            {'normal': (1., 1), 'cost': (3., 1), 'delay': (1., 2)})


def test_fire_scope_uses_lane_capital_and_household_model():
    scope = {'rule': 'signal_limited_adoption_v1', 'lane': 'bank_fire_cashflow', 'capability': 'weights',
        'account_model': 'fire_raw_cash', 'initial_cash': 1_000_000, 'concurrency': 2,
        'budget_basis': 'fixture', 'stop_rule': 'mismatch', 'limitations': ['historical'],
        'prepare_seconds': 10, 'task_seconds': 60, 'process_tree_rss_bytes': 1024, 'max_rows': 10, 'max_sessions': 10,
        'max_definitions': 5}
    assert _scope(scope) == scope
    bad = copy.deepcopy(scope)
    bad['initial_cash'] = 100_000
    with pytest.raises(EvidenceError, match='capital differs'):
        _scope(bad)


def test_goodwill_missing_cohort_sources_fail_before_targets():
    with pytest.raises(SignalError, match='no formation in the declared window'):
        goodwill_balance({'features': pd.DataFrame({'formation_date': pd.to_datetime(['2022-01-04'])}),
                          'actions': pd.DataFrame()}, start='2020-01-02', end='2020-12-31')


def test_native_household_qualification_keeps_original_boundaries_and_exposure():
    evidence = {'roles': list(REQUIRED_ROLES), 'audits': {role: {'status': 'passed'} for role in REQUIRED_ROLES},
        'source': {'point_in_time_certified': True},
        'risk': {'max_adv_participation': .01, 'return_gap': .01, 'volatility_increment': 0.,
                 'drawdown_increment': 0., 'reverse_beaten': True, 'cost_positive': True, 'delay_positive': True},
        'household': {'unmet_withdrawal_cny': 0., 'reserve_breaches': 0,
                      'withdrawal_gap_positive': True, 'reconciled': True}}
    result = assess_native(evidence)
    assert all(value for name, value in result['checks'].items() if name != 'independent_sample')
    assert result['checks']['independent_sample'] is False
    assert result['eligible'] is False and result['deployment_allowed'] is False
    evidence['risk']['return_gap'] = .009999999
    evidence['household']['reserve_breaches'] = 1
    failed = assess_native(evidence)
    assert failed['checks']['risk_exposure'] is False
    assert failed['checks']['spending_and_reserve_coverage'] is False


@pytest.mark.parametrize('role', ['candidate', 'base', 'control:control'])
def test_every_role_rejects_a_mislabelled_request_before_market_loading(monkeypatch, role):
    from quant_research.continuity.contracts import environment_identity, runtime_identity
    from quant_research.lanes.fire_complements import designs
    definition = designs()[0].to_dict()
    window = {'start': '2022-01-04', 'end': '2025-12-31'}
    packet = {'schema': fire_provider.SCHEMA, 'scope': {}, 'runtime': runtime_identity(),
        'environment': environment_identity(), 'cohorts': {'original': {'window': window,
            'roles': {'candidate': {'definition': definition}, 'control:control': {'definition': definition}}}}}
    monkeypatch.setattr(fire_provider, '_read', lambda *args: packet)
    monkeypatch.setattr(fire_provider, '_scope', lambda scope: {'initial_cash': 1e6})
    monkeypatch.setattr(fire_provider, 'Context', lambda *args, **kwargs: pytest.fail('wrong definition reached account inputs'))
    request = {'config': {'packet_ref': {}, 'cohort': 'original', 'role': role}, 'workspace': '.',
        'lane': fire_provider.LANE, 'execution': {'initial_cash': 1e6}, 'window': window,
        'experiment': {**definition, 'hypothesis': 'Different registered economic hypothesis'}}
    with pytest.raises(EvidenceError, match='experiment differs from the frozen candidate definition'):
        fire_provider.prepare(request)
