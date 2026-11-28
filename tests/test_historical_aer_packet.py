from hashlib import sha256
import importlib
import json

import pytest

from quant_research.core.experiment import EvidenceError
from quant_research_backtest_service.historical_aer_packet import NATIVE_PREFIX_FILES, native_prefix_runtime


def test_historical_prefix_runtime_pins_native_dependency_and_restores_installed_module(tmp_path):
    current = importlib.import_module('quant_research_signal_runtime.aer_deployed')
    bodies = (
        'PIN = "original-components"\n',
        'from . import aer_deployed_components\nPIN = aer_deployed_components.PIN\n',
        'from quant_research_signals import aer_deployed\nPIN = aer_deployed.PIN\n',
    )

    def freeze(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        raw = text.encode()
        path.write_bytes(raw)
        return {'path': str(path), 'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}

    closure = {relative: freeze(tmp_path / 'src' / relative, body) for relative, body in zip(NATIVE_PREFIX_FILES, bodies)}
    base = freeze(tmp_path / 'base.json', json.dumps({'code_files': {name: ref['sha256'] for name, ref in closure.items()}}))
    cfg = {'native_base_ref': base}
    with native_prefix_runtime(cfg, tmp_path, closure) as pinned:
        assert importlib.import_module('quant_research_signal_runtime.aer_deployed').PIN == 'original-components'
        assert pinned[f'historical_aer_prefix:{NATIVE_PREFIX_FILES[-1]}'] == closure[NATIVE_PREFIX_FILES[-1]]['sha256']
    assert importlib.import_module('quant_research_signal_runtime.aer_deployed') is current

    changed = freeze(tmp_path / 'src' / NATIVE_PREFIX_FILES[-1], 'raise RuntimeError("changed fixture ran")\n')
    with pytest.raises(EvidenceError, match='frozen AER native Base source changed'):
        with native_prefix_runtime(cfg, tmp_path, {**closure, NATIVE_PREFIX_FILES[-1]: changed}):
            pytest.fail('changed code entered preparation')
