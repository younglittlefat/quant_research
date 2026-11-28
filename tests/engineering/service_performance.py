"""Serial ABBA of the frozen native accounting path and installed backtest service."""

import argparse
from concurrent.futures import Future, ThreadPoolExecutor
import ctypes
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tarfile
from time import perf_counter, sleep
import threading
import uuid


BASELINE = '1038073d58b7004a53834d9d1b27cfc4db50996b'
HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
RUNTIME_PACKAGES = ('quant_research', 'quant_research_signals', 'quant_research_signal_runtime')
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
STATUS_POLL_SECONDS = .5


def _check(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def _load(path):
    return json.loads(path.read_bytes())


def _write(path, payload):
    with path.open('x', encoding='utf-8') as file:
        json.dump(payload, file, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)
        file.write('\n')


def _sha_file(path):
    return sha256(path.read_bytes()).hexdigest()


def _check_plan(plan, build):
    _check(plan['runner'] == 'historical' and plan['build_sha256'] == build and plan['disclosure'] == 'owner',
           'benchmark requires an installed, owner-readable historical plan')
    _check(plan['execution'].get('verified_reuse') is None,
           'benchmark plan enables verified book reuse; use a frozen plan without verified_reuse')


def _check_output(output, install, metadata):
    from quant_research.core.nas_paths import resolved_nas_unc

    unc = resolved_nas_unc(output)
    _check(unc is not None and any(part.casefold() == 'tests' for part in output.parts),
           'benchmark output must use an independent NAS tests directory')
    protected = [install, *(Path(metadata[name]).resolve() for name in ('archive_root', 'work_root') if metadata.get(name))]
    _check(all(not output.is_relative_to(path) and not path.is_relative_to(output) for path in protected),
           'benchmark output overlaps an installed release, archive or worker directory')
    return unc


def _included(relative):
    return relative.split('/')[0] in RUNTIME_PACKAGES and relative.endswith(('.py', '.json'))


def _baseline_lock(root):
    """Check the actual extracted bytes, without loading any financial module."""
    tree = subprocess.check_output(['git', '-C', str(REPO), 'archive', '--format=tar', BASELINE, 'src'],
                                   creationflags=NO_WINDOW)
    expected = {}
    with tarfile.open(fileobj=BytesIO(tree), mode='r:') as archive:
        for member in archive:
            name = member.name.removeprefix('src/')
            if member.isfile() and _included(name):
                expected[name] = sha256(archive.extractfile(member).read()).hexdigest()
    actual = {path.relative_to(root).as_posix(): _sha_file(path) for path in root.rglob('*')
              if path.is_file() and _included(path.relative_to(root).as_posix())}
    changed = sorted(set(actual) ^ set(expected) | {key for key in actual.keys() & expected.keys() if actual[key] != expected[key]})
    _check(bool(expected) and not changed, f'baseline source differs from {BASELINE}: {changed[:10]}')
    return expected


def _place(cpu):
    from ctypes import wintypes
    from quant_research.adapters import placement

    rows = placement._cpu_sets()
    highest = max(category for _, category in rows)
    _check((cpu, highest) in rows, 'requested logical processor is not in the highest efficiency class')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    mask = 1 << cpu
    _check(kernel.SetProcessAffinityMask(kernel.GetCurrentProcess(), mask), 'requested processor affinity was unavailable')
    record = placement.apply()
    _check(record['status'] in ('applied', 'homogeneous') and record['eco_qos_disabled'], 'benchmark CPU placement failed')
    return {**record, 'requested_cpu': cpu, 'requested_mask': hex(mask)}


def _system_cpu():
    from ctypes import wintypes
    idle, kernel, user = (wintypes.FILETIME() for _ in range(3))
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    _check(kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)), 'system CPU counter unavailable')
    return _filetime(idle), _filetime(kernel), _filetime(user)


def _filetime(value):
    return (value.dwHighDateTime << 32) | value.dwLowDateTime


class _CounterValue(ctypes.Union):
    _fields_ = [('value', ctypes.c_double), ('pointer', ctypes.c_void_p)]


