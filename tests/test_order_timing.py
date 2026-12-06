import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from quant_research.adapters import order_timing as clock
from quant_research.adapters.research_efficiency import summarize
from quant_research.continuity.session import task_logs
from quant_research.core.experiment import canonical_hash


def test_daily_order_clock_retries_readback_and_nested_wall(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path/'artifacts/research-sessions/task'
    root.mkdir(parents=True)
    utc = lambda second: f'2026-12-06T00:00:{second:02}+00:00'
    task = dict(run_id='task', lane='trend_following', timing_path=str(root/'timing.jsonl'))
    rows = [dict(task, event='task_started', at=utc(0)), dict(task, event='task_finished', at=utc(30))]
    (root/'timing.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
    assert clock.task_timer('../task', task['lane']) is None
    assert clock.task_timer('task', 'other') is None
    timer = clock.task_timer('task', task['lane'], 't')
    run = 'a'*32
    for _ in range(2):
        clock.link_job(timer, tmp_path, run)
    (tmp_path/'installation.json').write_text('{}')
    events = [dict(sequence=n, state=state, updated_at=utc(at), stage_seconds=seconds)
              for n, (state, at, seconds) in enumerate([
                  ('queued', 1, None), ('replaying', 3, None), ('replay_failed', 5, 1.8),
                  ('queued', 7, None), ('replaying', 8, None), ('verifying', 12, 3.9),
                  ('sealing', 16, 3.8), ('succeeded', 21, 4.7)])]
    events[-1]['archive_spans'] = [dict(phase='order_archive_readback', started_at=utc(17),
                                         finished_at=utc(20), wall_seconds=3)]
    read = []
    def query(settings, key):
        read.append(key)
        return [(e['sequence'], canonical_hash(e), json.dumps(e)) for e in
                (events[:3] if len(read) == 1 else events)]
    monkeypatch.setattr(clock, 'job_event_rows', query)
    path = root/'session.json'
    task_logs(task, path)
    assert not read
    first = summarize(task_logs(task, path, refresh_orders=True))['overview'][0]['wall_breakdown']
    assert first['failed_or_rework_overlap_seconds'] == 2
    for _ in range(2):
        final = summarize(task_logs(task, path, refresh_orders=True))['overview'][0]['wall_breakdown']
        assert final['by_category_seconds'] == {'unclassified': 12, 'queue_wait': 3, 'machine': 15}
        assert final['workflow_step_seconds']['audit_and_archive'] == 9
        assert final['exclusive_machine_stages']['order_archive_readback'] == 3
        assert final['workflow_step_seconds']['formation'] is None
        assert sum(v or 0 for v in final['workflow_step_seconds'].values()) == 30
    assert read == [run, run]


def test_failed_instrumented_action_preserves_error_and_cpu_scope(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    root = tmp_path/'artifacts/research-sessions/task'
    root.mkdir(parents=True)
    (root/'timing.jsonl').write_text('{"run_id":"task","lane":"fire"}\n')
    with pytest.raises(ValueError, match='bad order'):
        with clock.stage(clock.task_timer('task', 'fire'), 'order_form'):
            raise ValueError('bad order')
    last = json.loads((root/'machine.jsonl').read_text().splitlines()[-1])
    assert last['status'] == 'failed' and last['wall_seconds'] >= 0
    assert last['cpu_scope'] == 'this process'


def test_live_task_counts_search_and_launcher_without_inventing_child_cpu(tmp_path, monkeypatch):
    from quant_research.adapters import storage_cli
    from quant_research.adapters.storage import ResearchTiming
    root = tmp_path/'artifacts/research-sessions/task'
    monkeypatch.chdir(tmp_path)
    timer = ResearchTiming(root/'timing.jsonl', run_id='task', lane='fire')
    now = datetime.now(timezone.utc)
    timer.start_task(started_at=(now-timedelta(seconds=10)).isoformat())
    args = SimpleNamespace(action='search', lane='fire', clock_task='task')
    monkeypatch.setattr(storage_cli, 'CentralStore', object)
    monkeypatch.setattr(storage_cli, '_search', lambda args, store: 'matches')
    assert storage_cli.dispatch(args) == 'matches'
    timer = clock.task_timer('task', 'fire')
    clock.client_setup(timer, 'order_register_setup', (now-timedelta(seconds=3)).isoformat())
    rows = [json.loads(line) for line in timer.path.read_text().splitlines()]
    assert rows[-1]['wall_seconds'] >= 3 and rows[-1]['cpu_seconds'] is None
    logs = [root/'timing.jsonl', timer.path]
    assert summarize(logs)['overview'][0]['task_wall_seconds'] is None
    preview = summarize(logs, as_of=datetime.now(timezone.utc).timestamp())['overview'][0]
    assert preview['task_wall_seconds'] is None
    assert preview['wall_breakdown']['exclusive_machine_stages']['order_register_setup'] > 0
