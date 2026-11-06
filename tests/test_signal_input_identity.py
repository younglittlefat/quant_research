"""Fast input identities retain values, schema and legacy output compatibility."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest

from quant_research_signal_runtime import adapter
from tests.test_signal_contracts import admitted


@pytest.mark.parametrize('change', ['value', 'index', 'order', 'dtype', 'name', 'nested'])
def test_buffer_identity_detects_structural_and_content_changes(change):
    frame = pd.DataFrame({'number': [1., np.nan], 'text': ['a', 'b'],
                          'nested': [np.array([1, 2]), np.array([3])]})
    original = adapter.input_fingerprint(frame)
    if change == 'value':
        frame.loc[0, 'number'] = 2.
    elif change == 'index':
        frame.index = pd.Index([3, 4])
    elif change == 'order':
        frame = frame.iloc[::-1]
    elif change == 'dtype':
        frame.number = frame.number.astype('float32')
    elif change == 'name':
        frame.index.name = 'identity'
    else:
        frame.at[0, 'nested'][0] = 9
    assert adapter.input_fingerprint(frame) != original


def test_new_binding_and_legacy_spec_both_enforce_mutation(tmp_path):
    spec, view = admitted(tmp_path)
    legacy = adapter.build_signal(spec, view)
    spec = replace(spec, **adapter.specification_identity(view))
    current = adapter.build_signal(spec, view)
    assert adapter.fingerprint(legacy.targets) == adapter.fingerprint(current.targets)
    view.values['features']['driver'].iloc[0, 0] += 1
    with pytest.raises(ValueError, match='prepared input changed'):
        adapter.build_signal(spec, view)


def test_identity_matches_pre_optimization_bytes_for_json_arrays_and_provenance():
    # Digests recorded from 8690a47 before changing encoding or buffer reads.
    value = {'json': [{'cal_date': '2020-01-01', 'is_open': True, 'n': None,
                       'zero': -0., 'value': float('inf'), 'label': '中\n"'},
                      {'cal_date': '2020-01-02', 'is_open': False, 'n': 3}],
             'a': np.array([[1., np.nan], [0., -0.]]), 'tuple': ('x', 1),
             'frame': pd.DataFrame({'x': [1., 2.], 'proofs': [np.array(['a', 'b'], dtype=object),
                                                          np.array(['c'], dtype=object)]},
                                   index=pd.Index([4, 5], name='row'))}
    assert adapter.fingerprint(value) == 'b7729b9d14fc4f57a633981687972589c281f3274b9f10dd8e28290b2245d7d6'
    assert adapter.input_fingerprint(value, version='buffers-v1') == 'buffers-v1:92a66073787d56c2017cf06e1b8edcbefe4082b38ea43553b3c56d51d1c7359c'
    expected = 'buffers-v1:0ca269377069d625cc55fc3a0570ddd70903734127ca857f795663c99e2c8a21'
    for array in (np.array([[1., 2.], [3., 4.]], order='C'),
                  np.array([[1., 2.], [3., 4.]], order='F'),
                  np.array([[0., 1., 2.], [0., 3., 4.]])[:, 1:]):
        array.flags.writeable = False
        assert adapter.input_fingerprint(array, version='buffers-v1') == expected


@pytest.mark.parametrize('version', ['legacy', 'buffers-v1', 'buffers-v2'])
def test_all_input_versions_validate_and_reject_mutation(tmp_path, version):
    spec, view = admitted(tmp_path)
    view.values['calendar_metadata'] = [{'date': '2020-01-01', 'is_open': True}]
    spec = replace(spec, input_hashes={**spec.input_hashes,
                   'prepared_values': adapter.input_fingerprint(view.values, version=version)})
    adapter.build_signal(spec, view)
    view.values['calendar_metadata'][0]['is_open'] = False
    with pytest.raises(ValueError, match='prepared input changed'):
        adapter.build_signal(spec, view)


def test_json_encoding_keeps_types_keys_order_and_signed_zero_distinct():
    pairs = [([1, 2], (1, 2)), ({1: 'a'}, {'1': 'a'}), ([1], [1.]),
             ([False], [0]), ([0.], [-0.]), (['中'], ['\\u4e2d']),
             ([{'a': 1}, {'a': 2}], [{'a': 2}, {'a': 1}])]
    for left, right in pairs:
        assert adapter.input_fingerprint(left) != adapter.input_fingerprint(right)
    assert adapter.input_fingerprint({'a': [1, None], 'b': 'x'}) == adapter.input_fingerprint({'b': 'x', 'a': [1, None]})
    with pytest.raises(ValueError, match='unknown input fingerprint version'):
        adapter.input_fingerprint({}, version='buffers-unknown')


def test_mixed_identity_versions_share_a_batch_without_rebinding_old_specs(tmp_path):
    spec, view = admitted(tmp_path)
    specs = [replace(spec, input_hashes={**spec.input_hashes,
                     'prepared_values': adapter.input_fingerprint(view.values, version=version)})
             for version in ('legacy', 'buffers-v1', 'buffers-v2')]
    hashes = [item.input_hashes['prepared_values'] for item in specs]
    bundles = adapter.build_signals(specs, view)
    assert len({adapter.fingerprint(bundle.targets) for bundle in bundles}) == 1
    assert len({adapter.fingerprint(bundle.receipts) for bundle in bundles}) == 1
    assert [item.input_hashes['prepared_values'] for item in specs] == hashes