class _FormattedCounter(ctypes.Structure):
    _fields_ = [('status', ctypes.c_uint32), ('data', _CounterValue)]


class _WindowsCounters:
    def __init__(self, share, cpu):
        from ctypes import wintypes

        self.pdh = ctypes.WinDLL('pdh', use_last_error=True)
        self.pdh.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(wintypes.HANDLE)]
        self.pdh.PdhAddEnglishCounterW.argtypes = [wintypes.HANDLE, wintypes.LPCWSTR, ctypes.c_size_t,
                                                   ctypes.POINTER(wintypes.HANDLE)]
        self.pdh.PdhCollectQueryData.argtypes = [wintypes.HANDLE]
        self.pdh.PdhGetFormattedCounterValue.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                                        ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(_FormattedCounter)]
        self.pdh.PdhCloseQuery.argtypes = [wintypes.HANDLE]
        smb = '\\SMB Client Shares(\\' + share.strip('\\').lower() + ')\\'
        counters = {'p_core_cpu_pct': rf'\Processor Information(0,{cpu})\% Processor Time',
                    'all_cpu_pct': r'\Processor Information(_Total)\% Processor Time',
                    'smb_read_bytes_per_s': smb + 'Read Bytes/sec', 'smb_write_bytes_per_s': smb + 'Write Bytes/sec',
                    'smb_read_ops_per_s': smb + 'Read Requests/sec', 'smb_write_ops_per_s': smb + 'Write Requests/sec',
                    'smb_read_seconds': smb + 'Avg. sec/Read', 'smb_write_seconds': smb + 'Avg. sec/Write'}
        self.query = wintypes.HANDLE()
        self.handles, self.unavailable = {}, {}
        opened = self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query))
        _check(opened == 0, f'Windows counter query cannot open: {opened:#x}')
        for label, path in counters.items():
            handle = wintypes.HANDLE()
            status = self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(handle))
            if status == 0:
                self.handles[label] = handle
            else:
                self.unavailable[label] = hex(status & 0xffffffff)

    def sample(self):
        status = self.pdh.PdhCollectQueryData(self.query)
        values = {}
        for label, handle in self.handles.items():
            value = _FormattedCounter()
            code = self.pdh.PdhGetFormattedCounterValue(handle, 0x200, None, ctypes.byref(value))
            values[label] = value.data.value if status == code == 0 and value.status in (0, 1) else None
        return {'utc': datetime.now(timezone.utc).isoformat(), 'perf_counter': perf_counter(), **values}

    def close(self):
        self.pdh.PdhCloseQuery(self.query)


@contextmanager
def _observe(arm_dir, share, cpu):
    query = _WindowsCounters(share, cpu)
    stop = threading.Event()
    try:
        with (arm_dir / 'cpu-smb-samples.jsonl').open('x', encoding='utf-8') as stream:
            def capture():
                stream.write(json.dumps(query.sample(), allow_nan=False) + '\n')
                stream.flush()

            stream.write(json.dumps({'interval_seconds': 2, 'unavailable': query.unavailable,
                         'scope': 'whole-machine CPU and whole-share SMB client traffic, including concurrent applications'}) + '\n')
            capture()

            def periodically():
                while not stop.wait(2):
                    capture()

            sampler = threading.Thread(target=periodically, name='backtest-counters')
            sampler.start()
            try:
                yield
            finally:
                stop.set()
                sampler.join()
                capture()
    finally:
        query.close()


