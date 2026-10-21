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

from .cell_spec import nas_output, need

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
        """Observe pinned functions without replacing them or touching their code.

        Rules are explicit {path, function, span, counter?} supplied by spec.
        Events are buffered during the stage and durably appended on exit.
        This hook does not read arguments, change returns, or suppress failures.
        """
        need(sys.getprofile() is None, "existing profiler must not be replaced")
        lookup = {(os.path.normcase(os.path.abspath(r["path"])), r["function"]): r for r in rules}
        input_rules = {os.path.normcase(os.path.abspath(r['path'])): r for r in rules
                       if r.get('c_function') == 'input'}
        resolved, pending, records, calls = {}, {}, [], {}
        phases = []
        current_phase = None
        hook_ns = 0

        def hook(frame, event, arg):
            nonlocal hook_ns, current_phase
            tick = time.perf_counter_ns()
            try:
                if event in ('c_call', 'c_return', 'c_exception'):
                    if getattr(arg, '__name__', None) != 'input':
                        return
                    rule = input_rules.get(os.path.normcase(os.path.abspath(frame.f_code.co_filename)))
                    if rule is None:
                        return
                    key = ('input', id(frame))
                    if event == 'c_call':
                        row = {"event": "start", "id": uuid.uuid4().hex, "name": rule['span'],
                               "counters": {}, **_sample()}
                        pending[key] = row
                        records.append(row)
                    elif key in pending:
                        row = pending.pop(key)
                        records.append({"event": "end", "id": row['id'], "name": row['name'],
                                        "status": 'returned_or_unwound', "counters": {}, **_sample()})
                    return
                if event not in ("call", "return"):
                    return
                code = frame.f_code
                if code not in resolved:
                    key = (os.path.normcase(os.path.abspath(code.co_filename)), code.co_name)
                    resolved[code] = lookup.get(key)
                rule = resolved[code]
                if event == "call":
                    if collect_calls:
                        key = (code.co_filename, code.co_name, code.co_firstlineno)
                        calls[key] = calls.get(key, 0) + 1
                    if rule is not None:
                        if rule.get("begin_phase"):
                            current_phase = rule['begin_phase']
                            phases.append({"event": "start", "id": uuid.uuid4().hex,
                                           "name": rule["begin_phase"], "counters": {}, **_sample()})
                        row = {"event": "start", "id": uuid.uuid4().hex,
                               "name": rule["span"], "counters": {rule["counter"]: 1} if rule.get("counter") else {},
                               **_sample()}
                        if rule.get('phase_relative') and current_phase:
                            row['name'] = current_phase + '.' + rule['span'].split('.', 1)[1]
                        if rule.get("count_comparisons"):
                            body = frame.f_locals.get("body")
                            if isinstance(body, dict) and isinstance(body.get("comparisons"), list):
                                row["counters"]["materialized_comparisons"] = len(body["comparisons"])
                                row["counters"]["whole_task_materializations"] = int(len(body["comparisons"]) > 1)
                        records.append(row)
                        pending[id(frame)] = row
                elif id(frame) in pending:
                    start = pending.pop(id(frame))
                    records.append({"event": "end", "id": start["id"], "name": start["name"],
                                    "status": "returned_or_unwound", "counters": {}, **_sample()})
            finally:
                hook_ns += time.perf_counter_ns() - tick

        body_ns = time.perf_counter_ns()
        try:
            sys.setprofile(hook)
            yield
        finally:
            sys.setprofile(None)
            body_ns = time.perf_counter_ns() - body_ns
            for phase in phases:
                records.append(phase)
                records.append({"event": "end", "id": phase["id"], "name": phase["name"],
                                "status": "observation_scope_exit", "counters": {}, **_sample()})
            if records:
                self.append(records)
            metric = {"event": "observer_metrics", "hook_body_seconds": hook_ns / 1e9,
                      "profiled_interval_seconds": body_ns / 1e9,
                      "journal_write_seconds": self.write_seconds, "journal_writes": self.writes,
                      "journal_bytes": self.bytes_written, "unclosed_observed_frames": len(pending),
                      "profile_dispatch_overhead_included_in_hook_body": False,
                      "overhead_acceptance_requires_same_input_AB": True,
                      "calls": [{"path": k[0], "function": k[1], "line": k[2], "count": n}
                                for k, n in sorted(calls.items())]}
            self.append([metric])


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
