import numpy as np
import pandas as pd
import pytest

from quant_research_signals.holdouts import loan_composition


def credit_values():
    dates = pd.bdate_range('2024-01-01', periods=96)
    returns = pd.DataFrame({'510300.SH': .001+np.sin(np.arange(96))*.002,
                            '511260.SH': .0002+np.cos(np.arange(96))*.0001}, index=dates)
    base = pd.DataFrame({'510300.SH': .6, '511260.SH': .2}, index=dates[63:])
    credit = pd.DataFrame({'month': ['2020-01', '2020-02', '2020-03'],
        'available_at': pd.to_datetime(['2020-02-01', '2020-03-01', '2020-04-01']),
        'corporate_long': [10., 20., 30.], 'corporate_short': [2., 3., 4.], 'corporate_bills': [1., 2., 3.]})
    return {'base': base, 'returns': returns, 'observed': returns.notna(), 'credit': credit}


def test_credit_has_no_invented_expiry_and_only_refreshes_at_formation():
    values = credit_values()
    result = loan_composition(values)
    receipt = result.receipts['information']
    assert not receipt.warmup_base_fallback.any()
    assert receipt.index[receipt.rebalance].tolist() == [0, 20]
    assert receipt.latest_observation_month.eq('2020-03').all()
    # A newly visible broken adjacency is checked at the next formation,
    # preserving the original policy between formations.
    extra = values['credit'].iloc[[-1]].copy()
    extra['month'] = '2020-05'
    extra['available_at'] = values['base'].index[1]
    values['credit'] = pd.concat([values['credit'], extra], ignore_index=True)
    prefix = {**values, 'base': values['base'].iloc[:20]}
    assert len(loan_composition(prefix).decisions) == 20
    with pytest.raises(ValueError, match='nonadjacent'):
        loan_composition(values)