def _run_stage(phase, capsule, output, log, *, baseline_src, install_src):
    from quant_research_backtest_service.child import _environment
    from quant_research_backtest_service.protocol import canonical_bytes, parse_json

    execution = dict(capsule['execution'])
    process = execution.pop('process_environment', None)
    environment = _environment(process if process is not None else {'PYTHONHASHSEED': '0'}, True, baseline_src)
    environment['PYTHONPATH'] = os.pathsep.join(map(str, (baseline_src, install_src)))
    env_probe = ('import os, pathlib, runpy, sys, quant_research as package; '
                 'assert pathlib.Path(package.__file__).resolve().is_relative_to(pathlib.Path(sys.argv.pop(1))); '
                 'runpy.run_module("quant_research_backtest_service.child", run_name="__main__", alter_sys=True)')
    with log.open('xb') as stderr:
        result = subprocess.run([sys.executable, '-s', '-B', '-c', env_probe, str(baseline_src), phase],
                                cwd=baseline_src, env=environment, input=canonical_bytes({**capsule, 'execution': execution,
                                'output': str(output)}), stdout=subprocess.PIPE, stderr=stderr, creationflags=NO_WINDOW)
    _check(result.returncode == 0, f'baseline {phase} failed; see {log}')
    return parse_json(result.stdout)


def _archive_readback(archive, digest, *, expected_bytes=None):
    from quant_research_backtest_service.protocol import member_name, parse_json

    payload = archive.resolve(digest).read_bytes()
    _check(sha256(payload).hexdigest() == digest and (expected_bytes is None or len(payload) == expected_bytes),
           'baseline archive bundle changed')
    bundle = parse_json(payload)
    items = bundle['files']
    _check(bundle['schema'] == 1 and isinstance(items, dict) and bool(items)
           and all(member_name(name) and type(item['byte_size']) is int and item['byte_size'] >= 0
                   for name, item in items.items()), 'baseline archive member manifest differs')
    members = archive.resolve_many(item['sha256'] for item in items.values())
    _check(all(members[item['sha256']].stat().st_size == item['byte_size'] for item in items.values()), 'baseline archive size differs')
    return items, len(payload)


def _baseline(archive, args, plan, output, *, consumer=None):
    from quant_research_backtest_service.protocol import account_matrix

    begin = perf_counter()
    replay = _run_stage('historical-replay', {'execution': plan['execution']}, output, output / 'historical-replay.log',
                        baseline_src=args.baseline_src, install_src=args.baseline_adapter / 'src')
    replay_elapsed = perf_counter() - begin
    begin = perf_counter()
    audit = _run_stage('historical-verify', {'execution': plan['execution'], 'receipt': replay}, output,
                       output / 'historical-verify.log', baseline_src=args.baseline_src, install_src=args.baseline_adapter / 'src')
    _check(account_matrix(audit['accounts'], bare=False) == account_matrix(plan['accounts'], bare=True), 'baseline account matrix differs')
    verify_elapsed = perf_counter() - begin
    begin = perf_counter()
    bundle = archive.freeze_tree(output)
    items, size = _archive_readback(archive, bundle['sha256'])
    stages = {'replay': replay_elapsed, 'verify': verify_elapsed, 'archive_readback': perf_counter() - begin}
    if consumer is not None:
        begin = perf_counter()
        verified, _ = _archive_readback(consumer, bundle['sha256'], expected_bytes=size)
        _check(verified == items, 'baseline consumer archive readback differs')
        stages['consumer_readback'] = perf_counter() - begin
    return replay, audit, items, stages


@contextmanager
def _loopback(api):
    from quant_research_backtest_service import api as service_api

    # Capture the real HTTPServer created by the installed wrapper. Only this
    # isolated arm process replaces its constructor, and only until it binds.
    constructor = service_api.HTTPServer
    ready = Future()

    def listen(address, handler):
        server = constructor(address, handler)
        ready.set_result(server)
        return server

    def run():
        try:
            service_api.serve(api, 0)
        except BaseException as exc:
            if not ready.done():
                ready.set_exception(exc)
            raise

    with ThreadPoolExecutor(max_workers=1, thread_name_prefix='benchmark-http') as pool:
        service_api.HTTPServer = listen
        task = pool.submit(run)
        try:
            server = ready.result()
        finally:
            service_api.HTTPServer = constructor
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            task.result()


