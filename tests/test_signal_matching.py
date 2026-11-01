"""Stable matching retains exclusion, missing values and original row payloads."""
import pandas as pd
import pytest

from quant_research_signals.native import _matched_control


@pytest.mark.parametrize('match_beta', [True, False])
def test_stable_match_does_not_reuse_candidate_or_another_match(match_beta):
    # Equal distances must retain input order, not label or symbol order.
    frame = pd.DataFrame({'ts_code': ['X', 'Y', 'Z', 'A', 'Q'], 'industry': ['bank']*5,
        'circ_mv': [100.]*5, 'adv20': [200.]*5, 'beta120': [1.]*5,
        'provenance': pd.array([None, 'b', 'c', 'd', 'e'], dtype='string'),
        'available_at': pd.to_datetime(['2024-01-01']*5)}, index=[7, 4, 9, 2, 8])
    chosen = list(frame.iloc[:2].itertuples())
    actual = _matched_control(frame, chosen, match_beta=match_beta)
    assert actual == list(frame.iloc[[2, 3]].itertuples())
    assert _matched_control(frame, [], match_beta=match_beta) == []
    with pytest.raises(ValueError, match='no independent industry'):
        _matched_control(frame.iloc[:3], chosen, match_beta=match_beta)
