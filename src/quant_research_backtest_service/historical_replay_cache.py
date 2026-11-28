"""Reuse historical accounts only from an archived, successfully signed service run."""

from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.core.experiment import canonical_hash
from .protocol import (ATTESTATION_SCHEMA, ServiceError, canonical_bytes, digest, exact_fields,
                       parse_json, require, run_id_valid, sign_manifest, token)


CONFIG_SCHEMA = 'qr-historical-verified-books-v2'
LOCATOR_SCHEMA = 'qr-historical-book-locator-v2'
COMPLETION_SCHEMA = 'qr-historical-books-completion-v2'
CHECKPOINT_SCHEMA = 'qr-backtest-stage-checkpoint-v1'
PROOF_FILENAME = 'verified-books.json'


def cache_configuration(archive_root, work_root, environment, build, key_id, public_key_hex, *, store_prefix):
    archive = Path(archive_root).resolve()
    require(token(environment) and digest(build) and token(key_id) and digest(public_key_hex)
            and isinstance(store_prefix, str) and re.fullmatch(r'qr_[a-z0-9_]*', store_prefix) is not None,
            'invalid_historical_cache_trust')
    namespace = canonical_hash([build, environment, store_prefix, key_id, public_key_hex])
    return {'schema': CONFIG_SCHEMA, 'root': str(archive / 'verified-accounts-v2' / namespace),
            'attempts': str(Path(work_root).resolve() / environment), 'archive_root': str(archive),
            'environment': environment, 'build_sha256': build, 'key_id': key_id, 'public_key_hex': public_key_hex,
            'store_prefix': store_prefix, 'namespace_sha256': namespace}


def _claims(trust, run_id, plan_sha256):
    return {'run_id': run_id, 'plan_sha256': plan_sha256, **{
            field: trust[field] for field in ('environment', 'build_sha256', 'key_id')}}


def _signature(public_key, value, claims, reason):
    require(isinstance(value, str) and re.fullmatch(r'[0-9a-f]{128}', value) is not None, reason)
    try:
        public_key.verify(bytes.fromhex(value), canonical_bytes(claims))
    except InvalidSignature as exc:
        raise ServiceError(reason) from exc


def _signed(value, public_key, message):
    exact_fields(value, ('manifest', 'signature'), message)
    require(isinstance(value['manifest'], dict), message)
    _signature(public_key, value['signature'], value['manifest'], message)
    return value['manifest']


def _prior_checkpoint(path, trust, public_key, run_id, plan_sha256, expected_sha):
    require(path.is_file() and path.resolve() == path, 'missing_historical_cached_checkpoint')
    checkpoint = parse_json(path.read_bytes())
    claims = {'schema': CHECKPOINT_SCHEMA, 'stage': 'verification', 'sha256': expected_sha,
              **_claims(trust, run_id, plan_sha256)}
    exact_fields(checkpoint, (*claims, 'payload', 'signature'), 'invalid_historical_cached_checkpoint')
    require(all(checkpoint[key] == field for key, field in claims.items())
            and canonical_hash(checkpoint['payload']) == expected_sha, 'historical_cached_checkpoint_differs')
    _signature(public_key, checkpoint['signature'], claims, 'invalid_historical_cached_checkpoint_signature')
    return checkpoint['payload']


def publish_verified_books(config, job, output, saved_audit, envelope, signing_key):
    """Publish optional cache locators only after the worker's success commit."""
    require(job['state'] == 'succeeded' and job['attestation'] == envelope and run_id_valid(output.name)
            and output.parent.name == job['run_id'], 'historical_cache_requires_committed_success')
    trust = _claims(config, job['run_id'], job['plan_sha256'])
    manifest = envelope['manifest']
    require(all(manifest.get(key) == field for key, field in trust.items())
            and manifest['audit_version'] == 'historical_exact_native_v1', 'historical_cache_result_differs')
    claims = {'schema': COMPLETION_SCHEMA, 'state': 'succeeded', **trust, 'attempt': output.name,
              'succeeded_at': job['updated_at'],
              'namespace_sha256': config['namespace_sha256'],
              'envelope_sha256': canonical_hash(envelope), 'artifact_ref': manifest['artifact_ref'],
              'verification_sha256': canonical_hash(saved_audit)}
    root = Path(config['root'])
    path = output.parent / PROOF_FILENAME
    require(root.is_dir() and root.resolve() == root and output.resolve() == output
            and not path.exists() and not path.is_symlink(), 'unsafe_historical_cache_publication')
    proof = {'completion': sign_manifest(claims, signing_key), 'attestation': envelope}
    write_json(path, proof, compact=True)
    for account_id in dict.fromkeys(account['computation_id'] for account in manifest['accounts']):
        locator = root / f'{account_id}.json'
        if not locator.exists():
            write_json(locator, {'schema': LOCATOR_SCHEMA, 'account_id': account_id, 'run_id': job['run_id']},
                       compact=True)


