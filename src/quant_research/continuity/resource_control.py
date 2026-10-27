"""Dispatch-only resource limits for an explicitly bound native batch.

This never observes or controls another process.  The supplied NAS sampler
provides aggregate CPU and worker peaks; unavailable telemetry fails closed.
"""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
import ctypes
import json
import math
import os
from pathlib import Path
import re
from statistics import median
import time
import uuid


_ACTIVE = ContextVar('native_resource_control', default=None)
_TIERS = (1, 3, 6, 8)


def current_policy():
    return _ACTIVE.get()


def _saved_json(reference):
    from .cell_spec import pinned
    value = json.loads(pinned(reference).read_bytes())
    if not isinstance(value, dict):
        raise ValueError('resource transition evidence must be an object')
    return value


def verify_worker_transition(reference, *, old_entry, new_entry, old_workers, new_workers, gate_root):
    """Bind a worker-count change to its private experiment or exact A/B.

    Bootstrap evidence is usable only against an isolated NAS fixture gate.
    A production gate needs three measured, same-input, full-field pairs.
    """
    from .cell_spec import nas_output, pinned
    from .contracts import runtime_identity
    from ..core.experiment import canonical_hash
    proof = _saved_json(reference)
    if (proof.get('schema') != 'native_worker_transition_v1' or proof.get('author') != '/root'
            or (old_workers, new_workers) not in ((3, 6), (6, 8))
            or proof.get('old_workers') != old_workers or proof.get('new_workers') != new_workers
            or proof.get('old_entry_version') != old_entry or proof.get('new_entry_version') != new_entry
            or proof.get('runtime_sha256') != canonical_hash(runtime_identity())):
        raise ValueError('worker transition differs from the frozen core or runtime')
    authorization = pinned(proof['user_authorization_ref']).read_text(encoding='utf8')
    if '提高Python计算worker上限' not in authorization or '不得拖垮系统' not in authorization:
        raise ValueError('worker transition lacks the explicit user authorization')
    fixture_root = nas_output(proof['fixture_root']).resolve()
    fixture_namespace = (Path(os.environ['BT_ARCHIVE_ROOT']) / 'quant_research/tests/round13').resolve()
    if not fixture_root.is_relative_to(fixture_namespace) or fixture_root == fixture_namespace:
        raise ValueError('worker transition fixture must use its independent NAS namespace')
    if proof.get('purpose') == 'engineering_fixture':
        if proof.get('status') != 'fixture_bootstrap' or not Path(gate_root).resolve().is_relative_to(fixture_root):
            raise ValueError('fixture bootstrap cannot open a production gate')
        return proof
    if proof.get('purpose') != 'production' or proof.get('status') != 'passed':
        raise ValueError('worker transition has not been qualified for production')
    qualification = _saved_json(proof['qualification_ref'])
    if (qualification.get('schema') != 'native_worker_same_input_ab_v1'
            or qualification.get('author') != '/root' or qualification.get('status') != 'passed'
            or qualification.get('old_workers') != old_workers or qualification.get('new_workers') != new_workers
            or qualification.get('runtime_sha256') != proof['runtime_sha256']
            or qualification.get('production_writes') != 0):
        raise ValueError('worker A/B qualification differs from the transition')
    pairs = qualification.get('pairs', [])
    if len(pairs) != 3 or [row.get('order') for row in pairs] != ['AB', 'BA', 'AB']:
        raise ValueError('worker increase needs the three original AB/BA/AB pairs')
    expected_input, ratios = None, []
    for pair in pairs:
        for key in ('A_ref', 'B_ref', 'comparison_ref'):
            if not Path(pair[key]['path']).resolve().is_relative_to(fixture_root):
                raise ValueError('worker A/B evidence leaves its isolated fixture')
        left, right, comparison = (_saved_json(pair[key]) for key in ('A_ref', 'B_ref', 'comparison_ref'))
        if expected_input is None:
            expected_input = left.get('frozen_input_ref')
        if (not expected_input or left.get('frozen_input_ref') != expected_input
                or right.get('frozen_input_ref') != expected_input
                or left.get('workers') != old_workers or right.get('workers') != new_workers
                or left.get('runtime_sha256') != proof['runtime_sha256']
                or right.get('runtime_sha256') != proof['runtime_sha256']
                or left.get('observed_concurrent_workers', 0) < old_workers
                or right.get('observed_concurrent_workers', 0) < new_workers):
            raise ValueError('worker A/B did not use the same input or actual requested concurrency')
        if not pinned(expected_input).resolve().is_relative_to(fixture_root):
            raise ValueError('worker A/B frozen input leaves its isolated fixture')
        for arm in (left, right):
            result = _saved_json(arm['M_N_result_ref'])
            if (result.get('status') != 'awaiting_Root_review' or len(result.get('records', [])) != 10
                    or result.get('failures') or arm.get('production_writes') != 0
                    or not Path(arm['M_N_result_ref']['path']).resolve().is_relative_to(fixture_root)):
                raise ValueError('worker A/B arm is not a complete private ten-cell M/N batch')
            if len({row['item'] for row in result['records']}) != 10:
                raise ValueError('worker A/B arm repeats a cell')
            workload = _saved_json(arm['M_workload_ref'])
            resources = _saved_json(arm['resource_ref'])
            if (not all(Path(arm[key]['path']).resolve().is_relative_to(fixture_root)
                        for key in ('M_workload_ref', 'resource_ref'))
                    or arm.get('M_seconds') != workload.get('M_seconds_sum')
                    or arm.get('observed_concurrent_workers') != resources.get('sampled_max_workers')
                    or resources.get('resource_errors') != []):
                raise ValueError('worker A/B timing or concurrency is not bound to its measured receipts')
            if not pinned(resources['sample_ref']).resolve().is_relative_to(fixture_root):
                raise ValueError('worker resource samples leave the isolated fixture')
        if (comparison.get('schema') != 'native_worker_full_field_comparison_v1'
                or comparison.get('status') != 'passed' or comparison.get('A_ref') != pair['A_ref']
                or comparison.get('B_ref') != pair['B_ref'] or comparison.get('same_frozen_input') is not True
                or comparison.get('all_NI_books_audits_numbers_and_other_fields_exact') is not True
                or comparison.get('differences') != [] or comparison.get('compared_cells') != 10):
            raise ValueError('worker A/B lacks the complete exact comparison')
        a, b = left.get('M_seconds'), right.get('M_seconds')
        if not (type(a) in (int, float) and type(b) in (int, float)
                and math.isfinite(a) and math.isfinite(b) and 0 < b < a):
            raise ValueError('each six-worker arm must be faster on the measured M stage')
        ratios.append(a / b)
    if median(ratios) < 1.10:
        raise ValueError('paired median M speedup is below the prior adoption threshold')
    if new_workers == 8:
        baseline = _saved_json(qualification['prior_six_worker_batch_ref'])
        if (baseline.get('status') != 'passed' or baseline.get('workers') != 6
                or baseline.get('entire_batch_memory_coverage') is not True
                or baseline.get('minimum_available_pct', 0) < 25
                or baseline.get('maximum_cpu_pct', 100) >= 85 or baseline.get('resource_errors') != []):
            raise ValueError('eight workers need one complete safe six-worker batch')
    if not Path(qualification['full_chain_ref']['path']).resolve().is_relative_to(fixture_root):
        raise ValueError('worker downstream proof leaves its isolated fixture')
    full = _saved_json(qualification['full_chain_ref'])
    if (full.get('status') != 'passed_isolated_original_FIRE_batch_PUBLIC_and_native'
            or full.get('fixture_closed_cells', 0) < 2 or full.get('formal_closed_cells') != 0
            or full.get('production_writes') != 0):
        raise ValueError('worker transition lacks the isolated downstream PUBLIC/native chain')
    return proof


