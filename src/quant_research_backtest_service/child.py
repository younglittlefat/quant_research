"""Fixed child entry points for historical process identity and native signal isolation."""

from contextlib import contextmanager, redirect_stdout
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from .protocol import ServiceError, canonical_bytes, parse_json, require


PROCESS_KEYS = ('PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS')
HOST_KEYS = ('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'TEMP', 'TMP', 'TMPDIR',
             'PROCESSOR_ARCHITECTURE', 'PROCESSOR_ARCHITEW6432')


def _environment(config, historical, root):
    require(isinstance(config, dict) and set(config) <= set(PROCESS_KEYS), 'invalid_historical_process_config')
    env = {name: os.environ[name] for name in HOST_KEYS if name in os.environ}
    env.update(PYTHONPATH=str(root), PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    for key, value in config.items():
        if value is None:
            continue
        require(isinstance(value, str) and re.fullmatch(r'(?:0|[1-9][0-9]{0,9})', value) is not None
                and (int(value) <= 2**32 - 1 if key == 'PYTHONHASHSEED' else 0 < int(value) <= 1024),
                'invalid_historical_process_config')
        env[key] = value
    if historical:
        names = ('MYSQL_HOST', 'MYSQL_PORT', 'MYSQL_USER', 'MYSQL_PASSWORD', 'MYSQL_DATABASE', 'BT_ARCHIVE_ROOT')
        for name in names:
            source = 'QR_BACKTEST_READ_' + name
            if os.environ.get(source):
                env[name] = os.environ[source]
    return env


def call(operation, payload, log, *, config=None):
    root = Path(__file__).resolve().parents[1]
    env = _environment(config if config is not None else {'PYTHONHASHSEED': '0'}, operation.startswith('historical-'), root)
    python = Path(sys.executable)
    if python.name.lower() == 'pythonw.exe':
        python = python.with_name('python.exe')
    with log.open('ab') as stderr:
        result = subprocess.run([str(python), '-s', '-m', __name__, operation], cwd=root, env=env,
                                input=canonical_bytes(payload), stdout=subprocess.PIPE, stderr=stderr,
                                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0, check=False)
    if result.returncode != 0:
        raise ServiceError(operation.replace('-', '_') + '_child_failed', 503)
    return parse_json(result.stdout)


@contextmanager
def isolated_profile(attempt):
    """Supply an empty settings directory for frozen libraries that call Path.home()."""
    with TemporaryDirectory(prefix=".child-profile-", dir=attempt.parent) as temp:
        profile = Path(temp).resolve()
        if profile.parent != attempt.parent.resolve():
            raise ValueError("Child profile escaped the job directory")
        values = {"HOME": temp, "USERPROFILE": temp, "APPDATA": str(profile / "Roaming"),
                  "LOCALAPPDATA": str(profile / "Local")}
        (profile / "Roaming").mkdir()
        (profile / "Local").mkdir()
        prior = {key: os.environ.get(key) for key in values}
        os.environ.update(values)
        try:
            yield profile
        finally:
            for key, value in prior.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def _main():
    operation, = sys.argv[1:]
    packet = parse_json(sys.stdin.buffer.read())
    with redirect_stdout(sys.stderr):
        if operation in ('historical-replay', 'historical-verify', 'aer-replay', 'aer-verify',
                         't43-replay', 't43-verify', 'fire53-replay', 'fire53-verify',
                         'fire-reserve-replay', 'fire-reserve-verify', 'recent54-replay', 'recent54-verify',
                         'fire-history-cost-replay', 'fire-history-cost-verify',
                         'trend-history-cost-replay', 'trend-history-cost-verify'):
            if operation.startswith('recent54-'):
                from .historical_trend_recent import replay, verify
            elif operation.startswith('t43-'):
                from .t43_reconstruction import replay, verify
            elif operation.startswith('aer-'):
                from .aer_reconstruction import replay, verify
            elif operation.startswith('fire53-'):
                from .historical_fire53 import replay, verify
            elif operation.startswith('fire-reserve-'):
                from .historical_fire_reserve import replay, verify
            elif operation.startswith('fire-history-cost-'):
                from .historical_replay import replay_fire_cost as replay, verify_fire_cost as verify
            elif operation.startswith('trend-history-cost-'):
                from .historical_replay import replay_trend_cost as replay, verify_trend_cost as verify
            else:
                from .historical_replay import replay_historical as replay, verify_historical as verify
            from quant_research.adapters.placement import apply as place
            from quant_research.adapters.storage import json_value
            placement = place()
            args = packet['execution'], Path(packet['output'])
            options = {'source_scratch': Path(packet['source_scratch'])} if 'source_scratch' in packet else {}
            with isolated_profile(args[1]):
                result = replay(*args, **options) if operation.endswith('-replay') else verify(*args, packet['receipt'], **options)
            result = json_value({**result, 'process_placement': placement})
        elif operation == 'native-signal':
            from .listed_cash_runner import generate_native_signal
            result = generate_native_signal(packet)
        elif operation == 'dividend-core-signal':
            from quant_research_signals.dividend_core_satellite import form_signals
            result = form_signals(packet)
        else:
            raise ServiceError('unknown_worker_operation')
    sys.stdout.buffer.write(canonical_bytes(result))


if __name__ == '__main__':
    _main()
