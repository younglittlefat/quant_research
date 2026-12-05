"""Check native and legacy launch definitions without registering scheduled tasks."""

from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


REPO = Path(__file__).resolve().parents[1]
PYTHON = Path('D:/miniconda3/envs/backtesting/python.exe')


@pytest.mark.parametrize('shell', ['pwsh', 'powershell'])
def test_start_uses_frozen_no_window_launcher_and_native_service_arguments(tmp_path, shell):
    if os.name != 'nt' or not shutil.which(shell) or not PYTHON.with_name('pythonw.exe').is_file():
        pytest.skip('requires Windows PowerShell and the installed backtesting launcher')

    probe = tmp_path / 'check-start.ps1'
    probe.write_text('''$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$scheduled = [System.Collections.Generic.List[object]]::new()
$started = [System.Collections.Generic.List[string]]::new()
$triggers = [System.Collections.Generic.List[string]]::new()
function Get-ScheduledTask {
    [CmdletBinding()] param([string]$TaskName)
    if ($TaskName -ceq $env:QR_TEST_EXISTING_TASK) { return @{ name = $TaskName } }
}
function New-ScheduledTaskAction($Execute, $Argument, $WorkingDirectory) {
    @{ executable = $Execute; arguments = $Argument; directory = $WorkingDirectory }
}
function New-ScheduledTaskPrincipal { 'fixture principal' }
function New-ScheduledTaskSettingsSet { 'fixture settings' }
function Register-ScheduledTask($TaskName, $Action, $Principal, $Settings, $Description) {
    $scheduled.Add(@{ name = $TaskName; action = $Action })
}
function Start-ScheduledTask($TaskName) { $started.Add($TaskName) }
function New-ScheduledTaskTrigger { 'fixture logon trigger' }
function Set-ScheduledTask($TaskName, $Trigger) { $triggers.Add($TaskName) }
$failure = ''
try { & $env:QR_TEST_START -Release $env:QR_TEST_RELEASE -Python $env:QR_TEST_PYTHON -AtLogon | Out-Null }
catch { $failure = $_.Exception.Message }
@{ scheduled = $scheduled; started = $started; triggers = $triggers; failure = $failure } | ConvertTo-Json -Depth 6
''', encoding='utf-8')

    def invoke(release, existing=''):
        env = dict(os.environ, QR_TEST_START=str(REPO / 'ops/backtest_service/start.ps1'),
                   QR_TEST_RELEASE=str(release), QR_TEST_PYTHON=str(PYTHON), QR_TEST_EXISTING_TASK=existing)
        env.pop('PSMODULEPATH', None)
        result = subprocess.run([shell, '-NoProfile', '-File', str(probe)], env=env, cwd=tmp_path,
                                capture_output=True, check=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
        return json.loads(result.stdout)

    def launch_args(release, expected, rust):
        result = invoke(release)
        assert not result['failure'], result['failure']
        namespace = 'rust-fixture' if rust else 'legacy-fixture'
        names = [f'QuantResearch-BacktestEngineering-{namespace}-{action}' for action in expected]
        assert [entry['name'] for entry in result['scheduled']] == result['started'] == result['triggers'] == names
        for (kind, target), scheduled in zip(expected.items(), result['scheduled']):
            action = scheduled['action']
            assert Path(action['executable']) == PYTHON.with_name('pythonw.exe')
            assert Path(action['directory']) == release
            control = release / f'{kind}-logs'
            runner = (control if rust else release) / 'hidden_task_runner.py'
            assert runner.read_bytes() == (REPO / 'tools/hidden_task_runner.py').read_bytes()
            arguments = ('-B', runner, '--stdout', control / 'scheduled-launcher.stdout.log', '--stderr',
                         control / 'scheduled-launcher.stderr.log', '--sha256', sha256(runner.read_bytes()).hexdigest(),
                         '--', *target)
            assert action['arguments'] == ' '.join(f'"{argument}"' for argument in arguments)

    rust = tmp_path / 'native release'
    rust.mkdir()
    executable = rust / 'qr-backtest.exe'
    executable.write_bytes(b'scheduled-action fixture, never executed')
    config = rust / 'config.json'
    config.write_text('{}', encoding='utf-8')
    install = rust / 'installation.json'
    settings = dict(environment='engineering', store_prefix='qr_bt_eng_rust_fixture_', port=18765,
                    rust_engineering_root_identity={'volume_serial': 1, 'file_index': 2},
                    build_sha256=sha256(executable.read_bytes()).hexdigest())
    install.write_text(json.dumps(settings), encoding='utf-8')
    launch_args(rust, {'serve': (executable, 'serve', config, 18765), 'worker': (executable, 'worker', config, rust)},
                rust=True)

    occupied = invoke(rust, existing='QuantResearch-BacktestEngineering-rust-fixture-worker')
    assert not occupied['scheduled'] and 'Task already registered' in occupied['failure']
    install.write_text(json.dumps(dict(settings, store_prefix='qr_bt_eng_')), encoding='utf-8')
    retained = invoke(rust)
    assert not retained['failure'], retained['failure']
    assert retained['started'] == ['QuantResearch-BacktestEngineering-serve', 'QuantResearch-BacktestEngineering-worker']
    install.write_text(json.dumps(dict(settings, store_prefix='qr_archive_fixture_')), encoding='utf-8')
    unregistered = invoke(rust)
    assert not unregistered['scheduled'] and 'registered engineering installation' in unregistered['failure']
    install.write_text(json.dumps(dict(settings, build_sha256='0' * 64)), encoding='utf-8')
    changed = invoke(rust)
    assert not changed['scheduled'] and 'executable build differs' in changed['failure']

    legacy = tmp_path / 'legacy release'
    legacy.mkdir()
    host = legacy / 'host.py'
    host.touch()
    shutil.copyfile(REPO / 'tools/hidden_task_runner.py', legacy / 'hidden_task_runner.py')
    (legacy / 'installation.json').write_text('{"store_prefix":"qr_bt_eng_legacy_fixture_"}', encoding='utf-8')
    launch_args(legacy, {kind: (PYTHON, '-s', '-B', host, legacy, kind) for kind in ('serve', 'worker')}, rust=False)