def _http_service(api, worker, plan, auth, consumer):
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.cli import dispatch
    from quant_research_backtest_service.jobs import ACTIVE
    from quant_research_backtest_service.protocol import verify_attestation

    # The consumer trusts the benchmark worker's public key captured before any
    # HTTP response. Its CentralStore instance does its own catalog and CAS reads.
    public_key = worker.signing_key.public_key().public_bytes_raw().hex()
    settings = {'environment': worker.jobs.environment, 'trial_id': plan['trial_id'], 'task_id': plan['task_id'],
                'lane': plan['lane'], 'definition_sha256': plan['definition_sha256'], 'plan_revision': plan['plan_revision'],
                'expected_accounts': plan['accounts'], 'resolve_many': consumer.resolve_many,
                'build_sha256': worker.build_sha256, 'plan_sha256': canonical_hash(plan)}
    previous_token = os.environ.get('QR_BACKTEST_TOKEN')
    os.environ['QR_BACKTEST_TOKEN'] = auth
    try:
        with _loopback(api) as url, ThreadPoolExecutor(max_workers=1, thread_name_prefix='benchmark-worker') as pool:
            def call(action, **kwargs):
                return dispatch(argparse.Namespace(action=action, url=url, **kwargs))

            begin = perf_counter()
            submitted = call('submit', trial_id=plan['trial_id'], definition_sha256=plan['definition_sha256'],
                             idempotency_key=uuid.uuid4().hex)
            _check(submitted['state'] == 'queued', 'loopback service did not accept a fresh job')
            intake = perf_counter() - begin
            pending = pool.submit(worker.step)
            run_id = submitted['run_id']
            polls = 0
            while True:
                status = call('status', run_id=run_id)
                polls += 1
                _check(status['run_id'] == run_id, 'status returned a different loopback job')
                if status['state'] not in ACTIVE:
                    break
                if pending.done():
                    _check(pending.result() is not None, 'benchmark worker found no queued job')
                sleep(STATUS_POLL_SECONDS)
            _check(status['state'] == 'succeeded', f'loopback service job failed: {status["state"]}, {status["failure"]}')
            terminal = perf_counter()
            envelope = call('result', run_id=run_id)
            retrieved = perf_counter()
            signed = verify_attestation(envelope, {worker.key_id: public_key}, run_id=run_id, **settings)
            verified = perf_counter()
            result = pending.result()
            _check(result is not None and result['run_id'] == run_id and result['attestation'] == envelope,
                   'loopback result differs from the worker-signed receipt')
            return result, signed, {'intake': intake, 'submit_through_status': terminal - begin,
                                    'status_polls': polls, 'result_retrieval': retrieved - terminal,
                                    'consumer_readback': verified - retrieved, 'submit_through_consumer': verified - begin}
    finally:
        if previous_token is None:
            os.environ.pop('QR_BACKTEST_TOKEN', None)
        else:
            os.environ['QR_BACKTEST_TOKEN'] = previous_token


def _service(archive, jobs, plan, build, output, *, consumer=None, intake_jobs=None):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from quant_research_backtest_service.api import BacktestAPI
    from quant_research_backtest_service.protocol import PlanRegistry
    from quant_research_backtest_service.worker import Worker

    registry = PlanRegistry([plan])
    signer = Ed25519PrivateKey.generate()
    worker = Worker(jobs, registry, archive, work_root=output, build_sha256=build, key_id='performance-engineering',
                    signing_key=signer)
    auth = uuid.uuid4().hex
    principal = plan['principals'][0]
    api = BacktestAPI(intake_jobs if intake_jobs is not None else jobs, registry,
                      {principal: sha256(auth.encode('ascii')).hexdigest()})
    if consumer is not None:
        result, signed, stages = _http_service(api, worker, plan, auth, consumer)
    else:
        result, signed, stages = _internal_service(api, worker, plan, auth)
    stored = output / jobs.environment / result['run_id']
    replay = _load(stored / 'replay.json')['payload']
    verification = _load(stored / 'verification.json')['payload']
    audit = verification['report']
    _check(audit['evaluation'] == signed['evaluation'], 'sealed service evaluation differs from audited output')
    return replay['receipt'], audit, verification['files'], {**stages, 'replay': replay['replay_seconds'],
            'verify_with_checkpoint_hashes': verification['verification_seconds'], 'seal': result['stage_seconds']}


