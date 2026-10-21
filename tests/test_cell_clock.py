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
    import importlib.util
    fixture = directory/'observe_fixture.py'
    fixture.write_text("O = 'before'\ndef function(fail=False):\n"
                       "    if fail: raise LookupError('original failure')\n"
                       "    return {'unchanged': [1, None], 'O': O}\n", 'utf-8')
    module_spec = importlib.util.spec_from_file_location('clock_boundary_fixture', fixture)
    module = importlib.util.module_from_spec(module_spec)
    rule = {'path': str(fixture), 'function': 'function', 'span': 'public.session_materialize',
            'counter': 'session_materializations'}
    with timer.observe([rule], collect_calls=True):
        module_spec.loader.exec_module(module)
        assert module.function.__globals__ is vars(module)
        module.O = 'after'
        assert module.function() == {'unchanged': [1, None], 'O': 'after'}
        with pytest.raises(LookupError, match='original failure'):
            module.function(True)
    assert sys.getprofile() is None
    starts = [row for row in clock.events(directory) if row['event'] == 'start']
    assert len(starts) == 2
    assert all(row['counters']['session_materializations'] == 1 for row in starts)
    assert not hasattr(module.function, '__wrapped__')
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


def test_observed_factory_and_method_keep_globals_descriptors_and_restore(directory):
    import importlib.util
    fixture = directory/'factory_fixture.py'
    fixture.write_text("O = 7\ndef numeric(value): return value + O\n"
                       "def factory(): return numeric\n"
                       "class Reader:\n"
                       "    def read(self, value): return value + O\n"
                       "    @staticmethod\n"
                       "    def static(value): return value + O\n", 'utf-8')
    description = importlib.util.spec_from_file_location('clock_factory_fixture', fixture)
    module = importlib.util.module_from_spec(description)
    timer = clock.CellClock('fixture', directory)
    rules = [{'path': str(fixture), 'function': 'factory', 'span': 'n.factory',
              'returned_function': {'path': str(fixture), 'function': 'numeric', 'span': 'n.numeric'}},
             {'path': str(fixture), 'function': 'read', 'span': 'n.readback'},
             {'path': str(fixture), 'function': 'static', 'span': 'n.readback'}]
    with timer.observe(rules):
        description.loader.exec_module(module)
        numeric = module.factory()
        assert numeric.__globals__ is module.Reader.read.__globals__ is vars(module)
        assert numeric(2) == module.Reader().read(2) == module.Reader.static(2) == 9
        assert sys.getprofile() is None and sys.gettrace() is None
    assert not hasattr(module.factory, '__wrapped__')
    assert not hasattr(module.Reader.read, '__wrapped__')
    starts = [row for row in clock.events(directory) if row['event'] == 'start']
    assert sorted(row['name'] for row in starts) == ['n.factory', 'n.numeric', 'n.readback', 'n.readback']
