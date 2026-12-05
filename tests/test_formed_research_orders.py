import pandas as pd
import pytest

from ops.backtest_service.formed_research_orders import check_stock_targets, study_matrix
from quant_research.core.fire_evaluation import VARIANTS
from quant_research_backtest_service.protocol import ServiceError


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
