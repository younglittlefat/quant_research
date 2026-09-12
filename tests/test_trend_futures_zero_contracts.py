import pandas as pd

from trend_futures_zero_contracts import zero_contract_evidence


def inputs(weight):
    dates = pd.date_range('2020-01-01', periods=3)
    weights = pd.DataFrame({'ROOT': [weight, weight, 0.]}, index=dates)
    account = pd.DataFrame({'trade_date': dates, 'reported_nav': [100000., 100000., 100000.]})
    mapping = pd.DataFrame({'execution_date': dates, 'root_code': 'ROOT', 'current_contract': 'ROOT2001',
        'current_close': 6000., 'proposed_multiplier': 5.})
    return weights, account, mapping


def test_exact_integer_boundary_and_negative_target():
    rows, result = zero_contract_evidence(*inputs(-.29999), delay=1)
    assert result['status'] == 'zero_contract_equivalence_proved'
    assert rows.requested_contracts.eq(0).all()
    rows, result = zero_contract_evidence(*inputs(-.3), delay=1)
    assert result['status'] == 'zero_contract_equivalence_not_proved'
    assert rows.requested_contracts.eq(-1).all()


def test_missing_active_source_is_not_a_zero_order_and_delay_starts_empty():
    weights, account, mapping = inputs(.1)
    mapping.loc[1, 'proposed_multiplier'] = float('nan')
    _, result = zero_contract_evidence(weights, account, mapping, delay=1)
    assert result['missing_active_cells'] == 1 and result['status'] == 'zero_contract_equivalence_not_proved'
    rows, result = zero_contract_evidence(weights, account, mapping, delay=2)
    assert result['status'] == 'zero_contract_equivalence_proved' and len(rows) == 1
    assert rows.formation_date.iloc[0] == account.trade_date.iloc[0]
