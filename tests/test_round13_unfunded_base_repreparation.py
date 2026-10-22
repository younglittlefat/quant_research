"""A runtime transition can update an unfunded NI only by its original rule."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from validate_round13_current_aer_frontier import compare_reprepared_bases
from quant_research.core.experiment import canonical_hash


def sample():
    old_runtime = {'continuity/models/period_aer_source.py':'old', 'financial.py':'unchanged'}
    new_runtime = dict(old_runtime, **{'continuity/models/period_aer_source.py':'new'})
    identity = dict(capital=50000, computation_files=dict(old_runtime, provider='fixed'),
                    sources=dict(original='same'), cohort=dict(start='2024-01-01'))
    old = dict(identity=identity, account_id=canonical_hash(identity))
    current = deepcopy(old)
    current['identity']['computation_files'].update(new_runtime)
    current['account_id'] = canonical_hash(current['identity'])
    return old_runtime, new_runtime, old, current


def test_exact_original_runtime_rule_retains_old_identity_and_all_financial_fields():
    old_runtime, new_runtime, old, current = sample()
    frozen = deepcopy(old)
    changes = compare_reprepared_bases({'base':current}, {'base':old}, old_runtime, new_runtime,
                                      counts=dict(nodes=0, leaves=0))
    assert len(changes) == 1 and old == frozen and changes[0]['old_account_reused_under_new_id'] is False


@pytest.mark.parametrize('mutation', ('capital', 'provider', 'other_code', 'wrong_id'))
def test_no_runtime_exception_for_money_provider_other_code_or_invalid_NI(mutation):
    old_runtime, new_runtime, old, current = sample()
    if mutation == 'capital':
        current['identity']['capital'] = 100000
    elif mutation == 'provider':
        current['identity']['computation_files']['provider'] = 'changed'
    elif mutation == 'other_code':
        new_runtime['financial.py'] = 'changed'
        current['identity']['computation_files']['financial.py'] = 'changed'
    else:
        current['account_id'] = 'not-the-identity-hash'
    with pytest.raises(AssertionError):
        compare_reprepared_bases({'base':current}, {'base':old}, old_runtime, new_runtime,
                                counts=dict(nodes=0, leaves=0))
