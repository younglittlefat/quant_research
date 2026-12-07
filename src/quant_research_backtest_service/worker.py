"""Serialized execution of operator-admitted runners."""

from concurrent.futures import ThreadPoolExecutor
from importlib import metadata, util
import logging
from pathlib import Path
import platform
import re
import sys
from tempfile import TemporaryDirectory
import time
import uuid

from quant_research.adapters.storage import file_hash, write_json
from quant_research.adapters.central import VERIFIED_TREE_CHANGED, artifact_file_identity, artifact_source_paths
from quant_research.core.experiment import canonical_hash, EvidenceError
from .historical_replay_cache import CHECKPOINT_SCHEMA, cache_configuration, publish_verified_books
from .jobs import now
from .protocol import (ATTESTATION_SCHEMA, PlanRegistry, ServiceError, account_matrix, canonical_bytes, digest, exact_fields,
                       member_name, parse_json, require, run_id_valid, sign_manifest, token, verify_attestation,
                       verify_attestation_manifest)


logger = logging.getLogger(__name__)


def runtime_build_sha256():
    root = Path(__file__).resolve().parents[1]
    files = {}
    for module in ('quant_research', 'quant_research_signals', 'quant_research_signal_runtime',
                   'quant_research_backtest_service'):
        package = root / module
        spec = util.find_spec(module)
        require(spec is not None and spec.origin is not None and Path(spec.origin).resolve().parent == package,
                'unexpected_service_import_root')
        for path in sorted(package.rglob('*')):
            if path.is_file() and path.suffix in ('.py', '.json'):
                require(path.resolve().is_relative_to(package), 'service_import_path_escaped')
                files[path.relative_to(root).as_posix()] = file_hash(path)
    dependencies = {}
    for name in ('numpy', 'pandas', 'pyarrow', 'scipy', 'PyMySQL', 'cryptography'):
        distribution = metadata.distribution(name)
        dependencies[name] = {'version': distribution.version, 'record': distribution.read_text('RECORD'),
                              'package_metadata': distribution.read_text('METADATA')}
    return canonical_hash({'files': files, 'dependencies': dependencies, 'python': list(sys.version_info),
                           'implementation': sys.implementation.name, 'system': platform.system(),
                           'machine': platform.machine()})


def _historical_runner(_, _build, *, family='historical'):
    from .child import call

    def isolated(operation, execution, output, receipt=None):
        pinned = dict(execution)
        process = pinned.pop('process_environment', None)
        payload = {'execution': pinned, 'output': str(output), 'receipt': receipt}
        log = output / (operation + '.log')
        if family in ('t43', 'recent54'):
            # The Windows child owns the zip import handle. Clean its disposable
            # byte-verified inputs only after that child has exited.
            with TemporaryDirectory(prefix='t43-pinned-inputs-') as source_scratch:
                return call(operation, {**payload, 'source_scratch': source_scratch}, log, config=process)
        return call(operation, payload, log, config=process)

    return (lambda execution, output: isolated(f'{family}-replay', execution, output),
            lambda execution, output, receipt: isolated(f'{family}-verify', execution, output, receipt))


def _listed_cash_runner(archive, build, *, native=False):
    from .listed_cash_runner import replay_cash_group, verify_cash_group
    return (lambda execution, output: replay_cash_group(execution, output, archive, build, native=native),
            lambda execution, output, receipt: verify_cash_group(execution, output, receipt, archive, build, native=native))


def _dividend_runner(archive, build, plan):
    from .dividend_core_satellite import replay, verify
    trial = plan['trial_id']
    require(plan['definition_sha256'] == canonical_hash(
        {'definition_sha256': plan['execution']['definition_ref']['sha256'],
         'candidate': plan['execution']['candidate']}), 'dividend_candidate_definition_differs')
    require(plan['plan_revision'] == canonical_hash(plan['execution']), 'dividend_plan_revision_differs')
    return (lambda execution, output: replay(execution, output, archive, build, trial),
            lambda execution, output, receipt: verify(execution, output, receipt, archive, build, trial))


