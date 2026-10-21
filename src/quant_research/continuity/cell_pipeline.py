"""One durable wrapper around frozen model stages, with explicit saved resume.

Legacy stages retain their Root CP/input/signature and original Gate checks.
This wrapper cannot turn an incomplete stage into success or replay it itself.
"""
from argparse import Namespace
from datetime import datetime, timezone
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
import importlib.util
import json
import os
import sys
import time

from ..adapters.storage import file_hash, read_json, write_json
from .cell_spec import load_spec, nas_output, need, pinned


def reference(path):
    p = Path(path).resolve()
    return {'path': str(p), 'sha256': file_hash(p), 'bytes': p.stat().st_size}


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def run_cells(spec_ref, root, *, resume=False):
    tick = time.perf_counter()
    root = nas_output(root)
    clock = root / 'begin.json'
    if resume:
        begin = read_json(clock)
        need(begin['spec_ref'] == spec_ref, 'resume spec changed; preserve the original run')
    else:
        need(not root.exists(), 'exclusive new batch required; use explicit resume')
        root.mkdir(parents=True)
        write_json(clock, {'spec_ref': spec_ref, 'started_UTC': utc_now(),
                           'Root_owner_PID': os.getpid(), 'human_seconds': None})
    status, completed = 'failed', []
    try:
        spec = load_spec(spec_ref)
        for cell in spec['cells']:
            cell_root = root / cell['cell_id']
            cell_root.mkdir(exist_ok=True)
            for stage in cell['stages']:
                marker = cell_root / (stage['name'] + '.json')
                if marker.exists():
                    old = read_json(marker)
                    need(resume and old['spec_ref'] == spec_ref and old['stage'] == stage,
                         'stage already exists or resume contract differs')
                    pinned(old['result_ref'])
                    completed.append(old)
                    continue
                result_ref = stage.get('saved_result_ref')
                started = time.perf_counter()
                if result_ref is None:
                    started_marker = cell_root / (stage['name'] + '.started.json')
                    need(not started_marker.exists(),
                         'started stage has no accepted completion; STOP without replay: ' + stage['name'])
                    path = pinned(stage['entrypoint_ref'])
                    pinned(stage['request_ref'])
                    write_json(started_marker, {'spec_ref': spec_ref, 'stage': stage,
                                               'Root_owner_PID': os.getpid(), 'started_UTC': utc_now(),
                                               'automatic_retry': False})
                    name = '_frozen_cell_' + stage['entrypoint_ref']['sha256'][:16]
                    module_spec = importlib.util.spec_from_file_location(name, path)
                    module = importlib.util.module_from_spec(module_spec)
                    with (cell_root / (stage['name'] + '.stdout.log')).open('x', encoding='utf-8') as stdout, \
                         (cell_root / (stage['name'] + '.stderr.log')).open('x', encoding='utf-8') as stderr, \
                         redirect_stdout(stdout), redirect_stderr(stderr):
                        previous = sys.modules.get(name)
                        old_path = list(sys.path)
                        try:
                            sys.modules[name] = module
                            sys.path[:0] = [str(path.parent), *stage.get('python_paths', [])]
                            module_spec.loader.exec_module(module)
                            request = stage['request_ref']
                            pinned(request)
                            argument = request if stage['call_style'] == 'reference' else Namespace(**read_json(request['path']))
                            getattr(module, stage.get('function', 'main'))(argument)
                        finally:
                            sys.path[:] = old_path
                            if previous is None:
                                sys.modules.pop(name, None)
                            else:
                                sys.modules[name] = previous
                    result_ref = reference(stage['result_path'])
                result = read_json(pinned(result_ref))
                need(result.get('status') == stage['accepted_status'], 'stage incomplete: ' + stage['name'])
                record = {'cell_id': cell['cell_id'], 'stage': stage, 'spec_ref': spec_ref,
                          'result_ref': result_ref, 'status': 'passed', 'wall_seconds': time.perf_counter() - started,
                          'observed_UTC': utc_now(), 'restored_saved_result': 'saved_result_ref' in stage}
                write_json(marker, record)
                completed.append(record)
        status = 'completed'
        return {'status': status, 'stage_records': completed, 'research_coverage_credit': False,
                'note': 'Original PUBLIC/final closure remains authoritative, not this wrapper.'}
    finally:
        # Attempts are append-only; resume never overwrites the initial clock.
        path = root / ('attempt-' + str(time.time_ns()) + '.clock.json')
        write_json(path, {'status': status, 'wall_seconds': time.perf_counter() - tick,
                          'finished_UTC': utc_now(), 'Root_owner_PID': os.getpid(),
                          'completed_stages': len(completed), 'automatic_retry': False,
                          'human_seconds': None, 'includes_stage_waits_and_failures': True})
