"""Exercise the installed host without opening a service connection."""

import json
import os
from pathlib import Path
from shutil import copy2
import subprocess
import sys

import pytest

from ops.backtest_service.host import WORKER_THREAD_VARS


REPO = Path(__file__).resolve().parents[1]
SEED = '42'
BUILD = 'a' * 64


def _installation(tmp_path, profile=None):
    for origin in ('ops/backtest_service/host.py', 'tools/hidden_task_runner.py'):
        copy2(REPO / origin, tmp_path)
    settings = {'build_sha256': BUILD, 'archive_root': str(tmp_path), 'store_prefix': 'qr_fixture_',
                'work_root': str(tmp_path), 'port': 18766, 'key_id': 'fixture', 'key_file': 'unused'}
    if profile is not None:
        settings['worker_environment'] = profile
    (tmp_path / 'installation.json').write_text(json.dumps(settings), encoding='utf-8')
    src = tmp_path / 'src'
    for name in ('quant_research_backtest_service', 'quant_research', 'quant_research/adapters'):
        path = src / name
        path.mkdir(parents=True, exist_ok=True)
        (path / '__init__.py').touch()
    (src / 'quant_research/adapters/central.py').write_text('class CentralStore:\n    pass\n', encoding='utf-8')
    service = src / 'quant_research_backtest_service'
    (service / 'worker.py').write_text(f'def runtime_build_sha256():\n    return {BUILD!r}\n', encoding='utf-8')
    (service / 'cli.py').write_text(f'''
import json
import os
from pathlib import Path
import time

def configure(commands):
    actions = commands.add_parser('backtest').add_subparsers(required=True)
    for action in ('worker', 'serve'):
        parser = actions.add_parser(action)
        for option in ('--config', '--key-id', '--private-key-file', '--work-root', '--port'):
            parser.add_argument(option)

def dispatch(args):
    result = {{'pid': os.getpid(), 'probe': hash('quant-research-native-execution-v1'),
               'seed': os.environ.get('PYTHONHASHSEED'),
               'threads': {{key: os.environ.get(key) for key in {WORKER_THREAD_VARS!r}}}}}
    if Path(args.config).with_name('hold-worker').is_file():
        print(json.dumps(result), flush=True)
        time.sleep(300)
    return result
''', encoding='utf-8')
    return tmp_path


def _start(install, seed, action='worker'):
    env = {**os.environ, 'PYTHONHASHSEED': seed, **dict.fromkeys(WORKER_THREAD_VARS, '7')}
    return subprocess.Popen([sys.executable, '-s', '-B', str(install / 'host.py'), str(install), action],
                            cwd=install, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def _probe(install, seed, action='worker'):
    with _start(install, seed, action) as host:
        stdout, stderr = host.communicate(timeout=20)
        assert host.returncode == 0, stderr
        return host.pid, json.loads(stdout)


def test_configured_worker_starts_with_same_hash_probe_across_independent_hosts(tmp_path):
    profile = {'PYTHONHASHSEED': SEED, **dict.fromkeys(WORKER_THREAD_VARS, '1')}
    install = _installation(tmp_path, profile)
    _, first = _probe(install, '17')
    _, second = _probe(install, '29')
    expected = subprocess.check_output([sys.executable, '-c', "print(hash('quant-research-native-execution-v1'))"],
                                       env={**os.environ, 'PYTHONHASHSEED': SEED}, text=True)
    assert first['pid'] != second['pid']
    assert first['probe'] == second['probe'] == int(expected)
    assert first['seed'] == second['seed'] == SEED
    assert first['threads'] == second['threads'] == dict.fromkeys(WORKER_THREAD_VARS, '1')
    pid, server = _probe(install, '17', 'serve')
    assert server['pid'] == pid and server['seed'] == '17'
    assert server['threads'] == dict.fromkeys(WORKER_THREAD_VARS, '7')


def test_legacy_installation_preserves_worker_launch_and_inherited_environment(tmp_path):
    install = _installation(tmp_path)
    pid, observed = _probe(install, '17')
    assert observed['pid'] == pid and observed['seed'] == '17'
    assert observed['threads'] == dict.fromkeys(WORKER_THREAD_VARS, '7')


@pytest.mark.skipif(os.name != 'nt', reason='Windows job ownership')
def test_stopping_configured_host_ends_owned_worker(tmp_path):
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.TerminateProcess.argtypes = (wintypes.HANDLE, wintypes.UINT)

    install = _installation(tmp_path, {'PYTHONHASHSEED': SEED})
    (install / 'hold-worker').touch()
    with _start(install, '17') as host:
        pid = json.loads(host.stdout.readline())['pid']
        assert pid != host.pid
        worker = kernel.OpenProcess(0x00100001, False, pid)
        assert worker
        try:
            host.kill()
            host.wait(timeout=10)
            assert kernel.WaitForSingleObject(worker, 5000) == 0
        finally:
            if kernel.WaitForSingleObject(worker, 0) != 0:
                kernel.TerminateProcess(worker, 1)
            kernel.CloseHandle(worker)