class VerifiedBooks:
    def __init__(self, config, output, original_root):
        self.output = Path(output).resolve()
        self.config = config
        self.sources = {}
        if config is not None:
            exact_fields(config, ('schema', 'root', 'attempts', 'archive_root', 'environment',
                                  'build_sha256', 'key_id', 'public_key_hex', 'store_prefix', 'namespace_sha256'),
                         'invalid_historical_cache_trust')
            expected = cache_configuration(config['archive_root'], self.output.parent.parent.parent,
                                           config['environment'], config['build_sha256'], config['key_id'],
                                           config['public_key_hex'], store_prefix=config['store_prefix'])
            require(config == expected,
                    'invalid_historical_cache_trust')
            self.cache = Path(config['root']).resolve(strict=True)
            self.attempts = Path(config['attempts']).resolve(strict=True)
            self.objects = (Path(config['archive_root']).resolve(strict=True) /
                            'quant_research' / 'objects' / 'sha256')
            self.public_key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(config['public_key_hex']))
            require(self.cache == Path(config['root']) and self.attempts == Path(config['attempts'])
                    and self.cache.is_dir() and self.attempts.is_dir() and self.output.parent.parent == self.attempts
                    and run_id_valid(self.output.name) and run_id_valid(self.output.parent.name)
                    and not self.cache.is_relative_to(self.attempts) and not self.attempts.is_relative_to(self.cache)
                    and not self.cache.is_relative_to(original_root) and not original_root.is_relative_to(self.cache),
                    'unsafe_historical_cache_paths')

    def _object(self, reference):
        exact_fields(reference, ('sha256', 'bytes'), 'invalid_historical_cache_archive_ref')
        sha = reference['sha256']
        require(digest(sha) and type(reference['bytes']) is int and reference['bytes'] >= 0,
                'invalid_historical_cache_archive_ref')
        path = self.objects / sha[:2] / sha[2:4] / sha
        require(path.is_file() and path.resolve() == path, 'missing_historical_cache_archive_object')
        raw = path.read_bytes()
        require(len(raw) == reference['bytes'] and sha256(raw).hexdigest() == sha,
                'historical_cache_archive_object_changed')
        return raw

    def _source(self, run_id):
        if run_id in self.sources:
            return self.sources[run_id]
        require(run_id_valid(run_id) and run_id != self.output.parent.name, 'invalid_historical_cache_run')
        run_dir = self.attempts / run_id
        path = run_dir / PROOF_FILENAME
        require(path.is_file() and path.resolve() == path, 'missing_historical_cache_completion')
        saved = parse_json(path.read_bytes())
        exact_fields(saved, ('completion', 'attestation'), 'invalid_historical_cache_completion')
        completion = _signed(saved['completion'], self.public_key, 'invalid_historical_cache_completion_signature')
        manifest = _signed(saved['attestation'], self.public_key, 'invalid_historical_cache_result_signature')
        plan = completion.get('plan_sha256')
        scope = _claims(self.config, run_id, plan)
        require(completion.get('schema') == COMPLETION_SCHEMA and completion.get('state') == 'succeeded'
                and manifest.get('schema') == ATTESTATION_SCHEMA and digest(plan)
                and all(completion.get(key) == manifest.get(key) == value for key, value in scope.items())
                and canonical_hash(saved['attestation']) == completion.get('envelope_sha256')
                and completion.get('artifact_ref') == manifest.get('artifact_ref')
                and manifest.get('audit_version') == 'historical_exact_native_v1'
                and completion.get('namespace_sha256') == self.config['namespace_sha256']
                and run_id_valid(completion.get('attempt')) and digest(completion.get('verification_sha256'))
                and isinstance(completion.get('succeeded_at'), str),
                'historical_cache_completion_scope_differs')
        source = run_dir / completion['attempt']
        require(source.is_dir() and source.resolve() == source and source != self.output,
                'unsafe_historical_cached_attempt')
        checkpoint = _prior_checkpoint(run_dir / 'verification.json', self.config, self.public_key, run_id,
                                       plan, completion['verification_sha256'])
        bundle = parse_json(self._object(manifest['artifact_ref']))
        require(bundle.get('schema') == 1 and isinstance(bundle.get('files'), dict),
                'invalid_historical_cache_archive_bundle')
        self.sources[run_id] = source, checkpoint['files'], bundle['files'], manifest['accounts']
        return self.sources[run_id]

    def copy_verified(self, account_id, identity, destination):
        """Read and verify only the cached account's own sealed evidence members."""
        if self.config is None:
            return False
        require(digest(account_id) and canonical_hash(identity) == account_id, 'historical_cache_account_identity_differs')
        require(destination.root.resolve() == self.output, 'historical_cache_destination_differs')
        record_path = self.cache / f'{account_id}.json'
        if not record_path.exists():
            return False
        require(record_path.resolve() == record_path and record_path.is_file(), 'unsafe_historical_cache_locator')
        locator = parse_json(record_path.read_bytes())
        exact_fields(locator, ('schema', 'account_id', 'run_id'), 'invalid_historical_cache_locator')
        require(locator['schema'] == LOCATOR_SCHEMA and locator['account_id'] == account_id,
                'invalid_historical_cache_locator')
        source, checked, bundle, accounts = self._source(locator['run_id'])
        prefix = f'accounts/{account_id}/'
        evidence = {}
        for item in accounts:
            if item['computation_id'] != account_id:
                continue
            for ref in item['evidence']:
                name = ref['path']
                if not name.startswith(prefix):
                    continue
                relative = name.removeprefix(prefix)
                declaration = {'sha256': ref['sha256'], 'bytes': ref['bytes']}
                member = bundle.get(name, {})
                require(Path(relative).name == relative and declaration == checked.get(name)
                        and declaration == {'sha256': member.get('sha256'), 'bytes': member.get('byte_size')}
                        and evidence.get(relative, declaration) == declaration, 'historical_cache_member_scope_differs')
                evidence[relative] = declaration
        require('manifest.json' in evidence, 'missing_historical_cache_account_manifest')
        report_names = sorted(key for key in evidence if re.fullmatch(r'verification-[0-9a-f]{64}\.json', key))
        require(report_names, 'missing_historical_cache_account_audit')
        manifest_ref = evidence['manifest.json']
        manifest = parse_json(self._object(manifest_ref))
        proof = parse_json(self._object(evidence[report_names[0]]))
        require(manifest.get('identity') == identity and manifest.get('audit', {}).get('status') == 'passed'
                and proof.get('new_account_id') == account_id
                and proof.get('independent_audit', {}).get('status') == 'passed'
                and proof.get('exact_table_comparison', {}).get('status') == 'passed',
                'cached_historical_account_audit_differs')
        table_refs = []
        for table in manifest['tables'].values():
            ref = evidence.get(table['file'])
            require(ref is not None and ref['sha256'] == table['sha256'], 'historical_cached_table_not_sealed')
            table_refs.append(ref)
        require(table_refs, 'historical_cached_account_has_no_tables')
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix='qr-sealed-account') as pool:
            for _ in pool.map(self._object, table_refs):
                pass
        source_manifest = source / 'accounts' / account_id / 'manifest.json'
        require(source_manifest.resolve() == source_manifest and file_hash(source_manifest) == manifest_ref['sha256'],
                'historical_cached_work_manifest_differs')
        destination.copy_account_from(RunStore(source), account_id, identity)
        current_manifest = self.output / 'accounts' / account_id / 'manifest.json'
        require(file_hash(current_manifest) == manifest_ref['sha256'], 'historical_cache_copy_manifest_differs')
        return True
