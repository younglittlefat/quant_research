"""R108 review handoffs and account comparisons must not silently change scope."""
import importlib.util
from pathlib import Path

import pandas as pd
import pytest


PATH = Path(__file__).resolve().parents[1] / 'tools/research/blind-oracle-r108-20261211/review_accounts.py'
spec = importlib.util.spec_from_file_location('r108_review_accounts', PATH)
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def test_handoff_requires_explicit_three_scenarios_and_preserves_historical_exposure():
    scenario = dict(normal={'scenario': 'normal'}, cost=None, delay=None)
    candidate = dict(campaign_id='A', trial_id='1', window={'start': '2020-01-02', 'end': '2026-12-07'},
                     exposure_class='contaminated_retest',
                     accounts=dict(candidate=scenario, parent=scenario, base=scenario))
    handoff = dict(schema='qr-r108-account-review-handoff-v1', release='root-authorized',
                   base_policy='broad_liquid_20', initial_cash_cny=50000, candidates=[candidate])
    assert review.validate_handoff(handoff) is handoff
    with pytest.raises(ValueError, match='Duplicate'):
        review.validate_handoff(dict(handoff, candidates=[candidate, candidate]))
    with pytest.raises(ValueError, match='exposure'):
        review.validate_handoff(dict(handoff, candidates=[dict(candidate, exposure_class='out_of_sample')]))
    with pytest.raises(ValueError, match='scenarios'):
        review.validate_handoff(dict(handoff, candidates=[dict(candidate, accounts=dict(
            candidate={'normal': None}, parent=scenario, base=scenario))]))


def test_account_comparison_rejects_calendar_market_and_execution_mismatches():
    record = {'_daily': pd.DataFrame(index=['2020-01-02']), 'market_ref': {'sha256': 'a'},
              'target_check': dict(initial_cash_cny=50000, execution_lag=1, cost_bps=5, opening_clock='open')}
    with pytest.raises(ValueError, match='calendars'):
        review.compare(record, dict(record, _daily=pd.DataFrame(index=['2020-01-03'])))
    with pytest.raises(ValueError, match='market'):
        review.compare(record, dict(record, market_ref={'sha256': 'b'}))
    with pytest.raises(ValueError, match='execution'):
        review.compare(record, dict(record, target_check=dict(record['target_check'], cost_bps=10)))


def test_clean_preserves_year_keys_and_removes_internal_frames():
    assert review.clean({2024: 1.0, '_daily': object(), 'nested': {2025: 2.0}}) == {
        '2024': 1.0, 'nested': {'2025': 2.0}}