def _internal_service(api, worker, plan, auth):
    from quant_research_backtest_service.protocol import canonical_bytes

    begin = perf_counter()
    status, submitted = api.dispatch('POST', '/runs', 'Bearer ' + auth, canonical_bytes(
        {'trial_id': plan['trial_id'], 'definition_sha256': plan['definition_sha256'], 'idempotency_key': uuid.uuid4().hex}))
    _check(status == 202, 'service did not accept a new job')
    intake = perf_counter() - begin
    result = worker.step()
    _check(result is not None and result['run_id'] == submitted['run_id'] and result['state'] == 'succeeded',
           f'service job did not succeed: {result and (result["state"], result["failure"])}')
    elapsed = perf_counter() - begin
    return result, result['attestation']['manifest'], {'intake': intake, 'intake_through_seal': elapsed}


def _arm(args):
    from quant_research.adapters.central import CentralStore
    from quant_research.core.experiment import canonical_hash
    from quant_research_backtest_service.jobs import MySQLJobs
    from quant_research_signal_runtime.observation import observe_process

    install = _load(args.install / 'installation.json')
    build = install['build_sha256']
    plan = _load(args.plan)
    _check_plan(plan, build)
    _check_output(args.out, args.install, install)
    _check(args.namespace and re.fullmatch(r'qr_bt_perf_[0-9a-f]{10}_[1-9][0-9]*_', args.namespace),
           'benchmark arm requires its own randomly generated test catalog prefix')
    import quant_research as package
    expected_src = args.baseline_src if args.arm == 'A' else args.install / 'src'
    _check(Path(package.__file__).resolve().is_relative_to(expected_src), 'benchmark imported the wrong accounting source')
    if args.arm == 'B':
        from quant_research_backtest_service.worker import runtime_build_sha256
        _check(runtime_build_sha256() == build, 'protected installed runtime differs')
    placement = _place(args.cpu)
    archive_root, output = args.out / 'archive', args.out / 'work'
    archive_root.mkdir(exist_ok=False)
    output.mkdir(exist_ok=False)
    store = CentralStore(prefix=args.namespace, archive_root=archive_root)
    store.initialize()
    consumer = CentralStore(prefix=args.namespace, archive_root=archive_root) if args.mode == 'http' else None
    intake_store = CentralStore(prefix=args.namespace, archive_root=archive_root) if consumer is not None else store
    jobs = MySQLJobs(store, 'engineering-performance')
    if args.arm == 'B':
        jobs.initialize()
    initial_cpu = _system_cpu()
    started = datetime.now(timezone.utc).isoformat()
    with observe_process() as process_tree:
        began = perf_counter()
        if args.arm == 'A':
            replay, audit, objects, stages = _baseline(store, args, plan, output, consumer=consumer)
        else:
            replay, audit, objects, stages = _service(store, jobs, plan, build, output, consumer=consumer,
                                                      intake_jobs=MySQLJobs(intake_store, jobs.environment))
        enclosure_wall = perf_counter() - began
    wall = enclosure_wall if args.arm == 'A' else stages.get('submit_through_consumer', stages.get('intake_through_seal'))
    ended = datetime.now(timezone.utc).isoformat()
    final_cpu = _system_cpu()
    cpu = [(b - a) / 10**7 for a, b in zip(initial_cpu, final_cpu)]
    roles = sorted(tuple(item[k] for k in ('role', 'cohort', 'scenario')) for item in audit['accounts'])
    artifact_sizes = [item['byte_size'] if 'byte_size' in item else item['bytes'] for item in objects.values()]
    unique_sizes = {item['sha256']: size for item, size in zip(objects.values(), artifact_sizes)}
    children = [stage.get('process_placement') for stage in (replay, audit)]
    _check(all(child and child['status'] in ('applied', 'homogeneous') and child['eco_qos_disabled']
               and child.get('affinity_mask', child['previous_mask']) == placement['requested_mask']
               for child in children), 'historical child did not retain the frozen CPU placement')
    _check(replay['new_accounts'] > 0 and replay.get('reused_verified_accounts', 0) == 0
           and all(item.get('origin', 'fresh_replay') == 'fresh_replay' for item in replay['accounts'].values()),
           'benchmark arm did not freshly compute its complete account workload')
    return {'arm': args.arm, 'mode': args.mode, 'started_at': started, 'finished_at': ended, 'wall_seconds': wall, 'stages': stages,
            'placement': placement, 'child_placement': children, 'process_tree': process_tree,
            'engine_path': str(Path(package.__file__).resolve()), 'scope': replay['replay_input'],
            'accounting_seconds': replay['wall_seconds'] + audit['wall_seconds'],
            'accounting_cpu_seconds': replay['cpu_seconds'] + audit['cpu_seconds'],
            'system_nonidle_core_seconds': max(0, cpu[1] + cpu[2] - cpu[0]), 'system_idle_core_seconds': cpu[0],
            'new_accounts': replay['new_accounts'], 'accounts_per_wall_second': replay['new_accounts'] / wall,
            'roles': roles, 'evaluation_sha256': canonical_hash(audit['evaluation']),
            'arm_enclosure_seconds': enclosure_wall, 'artifact_members': len(objects), 'artifact_member_bytes': sum(artifact_sizes),
            'fresh_cas_objects_excluding_bundle': len(unique_sizes), 'fresh_cas_bytes_excluding_bundle': sum(unique_sizes.values()),
            'central_io': store.measurements,
            'consumer_central_io': consumer.measurements if consumer is not None else None,
            'intake_central_io': intake_store.measurements if args.arm == 'B' and intake_store is not store else None,
            'store_prefix': args.namespace}


