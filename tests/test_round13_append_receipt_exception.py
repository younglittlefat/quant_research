"""A named receipt-shape exception cannot exempt business fields or proof truth."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from validate_round13_saved_append import authorized_receipt_comparison, parse_utc_deadline


def receipts():
    common = dict(financial_calls=0, Source_changes=0, cells=[dict(NI='original', value=7)])
    request = dict(path='original-request', sha256='a'*64, bytes=12)
    failure = dict(path='original-failure', sha256='b'*64, bytes=34)
    left = dict(common, schema='Root_AER_original_finite_Pool_append_saved_tail_v1',
                original_request_ref=request, original_postwrite_failure_ref=failure,
                same_original_append_only_verified=True, original_postwrite_failure_preserved=True,
                original_nonprovider_body_hash_exact=True)
    right = dict(deepcopy(common), schema='Root_AER_original_finite_Pool_append_v1',
                 wall_seconds=0., human_seconds=None)
    return left, right, request, failure


def test_only_exact_named_success_receipt_shape_is_accepted():
    counts, differences = authorized_receipt_comparison(*receipts())
    assert counts['nodes'] > 0 and len(differences) == 8


@pytest.mark.parametrize('mutation', ('NI', 'extra', 'false_proof', 'wrong_failure'))
def test_exception_rejects_other_fields_and_invalid_recovery_proof(mutation):
    left, right, request, failure = receipts()
    if mutation == 'NI':
        right['cells'][0]['NI'] = 'changed'
    elif mutation == 'extra':
        right['new_unapproved_metadata'] = True
    elif mutation == 'false_proof':
        left['original_nonprovider_body_hash_exact'] = False
    else:
        left['original_postwrite_failure_ref'] = dict(failure, sha256='c'*64)
    with pytest.raises(AssertionError):
        authorized_receipt_comparison(left, right, request, failure)


@pytest.mark.parametrize('value', ('2026-10-22T15:51:43.7573228Z',
                                  '2026-10-22T15:51:43.7573228+00:00'))
def test_existing_python_accepts_original_PowerShell_UTC_deadlines(value):
    assert parse_utc_deadline(value).isoformat() == '2026-10-22T15:51:43.757322+00:00'


def test_timezone_missing_cannot_silently_extend_engineering_deadline():
    with pytest.raises(AssertionError):
        parse_utc_deadline('2026-10-22T15:51:43')


def test_parquet_registry_survives_complete_fixture_module_snapshots(tmp_path):
    import sys
    from unittest.mock import patch
    import pandas as pd
    from round13_fixture_storage import prepare_parquet_runtime
    original = prepare_parquet_runtime()
    path = tmp_path/'saved.parquet'
    expected = pd.DataFrame(dict(quantity=[0, 1], note=[None, 'saved']))
    expected.to_parquet(path)
    for arm in ('A', 'B'):
        with patch.dict(sys.modules, {'_fixture_arm_marker':arm}):
            pd.testing.assert_frame_equal(pd.read_parquet(path), expected)
        assert sys.modules['pandas.core.arrays.arrow.extension_types'] is original
    assert prepare_parquet_runtime() is original
