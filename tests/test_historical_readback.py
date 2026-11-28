from hashlib import sha256
import threading

import pandas as pd
import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service import historical_readback as readback


def table(folder, filename):
    frame = pd.DataFrame({'value': [3, 1], 'label': ['b', 'a']})
    path = folder / filename
    frame.to_parquet(path)
    raw = path.read_bytes()
    return frame, raw, {'file': filename, 'sha256': sha256(raw).hexdigest(), 'rows': len(frame), 'columns': list(frame)}


def test_same_verified_formation_bytes_share_decode_but_each_path_is_checked(tmp_path, monkeypatch):
    frame, raw, ref = table(tmp_path, 'targets.parquet')
    shadow = tmp_path / 'receipt.parquet'
    shadow.write_bytes(raw)
    manifest = {'tables': {'frozen_targets': ref, 'formation_receipt': {**ref, 'file': shadow.name}}}
    decodes = []
    actual_read = pd.read_parquet

    def capture(*args, **kwargs):
        decodes.append(1)
        return actual_read(*args, **kwargs)

    monkeypatch.setattr(readback.pd, 'read_parquet', capture)
    reader = readback.OriginalTables()
    prepared = reader.frame(tmp_path, manifest, 'frozen_targets', tmp_path)
    prepared.loc[0, 'value'] = -1
    result = reader.account(tmp_path, manifest, tmp_path)
    assert list(result) == list(manifest['tables']) and len(decodes) == 1
    for observed in result.values():
        pd.testing.assert_frame_equal(observed, frame, check_exact=True)

    shadow.write_bytes(raw[:-1] + bytes((raw[-1] ^ 1,)))
    with pytest.raises(EvidenceError, match='historical frozen table bytes changed') as failure:
        reader.account(tmp_path, manifest, tmp_path)
    assert failure.value.context['table'] == 'formation_receipt'


def test_relocation_uses_catalog_owner_thread_and_keeps_manifest_error_order(tmp_path, monkeypatch):
    frame, raw, ref = table(tmp_path, 'archived.parquet')
    path = tmp_path / ref['file']
    damaged = tmp_path / 'damaged.parquet'
    damaged.write_bytes(raw[:-1] + bytes((raw[-1] ^ 1,)))
    want = {**ref, 'file': 'missing.parquet'}
    context = threading.get_ident()
    calls = []

    def relocate(reference, workspace):
        assert threading.get_ident() == context
        calls.append(reference)
        assert reference['path'] == str(tmp_path / want['file']) and workspace == tmp_path
        return path

    monkeypatch.setattr(readback, 'verify_ref', relocate)
    reader = readback.OriginalTables()
    relocated = {'tables': {'formation_receipt': want}}
    pd.testing.assert_frame_equal(reader.account(tmp_path, relocated, tmp_path)['formation_receipt'], frame,
                                  check_exact=True)
    assert len(calls) == 1
    malformed = {'tables': {'formation_receipt': {**want, 'rows': 4}, 'positions': {**ref, 'file': damaged.name}}}
    with pytest.raises(EvidenceError, match='historical frozen table schema changed') as failure:
        reader.account(tmp_path, malformed, tmp_path)
    assert failure.value.context['table'] == 'formation_receipt'