def _arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('plan', 'install', 'baseline-src', 'out'):
        parser.add_argument('--' + option, type=Path, required=True)
    parser.add_argument('--baseline-adapter', type=Path,
                        help='Retained engineering release with an adapter compatible with the original accounting source')
    parser.add_argument('--cpu', required=True, type=int)
    parser.add_argument('--blocks', type=int, default=1)
    parser.add_argument('--limit-gib', type=int, default=8)
    parser.add_argument('--minimum-available-gib', type=int, default=4)
    parser.add_argument('--mode', choices=('internal', 'http'), default='internal',
                        help='internal submit-to-seal timing or real loopback submit/status/result and consumer readback')
    parser.add_argument('--check-only', action='store_true')
    parser.add_argument('--share-service-slot', action='store_true',
                        help='Reserve the installed engineering worker slot across this comparison')
    parser.add_argument('--arm', choices=('A', 'B'), help=argparse.SUPPRESS)
    parser.add_argument('--namespace', help=argparse.SUPPRESS)
    args = parser.parse_args()
    for key in ('plan', 'install', 'baseline_src', 'out'):
        setattr(args, key, getattr(args, key).resolve())
    args.baseline_adapter = (args.baseline_adapter or args.install).resolve()
    return args


def _installed_build(install):
    source = install / 'src'
    program = ('import pathlib, sys, quant_research_backtest_service.worker as w;'
               'assert pathlib.Path(w.__file__).resolve().is_relative_to(pathlib.Path(sys.argv[1]));'
               'print(w.runtime_build_sha256())')
    env = {**os.environ, 'PYTHONPATH': str(source), 'PYTHONNOUSERSITE': '1', 'PYTHONDONTWRITEBYTECODE': '1'}
    return subprocess.check_output([sys.executable, '-s', '-B', '-c', program, str(source)], cwd=source,
                                   env=env, text=True, creationflags=NO_WINDOW).strip()


