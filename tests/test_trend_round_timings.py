"""Boundaries of the read-only trend service timing entry point."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


MODULE = Path(__file__).resolve().parents[1] / 'ops' / 'backtest_service' / 'trend_round_timings.py'
spec = importlib.util.spec_from_file_location('trend_round_timings', MODULE)
timings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timings)


def event(sequence, state, second):
    return {'sequence': sequence, 'state': state,
            'updated_at': f'2026-12-02T00:00:{second:02d}+00:00'}


def test_retry_queues_are_separate_and_resume_can_start_at_verification():
    events = [event(0, 'queued', 0), event(1, 'replaying', 2),
              event(2, 'replay_failed', 8), event(3, 'queued', 10),
              event(4, 'verifying', 15), event(5, 'sealing', 20)]
    waits = timings.queue_intervals(events)
    assert [(row['start_state'], row['seconds']) for row in waits] == [('replaying', 2), ('verifying', 5)]
    missing = timings.queue_intervals([event(0, 'queued', 0), event(1, 'queued', 10),
                                       event(2, 'sealing', 12)])
    assert missing[0]['seconds'] is None and missing[1]['seconds'] == 2


def test_role_work_adds_substages_across_cohorts_and_leaves_old_diagnostics_unknown():
    stage = {'replay_diagnostic': {'account_work_by_role': {'trend58': {'accounts': 3, 'replayed_accounts': 0,
                 'reused_reference_accounts': 3, 'replay_wall_seconds': 0., 'reference_lookup_copy_wall_seconds': .25}},
                 'account_loop_residual_wall_seconds': .5}}
    group = 'replay_diagnostic'
    combined = timings.diagnostic_role_totals([stage, stage], group)
    assert combined['trend58'] == {'accounts': 6, 'replayed_accounts': 0, 'reused_reference_accounts': 6,
                                  'replay_wall_seconds': 0., 'reference_lookup_copy_wall_seconds': .5}
    assert timings.diagnostic_total([stage, stage], group, 'account_loop_residual_wall_seconds') == 1.
    legacy = {group: {'account_loop_wall_seconds': 10.}}
    assert timings.diagnostic_role_totals([stage, legacy], group) is None
    assert timings.diagnostic_total([stage, legacy], group, 'account_loop_residual_wall_seconds') is None


def test_optimized_python_still_rejects_wrong_frozen_sha(tmp_path):
    source = tmp_path/'frozen.json'
    source.write_bytes(b'original')
    code = ("import importlib.util; s=importlib.util.spec_from_file_location('t',r'"+str(MODULE)+"'); "
            "m=importlib.util.module_from_spec(s); s.loader.exec_module(m); "
            "m.read_ref({'path':r'"+str(source)+"','bytes':8,'sha256':'0'*64})")
    result = subprocess.run([sys.executable, '-O', '-B', '-c', code], capture_output=True, text=True)
    assert result.returncode != 0 and 'trend_timing_frozen_reference_changed' in result.stderr


def test_main_publishes_complete_bytes_once_and_refuses_different_bytes(tmp_path, monkeypatch):
    round_dir = tmp_path/'round'; round_dir.mkdir()
    output = tmp_path/'derived'/'timings.json'
    monkeypatch.setattr(timings, 'build_report', lambda *_: {'totals': {'value': 1}})
    args = ['--round-dir', str(round_dir), '--output', str(output)]
    assert timings.main(args) == 0
    original = output.read_bytes()
    assert json.loads(original)['totals']['value'] == 1
    assert timings.main(args) == 0 and output.read_bytes() == original
    monkeypatch.setattr(timings, 'build_report', lambda *_: {'totals': {'value': 2}})
    with pytest.raises(FileExistsError):
        timings.main(args)
    assert output.read_bytes() == original
    assert not list(output.parent.glob('.*.tmp'))


def test_client_wall_is_unknown_until_measured(tmp_path):
    wall = tmp_path / 'collect-wall.json'
    assert timings.optional_wall(wall) is None
    for value in (0, 12.25):
        wall.write_text(json.dumps({'wall_seconds': value}))
        assert timings.optional_wall(wall) == value
    wall.write_text(json.dumps({'wall_seconds': -1}))
    with pytest.raises(ValueError, match='trend_timing_invalid_client_wall'):
        timings.optional_wall(wall)


@pytest.mark.parametrize('stage', ['freeze', 'publish'])
def test_client_attempts_include_failure_and_elapsed_gap_once(tmp_path, stage):
    def receipt(start, end, code):
        return {'started_at': event(0, '', start)['updated_at'],
                'ended_at': event(0, '', end)['updated_at'],
                'wall_seconds': end-start, 'returncode': code}

    first, retry = receipt(1, 4, 1), receipt(8, 15, 0)
    (tmp_path/f'{stage}-wall.json').write_text(json.dumps(first))
    assert timings.client_attempt_walls(tmp_path, stage) == {f'{stage}_entry': first}
    path = tmp_path/f'{stage}-retry1-wall.json'
    path.write_text(json.dumps(retry))
    # The separate human-readable aggregate must not be counted as another run.
    (tmp_path/f'{stage}-all-attempts-wall.json').write_text('{}')
    assert timings.client_attempt_walls(tmp_path, stage)[f'{stage}_attempts'] == {
        'entries': [first, retry], 'failed_attempts': 1, 'active_machine_wall_seconds': 10,
        'elapsed_start_first_to_finish_last': 14}
    path.write_text(json.dumps(receipt(3, 10, 0)))
    with pytest.raises(ValueError, match='overlapping_client_attempts'):
        timings.client_attempt_walls(tmp_path, stage)


def test_task_id_resolves_unique_round_and_checks_transport_identity(tmp_path, monkeypatch):
    task_id = 'research-' + '1' * 32
    task = tmp_path / 'quant_research' / 'research' / task_id
    round_dir = task / 'round75'
    round_dir.mkdir(parents=True)
    (round_dir / 'service-transport-v1.json').touch()
    monkeypatch.setattr(timings, 'CentralStore', lambda: SimpleNamespace(archive_root=tmp_path))
    checked = []
    def report(root, installation):
        checked.append(root)
        return {'task_id': task_id, 'totals': {}}
    monkeypatch.setattr(timings, 'build_report', report)
    output = tmp_path / 'timings.json'
    assert timings.main(['--task-id', task_id, '--output', str(output)]) == 0
    assert checked == [round_dir]
    assert json.loads(output.read_bytes())['task_id'] == task_id

    with pytest.raises(Exception, match='trend_timing_output_inside_frozen_round'):
        timings.main(['--task-id', task_id, '--output', str(task / 'derived.json')])
    monkeypatch.setattr(timings, 'build_report', lambda *_: {'task_id': 'other', 'totals': {}})
    with pytest.raises(Exception, match='trend_timing_frozen_task_differs'):
        timings.main(['--task-id', task_id, '--output', str(output)])
