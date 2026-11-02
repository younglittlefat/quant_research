"""Fast input identities retain values, schema and legacy output compatibility."""
from dataclasses import replace
import numpy as np
import pandas as pd
import pytest

from quant_research_signals import adapter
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