def _physical_memory():
    class MemoryStatus(ctypes.Structure):
        _fields_ = [('length', ctypes.c_uint32), ('load', ctypes.c_uint32),
                    ('total', ctypes.c_uint64), ('available', ctypes.c_uint64),
                    ('total_page', ctypes.c_uint64), ('available_page', ctypes.c_uint64),
                    ('total_virtual', ctypes.c_uint64), ('available_virtual', ctypes.c_uint64),
                    ('available_extended_virtual', ctypes.c_uint64)]
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if os.name != 'nt' or not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise OSError('GlobalMemoryStatusEx is unavailable')
    return int(state.total), int(state.available)


def _latest_sample(path, now):
    """Read a bounded tail of the live NAS log, never a production alias."""
    with Path(path).open('rb') as stream:
        size = stream.seek(0, os.SEEK_END)
        start = max(0, size - 262144)
        stream.seek(start)
        rows = stream.read().splitlines()
    if start:
        rows = rows[1:]  # first line may have been truncated
    for raw in reversed(rows):
        try:
            sample = json.loads(raw)
            # PowerShell DateTimeOffset writes seven fractional digits; the
            # registered Python 3.10 accepts at most six.
            instant = re.sub(r'(\.\d{6})\d+(?=[+-]\d{2}:\d{2}$)', r'\1',
                             sample['utc'].replace('Z', '+00:00'))
            stamp = datetime.fromisoformat(instant)
            age = (now - stamp).total_seconds()
            if (0 <= age <= 30 and sample.get('external_window_seconds', 0) >= 299.9
                    and isinstance(sample.get('external_cpu_mean_cores'), (int, float))
                    and math.isfinite(sample['external_cpu_mean_cores'])
                    and sample['external_cpu_mean_cores'] >= 0):
                return sample
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            continue
    raise ValueError('no recent complete five-minute resource sample')


