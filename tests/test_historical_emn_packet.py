from hashlib import sha256

import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.historical_emn_packet import _module


def test_historical_module_checks_loaded_bytes(tmp_path):
    path = tmp_path / 'frozen.py'
    original = b'value = 10\n'
    path.write_bytes(original)
    fingerprint = sha256(original).hexdigest()
    assert _module('_frozen_original', path, fingerprint).value == 10
    path.write_bytes(b'value = 20\n')
    with pytest.raises(EvidenceError, match='Python bytes changed'):
        _module('_frozen_original', path, fingerprint)
