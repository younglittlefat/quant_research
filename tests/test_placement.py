"""EP-1 process placement: performance cores, no EcoQoS, recorded and never fatal."""
import os
import subprocess
import sys
import json

import pytest

SCRIPT = ("import json,os,sys; sys.path.insert(0, sys.argv[1]); from quant_research.adapters import placement; "
          "a=placement.apply(); b=placement.apply(); print(json.dumps([a, b]))")


def _run(env=None):
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
    out = subprocess.check_output([sys.executable, '-B', '-c', SCRIPT, src], env={**os.environ, **(env or {})}, text=True)
    return json.loads(out)


def test_placement_is_recorded_and_idempotent_per_process():
    first, second = _run()
    assert first == second and first['schema'] == 'execution_placement_v1'
    assert first['status'] in {'applied', 'homogeneous', 'unsupported', 'failed'}
    if sys.platform == 'win32' and first['status'] == 'applied':
        assert first['cpus'] and int(first['affinity_mask'], 16) == sum(1 << cpu for cpu in first['cpus'])
        assert len(first['efficiency_classes']) > 1 and first['eco_qos_disabled'] is True


def test_placement_can_be_disabled_explicitly():
    first, _ = _run({'QR_PLACEMENT': 'off'})
    assert first['status'] == 'disabled' and 'affinity_mask' not in first


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows CPU sets')
def test_placement_failure_is_recorded_not_raised(monkeypatch):
    from quant_research.adapters import placement
    monkeypatch.setattr(placement, '_STATE', {})
    monkeypatch.setattr(placement, '_cpu_sets', lambda: (_ for _ in ()).throw(OSError(0, 'no cpu sets')))
    record = placement.apply()
    assert record['status'] == 'failed' and 'no cpu sets' in record['error']