def _dividend_first_round(archive, _build):
    from .dividend_first_round import replay, verify
    return (lambda execution, output: replay(archive, execution, output),
            lambda execution, output, receipt: verify(archive, execution, output, receipt))


def _dividend_search(archive, build, plan):
    from .dividend_search import runner
    return runner(archive, build, plan)


def _trend_round(archive, build, *, load_reference=None):
    from .trend_round import replay, verify
    return (lambda execution, output: replay(execution, output, archive, build, load_reference=load_reference),
            lambda execution, output, receipt: verify(execution, output, receipt, archive, build,
                                                       load_reference=load_reference))


RUNNERS = {'dividend_first_round': _dividend_first_round, 'dividend_search': _dividend_search,
           'historical': _historical_runner, 'listed_cash': _listed_cash_runner,
           'trend_recent_reconstruction': lambda archive, build: _historical_runner(archive, build, family='recent54'),
           'aer_reconstruction': lambda archive, build: _historical_runner(archive, build, family='aer'),
           't43_reconstruction': lambda archive, build: _historical_runner(archive, build, family='t43'),
           'trend_historical_cost': lambda archive, build: _historical_runner(archive, build, family='t43'),
           'trend_historical_native_cost': lambda archive, build: _historical_runner(archive, build, family='trend-history-cost'),
           'fire53_reconstruction': lambda archive, build: _historical_runner(archive, build, family='fire53'),
           'fire_reserve_reconstruction': lambda archive, build: _historical_runner(archive, build, family='fire-reserve'),
           'fire_historical_cost': lambda archive, build: _historical_runner(archive, build, family='fire-history-cost'),
            'listed_cash_native': lambda archive, build: _listed_cash_runner(archive, build, native=True),
            'dividend_core_satellite': _dividend_runner,
            'trend_round': _trend_round}


def _checked_audit(plan, audit):
    require(isinstance(audit, dict) and token(audit.get('audit_version'))
            and isinstance(audit.get('evaluation'), dict) and audit['evaluation'], 'invalid_verification_receipt')
    accounts = audit.get('accounts')
    require(account_matrix(accounts, bare=False) == account_matrix(plan['accounts'], bare=True),
            'verification_account_matrix_differs')
    for item in accounts:
        require(digest(item.get('computation_id')), 'invalid_computation_identity')
        evidence = item.get('evidence')
        require(isinstance(evidence, list) and evidence and all(member_name(name) for name in evidence)
                and len(set(evidence)) == len(evidence), 'invalid_account_evidence')
    evaluation = audit['evaluation']
    if evaluation.get('data_adjudications'):
        from quant_research.core.lookahead_diagnostics import c10_data_adjudication_symmetry
        c10_data_adjudication_symmetry(evaluation['data_adjudications'], evaluation.get('role_books', ()),
                                       accounts=accounts)


def _evidence_files(output):
    try:
        paths = artifact_source_paths(output)
    except EvidenceError as exc:
        if exc.layer == 'central_storage' and exc.reason == VERIFIED_TREE_CHANGED:
            raise ServiceError('unsafe_artifact_path') from exc
        raise
    with ThreadPoolExecutor(max_workers=4, thread_name_prefix='qr-audit-artifact') as pool:
        return dict(zip(paths, pool.map(artifact_file_identity, paths.values())))


