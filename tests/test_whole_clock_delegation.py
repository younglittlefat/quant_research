"""Integration boundaries: the new clock never changes original Gate calls."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize('phase', ['finish', 'fail'])
def test_common_clock_preserves_original_gate_protocol(tmp_path, monkeypatch, phase):
    from quant_research.continuity import cell_clock
    from quant_research.adapters import performance_gate
    path = Path(__file__).resolve().parents[1]/'tools/measure_native_fullflow.py'
    description = importlib.util.spec_from_file_location('_whole_clock_test', path)
    driver = importlib.util.module_from_spec(description)
    description.loader.exec_module(driver)
    monkeypatch.setattr(driver, 'NAS', tmp_path)
    monkeypatch.setattr(cell_clock, 'nas_output', Path)
    samples = iter([dict(utc='2026-10-21T00:00:00+00:00', qpc_ns=10_000_000_000),
                    dict(utc='2026-10-21T00:00:02+00:00', qpc_ns=12_000_000_000)])
    monkeypatch.setattr(cell_clock, 'whole_boundary', lambda: next(samples))
    uptime = iter([10., 12.])
    monkeypatch.setattr(driver, 'uptime_seconds', lambda: next(uptime))
    calls = []

    class Gate:
        def __init__(self, root):
            assert root == str(tmp_path/'gate')

        def register(self, *args, **kwargs):
            calls.append(('register', args, kwargs))
            return dict(allowed=True, pilot_only=True)

        def reserve(self, *args, **kwargs):
            calls.append(('reserve', args, kwargs))
            return dict(reservation_id='original-reservation')

        def observe(self, reservation, **kwargs):
            calls.append(('observe', reservation, kwargs))
            return dict(allowed=True, block=None, reason=None)

    monkeypatch.setattr(performance_gate, 'PerformanceGate', Gate)
    version = driver.ref(path)['sha256']
    acceptance = tmp_path/'acceptance.json'
    acceptance.write_text(json.dumps(dict(entry_version=version, stage='whole_workflow')), 'utf-8')
    request = tmp_path/'request.json'
    q = dict(schema='Root_solo_whole_workflow_request_v1', author='/root', item='fixture',
             lane='adaptive_etf_rotation', comparable_key='original-fixed-key',
             max_Python_workers=3, no_subagents=True, saved_tail_or_engineering=False,
             gate_root=str(tmp_path/'gate'), acceptance_ref=driver.ref(acceptance))
    request.write_text(json.dumps(q), 'utf-8')
    root = tmp_path/'clock'
    driver.run(SimpleNamespace(phase='begin', root=root, request=request, proof=None))
    validated = []
    monkeypatch.setattr(driver, 'validate_closure', lambda begin, proof: validated.append(proof))
    proof = tmp_path/'proof.json'
    proof.write_text('{"fixture":true}', 'utf-8')
    driver.run(SimpleNamespace(phase=phase, root=root, request=None, proof=proof))
    assert [c[0] for c in calls] == ['register', 'reserve', 'observe']
    assert calls[1][1] == (q['lane'], q['comparable_key'], 'fixture', version)
    assert calls[1][2] == dict(cell_id='fixture', pilot=True, max_inflight=1)
    observation = json.loads((root/'observation.json').read_bytes())
    assert observation['wall_seconds'] == 2
    assert observation['failure_code'] == (None if phase == 'finish' else 'original_stage_or_workflow_failure')
    assert calls[2][1] == dict(reservation_id='original-reservation')
    assert calls[2][2]['status'] == ('completed' if phase == 'finish' else 'failed')
    assert calls[2][2]['failure_code'] == observation['failure_code']
    assert bool(validated) == (phase == 'finish')
    if phase == 'finish':
        table = json.loads((root/'stage-table.json').read_bytes())
        assert table['sum_seconds'] == table['whole_wall_seconds'] == 2
        assert next(r for r in table['top_level'] if r['span'] == 'root_turn')['wall_seconds'] == 2
    else:
        assert not (root/'stage-table.json').exists()
