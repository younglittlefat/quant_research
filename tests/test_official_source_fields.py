"""A successful RPC must retain the columns needed to interpret its result."""
import io
import json

import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_signal_runtime import emn_inputs


def setup_capture(tmp_path, monkeypatch, fields, rows):
    payload = json.dumps({'code': 0, 'data': {'fields': fields, 'items': rows}}).encode()
    calls = []

    def fetch(*args, **kwargs):
        calls.append(1)
        return io.BytesIO(payload)

    monkeypatch.setattr(emn_inputs, 'urlopen', fetch)
    token = tmp_path/'credential'
    token.write_text('TEST_PRIVATE_VALUE', encoding='utf8')
    args = dict(token_path=token, destination=tmp_path/'response.json')
    return args, calls, payload


def test_silent_field_omission_is_preserved_and_rejected_on_every_read(tmp_path, monkeypatch):
    args, calls, raw = setup_capture(tmp_path, monkeypatch,
                                    ['ts_code', 'suspend_type'], [['000001.SZ', 'S']])
    requested = 'ts_code,suspend_date,resume_date,suspend_type'
    with pytest.raises(EvidenceError, match='omitted requested fields'):
        emn_inputs.capture_official('suspend_d', {}, requested, **args)
    assert args['destination'].read_bytes() == raw
    receipt_path = args['destination'].with_suffix('.receipt.json')
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['response_code'] == 0 and receipt['error_type'] == 'EvidenceError'
    assert 'TEST_PRIVATE_VALUE' not in receipt_path.read_text(encoding='utf8')
    # A receipt captured by the previous implementation has no error_type.
    receipt.pop('error_type')
    receipt_path.write_text(json.dumps(receipt), encoding='utf8')
    before = receipt_path.read_bytes()
    with pytest.raises(EvidenceError, match='omitted requested fields'):
        emn_inputs.capture_official('suspend_d', {}, requested, **args)
    with pytest.raises(EvidenceError, match='omitted requested fields'):
        emn_inputs.official_frame(receipt, workspace=tmp_path)
    assert calls == [1] and receipt_path.read_bytes() == before


@pytest.mark.parametrize('rows', [[], [['000001.SZ', '20261116', 'S']]])
def test_complete_schema_with_empty_or_nonempty_rows_reuses_capture(tmp_path, monkeypatch, rows):
    fields = ['ts_code', 'trade_date', 'suspend_type']
    args, calls, _ = setup_capture(tmp_path, monkeypatch, fields, rows)
    receipt = emn_inputs.capture_official('suspend_d', {}, ','.join(fields), **args)
    assert emn_inputs.capture_official('suspend_d', {}, ','.join(fields), **args) == receipt
    frame = emn_inputs.official_frame(receipt, workspace=tmp_path)
    assert list(frame.columns) == fields and frame.values.tolist() == rows
    assert calls == [1]


def test_returned_column_order_and_extra_columns_do_not_change_meaning(tmp_path, monkeypatch):
    fields = ['trade_date', 'ts_code', 'suspend_type']
    args, _, _ = setup_capture(tmp_path, monkeypatch, fields, [['20261116', '000001.SZ', 'S']])
    receipt = emn_inputs.capture_official('suspend_d', {}, 'ts_code, trade_date', **args)
    frame = emn_inputs.official_frame(receipt, workspace=tmp_path)
    assert frame.loc[0, 'ts_code'] == '000001.SZ' and frame.loc[0, 'trade_date'] == '20261116'


def test_retained_frame_accepts_existing_reference_and_flat_receipt_formats(tmp_path, monkeypatch):
    args, _, _ = setup_capture(tmp_path, monkeypatch, ['ts_code'], [['000001.SZ']])
    receipt = emn_inputs.capture_official('stock_basic', {}, 'ts_code', **args)
    reference_only = {'response_ref': receipt['response_ref']}
    assert emn_inputs.official_frame(reference_only, workspace=tmp_path).ts_code.tolist() == ['000001.SZ']
    with pytest.raises(EvidenceError, match='omitted requested fields'):
        emn_inputs.official_frame({**reference_only, 'fields': 'ts_code,list_date'}, workspace=tmp_path)