class Worker:
    def __init__(self, jobs, registry, archive, *, work_root, build_sha256, key_id, signing_key,
                 compute_placement=None):
        self.jobs = jobs
        self.compute_placement = compute_placement
        self.registry = registry
        self.archive = archive
        self.work_root = Path(work_root).resolve(strict=True)
        require(self.work_root.is_dir() and digest(build_sha256) and token(key_id), 'invalid_worker_settings')
        self.build_sha256 = build_sha256
        self.key_id = key_id
        self.signing_key = signing_key
        self.public_key = signing_key.public_key()

    def _checkpoint_claims(self, path, job, payload):
        return dict(schema=CHECKPOINT_SCHEMA, stage=path.stem, environment=self.jobs.environment,
                    key_id=self.key_id, build_sha256=self.build_sha256, run_id=job['run_id'],
                    plan_sha256=job['plan_sha256'], sha256=canonical_hash(payload))

    def _checkpoint(self, path, job):
        from cryptography.exceptions import InvalidSignature

        if not path.exists():
            return None
        checkpoint = parse_json(path.read_bytes())
        require(isinstance(checkpoint, dict) and isinstance(checkpoint.get('payload'), dict),
                'invalid_stage_checkpoint')
        payload = checkpoint['payload']
        claims = self._checkpoint_claims(path, job, payload)
        exact_fields(checkpoint, (*claims, 'payload', 'signature'), 'invalid_stage_checkpoint')
        require(all(checkpoint[key] == expected for key, expected in claims.items()),
                'stage_checkpoint_identity_differs')
        signature = checkpoint['signature']
        require(isinstance(signature, str) and re.fullmatch(r'[a-f0-9]{128}', signature) is not None,
                'invalid_stage_checkpoint_signature')
        try:
            self.public_key.verify(bytes.fromhex(signature), canonical_bytes(claims))
        except InvalidSignature as exc:
            raise ServiceError('invalid_stage_checkpoint_signature') from exc
        return payload

    def _write_checkpoint(self, path, job, payload):
        # Freeze the JSON representation used at the next stage before signing.
        payload = parse_json(canonical_bytes(payload))
        claims = self._checkpoint_claims(path, job, payload)
        write_json(path, {**claims, 'payload': payload, 'signature': sign_manifest(claims, self.signing_key)['signature']},
                   compact=True)

    def step(self):
        with self.jobs.worker() as tx:
            if tx is None:
                return None
            job = tx.next()
            if job is None:
                return None
            return self._run(tx, job)

    def _trend_reference(self, run_id, job, plan):
        """Read a completed source from the worker's own queue and approved registry."""
        require(run_id_valid(run_id) and run_id != job['run_id'], 'invalid_trend_reference_run')
        source = self.jobs.get(run_id)
        require(source is not None and source['state'] == 'succeeded'
                and source['principal'] == job['principal'] and source['disclosure'] == job['disclosure'],
                'trend_reference_requires_committed_success')
        proof_ref = plan['execution'].get('reference_plan_ref')
        if proof_ref is None:
            registry = self.registry
        else:
            from .trend_round import _object

            frozen_plan = parse_json(_object(self.archive, proof_ref)[1])
            registry = PlanRegistry([frozen_plan])
        previous = registry.get(source['trial_id'], source['definition_sha256'], job['principal'])
        require(previous['runner'] == 'trend_round' and previous['lane'] == plan['lane']
                and (proof_ref is not None or previous['build_sha256'] == self.build_sha256)
                and previous['execution']['cohort'] == plan['execution']['cohort']
                and canonical_hash(previous) == source['plan_sha256'], 'trend_reference_plan_differs')
        envelope = source['attestation']
        verify_attestation_manifest(
            envelope, {self.key_id: self.public_key.public_bytes_raw().hex()}, environment=self.jobs.environment,
            trial_id=previous['trial_id'], task_id=previous['task_id'], lane=previous['lane'],
            definition_sha256=previous['definition_sha256'], plan_revision=previous['plan_revision'],
            expected_accounts=previous['accounts'], build_sha256=previous['build_sha256'], run_id=run_id,
            plan_sha256=source['plan_sha256'], audit_version='trend_round_observed_open_v1')
        return envelope

    def _run(self, tx, job):
        failure_states = {'queued': 'replay_failed', 'replaying': 'replay_failed',
                          'verifying': 'verification_failed', 'sealing': 'seal_failed'}
        started = time.perf_counter()
        try:
            plan = self.registry.get(job['trial_id'], job['definition_sha256'], job['principal'])
            require(canonical_hash(plan) == job['plan_sha256'], 'approved_plan_changed')
            require(plan['build_sha256'] == self.build_sha256, 'approved_build_differs')
            require(self.jobs.environment == 'engineering' or self.jobs.environment.startswith('engineering-'),
                    'runner_engineering_only')
            cache = plan['execution'].get('verified_reuse')
            if cache is not None:
                require(plan['runner'] == 'historical' and cache == cache_configuration(
                        self.archive.archive_root, self.work_root, self.jobs.environment, self.build_sha256,
                        self.key_id, self.public_key.public_bytes_raw().hex(), store_prefix=self.archive.prefix),
                        'approved_cache_trust_differs')
            if plan['runner'].startswith('listed_cash'):
                candidates = [item for item in plan['execution']['accounts'] if item.get('role') == 'candidate']
                require(candidates and all(item.get('signal_definition_sha256') == plan['definition_sha256']
                                           for item in candidates), 'candidate_definition_differs')
            runner = RUNNERS[plan['runner']]
            if plan['runner'] in ('dividend_core_satellite', 'dividend_search'):
                replay, verify = runner(self.archive, self.build_sha256, plan)
            elif plan['runner'] == 'trend_round' and 'reference_run' in plan['execution']:
                run_id = plan['execution']['reference_run']
                replay, verify = runner(self.archive, self.build_sha256,
                                        load_reference=lambda: self._trend_reference(run_id, job, plan))
            else:
                replay, verify = runner(self.archive, self.build_sha256)
            run_dir = self.work_root / self.jobs.environment / job['run_id']
            run_dir.mkdir(parents=True, exist_ok=True)
            require(run_dir.resolve() == run_dir, 'unsafe_work_directory')
            replay_path = run_dir / 'replay.json'
            audit_path = run_dir / 'verification.json'
            saved_replay = self._checkpoint(replay_path, job)
            replay_seconds = None
            if saved_replay is None:
                require(not audit_path.exists(), 'verification_without_replay')
                job = tx.update(job, 'replaying', failure=None, stage_seconds=None)
                started = time.perf_counter()
                cpu_started = time.process_time()
                attempt = uuid.uuid4().hex
                output = run_dir / attempt
                output.mkdir()
                receipt = replay(plan['execution'], output)
                require(isinstance(receipt, dict) and receipt, 'invalid_replay_receipt')
                replay_seconds = time.perf_counter() - started
                saved_replay = {'attempt': attempt, 'receipt': receipt, 'replay_seconds': replay_seconds,
                                'replay_process_cpu_seconds': time.process_time() - cpu_started}
                if self.compute_placement is not None:
                    saved_replay['compute_placement'] = self.compute_placement
                self._write_checkpoint(replay_path, job, saved_replay)
            else:
                require(run_id_valid(saved_replay.get('attempt')), 'invalid_replay_attempt')
                output = run_dir / saved_replay['attempt']
                require(output.is_dir() and output.resolve() == output, 'missing_replay_output')
                if job['state'] == 'replaying':
                    replay_seconds = saved_replay['replay_seconds']
            started = time.perf_counter()
            saved_audit = self._checkpoint(audit_path, job)
            verification_seconds = None
            if saved_audit is None:
                job = tx.update(job, 'verifying', failure=None, stage_seconds=replay_seconds)
                cpu_started = time.process_time()
                from .stress_reference import collect_reference
                with collect_reference(plan['accounts']) as stress:
                    audit = verify(plan['execution'], output, saved_replay['receipt'])
                _checked_audit(plan, audit)
                stress_report_seconds = None
                if stress is not None:
                    if plan['runner'] == 'trend_round':
                        stress_started = time.perf_counter()
                    audit["evaluation"]["stress_reference"] = stress.report(output, audit)
                    if plan['runner'] == 'trend_round':
                        stress_report_seconds = time.perf_counter() - stress_started
                saved_audit = {'report': audit, 'attested_at': now(), 'replay_sha256': canonical_hash(saved_replay),
                               'files': _evidence_files(output)}
                if plan['runner'] == 'trend_round':
                    saved_audit['diagnostic_timing'] = {
                        'schema': 'trend_round_worker_timing_v1',
                        'clock': 'process_local_perf_counter',
                        'stress_report_wall_seconds': stress_report_seconds}
                verification_seconds = time.perf_counter() - started
                saved_audit['verification_seconds'] = verification_seconds
                saved_audit['verification_process_cpu_seconds'] = time.process_time() - cpu_started
                self._write_checkpoint(audit_path, job, saved_audit)
            else:
                require(saved_audit.get('replay_sha256') == canonical_hash(saved_replay), 'verification_replay_differs')
                if job['state'] == 'verifying':
                    verification_seconds = saved_audit['verification_seconds']
            _checked_audit(plan, saved_audit['report'])
            job = tx.update(job, 'sealing', failure=None, stage_seconds=verification_seconds)
            started = time.perf_counter()
            envelope = self._seal(job, plan, output, saved_audit)
        except Exception as exc:
            logger.exception('Backtest run %s interrupted in %s', job['run_id'], job['state'])
            code = exc.code if isinstance(exc, ServiceError) else (
                'invalid_execution_evidence' if isinstance(exc, EvidenceError) else 'stage_exception')
            return tx.update(job, failure_states[job['state']], failure=code, stage_seconds=time.perf_counter() - started)
        completed = tx.update(job, 'succeeded', attestation=envelope, stage_seconds=time.perf_counter() - started)
        if cache is not None:
            try:
                publish_verified_books(cache, completed, output, saved_audit, envelope, self.signing_key)
            except Exception:
                # Retain the committed result. A missing cache locator merely
                # makes this independently verified account unavailable for reuse.
                logger.exception('Backtest run %s succeeded but cache publication failed', job['run_id'])
        return completed

    def _seal(self, job, plan, output, saved_audit):
        audit = saved_audit['report']
        # Validate each audited path before the archive deduplicates any bytes.
        try:
            bundle = self.archive.freeze_tree(output, expected_files=saved_audit['files'], io_workers=4)
        except EvidenceError as exc:
            if exc.layer == 'central_storage' and exc.reason == VERIFIED_TREE_CHANGED:
                raise ServiceError('verified_evidence_changed') from exc
            raise
        bundle_path = Path(bundle['path'])
        bundle_bytes = bundle_path.read_bytes()
        members = parse_json(bundle_bytes)['files']
        require({name: {'sha256': member['sha256'], 'bytes': member['byte_size']} for name, member in members.items()}
                == saved_audit['files'], 'verified_evidence_changed')
        accounts = []
        for account in audit['accounts']:
            evidence = []
            for name in account['evidence']:
                require(name in members, 'account_evidence_not_archived')
                member = members[name]
                evidence.append({'path': name, 'sha256': member['sha256'], 'bytes': member['byte_size']})
            accounts.append({**account, 'evidence': evidence})
        manifest = dict(schema=ATTESTATION_SCHEMA, environment=self.jobs.environment, key_id=self.key_id,
                        run_id=job['run_id'], trial_id=plan['trial_id'], task_id=plan['task_id'], lane=plan['lane'],
                        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'],
                        plan_sha256=job['plan_sha256'], build_sha256=self.build_sha256, audit_version=audit['audit_version'],
                        attested_at=saved_audit['attested_at'], accounts=accounts, evaluation=audit['evaluation'],
                        artifact_ref={'sha256': bundle['sha256'], 'bytes': len(bundle_bytes)})
        envelope = sign_manifest(manifest, self.signing_key)
        public_key = self.public_key.public_bytes_raw().hex()

        def resolve_expected(expected_sizes):
            return self.archive.resolve_many(expected_sizes, expected_sizes=expected_sizes, io_workers=4)

        verify_attestation(envelope, {self.key_id: public_key}, environment=self.jobs.environment, trial_id=plan['trial_id'],
                           task_id=plan['task_id'], lane=plan['lane'], definition_sha256=plan['definition_sha256'],
                           plan_revision=plan['plan_revision'], build_sha256=self.build_sha256,
                           run_id=job['run_id'], plan_sha256=job['plan_sha256'],
                           expected_accounts=plan['accounts'], resolve_many=self.archive.resolve_many,
                           resolve_expected=resolve_expected, verified_bundle_bytes=bundle_bytes)
        return envelope
