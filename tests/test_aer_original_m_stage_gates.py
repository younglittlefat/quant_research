"""A historical family closure must not hide a later N/PUBLIC performance STOP."""
from copy import deepcopy
import importlib.util
from pathlib import Path

import pytest

from quant_research.adapters import performance_gate
from quant_research.adapters.storage import write_json, read_json, file_hash


def reference(path):
    path = Path(path)
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def evidence(root, name, value):
    path = root / (name + '.json')
    write_json(path, value)
    return reference(path)


@pytest.fixture
def stage_case(tmp_path, monkeypatch):
    path = Path(__file__).parents[1] / 'tools/research/native-resume-20261020/execute_AER_original_one_Pool_M_Root_only.py'
    spec = importlib.util.spec_from_file_location('original_m_stage_guard_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Only this offline test fixture permits local Gate storage. Production
    # invokes the NAS-required class without any injection or fallback.
    cls = performance_gate.PerformanceGate
    monkeypatch.setattr(performance_gate, 'PerformanceGate', lambda root: cls(root, require_nas=False))
    monkeypatch.setattr('quant_research.core.nas_paths.resolved_nas_unc', lambda root: 'fixture-NAS')
    identity = {'code_identity': {'engine': 'original'}, 'runtime_identity': {'runtime': 'current'},
                'environment_identity': {'python': 'fixture'}}
    profiles = {}
    for stage, schema, key in (
        ('saved_numeric', 'AER_original2024_saved_numeric_profile_v1',
         'AER_original2024_12roles9pairs_saved_seven_books_v1'),
        ('saved_economic_PUBLIC', 'AER_original2024_saved_economic_PUBLIC_profile_v1',
         'AER_original2024_12roles9pairs_one_economic_PUBLIC_v1')):
        reader = tmp_path / (stage + '.py')
        reader.write_text('original_reader = True\n', encoding='utf-8')
        accepted = evidence(tmp_path, stage + '-acceptance', {
            'schema': 'performance_gate_acceptance_v1', 'lane': 'adaptive_etf_rotation',
            'comparable_key': key, 'stage': stage, 'entry_version': reference(reader)['sha256'],
            'max_inflight': 1, 'parallel_pilot': False, 'status': 'passed', 'correctness_passed': True})
        profiles[stage] = evidence(tmp_path, stage + '-profile', {
            **identity, 'schema': schema, 'lane': 'adaptive_etf_rotation', 'stage': stage,
            'comparable_key': key, 'Source_version': 183, 'reader_ref': reference(reader),
            'entry_version': reference(reader)['sha256'], 'max_inflight': 1,
            'parallel_pilot': False, 'baseline_ref': None, 'gate_root': str(tmp_path / 'gate'),
            'acceptance_ref': accepted})
    def check():
        return module.check_saved_stage_gates(profiles, identity, 183,
            read=lambda r: read_json(r['path']) if reference(Path(r['path'])) == r else None,
            ref=reference)
    return module, cls, identity, profiles, check


def test_registers_both_without_reserving_or_calibrating(stage_case):
    _, cls, _, profiles, check = stage_case
    assert set(check()) == set(profiles)
    for stage, profile_ref in profiles.items():
        profile = read_json(profile_ref['path'])
        decision = cls(profile['gate_root'], require_nas=False).check(
            profile['lane'], profile['comparable_key'], profile['entry_version'])
        assert decision['allowed'] and decision['pending_count'] == decision['successful_cells'] == 0
        assert decision['baseline_median_seconds'] is None


@pytest.mark.parametrize('stage', ['saved_numeric', 'saved_economic_PUBLIC'])
def test_later_stage_failure_stops_next_M_and_retains_failure_history(stage_case, tmp_path, stage):
    _, cls, _, profiles, check = stage_case
    assert check()[stage]['allowed']  # A previous family closure saw this state.
    profile = read_json(profiles[stage]['path'])
    gate = cls(profile['gate_root'], require_nas=False)
    r = gate.reserve(profile['lane'], profile['comparable_key'], 'later-cell',
        profile['entry_version'], cell_id='later-native-cell', pilot=True, max_inflight=1)
    observed = evidence(tmp_path, stage + '-actual-failure', {
        'schema': 'performance_gate_observation_v1', **r, 'stage': stage,
        'entry_version': profile['entry_version'], 'status': 'failed', 'wall_seconds': 123.5,
        'correctness_passed': False, 'observation_complete': True, 'failure_code': 'stage-failed'})
    gate.observe(r, status='failed', wall_seconds=123.5, correctness_passed=False,
                 observation_complete=True, evidence_ref=observed, failure_code='stage-failed')
    before = (gate._folder(profile['lane'], profile['comparable_key']) / 'events.jsonl').read_bytes()
    with pytest.raises(AssertionError):
        check()
    after = gate.check(profile['lane'], profile['comparable_key'], profile['entry_version'])
    assert after['failed_attempts'] == 1 and not after['allowed']
    assert after['successful_cells'] == 0 and after['baseline_median_seconds'] is None
    assert (gate._folder(profile['lane'], profile['comparable_key']) / 'events.jsonl').read_bytes() == before


@pytest.mark.parametrize('field,value', [('Source_version', 184), ('max_inflight', 2),
                                       ('runtime_identity', {}), ('environment_identity', {})])
def test_changed_stage_profile_cannot_authorize_financial_dispatch(stage_case, tmp_path, field, value):
    _, _, _, profiles, check = stage_case
    profile = deepcopy(read_json(profiles['saved_numeric']['path']))
    profile[field] = value
    profiles['saved_numeric'] = evidence(tmp_path, 'changed-profile', profile)
    with pytest.raises(AssertionError):
        check()