def _error_category(error):
    message = (str(error.get('message', '')) if isinstance(error, dict) else str(error)).lower()
    name = (error.get('type', '') if isinstance(error, dict) else type(error).__name__).lower()
    code = ((error.get('winerror') or error.get('errno')) if isinstance(error, dict) else
            (getattr(error, 'winerror', None) or getattr(error, 'errno', None)))
    if name == 'memoryerror' or 'out of memory' in message or 'cannot allocate memory' in message:
        return 'out_of_memory'
    if code == 10048 or '10048' in message:
        return 'windows_10048'
    if ('timeout' in name or 'timed out' in message
            or 'timeout' in message or '2013' in message or '10060' in message):
        return 'storage_or_network_timeout_or_disconnect'
    return None


class ResourcePolicy:
    def __init__(self, target, worker_peak_bytes, sample_path, events_path, *,
                 memory=_physical_memory, sample_reader=_latest_sample,
                 logical_processors=None, sleep=time.sleep, tier_state_path=None):
        if target not in _TIERS or type(worker_peak_bytes) is not int or worker_peak_bytes <= 0:
            raise ValueError('invalid target tier or measured worker peak')
        self.target = target
        self.peak = worker_peak_bytes
        self.sample_path = Path(sample_path)
        self.events_path = Path(events_path)
        self.tier_state_path = Path(tier_state_path) if tier_state_path is not None else None
        if self.tier_state_path is not None and self.tier_state_path.exists():
            state = json.loads(self.tier_state_path.read_text(encoding='utf8'))
            if state.get('schema') != 'native_resource_tier_state_v1' or state.get('target_workers') not in _TIERS:
                raise ValueError('invalid saved resource tier state')
            self.target = min(self.target, state['target_workers'])
        self.memory = memory
        self.sample_reader = sample_reader
        self.logical_processors = os.cpu_count() if logical_processors is None else logical_processors
        if not isinstance(self.logical_processors, int) or self.logical_processors < 1:
            raise ValueError('logical processor count is unavailable')
        self.sleep = sleep
        self.paused = False
        self._last_event = None
        self._last_event_time = 0.0
        self._wait_started = None
        self._long_wait_recorded = False
        self._sample_failure = None

    def _event(self, value, *, force=False):
        signature = (value.get('event'), value.get('reason'), value.get('cap'), self.target)
        now = time.monotonic()
        if not force and signature == self._last_event and now - self._last_event_time < 60:
            return
        row = {'utc': datetime.now(timezone.utc).isoformat(), 'target_workers': self.target, **value}
        # Parent exists only after the real stage creates its own output root.
        with self.events_path.open('a', encoding='utf8', newline='\n') as output:
            output.write(json.dumps(row, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
            output.flush()
        self._last_event, self._last_event_time = signature, now

    def decision(self, pending):
        total, available = self.memory()
        if not (0 < total and 0 <= available <= total):
            raise ValueError('invalid physical memory observation')
        if available * 5 < total:
            self.paused = True
        elif self.paused and available * 4 >= total:
            self.paused = False
        try:
            sample = self.sample_reader(self.sample_path, datetime.now(timezone.utc))
        except (OSError, ValueError, KeyError, TypeError) as error:
            category = _error_category(error)
            if category is not None and category != self._sample_failure:
                self.observe_error(error, stage='resource_sample')
            self._sample_failure = category
            result = dict(event='dispatch_wait', reason='five_minute_telemetry_unavailable', cap=0,
                          pending=pending, total_memory_bytes=total, available_bytes=available)
            self._event(result)
            return result
        self._sample_failure = None
        for row in sample.get('process_peaks', []):
            if row.get('role') == 'python_worker':
                for key in ('peak_working_set_bytes', 'peak_paged_memory_bytes'):
                    peak = row.get(key)
                    if isinstance(peak, (int, float)) and math.isfinite(peak):
                        self.peak = max(self.peak, math.ceil(peak))
        external = sample['external_cpu_mean_cores']
        cpu_cap = max(0, math.floor(self.logical_processors - external - 2))
        memory_cap = max(0, math.floor((available - total * 0.25) / self.peak))
        cap = 0 if self.paused else min(8, self.target, cpu_cap, memory_cap)
        reason = 'memory_hysteresis' if self.paused else ('resource_cap_zero' if cap == 0 else 'within_bound')
        result = dict(event='dispatch_check', reason=reason, cap=cap, pending=pending,
                      total_memory_bytes=total, available_bytes=available, worker_peak_bytes=self.peak,
                      external_cpu_cores=external, logical_processors=self.logical_processors,
                      cpu_cap=cpu_cap, memory_cap=memory_cap,
                      unreadable_processes=sample.get('unreadable_processes'))
        self._event(result)
        return result

    def wait_for_capacity(self):
        if self._wait_started is None:
            self._wait_started = time.monotonic()
        elapsed = time.monotonic() - self._wait_started
        if elapsed >= 900 and not self._long_wait_recorded:
            self._event(dict(event='over_15_minutes', reason='waiting_for_resource_capacity',
                             wait_seconds=elapsed), force=True)
            self._long_wait_recorded = True
        self.sleep(5)

    def dispatched(self):
        self._wait_started = None
        self._long_wait_recorded = False

    def observe_error(self, error, *, stage):
        category = _error_category(error)
        if category is None:
            return
        old = self.target
        self.target = _TIERS[max(0, _TIERS.index(self.target) - 1)]
        if self.tier_state_path is not None:
            state = dict(schema='native_resource_tier_state_v1', target_workers=self.target,
                         previous_target_workers=old, reason=category, stage=stage,
                         utc=datetime.now(timezone.utc).isoformat(), automatic_retry=False)
            temporary = self.tier_state_path.with_name(self.tier_state_path.name + '.' + uuid.uuid4().hex + '.tmp')
            with temporary.open('x', encoding='utf8', newline='\n') as output:
                output.write(json.dumps(state, ensure_ascii=False, allow_nan=False) + '\n')
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.tier_state_path)
        self._event(dict(event='downshift', reason=category, stage=stage,
                         old_target_workers=old, error_type=(error.get('type', 'unknown')
                             if isinstance(error, dict) else type(error).__name__),
                         automatic_retry=False), force=True)


@contextmanager
def bound_policy(ctx, request):
    """The stage spec supplies the sampler and prior measured worker peak."""
    from .cell_spec import nas_output
    from .batch_policy import current_policy_ref
    cfg = ctx.parameters['resource_control']
    if set(cfg) != {'sample_path', 'worker_peak_bytes', 'target_workers', 'tier_state_path'}:
        raise ValueError('resource control spec must bind sampler, peak, target and tier state')
    if cfg['target_workers'] != request['max_workers']:
        raise ValueError('resource control target differs from the stage request')
    policy_ref = request['policy_ref']
    active = current_policy_ref()
    if active is not None and active != policy_ref:
        raise ValueError('resource target differs from the active batch authorization')
    if _saved_json(policy_ref)['max_workers'] < cfg['target_workers']:
        raise ValueError('resource target exceeds the batch authorization')
    output = nas_output(request['output_root'])
    sample_path = nas_output(cfg['sample_path'])
    tier_state_path = nas_output(cfg['tier_state_path'])
    if ctx.spec['purpose'] == 'engineering_fixture':
        root = nas_output(ctx.parameters['fixture_root']).resolve()
        if not all(path.resolve().is_relative_to(root) for path in (output, sample_path, tier_state_path)):
            raise ValueError('fixture resource paths must stay under the independent NAS fixture root')
    policy = ResourcePolicy(cfg['target_workers'], cfg['worker_peak_bytes'], sample_path,
                            output / 'resource-dispatch-events.jsonl', tier_state_path=tier_state_path)
    token = _ACTIVE.set(policy)
    try:
        yield policy
    finally:
        _ACTIVE.reset(token)
