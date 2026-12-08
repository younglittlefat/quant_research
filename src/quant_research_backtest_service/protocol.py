"""Service wire format, immutable plans and consumer-side result verification."""

from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re

PLAN_SCHEMA = 'qr-backtest-plan-v1'
ATTESTATION_SCHEMA = 'qr-backtest-attestation-v1'
ACCOUNT_KEY = ('role', 'cohort', 'scenario')
DIVIDEND_STUDIES = 'prepared-dividend'


class ServiceError(ValueError):
    def __init__(self, code, status=400):
        self.code = code
        self.status = status
        super().__init__(code)


def require(condition, code, status=400):
    if not condition:
        raise ServiceError(code, status)


def token(value):
    return isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:@-]{0,127}', value) is not None


def digest(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def run_id_valid(value):
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{32}', value) is not None


def canonical_bytes(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def parse_json(raw):
    def pairs(items):
        result = dict(items)
        require(len(result) == len(items), 'duplicate_json_field')
        return result

    def constant(_):
        raise ServiceError('invalid_json_number')

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=constant)
    except (UnicodeError, RecursionError, json.JSONDecodeError) as exc:
        raise ServiceError('invalid_json') from exc


def exact_fields(value, names, code):
    require(isinstance(value, dict) and set(value) == set(names), code)


def submission(body):
    exact_fields(body, ('trial_id', 'definition_sha256', 'idempotency_key'), 'invalid_submission_fields')
    require(token(body['trial_id']) and digest(body['definition_sha256']) and token(body['idempotency_key']),
            'invalid_submission_identity')
    return body


def account_matrix(accounts, *, bare):
    require(isinstance(accounts, list) and accounts, 'missing_account_matrix')
    matrix = set()
    for item in accounts:
        if bare:
            exact_fields(item, ACCOUNT_KEY, 'invalid_plan_account_fields')
        require(isinstance(item, dict) and all(token(item.get(key)) for key in ACCOUNT_KEY), 'invalid_account_identity')
        matrix.add(tuple(item[key] for key in ACCOUNT_KEY))
    require(len(matrix) == len(accounts), 'duplicate_account_identity')
    return matrix


def member_name(value):
    return (isinstance(value, str) and bool(value) and '\\' not in value and ':' not in value
            and not any(ord(char) < 32 for char in value)
            and all(part not in ('', '.', '..') for part in value.split('/'))
            and not PurePosixPath(value).is_absolute())


class PlanRegistry:
    """Loaded from the operator's protected, versioned release configuration."""

    def __init__(self, plans, *, plan_dir=None):
        require(isinstance(plans, list), 'invalid_plan_registry')
        self._plans = {}
        self._plan_dir = None
        if plan_dir is not None:
            root = Path(plan_dir)
            require(root.is_absolute() and root.is_dir() and root.resolve(strict=True) == root, 'unsafe_plan_directory')
            self._plan_dir = root
        for plan in plans:
            exact_fields(plan, ('schema', 'trial_id', 'task_id', 'lane', 'definition_sha256', 'plan_revision',
                                'build_sha256', 'principals', 'runner', 'execution', 'accounts', 'disclosure'),
                         'invalid_plan_fields')
            require(plan['schema'] == PLAN_SCHEMA and all(token(plan[key]) for key in ('trial_id', 'task_id', 'lane', 'runner'))
                    and all(digest(plan[key]) for key in ('definition_sha256', 'plan_revision', 'build_sha256')),
                    'invalid_plan_identity')
            principals = plan['principals']
            require(isinstance(principals, list) and principals and all(token(x) for x in principals)
                    and len(set(principals)) == len(principals), 'invalid_plan_principals')
            require(isinstance(plan['execution'], dict) and plan['runner'] in ('historical', 'listed_cash', 'listed_cash_native',
                                                                              'aer_reconstruction', 't43_reconstruction',
                                                                              'fire53_reconstruction', 'fire_reserve_reconstruction',
                                                                              'fire_historical_cost', 'trend_historical_cost',
                                                                              'trend_historical_native_cost',
                                                                              'trend_recent_reconstruction', 'dividend_core_satellite',
                                                                              'dividend_first_round', 'dividend_search', 'trend_round',
                                                                              'trend_stock_round_v1')
                    and plan['disclosure'] in ('owner', 'restricted'), 'invalid_plan_policy')
            account_matrix(plan['accounts'], bare=True)
            key = (plan['trial_id'], plan['definition_sha256'])
            require(key not in self._plans, 'duplicate_plan')
            self._plans[key] = canonical_bytes(plan)

    def get(self, trial_id, definition_sha256, principal):
        raw = self._plans.get((trial_id, definition_sha256))
        if self._plan_dir is not None:
            path = self._plan_dir / plan_filename(trial_id, definition_sha256)
            require(not path.is_symlink(), 'unsafe_plan_file', 503)
            if path.exists():
                require(raw is None, 'shadowed_plan', 503)
                require(path.is_file() and path.resolve(strict=True) == path, 'unsafe_plan_file', 503)
                plan = parse_json(path.read_bytes())
                raw = PlanRegistry([plan])._plans.get((trial_id, definition_sha256))
                require(raw is not None, 'registry_filename_identity_differs', 503)
            study, separator, _ = trial_id.rpartition(':')
            if separator and study.startswith('dividend-income-'):
                study_file = dividend_study_file(self._plan_dir, study)
                require(not study_file.is_symlink(), 'unsafe_dividend_study_file', 503)
                if study_file.exists():
                    registered = PlanRegistry(read_dividend_study(study_file)['plans'])
                    prepared = registered._plans.get((trial_id, definition_sha256))
                    require(raw is None or prepared is None, 'shadowed_plan', 503)
                    raw = raw or prepared
        require(raw is not None, 'plan_not_available', 404)
        plan = parse_json(raw)
        require(principal in plan['principals'], 'plan_not_available', 404)
        return plan


def plan_filename(trial_id, definition_sha256):
    require(token(trial_id) and digest(definition_sha256), 'invalid_plan_identity')
    return sha256(canonical_bytes([trial_id, definition_sha256])).hexdigest() + '.json'


def dividend_study_file(plan_dir, study):
    return plan_dir / DIVIDEND_STUDIES / (sha256(study.encode('utf-8')).hexdigest() + '.json')


def read_dividend_study(path):
    require(path.is_file() and path.resolve(strict=True) == path, 'unsafe_dividend_study_file', 503)
    study = parse_json(path.read_bytes())
    exact_fields(study, ('study_id', 'definition_ref', 'plans'), 'invalid_prepared_dividend_study')
    require(token(study['study_id']) and path == dividend_study_file(path.parent.parent, study['study_id'])
            and isinstance(study['plans'], list) and 0 < len(study['plans']) <= 5,
            'invalid_prepared_dividend_study', 503)
    PlanRegistry(study['plans'])
    ref = study['definition_ref']
    exact_fields(ref, ('sha256', 'bytes'), 'invalid_prepared_dividend_definition')
    require(digest(ref['sha256']) and type(ref['bytes']) is int and ref['bytes'] > 0
            and all(plan['task_id'] == study['study_id'] and plan['runner'] == 'dividend_core_satellite'
                    and plan['trial_id'].startswith(study['study_id'] + ':')
                    and plan['execution'].get('definition_ref') == ref for plan in study['plans']),
            'prepared_dividend_study_binding_differs', 503)
    return study


def sign_manifest(manifest, signer):
    payload = canonical_bytes(manifest)
    return {'manifest': manifest, 'signature': signer.sign(payload).hex()}


def _readback(manifest, resolve_many, resolve_expected=None, verified_bundle_bytes=None):
    bundle = manifest['artifact_ref']
    exact_fields(bundle, ('sha256', 'bytes'), 'invalid_artifact_ref')
    require(digest(bundle['sha256']) and type(bundle['bytes']) is int and bundle['bytes'] > 0, 'invalid_artifact_ref')
    require(verified_bundle_bytes is None or resolve_expected is not None, 'missing_verified_bundle_resolver')
    raw_bundle = (resolve_many([bundle['sha256']])[bundle['sha256']].read_bytes()
                  if verified_bundle_bytes is None else verified_bundle_bytes)
    require(len(raw_bundle) == bundle['bytes'] and sha256(raw_bundle).hexdigest() == bundle['sha256'], 'artifact_ref_changed')
    archive = parse_json(raw_bundle)
    require(isinstance(archive, dict) and archive.get('schema') == 1 and isinstance(archive.get('files'), dict)
            and archive['files'], 'invalid_bundle_manifest')
    files = archive['files']
    expected_sizes = {}
    for name, entry in files.items():
        require(member_name(name) and isinstance(entry, dict) and digest(entry.get('sha256'))
                and type(entry.get('byte_size')) is int and entry['byte_size'] >= 0, 'invalid_bundle_member')
        observed = expected_sizes.setdefault(entry['sha256'], entry['byte_size'])
        require(observed == entry['byte_size'], 'inconsistent_artifact_size')
    for account in manifest['accounts']:
        refs = account.get('evidence')
        require(isinstance(refs, list) and refs, 'missing_account_evidence')
        seen = set()
        for ref in refs:
            exact_fields(ref, ('path', 'sha256', 'bytes'), 'invalid_account_ref')
            require(member_name(ref['path']) and ref['path'] in files and ref['path'] not in seen
                    and type(ref['bytes']) is int, 'invalid_account_ref')
            item = files[ref['path']]
            require(ref['sha256'] == item['sha256'] and ref['bytes'] == item['byte_size'], 'account_ref_differs_from_bundle')
            seen.add(ref['path'])
    if resolve_expected is not None:
        observed = expected_sizes.setdefault(bundle['sha256'], bundle['bytes'])
        require(observed == bundle['bytes'], 'inconsistent_artifact_size')
        # The optimized resolver checks signed sizes against both the owner
        # catalog and every actual CAS object's bytes, including the manifest.
        require(set(resolve_expected(expected_sizes)) == set(expected_sizes), 'bundle_member_readback_failed')
        return
    # CentralStore.resolve_many verifies every returned object against its registered SHA and size.
    resolved = resolve_many(expected_sizes)
    require(set(resolved) == set(expected_sizes)
            and all(path.stat().st_size == expected_sizes[sha] for sha, path in resolved.items()), 'bundle_member_readback_failed')


RESULT_SCHEMA = 'qr-backtest-result-v2'


def receipt_identity(settings):
    """Fields a frozen transport needs to locate its result authority."""
    if 'rust_engineering_root_identity' in settings or settings.get('receipt_schema') == RESULT_SCHEMA:
        return {'receipt_schema': RESULT_SCHEMA}
    return {key: settings.get(key) for key in ('key_id', 'public_key_hex')}


def receipt_authority(settings, store=None, *, job=None):
    """Select the source of a receipt from the local installation or frozen transport."""
    if 'rust_engineering_root_identity' not in settings and settings.get('receipt_schema') != RESULT_SCHEMA:
        return {settings['key_id']: settings['public_key_hex']}
    if job is not None:
        return lambda run: job if job['run_id'] == run else None
    from quant_research.adapters.central import CentralStore
    from .jobs import MySQLJobs
    if store is None:
        store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    return MySQLJobs(store, settings['environment']).get


def verify_attestation_manifest(envelope, trusted_keys, *, environment, trial_id, task_id, lane, definition_sha256,
                                plan_revision, expected_accounts, build_sha256=None, run_id=None,
                                plan_sha256=None, audit_version=None):
    """Check the registered result or a historical signature. Callers must verify the archived members they consume."""
    manifest = envelope.get('manifest') if isinstance(envelope, dict) else None
    require(isinstance(manifest, dict), 'invalid_attestation_fields')
    fields = ('schema', 'environment', 'run_id', 'trial_id', 'task_id', 'lane', 'definition_sha256',
              'plan_revision', 'plan_sha256', 'build_sha256', 'audit_version', 'attested_at',
              'accounts', 'evaluation', 'artifact_ref')
    if manifest.get('schema') == RESULT_SCHEMA:
        require(callable(trusted_keys), 'registered_result_required')
        exact_fields(envelope, ('manifest',), 'invalid_attestation_fields')
        exact_fields(manifest, fields, 'invalid_manifest_fields')
    else:
        require(manifest.get('schema') == ATTESTATION_SCHEMA, 'attestation_scope_differs')
        exact_fields(envelope, ('manifest', 'signature'), 'invalid_attestation_fields')
        exact_fields(manifest, (*fields, 'key_id'), 'invalid_manifest_fields')
    if callable(trusted_keys):
        require(run_id_valid(manifest['run_id']), 'attestation_scope_differs')
        job = trusted_keys(manifest['run_id'])
        require(job and job.get('state') == 'succeeded' and
                canonical_bytes(job.get('attestation')) == canonical_bytes(envelope), 'registered_result_differs')
    else:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        require(token(manifest['key_id']) and manifest['key_id'] in trusted_keys, 'untrusted_signing_key')
        signature = envelope['signature']
        require(isinstance(signature, str) and re.fullmatch(r'[a-f0-9]{128}', signature), 'invalid_attestation_signature')
        public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(trusted_keys[manifest['key_id']]))
        try:
            public_key.verify(bytes.fromhex(signature), canonical_bytes(manifest))
        except InvalidSignature as exc:
            raise ServiceError('invalid_attestation_signature') from exc
    require(manifest['environment'] == environment
            and manifest['trial_id'] == trial_id and manifest['task_id'] == task_id and manifest['lane'] == lane
            and manifest['definition_sha256'] == definition_sha256 and manifest['plan_revision'] == plan_revision
            and (build_sha256 is None or manifest['build_sha256'] == build_sha256)
            and (run_id is None or manifest['run_id'] == run_id)
            and (plan_sha256 is None or manifest['plan_sha256'] == plan_sha256)
            and (audit_version is None or manifest['audit_version'] == audit_version)
            and run_id_valid(manifest['run_id']) and digest(manifest['plan_sha256']) and digest(manifest['build_sha256'])
            and token(manifest['audit_version']) and isinstance(manifest['attested_at'], str)
            and isinstance(manifest['evaluation'], dict) and bool(manifest['evaluation']), 'attestation_scope_differs')
    require(account_matrix(manifest['accounts'], bare=False) == account_matrix(expected_accounts, bare=True),
            'attestation_account_matrix_differs')
    require(all(digest(item.get('computation_id')) for item in manifest['accounts']), 'invalid_computation_identity')
    return manifest


def verify_attestation(envelope, trusted_keys, *, environment, trial_id, task_id, lane, definition_sha256,
                       plan_revision, expected_accounts, resolve_many, build_sha256=None, run_id=None,
                       plan_sha256=None, audit_version=None, resolve_expected=None, verified_bundle_bytes=None):
    """Verify the receipt and read every referenced object through the central archive resolver."""
    manifest = verify_attestation_manifest(
        envelope, trusted_keys, environment=environment, trial_id=trial_id, task_id=task_id, lane=lane,
        definition_sha256=definition_sha256, plan_revision=plan_revision, expected_accounts=expected_accounts,
        build_sha256=build_sha256, run_id=run_id, plan_sha256=plan_sha256, audit_version=audit_version)
    _readback(manifest, resolve_many, resolve_expected, verified_bundle_bytes)
    return manifest
