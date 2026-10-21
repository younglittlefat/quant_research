"""Append-only, NAS-resident observations; never decides a financial Gate.

All intervals use the host monotonic clock (also across processes). CPU is
process CPU only; a Root interval closed in another process has unknown CPU.
Historical begin/observation files are inputs, never edited here.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys
import time
import uuid


def need(ok, message):
    if not ok:
        raise ValueError('cell_clock: ' + message)


def nas_output(root):
    # Clock CLI must not import the financial stack merely to append an event.
    from ..core.nas_paths import resolved_nas_unc
    root = Path(root)
    need(resolved_nas_unc(root) is not None, 'clock must reside on NAS; no local fallback')
    return root

TOP_LEVEL = ("prep", "root_m_sign", "m", "n", "root_review", "public",
             "final_closure", "bookkeeping")
_active = ContextVar("cell_clock", default=None)
_process_token = uuid.uuid4().hex


def _sample():
    return {"qpc_ns": time.perf_counter_ns(), "cpu_ns": time.process_time_ns(),
            "pid": os.getpid(), "process_token": _process_token,
            "utc": datetime.now(timezone.utc).isoformat(timespec="microseconds")}


class CellClock:
    def __init__(self, cell_id, root):
        self.cell_id = cell_id
        self.root = nas_output(root)
        need(self.root.is_dir(), "existing NAS whole-cell clock directory required")
        self.write_seconds = 0.0
        self.writes = 0
        self.bytes_written = 0

    def append(self, records):
        """One exclusive journal per write; a killed writer cannot corrupt others."""
        tick = time.perf_counter()
        path = self.root / ("spans-" + str(os.getpid()) + "-" + uuid.uuid4().hex + ".jsonl")
        raw = "".join(json.dumps({"schema": "cell_span_event", "cell_id": self.cell_id, **row},
                                 ensure_ascii=False, allow_nan=False) + "\n" for row in records).encode("utf-8")
        with path.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        elapsed = time.perf_counter() - tick
        self.write_seconds += elapsed
        self.writes += 1
        self.bytes_written += len(raw)
        return {"path": str(path), "write_seconds": elapsed, "bytes": len(raw)}

    def start(self, name, **counters):
        need(name.split(".")[0] in TOP_LEVEL, "unknown observation span")
        event = {"event": "start", "id": uuid.uuid4().hex, "name": name,
                 "counters": counters, **_sample()}
        self.append([event])
        return event

    def end(self, start, *, status="completed", **counters):
        need(start["event"] == "start", "start token required")
        end = {"event": "end", "id": start["id"], "name": start["name"],
               "status": status, "counters": counters, **_sample()}
        self.append([end])
        return end

    @contextmanager
    def span(self, name, **counters):
        start = self.start(name, **counters)
        status = "failed"
        try:
            yield start
            status = "completed"
        finally:
            self.end(start, status=status)

    @contextmanager
    def observe(self, rules, *, collect_calls=False):
        """Trace only selected Python call/return boundaries, with no line events.

        Unselected calls return immediately; native C calls are not profiled.
        The only wrapped builtin is input, to time the unchanged Root wait.
        All original arguments, return values, exceptions and code objects stay
        intact. Dispatch overhead is measured by same-input engineering A/B.
        """
        import builtins
        need(sys.getprofile() is None and sys.gettrace() is None,
             'existing profiler or tracer must not be replaced')
        lookup = {(os.path.normcase(os.path.abspath(r['path'])), r['function']): r
                  for r in rules if not r.get('c_function')}
        input_rules = {os.path.normcase(os.path.abspath(r['path'])): r
                       for r in rules if r.get('c_function') == 'input'}
        resolved, code_references, pending, records, calls = {}, {}, {}, [], {}
        phases = []
        current_phase = None
        hook_ns = 0
        missing = object()
        original_input = builtins.input

        def end_record(first):
            return {'event': 'end', 'id': first['id'], 'name': first['name'],
                    'status': 'returned_or_unwound', 'counters': {}, **_sample()}

        def returned(frame, event, arg):
            nonlocal hook_ns
            if event == 'return':
                tick = time.perf_counter_ns()
                first = pending.pop(id(frame), None)
                if first is not None:
                    records.append(end_record(first))
                hook_ns += time.perf_counter_ns()-tick
            return returned

        def entered(frame, event, arg):
            nonlocal current_phase, hook_ns
            if event != 'call':
                return None
            code = frame.f_code
            key = id(code)
            if collect_calls:
                calls[key] = calls.get(key, 0) + 1
            rule = resolved.get(key, missing)
            if rule is missing:
                rule = lookup.get((os.path.normcase(os.path.abspath(code.co_filename)), code.co_name))
                # Keep a reference so a dynamically compiled code object's id
                # cannot be reused while this observation is active.
                code_references[key] = code
                resolved[key] = rule
            if rule is None:
                return None
            tick = time.perf_counter_ns()
            if rule.get('begin_phase'):
                current_phase = rule['begin_phase']
                phases.append({'event': 'start', 'id': uuid.uuid4().hex,
                               'name': current_phase, 'counters': {}, **_sample()})
            name = rule['span']
            if rule.get('phase_relative') and current_phase:
                name = current_phase + '.' + name.split('.', 1)[1]
            first = {'event': 'start', 'id': uuid.uuid4().hex, 'name': name,
                     'counters': {rule['counter']: 1} if rule.get('counter') else {}, **_sample()}
            if rule.get('count_comparisons'):
                body = frame.f_locals.get('body')
                if isinstance(body, dict) and isinstance(body.get('comparisons'), list):
                    first['counters'].update(materialized_comparisons=len(body['comparisons']),
                                             whole_task_materializations=int(len(body['comparisons']) > 1))
            records.append(first)
            pending[id(frame)] = first
            frame.f_trace_lines = False
            frame.f_trace_opcodes = False
            hook_ns += time.perf_counter_ns()-tick
            return returned

        def observed_input(*args, **kwargs):
            caller = sys._getframe(1)
            rule = input_rules.get(os.path.normcase(os.path.abspath(caller.f_code.co_filename)))
            if rule is None:
                return original_input(*args, **kwargs)
            first = {'event': 'start', 'id': uuid.uuid4().hex, 'name': rule['span'],
                     'counters': {}, **_sample()}
            records.append(first)
            try:
                return original_input(*args, **kwargs)
            finally:
                records.append(end_record(first))

        body_ns = time.perf_counter_ns()
        try:
            if input_rules:
                builtins.input = observed_input
            sys.settrace(entered)
            yield
        finally:
            sys.settrace(None)
            builtins.input = original_input
            body_ns = time.perf_counter_ns()-body_ns
            for phase in phases:
                records.extend([phase, end_record(phase)])
            if records:
                self.append(records)
            self.append([{'event': 'observer_metrics', 'implementation': 'selected_call_return_trace',
                          'selected_hook_body_seconds': hook_ns/1e9,
                          'observed_interval_seconds': body_ns/1e9,
                          'journal_write_seconds': self.write_seconds, 'journal_writes': self.writes,
                          'journal_bytes': self.bytes_written, 'unclosed_observed_frames': len(pending),
                          'trace_dispatch_overhead_included_in_hook_body': False,
                          'overhead_acceptance_requires_same_input_AB': True,
                          'calls': [{'path': code.co_filename, 'function': code.co_name,
                                     'line': code.co_firstlineno, 'count': count}
                                    for code, count in sorted(((code_references[k], v) for k, v in calls.items()), key=lambda row:
                                        (row[0].co_filename, row[0].co_name, row[0].co_firstlineno))]}])


@contextmanager
def use_clock(clock):
    token = _active.set(clock)
    try:
        yield clock
    finally:
        _active.reset(token)


@contextmanager
def span(cell_id, name, **counters):
    clock = _active.get()
    need(clock is not None and clock.cell_id == cell_id, "explicit active cell clock required")
    with clock.span(name, **counters) as token:
        yield token


def events(root):
    rows = []
    for path in sorted(nas_output(root).glob("spans-*.jsonl")):
        for line in path.read_text("utf-8").splitlines():
            row = json.loads(line)
            need(row["schema"] == "cell_span_event", "invalid span journal")
            rows.append(row)
    return rows


def stage_table(root, *, start_ns, end_ns, cell_id):
    """Allocate each monotonic interval once, including nested Root pauses.

    Top-level spans may contain a more specific top-level span (Root signing
    inside a waiting owner). The inner interval owns that time. Same-category
    overlap is a union, never double counted. Child times remain inclusive.
    """
    need(type(start_ns) is int and type(end_ns) is int and end_ns > start_ns, "invalid whole interval")
    starts, ends = {}, {}
    metrics = []
    for row in events(root):
        need(row["cell_id"] == cell_id, "mixed-cell timing directory")
        if row["event"] == "observer_metrics":
            metrics.append(row)
            continue
        target = starts if row["event"] == "start" else ends
        need(row["id"] not in target, "duplicate timing event")
        target[row["id"]] = row
    need(starts.keys() == ends.keys(), "unclosed span; preserve original and close explicitly")
    intervals, children, counts, cpu = [], {}, {}, {}
    for token, first in starts.items():
        last = ends[token]
        need(first["name"] == last["name"] and last["qpc_ns"] >= first["qpc_ns"], "invalid span pair")
        name = first["name"]
        need(name.split(".")[0] in TOP_LEVEL, "unknown recorded span")
        left, right = max(start_ns, first["qpc_ns"]), min(end_ns, last["qpc_ns"])
        if right <= left:
            continue
        if name in TOP_LEVEL:
            intervals.append((left, right, name))
        else:
            children[name] = children.get(name, 0.0) + (right - left) / 1e9
        for key, value in first.get("counters", {}).items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                counts[key] = counts.get(key, 0) + value
        elapsed_cpu = ((last["cpu_ns"] - first["cpu_ns"]) / 1e9
                       if first["pid"] == last["pid"] and first.get("process_token") == last.get("process_token") else None)
        cpu.setdefault(name, []).append(elapsed_cpu)
    allocated = dict.fromkeys((*TOP_LEVEL, "root_turn"), 0)
    marks = sorted({start_ns, end_ns, *(p for a, b, _ in intervals for p in (a, b))})
    for left, right in zip(marks, marks[1:]):
        active = [(a, -b, name) for a, b, name in intervals if a <= left and right <= b]
        if active:
            # Distinct crossing top spans are an instrumentation error.
            for a, b, name in intervals:
                for c, d, other in intervals:
                    need(name == other or not (a < c < b < d), "crossing top-level spans")
            name = max(active)[2]
        else:
            name = "root_turn"
        allocated[name] += right - left
    wall = (end_ns - start_ns) / 1e9
    rows = [{"span": name, "wall_seconds": ns / 1e9,
             "CPU_seconds": None, "CPU_scope": "use raw per-process intervals; overlapping CPU is not additive"}
            for name, ns in allocated.items()]
    return {"schema": "cell_stage_table", "cell_id": cell_id, "whole_wall_seconds": wall,
            "top_level": rows, "sum_seconds": sum(allocated.values()) / 1e9,
            "absolute_error_seconds": abs(sum(allocated.values()) / 1e9 - wall),
            "children_inclusive_seconds": children, "counters": counts,
            "raw_span_CPU_seconds": cpu, "observer_metrics": metrics,
            "root_turn_is_uncovered_monotonic_time": True,
            "historical_whole_clock_or_gate_modified": False}


def configure(parser):
    parser.add_argument("--cell", required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--span", required=True)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--start", action="store_true")
    choice.add_argument("--end", action="store_true")
    parser.add_argument("--span-id")
    parser.add_argument("--status", default="completed")


def dispatch(args):
    clock = CellClock(args.cell, args.root)
    if args.start:
        return clock.start(args.span)
    all_events = events(args.root)
    ended = {r["id"] for r in all_events if r["event"] == "end"}
    matching = [r for r in all_events if r["event"] == "start" and r["id"] not in ended
                and r["name"] == args.span and r["cell_id"] == args.cell
                and (args.span_id is None or r["id"] == args.span_id)]
    need(len(matching) == 1, "one unclosed matching span required; pass --span-id")
    return clock.end(matching[0], status=args.status)
