"""Saved frozen inputs retain their identity, including filtered row indexes."""
import pandas as pd
import pytest

from quant_research.adapters.storage import RunStore, file_hash
from quant_research.continuity.representative import frozen_input_matches
from quant_research.runner import frame_identity


@pytest.mark.parametrize('index', [
    pd.Index([0, 1, 3]),
    pd.RangeIndex(3, name='original_row'),
    pd.DatetimeIndex(['2024-01-02', '2024-01-03', '2024-01-04']),
    pd.MultiIndex.from_tuples([('A', 0), ('A', 2), ('B', 1)], names=['source', 'row']),
    pd.Index([0, 1, 2], dtype='uint64'),
    pd.RangeIndex(4, 10, 2),
])
def test_account_roundtrip_retains_non_default_index(tmp_path, index):
    frame = pd.DataFrame({'weight': [.1, .2, .3]}, index=index)
    identity = {'targets': frame_identity(frame)}
    store = RunStore(tmp_path/'run')
    store.save_account('actual', {'frozen_targets': frame}, identity, {'status': 'passed'})
    loaded, _ = store.load_account('actual', identity, required=True)
    pd.testing.assert_frame_equal(loaded['frozen_targets'], frame, check_exact=True)
    assert frozen_input_matches(loaded['frozen_targets'], identity, 'frozen_targets')


@pytest.mark.parametrize('frame', [
    pd.DataFrame({'cash': [100., 90.]}),
    pd.DataFrame({'cash': pd.Series(dtype='float64')}),
])
def test_default_index_keeps_legacy_parquet_bytes(tmp_path, frame):
    legacy = tmp_path/'legacy.parquet'
    frame.to_parquet(legacy, index=False)
    store = RunStore(tmp_path/'run')
    manifest = store.save_account('actual', {'accounting': frame}, {}, {})
    assert manifest['tables']['accounting']['sha256'] == file_hash(legacy)
    loaded, _ = store.load_account('actual', {}, required=True)
    pd.testing.assert_frame_equal(loaded['accounting'], frame, check_exact=True)


def test_filtered_long_targets_cannot_be_replaced_by_reset_index(tmp_path):
    raw = pd.DataFrame({'formation_date': pd.to_datetime(['2024-01-02']*3),
        'item_id': ['daily-Base']*3, 'ts_code': ['A', 'B', 'C'],
        'weight': [.1, float('nan'), .2]})
    targets = raw[raw.weight.notna()].copy()
    identity = {'targets': frame_identity(targets)}
    store = RunStore(tmp_path/'run')
    store.save_account('actual', {'frozen_targets': targets}, identity, {})
    loaded, _ = store.load_account('actual', identity, required=True)
    assert frozen_input_matches(loaded['frozen_targets'], identity, 'frozen_targets')
    assert not frozen_input_matches(loaded['frozen_targets'].reset_index(drop=True), identity, 'frozen_targets')
