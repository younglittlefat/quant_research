"""Local/NAS dispatch brake; never starts work or grants research authority.

The dispatcher registers an accepted execution profile, atomically reserves a
cell before dispatch, and closes that reservation from a saved observation.
Compute and research-closure observations need distinct stage/key groups.
Pilot collection is serial unless its immutable acceptance explicitly permits
parallel calibration within the registered concurrency cap.
The append-only journal is checked against an atomic small-state snapshot.
An interrupted write or orphan lock fails closed; it is not auto-repaired.
"""
from contextlib import contextmanager
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median
import os
import uuid

from .storage import write_json
from ..core.experiment import canonical_hash
from ..core.nas_paths import resolved_nas_unc


class PerformanceGateError(RuntimeError):
    """Missing, inconsistent or concurrently owned gate evidence."""


class DispatchBlocked(PerformanceGateError):
    """A reservation was refused; already running work must not be killed."""


def _require(value, reason):
    if not value:
        raise PerformanceGateError(reason)


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _seconds(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def _version(value):
    _require(isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value),
             'entry_version must be the complete lower-case execution-profile SHA256')


def _evidence(ref):
    _require(isinstance(ref, dict) and set(ref) == {'path', 'sha256', 'bytes'},
             'evidence needs strict path/sha256/bytes')
    _require(_text(ref['path']) and Path(ref['path']).is_absolute(), 'evidence path must be absolute')
    _version(ref['sha256'])
    _require(type(ref['bytes']) is int and ref['bytes'] > 0, 'evidence bytes must be positive')
    try:
        raw = Path(ref['path']).read_bytes()
        _require(len(raw) == ref['bytes'] and hashlib.sha256(raw).hexdigest() == ref['sha256'],
                 'evidence bytes changed')
        value = json.loads(raw)
    except (OSError, ValueError, UnicodeError) as exc:
        raise PerformanceGateError('evidence missing or invalid') from exc
    _require(isinstance(value, dict), 'evidence must be a JSON object')
    return value


