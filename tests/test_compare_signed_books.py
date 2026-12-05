from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from ops.backtest_service.compare_signed_books import compare_runs, first_difference


def orders():
    return pd.DataFrame({'trade_date': pd.to_datetime(['2020-01-20', '2020-01-21', '2020-01-21']),
                         'ts_code': ['510300.SH', '510300.SH', '513100.SH'],
                         'order_id': ['a', 'b', 'c'], 'filled_shares': [100, 0, 0],
                         'cash_after': [201.0, np.nan, 200.0]})


def sample(tmp_path, label, frame, roles):
    logical = label + '/orders.parquet'
    path = tmp_path / (label + '.parquet')
    frame.to_parquet(path)
    raw = path.read_bytes()
    evidence = [{'path': logical, 'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}]
    accounts = [{'role': role, 'cohort': 'continuous', 'scenario': 'normal',
                 'computation_id': role, 'evidence': evidence} for role in roles]
    manifest = dict(environment='engineering', lane='aer', run_id=label, trial_id=label, definition_sha256='d',
                    build_sha256='b', plan_sha256='p', artifact_ref={}, accounts=accounts)
    return {'runner': 'historical'}, manifest, {logical: path}


def test_preserves_first_changed_order_even_when_an_earlier_column_or_row_count_differs_later():
    a = orders()
    b = a.copy()
    b.loc[2, 'filled_shares'] = 100
    b.loc[0, 'cash_after'] = np.nextafter(201., 202.)
    diff = first_difference(a, b.iloc[:2])
    assert (diff['row'], diff['field'], diff['left_key']['order_id']) == (0, 'cash_after', 'a')
    assert diff['left_value'] != diff['right_value']
    assert first_difference(a, a.copy()) is None


def test_schema_index_and_missing_trailing_rows():
    a = orders()
    assert first_difference(a, a.astype({'filled_shares': 'float64'}))['kind'] == 'schema'
    assert first_difference(a, a[a.columns[::-1]])['kind'] == 'schema'
    assert first_difference(a, a.set_axis([4, 5, 6]))['kind'] == 'index_or_metadata'
    diff = first_difference(a.iloc[:2], a)
    assert (diff['kind'], diff['row'], diff['left_key'], diff['right_key']['order_id']) == (
        'only_right_row', 2, None, 'c')


def test_partial_selection_reports_missing_accounts_tables_and_fields(tmp_path):
    left = sample(tmp_path, 'old', orders(), ['candidate', 'base'])
    right = sample(tmp_path, 'new', orders(), ['new_candidate'])
    assert not compare_runs(left, right)['equal_in_selection']
    opts = dict(roles=('candidate', 'new_candidate'), cohort='continuous', scenario='normal')
    assert compare_runs(left, right, **opts)['equal_in_selection']
    assert not compare_runs(left, right, **opts, table='absent.parquet')['equal_in_selection']
    assert not compare_runs(left, right, **opts, table='orders.parquet', fields=['missing'])['equal_in_selection']
    with pytest.raises(ValueError, match='No signed accounts'):
        compare_runs(left, right, cohort='unknown')
    right[1]['lane'] = 'fire'
    with pytest.raises(ValueError, match='different lanes'):
        compare_runs(left, right)


def test_projected_value_reports_full_order_context_and_detects_changed_bytes(tmp_path):
    a = orders()
    b = a.copy()
    b.loc[2, 'filled_shares'] = 100
    left = sample(tmp_path, 'old', a, ['candidate'])
    right = sample(tmp_path, 'new', b, ['candidate'])
    opts = dict(table='orders.parquet', fields=['filled_shares'])
    report = compare_runs(left, right, **opts)
    diff = report['accounts'][0]['tables'][0]['first_difference']
    assert (diff['row'], diff['field'], diff['left_value'], diff['right_value']) == (2, 'filled_shares', 0, 100)
    assert (diff['left_key']['ts_code'], diff['right_key']['order_id']) == ('513100.SH', 'c')
    (tmp_path / 'new.parquet').write_bytes(b'changed after receipt verification')
    with pytest.raises(ValueError, match='Signed table changed'):
        compare_runs(left, right, **opts)


def test_equal_digest_shortcut_and_role_selection_reject_ambiguous_evidence(tmp_path):
    left = sample(tmp_path, 'old', orders(), ['candidate'])
    right = sample(tmp_path, 'new', orders(), ['candidate'])
    row = right[1]['accounts'][0]
    right[1]['accounts'].append(row)
    with pytest.raises(ValueError, match='Duplicate signed account'):
        compare_runs(left, right)
    right[1]['accounts'].pop()
    row['evidence'][0]['bytes'] += 1
    with pytest.raises(ValueError, match='Inconsistent signed byte length'):
        compare_runs(left, right)