def main():
    args = _arguments()
    if args.arm:
        _write(args.out / 'receipt.json', _arm(args))
        return
    _check(args.blocks > 0 and args.limit_gib > 0 and args.minimum_available_gib > 0, 'invalid benchmark limits')
    install = _load(args.install / 'installation.json')
    plan = _load(args.plan)
    _check_plan(plan, install['build_sha256'])
    _check(not args.out.exists(), 'benchmark output directory must be fresh')
    share = Path(_check_output(args.out, args.install, install)).anchor
    baseline = _baseline_lock(args.baseline_src)
    _check(_installed_build(args.install) == install['build_sha256'], 'protected install does not match the frozen build')
    a_install = _load(args.baseline_adapter / 'installation.json')
    _check(a_install['environment'] == 'engineering' and (args.baseline_adapter == args.install
           or _installed_build(args.baseline_adapter) == a_install['build_sha256']), 'baseline adapter release differs')
    benchmark = {'baseline_commit': BASELINE, 'baseline_src': str(args.baseline_src), 'baseline_files': baseline,
                 'adapter_source_sha256': {p.name: _sha_file(p) for p in (args.install / 'src' / 'quant_research_backtest_service')
                                           .glob('historical_replay*.py')},
                 'plan_sha256': _sha_file(args.plan), 'build_sha256': install['build_sha256'], 'order': list('ABBA' * args.blocks),
                 'baseline_adapter': str(args.baseline_adapter), 'baseline_adapter_build_sha256': a_install['build_sha256'],
                 'mode': args.mode, 'status_poll_seconds': STATUS_POLL_SECONDS if args.mode == 'http' else None,
                 'cpu': args.cpu, 'memory_limit_gib': args.limit_gib, 'minimum_available_gib': args.minimum_available_gib,
                 'cache_condition': 'verified book reuse disabled; fresh account output and empty per-arm archive/catalog; '
                                    'inherited OS and NAS read caches unobservable',
                 'boundaries': {'accounting': 'native replay and full independent N/exact golden readback',
                                'whole_path': ('A runs frozen account code, archives, and passes an independent full readback. '
                                               'B uses the installed loopback client and server to submit, poll, retrieve, and '
                                               'independently verify the signed result and complete archive.' if args.mode == 'http' else
                                               'A archives and reads every member; B uses in-process intake through worker seal.'),
                                'historical_provenance': 'Original campaign walls, where recorded, cover a different workflow and '
                                                         'are excluded from A/B. Signal formation scope is in each arm receipt.',
                                'system_scope': 'Workstation-only job-tree CPU and commit; whole-host CPU and shared SMB samples '
                                                'include other work. Remote server CPU and memory are unmeasured.',
                                'memory': 'Windows job committed-memory ceiling, sampled tree RSS, and physical-memory '
                                          'launch check and subsequent samples are different measures.'}}
    if args.check_only:
        query = _WindowsCounters(share, args.cpu)
        try:
            benchmark['telemetry'] = {'share': share, 'available': sorted(query.handles), 'unavailable': query.unavailable}
        finally:
            query.close()
        print(json.dumps({key: value for key, value in benchmark.items() if key != 'baseline_files'}, indent=2))
        return
    if args.share_service_slot:
        from quant_research.adapters.central import CentralStore
        from quant_research_backtest_service.jobs import MySQLJobs

        _check(install['environment'] == 'engineering' and install['store_prefix'] == 'qr_bt_eng_',
               'only the local engineering service slot can be reserved')
        store = CentralStore(prefix=install['store_prefix'], archive_root=install['archive_root'])
        jobs = MySQLJobs(store, install['environment'])
        started = perf_counter()
        with store.connection() as connection, connection.cursor() as cursor:
            # A waiting lock request gets a turn between funded jobs, including on a continuously busy queue.
            while True:
                cursor.execute('SELECT GET_LOCK(%s,5)', (jobs.lock,))
                acquired = cursor.fetchone()[0]
                _check(acquired is not None, 'cannot reserve the engineering worker slot')
                if acquired:
                    break
            try:
                benchmark['engineering_worker_slot'] = {'wait_seconds': perf_counter() - started,
                    'acquired_at': datetime.now(timezone.utc).isoformat(), 'lock': jobs.lock}
                _run_blocks(args, benchmark, baseline, share, install)
            finally:
                cursor.execute('SELECT RELEASE_LOCK(%s)', (jobs.lock,))
                _check(cursor.fetchone()[0] == 1, 'engineering worker slot lost during measurement')
        return
    _run_blocks(args, benchmark, baseline, share, install)


