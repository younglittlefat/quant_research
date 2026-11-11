"""Preserve the historical qualification's block-planning edge cases."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import trend_qualification


@pytest.mark.parametrize('values', [np.zeros(40), np.zeros(80), np.arange(87)*.00001])
def test_precision_matches_frozen_historical_rule(values):
    path = Path(__file__).resolve().parents[1]/'tools/trend_qualification.py'
    spec = importlib.util.spec_from_file_location('trend_qualification_oracle', path)
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    assert trend_qualification.precision(values, 20, .05, .01, .8) == oracle.precision(values, 20, .05, .01, .8)


def test_annual_power_keeps_blocks_inside_each_cash_start_account():
    def accounts(year, values):
        dates = pd.bdate_range(f'{year}-01-02', periods=len(values)).strftime('%Y-%m-%d')

        def tables(returns, value):
            return {'daily_equity': pd.DataFrame({'trade_date': dates, 'daily_return': returns}),
                    'daily_account': pd.DataFrame({'trade_date': dates, 'reported_nav': 100_000.}),
                    'positions': pd.DataFrame({'trade_date': dates, 'ts_code': 'AAA', 'market_value': value}),
                    'fills': pd.DataFrame({'ts_code': ['AAA']}),
                    'execution_contract': pd.DataFrame({'initial_cash': [100_000.]})}
        return {'candidate:normal': tables(values, 50_000.), 'deployed:normal': tables(np.zeros(len(values)), 0.)}

    first = np.r_[np.linspace(-.01, .01, 40), .9]
    second = np.r_[np.linspace(-.02, .01, 20), np.repeat(.8, 19)]
    books = {'cash_start_2020': accounts(2020, first), 'cash_start_2021': accounts(2021, second),
             'continuous': accounts(2019, np.linspace(-.02, .02, 80))}
    mandate = {'statistics': {'block_sessions': 20, 'alpha': .05},
               'criteria': {'min_annual_return_gap': .01, 'target_power': .8, 'minimum_effective_interventions': 3}}
    comparisons = {role: {'normal': {'weighted': {'annual_return_gap': .1}}}
                   for role in ('deployed', 'control:cash', 'control:parent')}
    audits = {name: {role: {'status': 'passed'} for role in row} for name, row in books.items()}
    result = trend_qualification.qualify_annual(books, mandate=mandate, comparisons=comparisons,
                                              audits_by_cohort=audits, initial_cash=100_000.)
    expected = trend_qualification.precision(np.r_[first[:40], second[:20]], 20, .05, .01, .8)
    assert result['power'] == expected and result['power']['blocks'] == 3
    assert result['checks']['effective_interventions'] is True
    assert [len(row['discarded_tail_dates']) for row in result['power_block_cohorts']] == [1, 19]
    assert result['risk_cohort'] == 'continuous'
    assert result['checks']['point_in_time'] is False and result['checks']['future_confirmation'] is False
