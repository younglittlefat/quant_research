import pandas as pd
import pytest
import json

from ops.backtest_service.admit_research_orders import reference, trend_sources
from ops.backtest_service.formed_research_orders import check_etf_targets, check_stock_targets, study_matrix
from quant_research.core.fire_evaluation import VARIANTS
from quant_research_backtest_service.protocol import ServiceError


def test_repeated_trend_roles_parse_only_distinct_market_inputs(tmp_path, monkeypatch):
    from ops.backtest_service import formed_research_orders as formed
    refs = []
    for day in ('2026-12-01', '2026-12-02'):
        path = tmp_path / day
        path.write_text(json.dumps({'account': {'sessions': [day]}}))
        refs.append((path, reference(path)))
    reads = []
    parse = formed.parse_json
    def counting_parse(raw):
        reads.append(raw)
        return parse(raw)
    monkeypatch.setattr(formed, 'parse_json', counting_parse)
    cache = {}
    roles = refs * 24
    dates = [formed._trend_input_cutoff(path, ref, cache) for path, ref in roles]
    assert dates == ['2026-12-01', '2026-12-02'] * 24
    assert len(reads) == 2


def test_trend_operator_resolves_labels_nested_in_the_frozen_registry_before_formation(tmp_path):
    labels = tmp_path/'labels'
    labels.write_bytes(b'frozen episode labels')
    registry = tmp_path/'registry'
    registry.write_text(json.dumps({'labels_ref': reference(labels)}))
    paths = {reference(p)['sha256']: p for p in (labels, registry)}

    class Archive:
        def resolve_many(self, digests, *, expected_sizes):
            result = {k: paths[k] for k in digests}
            assert all(p.stat().st_size == expected_sizes[k] for k,p in result.items())
            return result

    runtime = {'trend_attribution': {'registry_ref': reference(registry)}}
    assert trend_sources(Archive(), runtime) == paths
    del paths[reference(labels)['sha256']]
    with pytest.raises(KeyError):
        trend_sources(Archive(), runtime)


def test_formed_etf_plan_requires_the_prefrozen_comparator_in_every_scenario():
    matrix = [dict(role=role, cohort='continuous', scenario=scenario)
              for role in ('candidate', 'deployed', 'matched') for scenario in ('normal', 'cost', 'delay')]
    study = dict(task_id='fixture', lane='adaptive_etf_rotation', formation_contract='aer_reconstruction',
                 accounts=matrix, candidate_roles=['candidate'], base_roles=['deployed'], control_roles=['matched'])
    study_matrix(study, matrix)
    with pytest.raises(ServiceError, match='formed_study_matrix_differs'):
        study_matrix({**study, 'accounts':matrix[:-1]}, matrix)
    with pytest.raises(ServiceError, match='formed_study_scenarios_incomplete'):
        study_matrix({**study, 'accounts':matrix[:-1]}, matrix[:-1])


def test_c889_preserves_the_instruction_clock_even_when_weights_are_unchanged():
    dates = ['2020-01-02','2020-01-03','2020-01-06']
    targets = pd.DataFrame({'510300.SH':[0., .5, .5]}, index=pd.DatetimeIndex(dates))
    account = dict(targets=targets.values.tolist(), codes=list(targets), sessions=dates, target_event_dates=dates[1:2])
    check_etf_targets(account, targets, event_days=dates[1:2])
    with pytest.raises(ServiceError, match='c889_order_event_clock_differs'):
        check_etf_targets({**account, 'target_event_dates':dates}, targets, event_days=dates[1:2])
    with pytest.raises(AssertionError):
        check_etf_targets(account, targets * 0, event_days=dates[1:2])


def test_fire_study_requires_withdrawal_accounts_and_the_normal_reverse_control():
    roles = ('candidate', 'base', 'control', 'reverse')
    matrix = [dict(role=role, cohort='continuous', scenario=scenario)
              for role in roles for scenario in VARIANTS if role != 'reverse' or scenario == 'normal']
    study = dict(task_id='fixture', lane='bank_fire_cashflow', formation_contract='fire_historical_cost',
                 accounts=matrix, candidate_roles=['candidate'], base_roles=['base'], control_roles=['control', 'reverse'])
    study_matrix(study, matrix)
    missing_reverse = [row for row in matrix if row['role'] != 'reverse']
    with pytest.raises(ServiceError, match='fire_formed_study_role_contract_differs'):
        study_matrix({**study, 'accounts': missing_reverse, 'control_roles': ['control']}, missing_reverse)
    missing_scenario = [row for row in matrix if (row['role'], row['scenario']) != ('base', 'withdrawal')]
    with pytest.raises(ServiceError, match='formed_fire_comparison_missing'):
        study_matrix({**study, 'accounts': missing_scenario}, missing_scenario)


def test_trend_cannot_relabel_a_funded_control_as_the_deployed_comparator():
    matrix = [dict(role=role, cohort='continuous', scenario=scenario)
              for role in ('candidate', 'family_mix', 'cash') for scenario in ('normal', 'cost', 'delay')]
    study = dict(task_id='fixture', lane='trend_following', formation_contract='trend_round',
                 accounts=matrix, candidate_roles=['candidate'], base_roles=['family_mix'], control_roles=['cash'])
    study_matrix(study, matrix)
    with pytest.raises(ServiceError, match='trend_formed_study_deployed_role_differs'):
        study_matrix({**study, 'base_roles': ['cash'], 'control_roles': ['family_mix']}, matrix)


def test_stock_formation_preserves_prefix_and_rejects_a_late_publication_or_changed_weight():
    row = dict(formation_date='2020-01-02', ts_code='A', target_weight=0.5)
    account = dict(sessions=['2020-01-02'], targets=[row])
    known = pd.DataFrame([{**row, 'available_at':'2019-12-31'}])
    future = pd.DataFrame([{**row, 'formation_date':'2020-01-03', 'target_weight':0.1, 'available_at':'2020-01-03'}])
    check_stock_targets(account, known, 'candidate', dividend=False)
    check_stock_targets(account, pd.concat([known, future]), 'candidate', dividend=False)
    with pytest.raises(ServiceError, match='stock_signal_published_after_formation'):
        check_stock_targets(account, known.assign(available_at='2020-01-03'), 'candidate', dividend=False)
    with pytest.raises(ServiceError, match='stock_signal_published_after_formation'):
        check_stock_targets(account, known.assign(available_at=pd.NaT), 'candidate', dividend=False)
    with pytest.raises(AssertionError):
        check_stock_targets(account, known.assign(target_weight=0.1), 'candidate', dividend=False)


def test_dividend_selection_uses_its_own_announced_weights_and_same_day_cash_priority():
    order = dict(formation_date='2020-03-31', ts_code='600000.SH', target_weight=.4, priority=1)
    account = dict(sessions=['2020-03-31'], targets=[order])
    source = pd.DataFrame([{**order, 'role':'alpha', 'available_at':'2020-03-30'},
                           {**order, 'role':'control_alpha', 'target_weight':.8, 'available_at':'2020-03-27'}])
    check_stock_targets(account, source, 'alpha', dividend=True)
    with pytest.raises(AssertionError):
        check_stock_targets(account, source, 'control_alpha', dividend=True)
    with pytest.raises(AssertionError):
        check_stock_targets(account, source.assign(priority=0), 'alpha', dividend=True)
    with pytest.raises(ServiceError, match='stock_signal_published_after_formation'):
        check_stock_targets(account, source.assign(available_at='2020-04-01'), 'alpha', dividend=True)