class PerformanceGate:
    """One immutable baseline per explicit lane/stage/comparability group.

    All methods take a file lock. reserve() combines checking and occupancy in
    that transaction; check() alone is not a dispatch permit. A reservation is
    a dict with lane/comparable_key/task_id/cell_id/token, not a financial token.
    wall_seconds is the complete duration of the declared stage, including its
    waiting, not a sum of overlapping child phases. Unknown remains None.
    """

    def __init__(self, root, *, require_nas=True):
        self.root = resolved_nas_unc(root) if require_nas else Path(root).resolve()
        _require(self.root is not None, 'gate root must be NAS UNC; no local fallback')
        self.root.mkdir(parents=True, exist_ok=True)

    def _folder(self, lane, comparable_key):
        _require(_text(lane) and _text(comparable_key), 'explicit lane and comparable_key required')
        return self.root / canonical_hash([lane, comparable_key])

    @contextmanager
    def _locked(self, lane, comparable_key, *, create=False):
        folder = self._folder(lane, comparable_key)
        if create:
            folder.mkdir(parents=True, exist_ok=True)
        lock = folder / 'dispatch.lock'
        try:
            stream = lock.open('x', encoding='utf-8')
        except FileExistsError as exc:
            raise DispatchBlocked('gate is busy or has an orphan lock; no automatic unlock') from exc
        except FileNotFoundError as exc:
            raise DispatchBlocked('execution group is not registered') from exc
        try:
            with stream:
                stream.write(json.dumps({'pid': os.getpid(), 'at': datetime.now(timezone.utc).isoformat()}))
                stream.flush()
                yield folder
        finally:
            lock.unlink()

    def _load(self, folder, *, allow_empty=False):
        path, journal, index = folder / 'state.json', folder / 'events.jsonl', folder / 'completed.jsonl'
        try:
            try:
                snapshot = json.loads(path.read_bytes())
            except FileNotFoundError:
                if allow_empty and not journal.exists() and not index.exists():
                    return None
                raise
            state = snapshot['state']
            _require(state['schema'] == 'performance_gate_state_v2', 'unsupported gate format; no automatic migration')
            raw, completed = journal.read_bytes(), index.read_bytes()
            # Full fresh byte hashes cover every historical record, not only
            # the head. This removes repeated JSON/canonical decoding of the
            # long journal without weakening detection of any changed byte.
            _require(hashlib.sha256(raw).hexdigest() == snapshot['journal_sha256'] and
                     hashlib.sha256(completed).hexdigest() == snapshot['index_sha256'], 'gate historical bytes changed')
            _require(raw.endswith(b'\n'), 'gate journal incomplete')
            last = json.loads(raw.rsplit(b'\n', 2)[-2])
            head = last.pop('sha256')
            _require(last['sequence'] == snapshot['sequence'] and head == snapshot['head'] and
                     canonical_hash(last) == head and last['index_sha256'] == snapshot['index_sha256'] and
                     canonical_hash(state) == last['state_sha256'], 'gate snapshot/journal disagree')
            _require(
                     folder.name == canonical_hash([state['lane'], state['comparable_key']]), 'gate group changed')
            finished, accepted, failures, recoveries = {}, set(), Counter(), set()
            for line in completed.splitlines():
                row = json.loads(line)
                kind = row['kind']
                if kind == 'attempt':
                    _require(row['task_id'] not in finished, 'duplicate completed task index')
                    finished[row['task_id']] = row['digest']
                    if row['failure_code'] is not None:
                        failures[row['failure_code']] += 1
                elif kind == 'recovery':
                    _require(row['repair_id'] not in recoveries, 'duplicate recovery index')
                    recoveries.add(row['repair_id'])
                else:
                    _require(kind == 'baseline', 'unknown completion index record')
                if kind == 'baseline' or (kind == 'attempt' and row['accepted']):
                    _require(row['cell_id'] not in accepted, 'duplicate successful cell index')
                    accepted.add(row['cell_id'])
            snapshot.update(_journal_raw=raw, _index_raw=completed, _finished=finished,
                            _accepted=accepted, _failures=failures, _recoveries=recoveries)
            return snapshot
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise PerformanceGateError('unreadable gate state/journal; dispatch stopped') from exc

    def _save(self, folder, snapshot, state, operation, payload, *, index_records=()):
        sequence = snapshot['sequence'] + 1 if snapshot else 1
        index_tail = b''.join((json.dumps(row, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
                              for row in index_records)
        index_raw = (snapshot['_index_raw'] if snapshot else b'') + index_tail
        index_sha = hashlib.sha256(index_raw).hexdigest()
        event = {'sequence': sequence, 'previous': snapshot['head'] if snapshot else None,
                 'at': datetime.now(timezone.utc).isoformat(), 'operation': operation,
                 'payload': payload, 'state_sha256': canonical_hash(state), 'index_sha256': index_sha}
        head = canonical_hash(event)
        line = (json.dumps({**event, 'sha256': head}, ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')
        if index_tail or snapshot is None:
            with (folder / 'completed.jsonl').open('ab' if snapshot else 'xb') as stream:
                stream.write(index_tail)
                stream.flush()
                os.fsync(stream.fileno())
        with (folder / 'events.jsonl').open('ab') as stream:
            stream.write(line)
            stream.flush()
            os.fsync(stream.fileno())
        journal_raw = (snapshot['_journal_raw'] if snapshot else b'') + line
        write_json(folder / 'state.json', {'sequence': sequence, 'head': head, 'state': state,
                   'journal_sha256': hashlib.sha256(journal_raw).hexdigest(), 'index_sha256': index_sha}, compact=True)

    @staticmethod
    def _block(state, reason):
        from ..continuity.batch_policy import collecting_is_record_only
        if (state['block'] is not None and state['block']['reason'] == 'two_slow_windows'
                and reason != 'two_slow_windows' and collecting_is_record_only()):
            state.setdefault('retained_speed_blocks', []).append(deepcopy(state['block']))
            state['block'] = None
        if state['block'] is None:
            state['block'] = {'id': uuid.uuid4().hex, 'reason': reason,
                              'at': datetime.now(timezone.utc).isoformat(), 'entry_version': state['entry_version']}

    @staticmethod
    def _decision(state, entry_version=None):
        reason = None
        if entry_version is not None and entry_version != state['entry_version']:
            reason = 'entry_version_drift'
        elif state['block']:
            reason = state['block']['reason']
        decision = {'allowed': reason is None, 'reason': reason, 'stage': state['stage'],
                'baseline_median_seconds': state['baseline']['median_seconds'] if state['baseline'] else None,
                'pilot_only': state['baseline'] is None, 'pending_count': len(state['pending']),
                'successful_cells': state['successful_cells'], 'failed_attempts': state['failed_attempts'],
                'unknown_attempts': state['unknown_attempts'], 'block': deepcopy(state['block'])}
        from ..continuity.batch_policy import record_flow, speed_only
        if speed_only(reason):
            record_flow(reason, lane=state['lane'], comparable_key=state['comparable_key'],
                        stage=state['stage'], retained_block=state['block'])
            decision.update(allowed=True, reason=None, record_only_reason=reason)
        return decision

    def register(self, lane, comparable_key, entry_version, acceptance_ref, *, stage, max_inflight=1, baseline_ref=None):
        """Freeze an accepted profile; calling again cannot replace its baseline."""
        _version(entry_version)
        _require(_text(stage) and type(max_inflight) is int and 1 <= max_inflight <= 8, 'invalid stage/concurrency bound')
        accepted = _evidence(acceptance_ref)
        if max_inflight > 3:
            from ..continuity.resource_control import verify_worker_transition
            transition_ref = accepted.get('worker_transition_ref')
            transition = _evidence(transition_ref)
            verify_worker_transition(transition_ref, old_entry=transition['old_entry_version'],
                new_entry=entry_version, old_workers=transition['old_workers'],
                new_workers=max_inflight, gate_root=self.root)
        parallel_pilot = accepted.get('parallel_pilot', False)
        _require(type(parallel_pilot) is bool, 'parallel pilot acceptance must be an explicit bool')
        expected = {'schema': 'performance_gate_acceptance_v1', 'lane': lane, 'comparable_key': comparable_key,
                    'stage': stage, 'entry_version': entry_version, 'max_inflight': max_inflight,
                    'status': 'passed', 'correctness_passed': True}
        _require(all(type(accepted.get(k)) is type(v) and accepted.get(k) == v for k, v in expected.items()),
                 'acceptance does not bind this execution group')
        with self._locked(lane, comparable_key, create=True) as folder:
            old = self._load(folder, allow_empty=True)
            if old:
                state = old['state']
                _require(all(state[k] == v for k, v in {'entry_version': entry_version, 'stage': stage,
                         'max_inflight': max_inflight, 'acceptance_ref': acceptance_ref}.items()), 'registered profile is immutable')
                _require(baseline_ref == state.get('baseline_source_ref'), 'cannot replace a registered baseline')
                _require(parallel_pilot == state.get('parallel_pilot', False), 'cannot change registered pilot concurrency')
                return self._decision(state)
            state = {'schema': 'performance_gate_state_v2', 'lane': lane, 'comparable_key': comparable_key,
                     'stage': stage, 'entry_version': entry_version, 'max_inflight': max_inflight,
                     'acceptance_ref': acceptance_ref, 'baseline_source_ref': baseline_ref, 'baseline': None,
                     'parallel_pilot': parallel_pilot,
                     'baseline_pending': [], 'window_pending': [], 'recent_windows': [], 'window_count': 0,
                     'successful_cells': 0, 'failed_attempts': 0, 'unknown_attempts': 0,
                     'pending': {}, 'recovery_count': 0, 'block': None}
            imported = []
            if baseline_ref is not None:
                baseline = _evidence(baseline_ref)
                _require(all(baseline.get(k) == v for k, v in {'schema': 'performance_gate_baseline_v1',
                         'lane': lane, 'comparable_key': comparable_key, 'stage': stage, 'entry_version': entry_version}.items()),
                         'baseline belongs to another group')
                samples = baseline.get('samples', [])
                _require(len(samples) == 5 and len({s['cell_id'] for s in samples}) == 5 and
                         all(_text(s.get('cell_id')) and _seconds(s.get('wall_seconds')) and
                             s.get('status') == 'completed' and s.get('correctness_passed') is True and
                             s.get('observation_complete') is True for s in samples), 'baseline needs five successful comparable cells')
                for sample in samples:
                    saved = _evidence(sample.get('evidence_ref'))
                    binding = {'schema': 'performance_gate_observation_v1', 'lane': lane,
                               'comparable_key': comparable_key, 'stage': stage, 'entry_version': entry_version,
                               'cell_id': sample['cell_id'], 'wall_seconds': sample['wall_seconds'],
                               'status': 'completed', 'correctness_passed': True, 'observation_complete': True}
                    _require(all(k in saved and type(saved[k]) is type(v) and saved[k] == v for k, v in binding.items()),
                             'baseline sample differs from its saved observation')
                state['baseline'] = {'median_seconds': median(s['wall_seconds'] for s in samples), 'samples': samples}
                imported = [{'kind': 'baseline', 'cell_id': s['cell_id'],
                             'digest': canonical_hash({'baseline_ref': baseline_ref, 'sample': s})} for s in samples]
            self._save(folder, None, state, 'registered', {'acceptance_ref': acceptance_ref, 'baseline_ref': baseline_ref},
                       index_records=imported)
            return self._decision(state)

    def check(self, lane, comparable_key, entry_version=None):
        """Read a decision; only reserve() atomically permits a new dispatch."""
        with self._locked(lane, comparable_key) as folder:
            snapshot = self._load(folder)
            _require(snapshot is not None, 'execution group is not registered')
            return self._decision(snapshot['state'], entry_version)

    def reserve(self, lane, comparable_key, task_id, entry_version, *, cell_id, pilot=False, max_inflight=1):
        _version(entry_version)
        _require(_text(task_id) and _text(cell_id) and type(pilot) is bool and type(max_inflight) is int and max_inflight >= 1,
                 'explicit task/cell/pilot/concurrency required')
        with self._locked(lane, comparable_key) as folder:
            snapshot = self._load(folder)
            _require(snapshot is not None, 'execution group is not registered')
            state = snapshot['state']
            if entry_version != state['entry_version']:
                self._block(state, 'entry_version_drift')
                self._save(folder, snapshot, state, 'blocked', {'requested_entry_version': entry_version})
            from ..continuity.batch_policy import collecting_is_record_only, record_flow, speed_only
            if state['block'] and not speed_only(state['block']['reason']):
                raise DispatchBlocked(state['block']['reason'])
            record_only = collecting_is_record_only()
            limit = (state['max_inflight'] if state['baseline'] is not None or
                     state.get('parallel_pilot', False) or record_only else 1)
            _require(max_inflight <= limit, 'requested concurrency exceeds frozen or collecting bound')
            if state['baseline'] is None and not pilot and not record_only:
                raise DispatchBlocked('no baseline; only an explicitly authorized pilot is eligible')
            if state['baseline'] is not None and pilot and not record_only:
                raise DispatchBlocked('pilot mode is only for an unfinished baseline')
            if record_only and state['baseline'] is None:
                record_flow('first_five_collecting', lane=lane, comparable_key=comparable_key,
                            task_id=task_id, cell_id=cell_id)
            pending_limit = 10 if record_only and state['stage'] == 'research_delivery' else max_inflight
            if len(state['pending']) >= pending_limit:
                raise DispatchBlocked('inflight bound reached; existing observations are not zero-duration results')
            if pending_limit != max_inflight:
                record_flow('delivery_waiting_for_batch_review', lane=lane, comparable_key=comparable_key,
                            task_id=task_id, pending_limit=pending_limit, sole_central_writer='/root')
            _require(task_id not in snapshot['_finished'] and task_id not in state['pending'], 'task attempt already recorded')
            _require(cell_id not in snapshot['_accepted'] and all(p['cell_id'] != cell_id for p in state['pending'].values()),
                     'cell already successful or inflight; do not replay it')
            _require(cell_id not in state.get('quarantined_cells', {}),
                     'cell is quarantined; preserve its failure and use explicit repair/recover')
            reservation = {'lane': lane, 'comparable_key': comparable_key, 'task_id': task_id,
                           'cell_id': cell_id, 'token': uuid.uuid4().hex}
            state['pending'][task_id] = {**reservation, 'entry_version': entry_version,
                                        'reserved_at': datetime.now(timezone.utc).isoformat()}
            self._save(folder, snapshot, state, 'reserved', reservation)
            return reservation

    def observe(self, reservation, *, status, wall_seconds, correctness_passed, observation_complete,
                evidence_ref, failure_code=None):
        """Close one attempt. Failure/unknown is retained, never a fast baseline cell."""
        _require(isinstance(reservation, dict) and set(reservation) ==
                 {'lane', 'comparable_key', 'task_id', 'cell_id', 'token'} and
                 all(_text(value) for value in reservation.values()), 'invalid reservation')
        with self._locked(reservation['lane'], reservation['comparable_key']) as folder:
            snapshot = self._load(folder)
            _require(snapshot is not None, 'execution group is not registered')
            state = snapshot['state']
            try:
                _require(status in ('completed', 'failed', 'unknown') and type(observation_complete) is bool and
                         (correctness_passed is None or type(correctness_passed) is bool), 'invalid outcome flags')
                _require(wall_seconds is None or _seconds(wall_seconds), 'wall must be a finite positive duration or None')
            except PerformanceGateError:
                self._block(state, 'invalid_observation')
                self._save(folder, snapshot, state, 'blocked', {'task_id': reservation['task_id']})
                raise
            expected = {'schema': 'performance_gate_observation_v1', **reservation, 'stage': state['stage'],
                        'entry_version': state['entry_version'], 'status': status, 'wall_seconds': wall_seconds,
                        'correctness_passed': correctness_passed, 'observation_complete': observation_complete,
                        'failure_code': failure_code}
            try:
                observed = _evidence(evidence_ref)
                _require(all(k in observed and type(observed[k]) is type(v) and observed[k] == v for k, v in expected.items()),
                         'saved observation does not match reserved group and declared outcome')
            except PerformanceGateError:
                self._block(state, 'missing_or_invalid_observation_evidence')
                self._save(folder, snapshot, state, 'blocked', {'task_id': reservation['task_id']})
                raise
            digest = canonical_hash({'observation': expected, 'evidence_ref': evidence_ref})
            task = reservation['task_id']
            if task in snapshot['_finished']:
                if snapshot['_finished'][task] != digest:
                    self._block(state, 'closed_attempt_changed')
                    self._save(folder, snapshot, state, 'blocked', {'task_id': task})
                    raise PerformanceGateError('closed attempt changed')
                return self._decision(state)
            pending = state['pending'].get(task)
            _require(pending is not None and all(pending.get(k) == v for k, v in reservation.items()), 'unknown reservation')
            del state['pending'][task]
            from ..continuity.batch_policy import collecting_is_record_only, record_flow
            isolated_failure = collecting_is_record_only() and (
                correctness_passed is False or not observation_complete or wall_seconds is None
                or correctness_passed is None or status != 'completed')
            if isolated_failure:
                state.setdefault('quarantined_cells', {})[reservation['cell_id']] = {
                    'task_id': task, 'evidence_ref': evidence_ref, 'failure_code': failure_code,
                    'correctness_passed': correctness_passed, 'observation_complete': observation_complete,
                    'status': status}
                record_flow('cell_quarantined_correctness_STOP', disposition='cell_STOP',
                            cell_id=reservation['cell_id'],
                            task_id=task, evidence_ref=evidence_ref, failure_code=failure_code)
            if correctness_passed is False and not isolated_failure:
                self._block(state, 'correctness_failed')
            if not isolated_failure and (not observation_complete or wall_seconds is None or
                                         correctness_passed is None or status == 'unknown'):
                self._block(state, 'missing_or_unclosed_observation')
            usable = status == 'completed' and correctness_passed is True and observation_complete and _seconds(wall_seconds)
            if not usable:
                state['failed_attempts'] += 1
                state['unknown_attempts'] += int(status == 'unknown' or not observation_complete or
                                                wall_seconds is None or correctness_passed is None)
                if not _text(failure_code):
                    self._block(state, 'missing_failure_code')
                else:
                    count = snapshot['_failures'].get(failure_code, 0) + 1
                    if count >= 2 and not isolated_failure:
                        self._block(state, 'repeated_failure:' + failure_code)
            if usable:
                sample = {'cell_id': reservation['cell_id'], 'task_id': task,
                          'wall_seconds': wall_seconds, 'evidence_ref': evidence_ref}
                state['successful_cells'] += 1
                if state['baseline'] is None:
                    state['baseline_pending'].append(sample)
                    if len(state['baseline_pending']) == 5:
                        state['baseline'] = {'median_seconds': median(s['wall_seconds'] for s in state['baseline_pending']),
                                             'samples': state['baseline_pending']}
                        state['baseline_pending'] = []
                else:
                    state['window_pending'].append(sample)
                    if len(state['window_pending']) == 5:
                        seconds = median(s['wall_seconds'] for s in state['window_pending'])
                        window = {'number': state['window_count'] + 1, 'median_seconds': seconds,
                                  'slow': seconds > state['baseline']['median_seconds'] * 1.2,
                                  'failed_attempts_total': state['failed_attempts'], 'samples': state['window_pending']}
                        state['window_count'] += 1
                        state['recent_windows'] = (state['recent_windows'] + [window])[-2:]
                        state['window_pending'] = []
                        if len(state['recent_windows']) == 2 and all(w['slow'] for w in state['recent_windows']):
                            self._block(state, 'two_slow_windows')
            self._save(folder, snapshot, state, 'observed', {'reservation': reservation, 'evidence_ref': evidence_ref},
                       index_records=[{'kind': 'attempt', 'task_id': task, 'cell_id': reservation['cell_id'],
                                       'digest': digest, 'accepted': bool(usable),
                                       'failure_code': failure_code if not usable and _text(failure_code) else None}])
            decision = self._decision(state)
            if isolated_failure:
                decision.update(allowed=False, reason='quarantined_cell',
                                quarantined_cell_id=reservation['cell_id'])
            return decision

    def upgrade_unused_entry(self, lane, comparable_key, *, change_ref, acceptance_ref):
        """Move an unstarted sibling group with an explicitly validated repair.

        A blocked or previously observed group must use recover instead. No
        sample, clock, counter, baseline or journal prefix can be discarded.
        """
        change, accepted = _evidence(change_ref), _evidence(acceptance_ref)
        with self._locked(lane, comparable_key) as folder:
            snapshot = self._load(folder)
            state = snapshot['state']
            _require(state['block'] is None and not state['pending'] and
                     not snapshot['_finished'] and not snapshot['_accepted'] and
                     not snapshot['_recoveries'] and state['successful_cells'] == 0 and
                     state['failed_attempts'] == state['unknown_attempts'] == state['recovery_count'] == 0 and
                     state['baseline'] is None and not state['baseline_pending'] and
                     not state['window_pending'] and not state['recent_windows'] and
                     state['window_count'] == 0 and state['baseline_source_ref'] is None,
                     'entry upgrade requires a wholly unstarted, unblocked group')
            _require(change.get('schema') == 'performance_gate_unused_entry_upgrade_v1' and
                     change.get('author') == '/root' and
                     all(change.get(k) == state[k] for k in ('lane', 'comparable_key', 'stage')) and
                     change.get('old_entry_version') == state['entry_version'] and
                     change.get('new_acceptance_ref') == acceptance_ref,
                     'unused entry change does not bind this original group')
            new_version = change.get('new_entry_version')
            _version(new_version)
            _require(new_version != state['entry_version'], 'unused upgrade requires a new entry')
            repair, validation = _evidence(change.get('repair_ref')), _evidence(change.get('validation_ref'))
            _require(repair.get('schema') == 'performance_gate_repair_v1' and
                     validation.get('schema') == 'performance_gate_validation_v1' and
                     validation.get('repair_ref') == change['repair_ref'] and
                     repair.get('old_entry_version') == state['entry_version'] and
                     repair.get('new_entry_version') == validation.get('new_entry_version') == new_version and
                     validation.get('correctness_passed') is True and
                     validation.get('observation_complete') is True and
                     validation.get('limited_validation') is True and
                     validation.get('performance_recovered') is True,
                     'unused sibling upgrade needs the same finite validated repair')
            _require(repair.get('lane') == lane and repair.get('comparable_key') != comparable_key,
                     'unused upgrade requires a distinct repaired sibling in this lane')
            with self._locked(lane, repair['comparable_key']) as repaired_folder:
                repaired = self._load(repaired_folder)
                _require(repaired['state']['entry_version'] == new_version and
                         repaired['state']['block'] is None and not repaired['state']['pending'] and
                         repair.get('repair_id') in repaired['_recoveries'] and
                         any(row.get('operation') == 'recovered' and
                             row['payload'].get('repair_ref') == change['repair_ref'] and
                             row['payload'].get('validation_ref') == change['validation_ref']
                             for row in map(json.loads, repaired['_journal_raw'].splitlines())),
                         'repaired sibling must actually recover before an unused upgrade')
            expected = {'schema': 'performance_gate_acceptance_v1', 'lane': lane,
                'comparable_key': comparable_key, 'stage': state['stage'], 'entry_version': new_version,
                'max_inflight': state['max_inflight'], 'status': 'passed', 'correctness_passed': True,
                'parallel_pilot': state.get('parallel_pilot', False)}
            _require(all(type(accepted.get(k, False if k == 'parallel_pilot' else None)) is type(v) and
                         accepted.get(k, False if k == 'parallel_pilot' else None) == v
                         for k, v in expected.items()), 'unused entry acceptance changed its group rules')
            old_acceptance = state['acceptance_ref']
            state.update(entry_version=new_version, acceptance_ref=acceptance_ref)
            self._save(folder, snapshot, state, 'unused_entry_upgraded', {
                'change_ref': change_ref, 'old_acceptance_ref': old_acceptance,
                'new_acceptance_ref': acceptance_ref})
            return self._decision(state)

    def recover(self, lane, comparable_key, *, repair_ref, validation_ref):
        """Evidence-bound limited recovery, never a reason-only override or reset."""
        repair, validation = _evidence(repair_ref), _evidence(validation_ref)
        with self._locked(lane, comparable_key) as folder:
            snapshot = self._load(folder)
            _require(snapshot is not None, 'execution group is not registered')
            state = snapshot['state']
            _require(state['block'] is not None and not state['pending'], 'recovery requires a block and closed inflight attempts')
            common = {'lane': lane, 'comparable_key': comparable_key, 'stage': state['stage'],
                      'block_id': state['block']['id'], 'old_entry_version': state['entry_version']}
            _require(all(repair.get(k) == v and validation.get(k) == v for k, v in common.items()), 'repair/validation block linkage differs')
            _require(repair.get('schema') == 'performance_gate_repair_v1' and _text(repair.get('repair_id')),
                     'schemaized new repair evidence required')
            _evidence(repair.get('change_ref'))
            new_version = repair.get('new_entry_version')
            _version(new_version)
            new_acceptance_ref = repair.get('new_acceptance_ref', state['acceptance_ref'])
            _require(new_version == state['entry_version'] or
                     ('new_acceptance_ref' in repair and new_acceptance_ref != state['acceptance_ref']),
                     'new entry version requires a new acceptance reference')
            accepted = _evidence(new_acceptance_ref)
            transition_ref = repair.get('worker_transition_ref')
            target_inflight = state['max_inflight']
            if transition_ref is not None:
                _require(state['stage'] == 'compute' and new_version != state['entry_version'] and
                         accepted.get('worker_transition_ref') == transition_ref,
                         'worker transition only applies to this new compute entry')
                target_inflight = accepted.get('max_inflight')
                from ..continuity.resource_control import verify_worker_transition
                verify_worker_transition(transition_ref, old_entry=state['entry_version'],
                    new_entry=new_version, old_workers=state['max_inflight'],
                    new_workers=target_inflight, gate_root=self.root)
            expected_acceptance = {'schema': 'performance_gate_acceptance_v1', 'lane': lane,
                'comparable_key': comparable_key, 'stage': state['stage'], 'entry_version': new_version,
                'max_inflight': target_inflight, 'status': 'passed', 'correctness_passed': True}
            _require(all(type(accepted.get(k)) is type(v) and accepted.get(k) == v
                         for k, v in expected_acceptance.items()),
                     'new acceptance does not bind this recovered execution group')
            _require(type(accepted.get('parallel_pilot', False)) is bool and
                     accepted.get('parallel_pilot', False) == state.get('parallel_pilot', False),
                     'recovery cannot change registered pilot concurrency')
            _require(validation.get('schema') == 'performance_gate_validation_v1' and
                     validation.get('repair_ref') == repair_ref and validation.get('new_entry_version') == new_version and
                     validation.get('correctness_passed') is True and validation.get('observation_complete') is True and
                     validation.get('limited_validation') is True and validation.get('performance_recovered') is True,
                     'finite correct performance validation required')
            samples = validation.get('samples', [])
            _require(isinstance(samples, list) and bool(samples) and
                     len({s['sample_id'] for s in samples}) == len(samples) and
                     all(_text(s.get('sample_id')) and _seconds(s.get('wall_seconds')) for s in samples),
                     'validation needs distinct closed timed samples')
            for sample in samples:
                saved = _evidence(sample.get('evidence_ref'))
                binding = {'schema': 'performance_gate_validation_sample_v1', 'lane': lane,
                           'comparable_key': comparable_key, 'stage': state['stage'], 'entry_version': new_version,
                           'sample_id': sample['sample_id'], 'wall_seconds': sample['wall_seconds'],
                           'status': 'completed', 'correctness_passed': True, 'observation_complete': True}
                _require(all(k in saved and type(saved[k]) is type(v) and saved[k] == v for k, v in binding.items()),
                         'validation sample differs from its saved result')
            released = repair.get('quarantined_cells', {})
            _require(isinstance(released, dict), 'cell recovery needs explicit original quarantine references')
            old_quarantines = state.get('quarantined_cells', {})
            for cell_id, original_failure_ref in released.items():
                _require(cell_id in old_quarantines and
                         old_quarantines[cell_id]['evidence_ref'] == original_failure_ref,
                         'cell recovery does not identify its original failed attempt')
                _evidence(original_failure_ref)
                closed = [_evidence(sample['evidence_ref']) for sample in samples]
                _require(any(sample.get('repaired_cell_id') == cell_id and
                             sample.get('original_failure_ref') == original_failure_ref and
                             sample.get('all_fields_exact') is True and
                             sample.get('same_frozen_input') is True for sample in closed),
                         'quarantined cell needs a same-input exact finite validation sample')
            measured = median(s['wall_seconds'] for s in samples)
            if state['baseline'] is not None:
                _require(measured <= state['baseline']['median_seconds'] * 1.2, 'validation still exceeds fixed baseline threshold')
            else:
                _require(validation.get('bounded_pilot_only') is True, 'no baseline: recovery can only reopen bounded pilot')
            _require(repair['repair_id'] not in snapshot['_recoveries'], 'repair already used')
            state['recovery_count'] += 1
            old_block = state['block']
            old_acceptance_ref = state['acceptance_ref']
            state['block'] = None
            state['entry_version'] = new_version
            state['acceptance_ref'] = new_acceptance_ref
            state['max_inflight'] = target_inflight
            preserved_quarantines = {cell_id: deepcopy(old_quarantines[cell_id]) for cell_id in released}
            for cell_id in released:
                del state['quarantined_cells'][cell_id]
            # Keep the original baseline and cumulative failures. A repaired run
            # must establish two new non-overlapping windows, not inherit one.
            state['recent_windows'] = []
            state['window_pending'] = []
            recovery_payload = {'old_block': old_block,
                       'old_acceptance_ref': old_acceptance_ref, 'new_acceptance_ref': new_acceptance_ref,
                       'repair_ref': repair_ref, 'validation_ref': validation_ref, 'validation_median_seconds': measured}
            if preserved_quarantines:
                recovery_payload['original_quarantines'] = preserved_quarantines
            self._save(folder, snapshot, state, 'recovered', recovery_payload,
                       index_records=[{'kind': 'recovery', 'repair_id': repair['repair_id'],
                                       'digest': canonical_hash([repair_ref, validation_ref])}])
            return self._decision(state)
