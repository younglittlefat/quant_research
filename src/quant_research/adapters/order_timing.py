"""Link ordinary Rust order operations and the service queue to the existing task clock."""
from contextlib import nullcontext
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import warnings

from .storage import ResearchTiming, timing_context


def task_timer(task, lane, trial=None, *, workspace=None):
    """Standalone formation/registration commands use the task already opened in this checkout."""
    if not isinstance(task, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', task):
        return None
    context = timing_context()
    if context.get('root_run_id') == task and context.get('session_path'):
        root = Path(context['session_path']).parent
    else:
        root = Path(workspace or Path.cwd()) / 'artifacts' / 'research-sessions' / task
    try:
        if not (root/'timing.jsonl').is_file() or next(root.glob('closeout-*.json'), None):
            return None
        with (root/'timing.jsonl').open(encoding='utf-8') as stream:
            first = json.loads(stream.readline())
        if (first.get('run_id'), first.get('lane')) != (task, lane):
            return None
        return ResearchTiming(root/'machine.jsonl', run_id=task, lane=lane, trial_id=trial,
                              root_run_id=task, root_lane=lane, session_path=str(root/'session.json'))
    except (OSError, ValueError):
        return None


def stage(timer, phase, **fields):
    return timer.stage(phase, **fields) if timer is not None else nullcontext()


def client_setup(timer, phase, started):
    """The launcher and selected Python client share UTC, but not a CPU clock."""
    if timer is None or not started:
        return
    try:
        start = datetime.fromisoformat(started)
        end = datetime.now(timezone.utc)
        seconds = (end-start).total_seconds()
    except (TypeError, ValueError):
        return
    if seconds >= 0:
        from uuid import uuid4
        timer._write(dict(event='finished', phase=phase, span_id=uuid4().hex, status='completed',
                          started_at=start.isoformat(), finished_at=end.isoformat(),
                          wall_seconds=seconds, cpu_seconds=None))


def link_job(timer, release, run):
    if timer is None or not re.fullmatch('[a-f0-9]{32}', run):
        return
    try:
        with (timer.path.parent/'order-jobs.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps([run, str(release), timer.context.get('trial_id')])+'\n')
    except OSError as exc:
        warnings.warn(f'Order timing link unavailable: {exc}', RuntimeWarning)


def submit_timed(release, args, client, started=None):
    from quant_research_backtest_service.protocol import plan_filename
    timer = None
    try:
        plan = json.loads((release/'plans'/plan_filename(args.trial_id, args.definition_sha256)).read_bytes())
        timer = task_timer(plan['task_id'], plan['lane'], args.trial_id)
    except (OSError, ValueError, KeyError):
        pass  # The service handles unknown and invalid submissions.
    client_setup(timer, 'order_submit_setup', started)
    with stage(timer, 'order_submit'):
        job = client(args)
        link_job(timer, release, job['run_id'])
        return job


def queue_spans(events, run, task, lane, trial):
    """Queue dwell uses transitions. Measured worker seconds exclude transition overhead."""
    phases = {'queued': 'queue_wait', 'replaying': 'order_replay',
              'verifying': 'order_audit', 'sealing': 'order_seal'}
    for before, after in zip(events, events[1:]):
        phase = phases.get(before['state'])
        if phase is None or after['state'] == 'queued':
            continue
        start, end = (datetime.fromisoformat(row['updated_at'].replace('Z', '+00:00')) for row in (before, after))
        if start.tzinfo is None or end.tzinfo is None or end < start:
            raise ValueError('Invalid order queue interval')
        yield dict(event='finished', phase=phase, run_id=task, lane=lane, trial_id=trial,
                   span_id=f"{run}-{before['sequence']}", started_at=start.isoformat(), finished_at=end.isoformat(),
                   wall_seconds=(end-start).total_seconds(), cpu_seconds=None,
                   status='failed' if after['state'].endswith('_failed') else 'completed',
                   counters={'service_run_id': run, 'worker_stage_seconds': after.get('stage_seconds')})
        for detail in after.get('archive_spans', []):
            yield dict(detail, event='finished', run_id=task, lane=lane, trial_id=trial,
                       span_id=f"{run}-{before['sequence']}-{detail['phase']}",
                       cpu_seconds=None, status='completed', counters={'service_run_id': run})


def job_event_rows(settings, run):
    from .central import CentralStore
    from quant_research_backtest_service.jobs import MySQLJobs
    jobs = MySQLJobs(CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root']),
                     settings['environment'])
    with jobs.store.connection() as con, con.cursor() as cur:
        cur.execute(f'SELECT event_no,sha256,body FROM {jobs.event_table} '
                    'WHERE environment=%s AND run_id=%s ORDER BY event_no', (jobs.environment, run))
        return cur.fetchall()


def checked_events(rows):
    from quant_research.core.experiment import canonical_hash
    for index, (number, digest, raw) in enumerate(rows):
        row = json.loads(raw)
        if row['sequence'] != number or number != index or canonical_hash(row) != digest:
            raise ValueError('Order queue timing sequence or digest differs')
        yield row


def job_logs(root, task, lane, *, refresh):
    """Refresh outstanding jobs on task inspection, and reuse completed snapshots on retry."""
    index = root/'order-jobs.jsonl'
    if not index.is_file():
        return []
    paths = []
    try:
        links = index.read_text('utf-8').splitlines()
    except OSError as exc:
        warnings.warn(f'Order timing links unavailable: {exc}', RuntimeWarning)
        return paths
    for link in dict.fromkeys(links):
        temp = partial = None
        try:
            run, release, trial = json.loads(link)
            if not re.fullmatch('[a-f0-9]{32}', run):
                raise ValueError('Invalid order run in timing log')
            done = root/f'order-{run}-complete.jsonl'
            partial = root/f'order-{run}.jsonl'
            if done.is_file():
                paths.append(str(done))
                continue
            if not refresh:
                if partial.is_file():
                    paths.append(str(partial))
                continue
            settings = json.loads((Path(release)/'installation.json').read_bytes())
            events = list(checked_events(job_event_rows(settings, run)))
            output = done if events and events[-1]['state'] == 'succeeded' else partial
            with NamedTemporaryFile(mode='w', dir=root, delete=False, encoding='utf-8') as stream:
                temp = Path(stream.name)
                for row in queue_spans(events, run, task, lane, trial):
                    stream.write(json.dumps(row)+'\n')
            os.replace(temp, output)
            paths.append(str(output))
        except Exception as exc:
            # A missing observation must not interrupt research or discard a previous snapshot.
            warnings.warn(f'Order timing incomplete: {type(exc).__name__}', RuntimeWarning)
            if partial is not None and partial.is_file():
                paths.append(str(partial))
        finally:
            if temp is not None:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
    return paths
