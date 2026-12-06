"""Isolated Windows client contract for a service release without Python source."""

from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
from threading import Thread

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from quant_research.adapters.central import CentralStore
from quant_research_backtest_service.protocol import canonical_bytes, plan_filename, sign_manifest


REPO = Path(__file__).resolve().parents[1]
PYTHON = Path('D:/miniconda3/envs/backtesting/python.exe')


def test_native_plans_distinguish_unmigrated_routes(tmp_path):
    binary = os.environ.get('QR_TEST_NATIVE_EXECUTABLE')
    if os.name != 'nt' or not binary or not Path(binary).is_file() or not shutil.which('pwsh'):
        pytest.skip('requires a freshly built native service')
    release = tmp_path / 'QuantResearch/BacktestEngineering/releases/native'
    plans = release / 'plans'
    plans.mkdir(parents=True)
    for name in ('src/quant_research/cli.py', 'src/quant_research_backtest_service/protocol.py'):
        path = release / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('', encoding='utf-8')
    executable = release / 'qr-backtest.exe'
    shutil.copyfile(binary, executable)
    build = sha256(executable.read_bytes()).hexdigest()
    settings = {'schema': 1, 'environment': 'engineering', 'port': 1, 'build_sha256': build,
                'key_file': str(release / 'signer.hex')}
    (release / 'installation.json').write_bytes(canonical_bytes(settings))
    common = {'schema': 'qr-backtest-plan-v1', 'task_id': 'task', 'lane': 'adaptive_etf_rotation',
              'definition_sha256': 'a' * 64, 'plan_revision': 'b' * 64, 'build_sha256': build,
              'principals': ['research'], 'runner': 'aer_reconstruction',
              'accounts': [{'role': 'candidate', 'cohort': 'continuous', 'scenario': 'normal'}],
              'disclosure': 'owner'}
    for trial, runner, execution in (
        ('supported', 'aer_reconstruction', {'schema': 'aer_reconstruction_v1', 'original_comparison': False}),
        ('with-original', 'aer_reconstruction', {'schema': 'aer_reconstruction_v1', 'original_comparison': True}),
        ('not-migrated', 't43_reconstruction', {'schema': 't43_reconstruction_v1'}),
    ):
        plan = {**common, 'trial_id': trial, 'runner': runner, 'execution': execution}
        (plans / plan_filename(trial, plan['definition_sha256'])).write_bytes(canonical_bytes(plan))
    env = dict(os.environ, LOCALAPPDATA=str(tmp_path), QR_BACKTEST_RELEASE_NAME='native')
    env.pop('QR_BACKTEST_INSTANCE', None)
    result = subprocess.run(['pwsh', '-NoProfile', '-File', str(REPO / 'ops/backtest_service/client.ps1'), 'plans'],
                            env=env, capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0, result.stderr.decode('utf-8', errors='replace')
    assert {row['trial_id']: row['rust_route'] for row in json.loads(result.stdout)} == {
        'supported': 'available_for_preflight', 'with-original': 'available_for_preflight',
        'not-migrated': 'not_migrated'}


def receipt_fixture(release, server_port, database, identity, *, legacy=True):
    release.mkdir()
    archive = release / 'archive'
    settings = dict(schema=1, environment='engineering', port=server_port, archive_root=str(archive),
                    store_prefix=f'qr_bt_eng_client_{identity}_', build_sha256=identity * 64)
    if legacy:
        signing = Ed25519PrivateKey.generate()
        settings.update(key_id=f'eng-client-{identity}', key_file=str(release / 'private/signing.hex'),
                        public_key_hex=signing.public_key().public_bytes_raw().hex())
    else:
        settings.update(rust_engineering_root_identity=True, receipt_schema='qr-backtest-result-v2')
    store = CentralStore(prefix=settings['store_prefix'], archive_root=archive)
    table = store.prefix + 'object'
    database.execute(f'CREATE TABLE {table}(sha256 TEXT PRIMARY KEY, byte_size INTEGER, uri TEXT)')

    def archived(raw):
        digest = sha256(raw).hexdigest()
        path = store.object_path(digest)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        database.execute(f'INSERT INTO {table} VALUES (?,?,?)', (digest, len(raw), path.as_uri()))
        return {'sha256': digest, 'bytes': len(raw)}

    accounts = [dict(role=role, cohort='continuous', scenario='normal') for role in ('candidate', 'base')]
    plan = dict(schema='qr-backtest-plan-v1', trial_id=f'trial-{identity}', task_id=f'task-{identity}',
                lane='trend_following', definition_sha256='d' * 64, plan_revision='e' * 64,
                build_sha256=settings['build_sha256'], principals=['research'], runner='trend_round',
                execution={}, accounts=accounts, disclosure='owner')
    plans = release / 'plans'
    plans.mkdir()
    (plans / plan_filename(plan['trial_id'], plan['definition_sha256'])).write_bytes(canonical_bytes(plan))
    ledger = archived(f'{identity}: synthetic ledger'.encode())
    metadata = archived(f'{identity}: extra bundle member'.encode())
    bundle = archived(canonical_bytes({'schema': 1, 'files': {
        'ledger.json': {'sha256': ledger['sha256'], 'byte_size': ledger['bytes']},
        'metadata.json': {'sha256': metadata['sha256'], 'byte_size': metadata['bytes']},
    }}))
    manifest = {key: plan[key] for key in ('trial_id', 'task_id', 'lane', 'definition_sha256', 'plan_revision',
                                            'build_sha256')}
    manifest.update(schema=settings.get('receipt_schema', 'qr-backtest-attestation-v1'), environment='engineering',
                    run_id=identity * 32, audit_version='audit-fixture', attested_at='2026-12-05T00:00:00+00:00',
                    plan_sha256=sha256(canonical_bytes(plan)).hexdigest(),
                    accounts=[dict(role, computation_id='f' * 64, evidence=[dict(ledger, path='ledger.json')])
                              for role in accounts],
                    evaluation={'fixture': True}, artifact_ref=bundle)
    if legacy:
        manifest['key_id'] = settings['key_id']
        envelope = sign_manifest(manifest, signing)
    else:
        envelope = {'manifest': manifest}
    return settings, envelope, store.object_path(metadata['sha256'])


def test_old_attestation_uses_retained_key_when_build_and_plan_match(tmp_path):
    from ops.backtest_service.verify import approved_release
    from quant_research_backtest_service.protocol import verify_attestation_manifest

    releases = tmp_path / 'releases'
    releases.mkdir()
    old, active = releases / 'old', releases / 'active'
    with sqlite3.connect(':memory:') as database:
        old_settings, envelope, _ = receipt_fixture(old, 1, database, 'a')
    (old / 'installation.json').write_bytes(canonical_bytes(old_settings))
    active.mkdir()
    shutil.copytree(old / 'plans', active / 'plans')
    rotated = Ed25519PrivateKey.generate()
    new_settings = {**old_settings, 'key_id': 'rotated-key',
                    'public_key_hex': rotated.public_key().public_bytes_raw().hex()}
    (active / 'installation.json').write_bytes(canonical_bytes(new_settings))
    claim = envelope['manifest']
    selected, plan = approved_release(active, claim['build_sha256'], claim['plan_sha256'],
                                      claim['trial_id'], claim['definition_sha256'], claimed_key=claim['key_id'])
    assert selected == old_settings
    assert verify_attestation_manifest(
        envelope, {selected['key_id']: selected['public_key_hex']}, environment='engineering',
        trial_id=plan['trial_id'], task_id=plan['task_id'], lane=plan['lane'],
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
        expected_accounts=plan['accounts'], build_sha256=plan['build_sha256'], plan_sha256=claim['plan_sha256'],
    ) == claim
    selected, _ = approved_release(active, claim['build_sha256'], claim['plan_sha256'],
                                   claim['trial_id'], claim['definition_sha256'], claimed_key='rotated-key')
    assert selected == new_settings
    with pytest.raises(ValueError):
        approved_release(active, claim['build_sha256'], claim['plan_sha256'],
                         claim['trial_id'], claim['definition_sha256'], claimed_key='unknown-key')


@pytest.mark.parametrize('shell', ['pwsh', 'powershell'])
def test_rust_only_release_preserves_installed_client_and_original_trust(tmp_path, shell):
    if os.name != 'nt' or not shutil.which(shell) or not PYTHON.is_file():
        pytest.skip('requires Windows PowerShell and the installed backtesting interpreter')

    tokens = ('fixture-old-' + 'a' * 32, 'fixture-new-' + 'b' * 32)
    requests = []
    envelopes = {}

    class Handler(BaseHTTPRequestHandler):
        def respond(self):
            token = self.headers.get('Authorization')
            body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            requests.append((self.path, token, body))
            if token not in {f'Bearer {value}' for value in tokens}:
                status, result = 401, {'error': 'authentication_required'}
            elif self.path == '/runs':
                status, result = 202, {'run_id': 'b' * 32, 'state': 'queued'}
            elif self.path == '/dividend-plans':
                status, result = 201, {'plans': []}
            else:
                _, _, run_id, *tail = self.path.split('/')
                status, result = 200, envelopes[run_id] if tail else {'run_id': run_id, 'state': 'succeeded'}
            self.send_response(status)
            self.end_headers()
            self.wfile.write(canonical_bytes(result))

        do_GET = do_POST = respond

        def log_message(self, *_):
            pass

    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        root = tmp_path / 'QuantResearch/BacktestEngineering'
        releases = root / 'releases'
        releases.mkdir(parents=True)
        legacy = releases / 'trusted-client'
        rust = releases / 'native-service'
        database_path = tmp_path / 'catalog.sqlite'
        with sqlite3.connect(database_path) as database:
            old_install, old_result, extra = receipt_fixture(legacy, server.server_port, database, 'a')
            rust_install, new_result, _ = receipt_fixture(rust, server.server_port, database, 'b', legacy=False)
        for result in (old_result, new_result):
            envelopes[result['manifest']['run_id']] = result
        shutil.copytree(REPO / 'src', legacy / 'src', ignore=shutil.ignore_patterns('__pycache__', '*.egg-info'))
        # Only the fixture's SQL connection is substituted. CentralStore still performs its real CAS readback.
        (legacy / 'src/pymysql.py').write_text('''import os
import sqlite3

class Cursor(sqlite3.Cursor):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def execute(self, sql, parameters):
        return super().execute(sql.replace('%s', '?'), parameters)

class Connection(sqlite3.Connection):
    def cursor(self):
        return super().cursor(Cursor)

def connect(**settings):
    assert settings['host'] == 'isolated-client-fixture.invalid'
    return sqlite3.connect(os.environ['QR_TEST_CLIENT_CATALOG'], factory=Connection)
''', encoding='utf-8')
        legacy_token = legacy / 'private/client.token'
        legacy_token.parent.mkdir()
        legacy_token.write_text(tokens[0], encoding='ascii')
        (legacy / 'installation.json').write_bytes(canonical_bytes(old_install))
        new_token = tmp_path / 'research-client.token'
        new_token.write_text(tokens[1], encoding='ascii')
        rust_install.update(client_release=legacy.name, client_token_file=str(new_token))
        metadata = rust / 'installation.json'
        metadata.write_bytes(canonical_bytes(rust_install))
        (root / 'active-release-fixture.txt').write_text(str(rust), encoding='utf-8')
        assert not (rust / 'src').exists()

        env = dict(os.environ, LOCALAPPDATA=str(tmp_path), QR_BACKTEST_INSTANCE='fixture',
                   QR_TEST_CLIENT_CATALOG=str(database_path), MYSQL_HOST='isolated-client-fixture.invalid',
                   MYSQL_USER='fixture', MYSQL_PASSWORD='fixture', MYSQL_DATABASE='fixture', MYSQL_PORT='3306')
        for inherited in ('QR_BACKTEST_TOKEN', 'QR_BACKTEST_RELEASE_NAME', 'QR_BACKTEST_EXPECT_SUBMIT_BUILD'):
            env.pop(inherited, None)

        client = [shell, '-NoProfile', '-File', str(REPO / 'ops/backtest_service/client.ps1')]
        verifier = [str(PYTHON), '-s', '-B', str(REPO / 'ops/backtest_service/verify.py'), str(rust)]

        def invoke(*args, error=None, settings=env, entry=client):
            process = subprocess.run([*entry, *args], cwd=tmp_path, env=settings, capture_output=True, timeout=20,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            if error:
                assert process.returncode != 0 and error in process.stderr.decode('utf-8', errors='replace')
                return
            assert process.returncode == 0, process.stderr.decode('utf-8', errors='replace')
            return json.loads(process.stdout)

        def verify_args(result):
            manifest = result['manifest']
            return ('verify', manifest['run_id'], manifest['trial_id'], manifest['definition_sha256'])

        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            assert [row['trial_id'] for row in invoke('plans', '--lane', 'trend_following')] == ['trial-b']
            submit = ('submit', '--trial-id', 'trial-b', '--definition-sha256', 'd' * 64, '--idempotency-key', 'fixture')
            invoke(*submit, settings=dict(env, QR_BACKTEST_EXPECT_SUBMIT_BUILD='a' * 64), error='pinned submission')
            assert invoke(*submit, settings=dict(env, QR_BACKTEST_EXPECT_SUBMIT_BUILD='b' * 64))['state'] == 'queued'
            assert json.loads(requests[-1][2]) == {'trial_id': 'trial-b', 'definition_sha256': 'd' * 64,
                                                   'idempotency_key': 'fixture'}
            definition = tmp_path / 'definition.json'
            definition.write_bytes(b'{ "fixture": true }\n')
            assert invoke('prepare-dividend', '--definition', str(definition)) == {'plans': []}
            assert requests[-1][2] == definition.read_bytes()
            assert invoke('status', 'b' * 32)['state'] == 'succeeded'
            assert invoke('result', 'b' * 32) == new_result
            for result in (old_result, new_result):
                proof = invoke(*verify_args(result))
                assert proof['build_sha256'] == result['manifest']['build_sha256']
                assert proof['artifact'] == result['manifest']['artifact_ref']
                assert proof['verified_accounts'] == 2
                assert requests[-1][1] == f'Bearer {tokens[1]}'

            untrusted = tmp_path / 'untrusted-source'
            (untrusted / 'src/quant_research').mkdir(parents=True)
            (untrusted / 'src/quant_research/__init__.py').write_text('raise RuntimeError("untrusted source")\n')
            direct_env = dict(env, PYTHONPATH=str(untrusted / 'src'), QR_BACKTEST_TOKEN_FILE=str(new_token))
            direct_args = verify_args(new_result)[1:]
            assert invoke(*direct_args, settings=direct_env, entry=verifier)['verified_accounts'] == 2

            legacy_env = dict(env, QR_BACKTEST_RELEASE_NAME=legacy.name)
            legacy_env.pop('QR_BACKTEST_INSTANCE')
            assert invoke(*verify_args(old_result), settings=legacy_env)['verified_accounts'] == 2
            assert requests[-1][1] == f'Bearer {tokens[0]}'
            extra.write_bytes(b'X' + extra.read_bytes()[1:])
            invoke(*verify_args(old_result), error='registered archive object missing or changed')
            metadata.write_bytes(canonical_bytes(dict(rust_install, client_release='../trusted-client')))
            invoke('plans', error='client_release requires an installed release name')
            invoke(*direct_args, settings=direct_env, entry=verifier,
                   error='client_release requires an installed release name')

            redirected = releases / 'redirected-client'
            subprocess.run([shell, '-NoProfile', '-Command', '$ErrorActionPreference = "Stop"; '
                            '$null = New-Item -ItemType Junction -Path $env:QR_TEST_JUNCTION '
                            '-Target $env:QR_TEST_JUNCTION_TARGET'],
                           env=dict(env, QR_TEST_JUNCTION=str(redirected), QR_TEST_JUNCTION_TARGET=str(untrusted)),
                           capture_output=True, check=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
            metadata.write_bytes(canonical_bytes(dict(rust_install, client_release=redirected.name)))
            invoke('plans', error='requires a local installed source directory')
            invoke(*direct_args, settings=direct_env, entry=verifier,
                   error='requires a local installed source directory')
        finally:
            server.shutdown()
            thread.join(timeout=5)


@pytest.mark.parametrize("schema", ["qr-backtest-attestation-v1", "qr-backtest-result-v2"])
def test_rust_receipts_use_completed_job_without_key_material(schema):
    from copy import deepcopy
    from quant_research_backtest_service.protocol import receipt_authority, verify_attestation_manifest

    run = 'a' * 32
    role = {'role': 'candidate', 'scenario': 'normal', 'cohort': 'continuous'}
    scope = dict(environment='engineering', trial_id='trial', task_id='task', lane='trend_following',
                 definition_sha256='b'*64, plan_revision='c'*64, build_sha256='d'*64, plan_sha256='e'*64, run_id=run)
    receipt = {'manifest': dict(schema=schema, **scope, audit_version='cash_orders_v1',
                   attested_at='2026-12-06', accounts=[dict(role, computation_id='f'*64)],
                   evaluation={'account_days': 1}, artifact_ref={'sha256': '0'*64, 'bytes': 20})}
    if schema.endswith('v1'):
        receipt['manifest']['key_id'] = 'historical'
        receipt['signature'] = '1'*128
    job = {'run_id': run, 'state': 'succeeded', 'attestation': deepcopy(receipt)}
    authority = receipt_authority({'rust_engineering_root_identity': True}, job=job)
    def verify():
        return verify_attestation_manifest(receipt, authority, **scope, expected_accounts=[role])
    assert verify() == receipt['manifest']
    job['state'] = 'sealing'
    with pytest.raises(ValueError, match='registered_result_differs'):
        verify()
    job['state'] = 'succeeded'
    receipt['manifest']['evaluation']['account_days'] = True
    with pytest.raises(ValueError, match='registered_result_differs'):
        verify()
