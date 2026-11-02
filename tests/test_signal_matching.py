"""Stable matching retains exclusion, missing values and original row payloads."""
import pandas as pd
import pytest
import numpy as np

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


def test_positional_candidates_keep_original_distance_arithmetic_and_order():
    rng = np.random.default_rng(71)
    frame = pd.DataFrame({'ts_code': [str(i) for i in range(200)], 'industry': np.arange(200)%5,
        'circ_mv': np.exp(rng.normal(10, 1, 200)), 'adv20': np.exp(rng.normal(12, 1, 200)),
        'beta120': rng.normal(1, .3, 200)}, index=rng.permutation(200))
    frame.loc[frame.index[[7, 13]], 'beta120'] = np.nan
    chosen = list(frame.iloc[:20].itertuples())
    x = pd.DataFrame({'size': np.log(frame.circ_mv), 'liquidity': np.log(frame.adv20), 'beta': frame.beta120})
    x = (x-x.mean())/x.std().clip(lower=1e-9)
    used, indices = {r.ts_code for r in chosen}, []
    for row in chosen:
        available = frame[frame.industry.eq(row.industry) & ~frame.ts_code.isin(used)]
        distance = (x.loc[available.index]-x.loc[row.Index]).pow(2).sum(axis=1)
        index = distance.sort_values(kind='stable').index[0]
        indices.append(index)
        used.add(frame.at[index, 'ts_code'])
    assert [r.Index for r in _matched_control(frame, chosen)] == indices
