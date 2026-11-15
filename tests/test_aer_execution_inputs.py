from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime.aer_execution_inputs import _append


def test_append_keeps_admitted_history_and_explains_only_storage_rounding():
    old = pd.DataFrame({'trade_date': pd.to_datetime(['2026-09-29', '2026-09-30']),
                        'ts_code': ['x', 'x'], 'close': [2., 3.],
                        'volume': [538962., 100.12], 'amount': [1.23, 2.3456]})
    new = pd.concat([old, old.iloc[[-1]].assign(trade_date=pd.Timestamp('2026-10-08'))], ignore_index=True)
    new.loc[0, ['volume', 'amount']] = [538962.5, 1.2349]
    result, evidence = _append(old, new, ['close', 'volume', 'amount'], retained_precision={
        'volume': ('1', ROUND_HALF_EVEN), 'amount': ('.01', ROUND_HALF_UP)})
    pd.testing.assert_frame_equal(result.iloc[:2], old, check_exact=True)
    assert evidence['retained_rounding_cells'] == {'volume': 1, 'amount': 1}
    assert evidence['appended_rows'] == 1
    for field, value in [('close', 2.0001), ('volume', 538963.1), ('amount', 1.236)]:
        changed = new.copy()
        changed.loc[0, field] = value
        with pytest.raises(EvidenceError, match='overlap differs'):
            _append(old, changed, ['close', 'volume', 'amount'], retained_precision={
                'volume': ('1', ROUND_HALF_EVEN), 'amount': ('.01', ROUND_HALF_UP)})


def test_append_rejects_duplicate_source_keys():
    frame = pd.DataFrame({'trade_date': ['2026-09-30'], 'ts_code': ['x'], 'close': [1.]})
    with pytest.raises(EvidenceError, match='duplicate'):
        _append(frame, pd.concat([frame, frame]), ['close'])
