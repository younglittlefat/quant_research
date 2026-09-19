import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research.lanes.capital import initial_cash_for
from quant_research.lanes.fire_reference import DailyCarryPolicy
from quant_research.runner import account_identity


def test_fire_default_only_changes_new_fire_capital():
    assert initial_cash_for('bank_fire_cashflow') == 1_000_000
    assert initial_cash_for('bank_fire_cashflow', 50_000) == 50_000
    assert initial_cash_for('trend_following') == 100_000
    assert initial_cash_for('adaptive_etf_rotation') == 50_000


def test_deployed_daily_carry_uses_prior_known_targets_and_preserves_drift():
    targets = pd.DataFrame({'formation_date': ['2020-01-02', '2020-01-06'],
                            'ts_code': ['A', 'B'], 'target_weight': [.5, .7]})
    policy = DailyCarryPolicy(targets)
    request = policy.requests(pd.Timestamp('2020-01-03'), pd.Timestamp('2020-01-06'), {'OLD': 100})
    assert request['A']['target_weight'] == .5
    assert request['OLD']['target_weight'] == 0
    assert 'B' not in request
    assert policy.requests(pd.Timestamp('2020-01-06'), pd.Timestamp('2020-01-07'), {'A': 100})['A']['target_weight'] == 0
    with pytest.raises(EvidenceError, match='target known'):
        policy.requests(pd.Timestamp('2020-01-01'), pd.Timestamp('2020-01-02'), {})


def test_daily_targets_reject_future_and_duplicate_definitions():
    frame = pd.DataFrame({'formation_date': ['2020-01-02'], 'ts_code': ['A'], 'target_weight': [.5]})
    with pytest.raises(EvidenceError, match='duplicate'):
        DailyCarryPolicy(pd.concat([frame, frame]))
    with pytest.raises(EvidenceError, match='does not precede'):
        DailyCarryPolicy(frame).requests(pd.Timestamp('2020-01-02'), pd.Timestamp('2020-01-02'), {})
