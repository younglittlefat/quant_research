"""Frozen strategy labels and persisted date indexes must survive comparison."""
from copy import deepcopy

import pandas as pd
import pytest

from quant_research.continuity.representative import compare_account_tables
from quant_research.core.experiment import EvidenceError, canonical_hash
from quant_research.runner import frame_identity


def books(*, wide=False):
    dates = pd.to_datetime(['2020-01-02', '2020-01-03'])
    receipt = pd.DataFrame({'formation_date': dates, 'item_id': ['strategy-A'] * 2,
                            'status': ['passed', 'passed']})
    if wide:
        targets = pd.DataFrame({'159001.SZ': [.2, .3]},
            index=pd.DatetimeIndex(dates, name='formation_date'))
        saved = targets.reset_index()
    else:
        targets = pd.DataFrame({'formation_date': dates, 'item_id': ['strategy-A'] * 2,
            'source_item_id': ['parent-B'] * 2, 'ts_code': ['159001.SZ'] * 2,
            'weight': [.2, .3]})
        saved = targets.copy(deep=True)
    identities = [dict(targets=frame_identity(targets),
        formation_receipt=frame_identity(receipt), technical_address=x)
        for x in ('current', 'original')]
    ids = [canonical_hash(i) for i in identities]
    ledgers = [pd.DataFrame({'item_id': [i] * 2, 'cash': [100., 90.]}) for i in ids]
    frames = [dict(frozen_targets=saved.copy(deep=True),
                   formation_receipt=receipt.copy(deep=True), accounting=t)
              for t in ledgers]
    return frames, dict(account_id=ids[0], identity=identities[0],
        reference_id=ids[1], reference_identity=identities[1])


@pytest.mark.parametrize('wide', [False, True])
def test_exact_inputs_and_real_account_address_mapping(wide):
    (current, previous), args = books(wide=wide)
    before = deepcopy(current)
    result = compare_account_tables(current, previous, **args)
    assert result['tables'] == 3
    assert result['identity_columns_mapped'] == 1
    assert result['frozen_semantic_item_columns_exact'] == (1 if wide else 2)
    for name in current:
        pd.testing.assert_frame_equal(current[name], before[name], check_exact=True)


@pytest.mark.parametrize('tamper', ['unknown_address', 'dtype', 'missing_column',
                                  'cash', 'row_order', 'missing_table'])
def test_ordinary_account_ledgers_still_reject_changes(tamper):
    (current, previous), args = books()
    if tamper == 'unknown_address':
        current['accounting']['item_id'] = 'strategy-A'
    elif tamper == 'dtype':
        current['accounting']['item_id'] = current['accounting'].item_id.astype('string')
    elif tamper == 'missing_column':
        current['accounting'] = current['accounting'].drop(columns='item_id')
    elif tamper == 'cash':
        current['accounting'].loc[0, 'cash'] = 99.
    elif tamper == 'row_order':
        current['accounting'] = current['accounting'].iloc[::-1].reset_index(drop=True)
    else:
        del current['accounting']
    with pytest.raises((EvidenceError, AssertionError)):
        compare_account_tables(current, previous, **args)


@pytest.mark.parametrize('tamper', ['semantic_label', 'delete_both_labels',
                                  'delete_both_parent_columns', 'same_new_weights'])
def test_matching_tampered_frozen_frames_do_not_replace_bound_inputs(tamper):
    (current, previous), args = books()
    for tables in (current, previous):
        if tamper == 'semantic_label':
            tables['frozen_targets']['item_id'] = 'other-strategy'
        elif tamper == 'delete_both_labels':
            tables['frozen_targets'] = tables['frozen_targets'].drop(columns='item_id')
        elif tamper == 'delete_both_parent_columns':
            tables['frozen_targets'] = tables['frozen_targets'].drop(columns='source_item_id')
        else:
            tables['frozen_targets']['weight'] = [.2, .4]
    with pytest.raises((EvidenceError, AssertionError)):
        compare_account_tables(current, previous, **args)


@pytest.mark.parametrize('tamper', ['strings', 'duplicate_dates', 'row_order',
                                  'weight', 'receipt_index'])
def test_wide_targets_allow_only_the_exact_persisted_date_representation(tamper):
    (current, previous), args = books(wide=True)
    if tamper == 'strings':
        current['frozen_targets']['formation_date'] = ['2020-01-02', '2020-01-03']
    elif tamper == 'duplicate_dates':
        current['frozen_targets'].loc[1, 'formation_date'] = pd.Timestamp('2020-01-02')
    elif tamper == 'row_order':
        current['frozen_targets'] = current['frozen_targets'].iloc[::-1].reset_index(drop=True)
    elif tamper == 'weight':
        current['frozen_targets'].loc[1, '159001.SZ'] = .4
    else:
        current['formation_receipt'] = current['formation_receipt'].set_index('formation_date')
    with pytest.raises((EvidenceError, AssertionError)):
        compare_account_tables(current, previous, **args)


def test_account_address_is_bound_to_the_supplied_identity():
    (current, previous), args = books()
    args['identity'] = {**args['identity'], 'technical_address': 'changed'}
    with pytest.raises(EvidenceError):
        compare_account_tables(current, previous, **args)
