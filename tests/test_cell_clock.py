import json
from pathlib import Path
import sys
import time

import pytest

from quant_research.continuity import cell_clock as clock


@pytest.fixture
def directory(tmp_path, monkeypatch):
    # Unit fixture only: production CellClock still requires resolved NAS UNC.
    monkeypatch.setattr(clock, "nas_output", Path)
    return tmp_path


def write_intervals(directory, rows):
    events = []
    for token, name, left, right, first_process, last_process in rows:
        for kind, at, process in (("start", left, first_process), ("end", right, last_process)):
            events.append({"schema": "cell_span_event", "event": kind, "id": token,
                           "cell_id": "fixture", "name": name, "qpc_ns": at,
                           "cpu_ns": at // 2, "pid": process, "counters": {}})
    (directory / 'spans-fixture.jsonl').write_text('\n'.join(json.dumps(row) for row in events), 'utf-8')


def test_time_partition_nested_root_wait_and_uncovered_turn(directory):
    write_intervals(directory, [('outer', 'm', 10, 80, 1, 1),
                                ('sign', 'root_m_sign', 20, 30, 2, 3),
                                ('pool', 'm.pool', 40, 60, 1, 1),
                                ('public', 'public', 90, 100, 4, 4)])
    result = clock.stage_table(directory, start_ns=0, end_ns=120, cell_id='fixture')
    times = {row['span']: row['wall_seconds'] for row in result['top_level']}
    assert times['m'] == 60e-9
    assert times['root_m_sign'] == 10e-9
    assert times['root_turn'] == 40e-9
    assert result['sum_seconds'] == result['whole_wall_seconds'] == 120e-9
    assert result['raw_span_CPU_seconds']['root_m_sign'] == [None]
    assert result['children_inclusive_seconds']['m.pool'] == 20e-9


def test_crossing_phases_stop_instead_of_inventing_attribution(directory):
    write_intervals(directory, [('one', 'm', 10, 60, 1, 1), ('two', 'n', 40, 90, 1, 1)])
    with pytest.raises(Exception, match='crossing'):
        clock.stage_table(directory, start_ns=0, end_ns=100, cell_id='fixture')


def test_open_or_duplicate_event_cannot_close_cell(directory):
    timer = clock.CellClock('fixture', directory)
    first = timer.start('prep')
    with pytest.raises(Exception, match='unclosed'):
        clock.stage_table(directory, start_ns=0, end_ns=time.perf_counter_ns(), cell_id='fixture')
    timer.end(first)
    timer.end(first)
    with pytest.raises(Exception, match='duplicate'):
        clock.stage_table(directory, start_ns=0, end_ns=time.perf_counter_ns(), cell_id='fixture')


def test_observer_keeps_original_return_failure_and_profiler(directory):
    timer = clock.CellClock('fixture', directory)

    def function(fail=False):
        if fail:
            raise LookupError('original failure')
        return {'unchanged': [1, None]}

    rule = {'path': __file__, 'function': 'function', 'span': 'public.session_materialize',
            'counter': 'session_materializations'}
    with timer.observe([rule], collect_calls=True):
        assert function() == {'unchanged': [1, None]}
        with pytest.raises(LookupError, match='original failure'):
            function(True)
    assert sys.getprofile() is None
    starts = [row for row in clock.events(directory) if row['event'] == 'start']
    assert len(starts) == 2
    assert all(row['counters']['session_materializations'] == 1 for row in starts)
    existing = lambda *args: None
    try:
        sys.setprofile(existing)
        with pytest.raises(Exception, match='existing profiler'):
            with timer.observe([]):
                pass
        assert sys.getprofile() is existing
    finally:
        sys.setprofile(None)


def test_cli_explicit_end_and_unknown_span(directory):
    from argparse import Namespace
    args = Namespace(cell='fixture', root=directory, span='root_review', start=True)
    first = clock.dispatch(args)
    args.start = False
    args.span_id = first['id']
    args.status = 'completed'
    assert clock.dispatch(args)['id'] == first['id']
    with pytest.raises(Exception, match='one unclosed'):
        clock.dispatch(args)
    with pytest.raises(Exception, match='unknown observation span'):
        clock.CellClock('fixture', directory).start('invalid')