def _run_blocks(args, benchmark, baseline, share, install):
    args.out.mkdir(parents=True, exist_ok=False)
    _write(args.out / 'preflight.json', benchmark)
    namespace = 'qr_bt_perf_' + uuid.uuid4().hex[:10]
    keeper = HERE.with_name('limited_replay.py')
    receipts = []
    for index, arm in enumerate(benchmark['order'], 1):
        arm_dir = args.out / f'{index:02d}-{arm}'
        arm_dir.mkdir()
        path_order = [args.baseline_src, args.baseline_adapter / 'src'] if arm == 'A' else [args.install / 'src']
        env = {**os.environ, 'PYTHONPATH': os.pathsep.join(map(str, path_order)), 'PYTHONNOUSERSITE': '1',
               'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
        if args.mode == 'http':
            env['NO_PROXY'] = '127.0.0.1'
        launch = [sys.executable, '-B', str(keeper), '--memory-limit-gib', str(args.limit_gib), '--minimum-available-gib',
                  str(args.minimum_available_gib), '--receipt', str(arm_dir / 'resources.json'), str(HERE), '--', '--arm', arm,
                  '--namespace', f'{namespace}_{index}_', '--cpu', str(args.cpu), '--plan', str(args.plan),
                  '--install', str(args.install), '--baseline-src', str(args.baseline_src), '--out', str(arm_dir),
                  '--mode', args.mode, '--baseline-adapter', str(args.baseline_adapter)]
        begin = perf_counter()
        with _observe(arm_dir, share, args.cpu), (arm_dir / 'stdout.log').open('xb') as stdout, \
                (arm_dir / 'stderr.log').open('xb') as stderr:
            process = subprocess.run(launch, env=env, cwd=path_order[0], stdout=stdout, stderr=stderr, creationflags=NO_WINDOW)
        _write(arm_dir / 'launcher.json', {'exit_code': process.returncode, 'seconds': perf_counter() - begin})
        _check(process.returncode == 0, f'ABBA interrupted at {arm_dir}')
        measured = _load(arm_dir / 'receipt.json')
        resources = _load(arm_dir / 'resources.json')
        cpu = resources['job_cpu']
        measured['local_job_tree_cpu_seconds'] = (cpu['kernel_seconds'] + cpu['user_seconds'] if cpu is not None else None)
        measured['resource_guard'] = resources
        keys = ('scope', 'new_accounts', 'roles', 'evaluation_sha256')
        _check(not receipts or all(measured[key] == receipts[0][key] for key in keys), f'finance or work differs at {arm_dir}')
        receipts.append(measured)
        print(json.dumps({'completed': arm_dir.name, 'wall_seconds': measured['wall_seconds']}), flush=True)
    _check(baseline == _baseline_lock(args.baseline_src) and benchmark['plan_sha256'] == _sha_file(args.plan)
           and _installed_build(args.install) == install['build_sha256'], 'frozen benchmark input changed')
    if args.baseline_adapter != args.install:
        _check(_installed_build(args.baseline_adapter) == benchmark['baseline_adapter_build_sha256'],
               'baseline adapter changed during measurement')
    medians = {metric: {arm: statistics.median(r[metric] for r in receipts if r['arm'] == arm) for arm in 'AB'}
               for metric in ('accounting_seconds', 'accounting_cpu_seconds', 'wall_seconds', 'local_job_tree_cpu_seconds')
               if all(r[metric] is not None for r in receipts)}
    total_cpu = {arm: sum(r['local_job_tree_cpu_seconds'] for r in receipts if r['arm'] == arm) for arm in 'AB'} \
        if 'local_job_tree_cpu_seconds' in medians else None
    _write(args.out / 'summary.json', {'mode': args.mode, 'medians': medians, 'local_job_tree_cpu_totals_seconds': total_cpu,
           'local_job_tree_cpu_all_arms_seconds': sum(total_cpu.values()) if total_cpu is not None else None,
           'B_over_A': {key: value['B'] / value['A'] if value['A'] else None for key, value in medians.items()},
           'arms': receipts, 'whole_path_note': benchmark['boundaries']['whole_path']})


if __name__ == '__main__':
    main()
