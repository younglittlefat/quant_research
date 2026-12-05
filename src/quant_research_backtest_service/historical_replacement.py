"""Read an adopted historical result through the installed verifier and production archive."""

import os
from hashlib import sha256
from pathlib import Path

from quant_research.core.experiment import canonical_hash

from .historical_replay import logical_account
from .protocol import (PlanRegistry, ServiceError, account_matrix, canonical_bytes, digest, exact_fields, parse_json,
                       require, run_id_valid, verify_attestation)
from .qualification import SCHEMA as QUALIFICATION, historical_qualification


SUPERSESSION = 'qr-historical-service-supersession-v1'
_RESULT_FIELDS = ('plan_id', 'item_id', 'delivery_comparison_id', 'status', 'candidate_id', 'lane',
                  'cohort', 'window', 'initial_cash', 'accounts', 'base_accounts', 'comparisons',
                  'base_comparisons', 'cohorts', 'qualification', 'environment', 'service_run_id',
                  'build_sha256', 'artifact_ref', 'deployment_allowed', 'deployment_qualified', 'service_supersession')
_ALIASES = ('comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison')
_TREND58_ITEM = 'TREND58-VOLUME-MAGNITUDE'
_TREND58_DEFINITION = '1795fd9656c264faa44ba09341bf00661cbbb3c4c377364e3d8a9e253a740d98'
_RUST_FIRE = 'qr-fire-rust-historical-v1'
_INDEPENDENT_SIGNAL_PROOF = 'independent-signal-proof.json'
_REGISTERED_FIRE_AUDIT = 'fire_historical_registered_v1'
_REGISTERED_TREND_AUDIT = 'historical_exact_registered_trend_v1'


def historical_audit_version(plan, claimed):
    """Select only an audit version actually defined for the registered contract."""
    if claimed == _REGISTERED_FIRE_AUDIT:
        from .historical_fire_reserve import is_source_plan

        require(is_source_plan(plan) and plan['execution'].get('schema') == 'historical_legacy_campaign_replay_v1',
                'historical_replacement_audit_version_differs')
        return _REGISTERED_FIRE_AUDIT
    if claimed == _REGISTERED_TREND_AUDIT:
        execution = plan['execution']
        require(plan.get('runner') == 'historical' and plan.get('lane') == 'trend_following'
                and execution.get('schema') == 'historical_campaign_replay_v1'
                and plan.get('trial_id') == execution.get('comparison_id')
                and plan.get('task_id') == execution.get('run_id')
                and plan.get('plan_revision') == _ref_sha(execution, 'plan_ref')
                and all(digest(_ref_sha(execution, name)) for name in
                        ('plan_ref', 'workload_ref', 'result_ref', 'request_ref', 'economic_review_ref')),
                'historical_replacement_audit_version_differs')
        return _REGISTERED_TREND_AUDIT
    return 'historical_exact_native_v1'


def _ref_sha(execution, name):
    ref = execution.get(name)
    return ref.get('sha256') if isinstance(ref, dict) else None


def _rust_store_prefix(settings):
    if settings is None:
        return 'qr_bt_eng_'
    prefix = settings.get('store_prefix')
    if settings.get('environment') != 'engineering' or not isinstance(prefix, str):
        return None
    suffix = prefix.removeprefix('qr_bt_eng_')
    if (suffix != prefix and prefix.endswith('_') and len(prefix) <= 43
            and all(c in 'abcdefghijklmnopqrstuvwxyz0123456789_' for c in suffix)):
        return prefix
    return None


def historical_store_prefix(plan, *, settings=None):
    execution = plan['execution']
    if not isinstance(execution, dict):
        return None
    if execution.get('schema') == 'qr-trend62-rust-historical-v1':
        # The namespace comes from the trusted installed release, never a
        # request or an arbitrary field in the plan. Keep the original queue
        # available for the eventual normal cutover; isolated Rust engineering
        # installations may use their own explicitly registered namespace.
        comparison = execution.get('comparison_id')
        plan_digest = _ref_sha(execution, 'plan_ref')
        if (plan.get('runner') != 'historical' or plan.get('lane') != 'trend_following'
                or not isinstance(execution.get('cohort'), str) or not execution['cohort']
                or not isinstance(comparison, str) or not comparison
                or plan.get('trial_id') != comparison or not digest(plan_digest)
                or plan.get('plan_revision') != plan_digest
                or not run_id_valid(execution.get('original_run_id'))
                or not digest(execution.get('original_artifact_sha256'))
                or not digest(_ref_sha(execution, 'original_plan_ref')) or not digest(_ref_sha(execution, 'packet_ref'))):
            return None
        return _rust_store_prefix(settings)
    if execution.get('schema') == _RUST_FIRE:
        if (plan.get('runner') != 'historical' or plan.get('lane') != 'bank_fire_cashflow'
                or not isinstance(plan.get('trial_id'), str) or not plan['trial_id'].startswith('campaign:')
                or not digest(plan.get('plan_revision'))
                or not isinstance(execution.get('cohort'), str) or not execution['cohort']
                or not run_id_valid(execution.get('original_run_id'))
                or not digest(execution.get('original_artifact_sha256'))
                or not all(digest(_ref_sha(execution, name)) for name in
                           ('original_plan_ref', 'original_installation_ref', 'market_manifest_ref'))):
            return None
        return _rust_store_prefix(settings)
    if 'original_approved_plan' in execution:
        from .historical_reserve_original import PREFIX, original_matches
        return PREFIX if original_matches(plan) else None
    if plan['runner'] == 'historical':
        if 'independent_signal_source_ref' in execution:
            from .historical_fire53 import is_source_plan as is_fire53
            from .historical_fire68 import is_source_plan
            from .historical_fsta08 import is_source_plan as is_fsta08
            from .historical_fire_reserve import PREFIX as FIRE_RESERVES_PREFIX, is_source_plan as is_fire_reserve

            if is_fire_reserve(plan):
                if settings is not None and 'rust_engineering_root_identity' in settings:
                    return _rust_store_prefix(settings)
                return FIRE_RESERVES_PREFIX

            if is_fsta08(plan):
                return 'qr_bt_eng_fsta_salvage_'
            if is_fire53(plan):
                return 'qr_bt_eng_fire53_salvage_'

            return 'qr_bt_eng_fire_salvage_' if is_source_plan(plan) else None
        if (plan.get('lane') == 'trend_following' and execution.get('schema') == 'historical_campaign_replay_v1'
                and settings is not None and 'rust_engineering_root_identity' in settings):
            return _rust_store_prefix(settings)
        return 'qr_bt_eng_'
    if (plan['runner'] != 't43_reconstruction' or plan['lane'] != 'trend_following'
            or execution.get('t43_opening_policy') != 'original'):
        return None
    trial = plan['trial_id']
    if trial.endswith(':T43-CROSSASSET'):
        return 'qr_bt_eng_t43_salvage_'
    if (trial.startswith('campaign:') and trial.endswith(':' + _TREND58_ITEM)
            and plan['definition_sha256'] == _TREND58_DEFINITION
            and plan['task_id'] == execution.get('run_id') == 'research-period-trend-20261006'
            and execution.get('comparison_id') == trial and execution.get('item') == _TREND58_ITEM):
        return 'qr_bt_eng_salvage_'
    return None


def is_exact_historical_plan(plan):
    return historical_store_prefix(plan) is not None


def _releases(root):
    if root is None:
        local = os.environ.get('LOCALAPPDATA')
        require(bool(local), 'historical_replacement_trust_not_configured')
        root = Path(local) / 'QuantResearch' / 'BacktestEngineering' / 'releases'
    return Path(root).resolve(strict=True)


def _fire_original_plan(plan, release_root):
    execution = plan['execution']
    require(is_exact_historical_plan(plan), 'historical_replacement_plan_differs')
    root = _releases(release_root)

    def pinned(reference):
        path = Path(reference['path'])
        require(path.is_absolute() and path.is_file() and path.resolve(strict=True) == path,
                'historical_replacement_original_rust_reference_unavailable')
        return _resolved_json({reference['sha256']: path}, reference)

    installation_ref = execution['original_installation_ref']
    installation = Path(installation_ref['path'])
    require(installation.name == 'installation.json' and installation.parent.parent.resolve() == root,
            'historical_replacement_original_rust_installation_differs')
    settings = pinned(installation_ref)
    old = pinned(execution['original_plan_ref'])
    original = old['execution']
    old_registry = PlanRegistry([], plan_dir=installation.parent / 'plans')
    approved = old_registry.get(old['trial_id'], old['definition_sha256'], 'research')
    require(approved == old and settings.get('environment') == 'engineering'
            and settings.get('build_sha256') == old['build_sha256']
            and all(plan[key] == old[key] for key in ('runner', 'lane', 'trial_id', 'task_id', 'definition_sha256',
                                                       'plan_revision', 'disclosure', 'principals'))
            and account_matrix(old['accounts'], bare=True) == account_matrix(plan['accounts'], bare=True)
            and original['schema'] == 'historical_legacy_campaign_replay_v1'
            and original['cohort'] == execution['cohort']
            and original['comparison_id'] == plan['trial_id'] and original['run_id'] == plan['task_id']
            and original['plan_ref']['sha256'] == plan['plan_revision']
            and digest(_ref_sha(original, 'independent_signal_source_ref'))
            and 'cost_policy' not in original and 'share_exchange_amendment' not in original,
            'historical_replacement_original_rust_plan_differs')
    return settings, old


def historical_execution(plan, *, release_root=None):
    """Read the original execution fields while preserving the signed service plan."""
    execution = plan['execution']
    if execution.get('schema') != _RUST_FIRE:
        return execution
    _, old = _fire_original_plan(plan, release_root)
    return old['execution']


def historical_original_accounts(plan, manifest, *, release_root=None):
    """Read the issued Python predecessor when the new proof compares its service accounts."""
    execution = plan['execution']
    if execution.get('schema') != _RUST_FIRE:
        return {}
    from quant_research.adapters.central import CentralStore

    from .jobs import MySQLJobs

    settings, old = _fire_original_plan(plan, release_root)
    store = CentralStore(prefix=settings['store_prefix'], archive_root=settings['archive_root'])
    run = execution['original_run_id']
    old_hash = canonical_hash(old)
    job = MySQLJobs(store, settings['environment']).get(run)
    require(job and job['state'] == 'succeeded' and job['trial_id'] == old['trial_id']
            and job['definition_sha256'] == old['definition_sha256'] and job['plan_sha256'] == old_hash
            and job['principal'] in old['principals'],
            'historical_replacement_original_rust_run_differs')
    envelope = job['attestation']
    require(manifest['evaluation']['delivery_compatibility']['original_attestation_sha256'] == canonical_hash(envelope),
            'historical_replacement_original_rust_run_differs')
    resolved = {}

    def resolve_expected(sizes):
        resolved.update(store.resolve_many(sizes, expected_sizes=sizes, io_workers=4))
        return resolved

    original = verify_attestation(
        envelope, {settings['key_id']: settings['public_key_hex']}, environment=settings['environment'],
        trial_id=old['trial_id'], task_id=old['task_id'], lane=old['lane'], definition_sha256=old['definition_sha256'],
        plan_revision=old['plan_revision'], expected_accounts=old['accounts'], resolve_many=store.resolve_many,
        plan_sha256=old_hash, build_sha256=old['build_sha256'], run_id=run, audit_version='historical_exact_native_v1',
        resolve_expected=resolve_expected)
    require(original['artifact_ref']['sha256'] == execution['original_artifact_sha256']
            and original['evaluation']['independent_signal_source_ref'] == old['execution']['independent_signal_source_ref'],
            'historical_replacement_original_rust_run_differs')
    return {(row['role'], row['scenario']): (row, resolved) for row in original['accounts']}


def historical_account_predecessor(original, original_approval):
    """Return the account identity and manifest the new comparison must cite."""
    if original_approval is None:
        return original['account_id'], original['manifest_sha256']
    signed, resolved = original_approval
    aid = signed['computation_id']
    stem = f'accounts/{aid}/'
    evidence = {ref['path']: ref for ref in signed['evidence']}
    manifest_ref = evidence.get(stem + 'manifest.json')
    verification_ref = evidence.get(stem + f'verification-{original["account_id"]}.json')
    require(manifest_ref is not None and verification_ref is not None,
            'historical_replacement_original_rust_account_differs')
    manifest = _resolved_json(resolved, manifest_ref)
    verification = _resolved_json(resolved, verification_ref)
    require(canonical_hash(manifest['identity']) == aid and manifest['audit']['status'] == 'passed'
            and verification['new_account_id'] == aid and verification['original_account_id'] == original['account_id']
            and verification['original_manifest_sha256'] == original['manifest_sha256']
            and verification['independent_audit']['status'] == 'passed'
            and verification['exact_table_comparison']['status'] == 'passed'
            and verification['exact_table_comparison']['tables'] == len(manifest['tables']),
            'historical_replacement_original_rust_account_differs')
    return aid, manifest_ref['sha256']


def verify_historical_signal_proof(plan, execution, evaluation, files, resolved):
    approved = execution.get('independent_signal_source_ref')
    proof = evaluation.get('independent_signal_source_ref')
    rust_fire = plan['execution'].get('schema') == _RUST_FIRE
    name = _INDEPENDENT_SIGNAL_PROOF
    require((isinstance(proof, dict) and proof.get('path') == name) if rust_fire else proof == approved,
            'historical_replacement_signal_proof_differs')
    if proof is None:
        return
    entry = files.get(name, {})
    require(entry.get('sha256') == proof.get('sha256') and entry.get('byte_size') == proof.get('bytes')
            and digest(proof.get('sha256')) and proof['sha256'] in resolved,
            'historical_replacement_signal_proof_differs')
    if rust_fire:
        source = _resolved_json(resolved, proof)
        require(source.get('schema') == 'qr-rust-fire-historical-source-v1'
                and source.get('plan_sha256') == canonical_hash(plan)
                and source.get('market_manifest_ref') == plan['execution']['market_manifest_ref']
                and source.get('original_signed_source_ref') == approved
                and source.get('old_target_and_receipt_comparison') == 'all_formed_rows_exact',
                'historical_replacement_signal_proof_differs')


def _approved(root, approval, trial):
    for release in sorted(_releases(root).iterdir()):
        if (release.is_symlink() or not (release / 'installation.json').is_file()
                or not (release / 'plans').is_dir()):
            continue
        settings = parse_json((release / 'installation.json').read_bytes())
        if (settings.get('environment') != 'engineering'
                or settings.get('build_sha256') != approval['build_sha256']
                or settings.get('key_id') != approval['key_id']):
            continue
        registry = PlanRegistry([], plan_dir=release / 'plans')
        try:
            plan = registry.get(trial, approval['definition_sha256'], 'research')
        except ServiceError as exc:
            if exc.status != 404:
                raise
            continue
        if canonical_hash(plan) == approval['plan_sha256']:
            prefix = historical_store_prefix(plan, settings=settings)
            require(prefix is not None and settings.get('store_prefix') == prefix
                    and plan['plan_revision'] == approval['plan_revision'],
                    'historical_replacement_plan_differs')
            return settings, plan
    raise ServiceError('historical_replacement_approval_unavailable')


def _archived_json(store, ref):
    path = store.resolve(ref['sha256'])
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == ref['sha256'] and len(raw) == ref.get('bytes', len(raw)),
            'historical_replacement_archive_ref_changed')
    return parse_json(raw)


def read_active_replacement(pointer, *, result_ref, comparison_id, lane, task_id, original_plan_ref,
                            original_review_ref=None, original_review_refs=(), store, release_root=None):
    require(isinstance(pointer, dict) and bool(result_ref) and pointer.get('result_ref') == result_ref,
            'active_historical_replacement_differs_from_delivery')
    result = _archived_json(store, result_ref)
    current = read_replacement(result, comparison_id=comparison_id, lane=lane, task_id=task_id,
                               original_plan_ref=original_plan_ref, store=store, release_root=release_root)
    manifest = current['manifest']
    bound_review = manifest['evaluation']['original_review_sha256']
    require(pointer.get('service_run_id') == manifest['run_id']
            and pointer.get('original_result_ref') == current['original_result_ref']
            and any(ref and ref.get('sha256') == bound_review for ref in (original_review_ref, *original_review_refs)),
            'active_historical_replacement_run_or_review_differs')
    return result, current


def read_replacement(result, *, comparison_id, lane, task_id, original_plan_ref, store, release_root=None):
    """Return verified current service accounts without rebinding the original contract's account identities."""
    layer = result.get('service_supersession')
    require(isinstance(layer, dict) and layer.get('schema') == SUPERSESSION
            and result.get('delivery_comparison_id') == comparison_id and result.get('status') == 'completed',
            'invalid_historical_replacement')
    aliases = layer['metric_aliases']
    require(isinstance(aliases, dict) and set(aliases) <= set(_ALIASES), 'historical_replacement_metric_alias_differs')
    exact_fields(result, (*_RESULT_FIELDS, *aliases), 'invalid_historical_replacement_result_fields')
    approval = layer['approval']
    settings, plan = _approved(release_root, approval, comparison_id)
    execution = historical_execution(plan, release_root=release_root)
    envelope = layer['signed_attestation']
    require(plan['lane'] == lane and plan['task_id'] == task_id and execution['comparison_id'] == comparison_id
            and plan['build_sha256'] == approval['build_sha256']
            and plan['plan_revision'] == execution['plan_ref']['sha256']
            and execution['plan_ref']['sha256'] == original_plan_ref['sha256']
            and execution['result_ref'] == layer['original_result_ref']
            and execution['economic_review_ref'] == layer['original_economic_review_ref']
            and execution['result_ref']['path'] == layer['original_result_path']
            and layer['approved_plan_ref']['sha256'] == approval['plan_sha256']
            and layer['signed_wire_ref']['sha256'] == sha256(canonical_bytes(envelope)).hexdigest()
            and _archived_json(store, layer['approved_plan_ref']) == plan
            and _archived_json(store, layer['signed_wire_ref']) == envelope,
            'historical_replacement_original_scope_differs')
    resolved = {}

    def resolve_many(hashes):
        paths = store.resolve_many(hashes)
        resolved.update(paths)
        return paths

    manifest = verify_attestation(
        envelope, {settings['key_id']: settings['public_key_hex']},
        environment=settings['environment'], trial_id=comparison_id, task_id=task_id, lane=lane,
        definition_sha256=plan['definition_sha256'], plan_revision=plan['plan_revision'], expected_accounts=plan['accounts'],
        resolve_many=resolve_many, plan_sha256=approval['plan_sha256'], build_sha256=settings['build_sha256'],
        audit_version=historical_audit_version(plan, envelope['manifest'].get('audit_version')))
    declared = manifest['evaluation']
    if (declared.get('independent_signal_source_ref') is not None
            or execution.get('independent_signal_source_ref') is not None):
        files = _resolved_json(resolved, manifest['artifact_ref'])['files']
        verify_historical_signal_proof(plan, execution, declared, files, resolved)
    original_review = _archived_json(store, layer['original_economic_review_ref'])
    require(manifest['artifact_ref'] == layer['artifact_ref']
            and result['artifact_ref'] == manifest['artifact_ref']
            and result['environment'] == manifest['environment']
            and result['service_run_id'] == manifest['run_id']
            and result['build_sha256'] == manifest['build_sha256']
            and result['lane'] == lane and result['cohort'] == execution['cohort']
            and result['candidate_id'].removeprefix('legacy:') == plan['definition_sha256']
            and (plan['runner'] != 't43_reconstruction' or declared.get('opening_policy') == 'original')
            and declared['original_review_sha256'] == layer['original_economic_review_ref']['sha256']
            and original_review['comparison_id'] == comparison_id and original_review['complete'] is True
            and original_review['comparison_sha256'] == layer['original_comparison_sha256']
            and declared['comparisons'] == original_review['comparisons'] == layer['comparisons'] == result['comparisons']
            and result['base_comparisons'] == {role: pair for role, pair in declared['comparisons'].items()
                                              if role.startswith('base:')}
            and declared['cohorts'] == original_review['cohorts'] == layer['cohorts'] == result['cohorts']
            and all(result['window'] == {field: span[field] for field in ('start', 'end')}
                    and result['initial_cash'] == span['initial_cash']
                    for span in declared['cohorts'].values()),
            'historical_replacement_signed_evidence_differs')
    original = _archived_json(store, layer['original_result_ref'])
    require(original.get('delivery_comparison_id') == comparison_id
            and original['item_id'] == result['item_id']
            and original.get('qualification') == layer['original_qualification'],
            'historical_replacement_original_result_differs')
    for field in _ALIASES:
        signed_names = sorted(name for name, value in declared['comparisons'].items()
                              if field in original and value == original[field])
        require((bool(signed_names) == (field in result) == (field in aliases))
                and (not signed_names or (aliases[field] == signed_names and result[field] == original[field])),
                'historical_replacement_metric_alias_differs')
    roles = {**original['accounts'], **original['base_accounts']}
    projected = {**result['accounts'], **result['base_accounts']}
    require(roles and set(roles) == set(layer['account_refs']) == set(projected)
            and result['accounts'].keys() == original['accounts'].keys()
            and result['base_accounts'].keys() == original['base_accounts'].keys(),
            'historical_replacement_original_roles_differ')
    frozen_plan = _archived_json(store, original_plan_ref)
    require(original['plan_id'] == result['plan_id'] == canonical_hash(frozen_plan),
            'historical_replacement_original_plan_differs')
    qualification = declared.get('qualification')
    if qualification is None:
        originals = {role['account_id']: role for role in roles.values()}
        require(layer['original_manifest_refs'].keys() == originals.keys(),
                'historical_replacement_original_manifests_differ')
        for aid, original_role in originals.items():
            ref = layer['original_manifest_refs'][aid]
            saved = _archived_json(store, ref)
            require(ref['sha256'] == original_role['manifest_sha256']
                    and saved['identity'] == original_role['identity'] and saved['audit']['status'] == 'passed',
                    'historical_replacement_original_manifests_differ')
        qualification = historical_qualification(frozen_plan, list(originals.values()),
                                                 original_t43=plan['runner'] == 't43_reconstruction')
        require(layer['qualification_source'] == 'verified_original_manifests',
                'historical_replacement_qualification_provenance_differs')
    else:
        require(layer['qualification_source'] == 'signed_manifest',
                'historical_replacement_qualification_provenance_differs')
    require(qualification == layer['qualification'] == result['qualification'] and qualification['schema'] == QUALIFICATION
            and qualification['production_adoption_certified'] is False
            and qualification['live_opening_tradability_certified'] is False
            and result['deployment_allowed'] is False and result['deployment_qualified'] is False,
            'historical_replacement_qualification_differs')
    by_slot = {(row['role'], row['scenario']): row for row in manifest['accounts'] if row['cohort'] == execution['cohort']}
    require(len(by_slot) == len(roles) and {logical_account(name, frozen_plan) for name in roles} == by_slot.keys(),
            'historical_replacement_role_matrix_differs')

    def path_ref(ref):
        return {**ref, 'path': str(resolved[ref['sha256']])}

    accounts = {}
    predecessors = historical_original_accounts(plan, manifest, release_root=release_root)
    for name, original_role in roles.items():
        role = logical_account(name, frozen_plan)
        old_id, old_manifest = historical_account_predecessor(original_role, predecessors[role] if predecessors else None)
        signed = by_slot[role]
        registered = layer['account_refs'][name]
        aid = signed['computation_id']
        signed_refs = {ref['path']: ref for ref in signed['evidence']}
        manifest_ref = registered['manifest_ref']
        verification_ref = registered['verification_ref']
        tables = registered['tables']
        stem = f'accounts/{aid}/'
        expected_paths = (manifest_ref, verification_ref, *tables.values())
        if plan['execution'].get('schema') == _RUST_FIRE:
            expected_paths += (declared['independent_signal_source_ref'],)
        require(registered['computation_id'] == aid and manifest_ref.get('path') == stem + 'manifest.json'
                and verification_ref.get('path') == stem + f'verification-{old_id}.json'
                and 'daily_equity' in tables and set(frozen_plan['delivery_contract']['required_tables']) <= tables.keys()
                and all(ref == signed_refs.get(ref.get('path')) for ref in expected_paths)
                and {ref['path'] for ref in expected_paths} == signed_refs.keys(),
                'historical_replacement_account_binding_differs')
        account_manifest = _resolved_json(resolved, manifest_ref)
        verification = _resolved_json(resolved, verification_ref)
        require((account_manifest.get('audit') or {}).get('status') == 'passed'
                and canonical_hash(account_manifest['identity']) == aid
                and verification['new_account_id'] == aid
                and verification['original_account_id'] == old_id
                and verification['original_manifest_sha256'] == old_manifest
                and verification['exact_table_comparison']['status'] == 'passed'
                and verification['exact_table_comparison']['tables'] == len(tables)
                and verification['independent_audit']['status'] == 'passed'
                and set(account_manifest['tables']) == tables.keys()
                and all(tables[k]['path'] == stem + ref['file'] and tables[k]['sha256'] == ref['sha256']
                        for k, ref in account_manifest['tables'].items()),
                'historical_replacement_account_manifest_differs')
        exact_fields(projected[name], ('account_id', 'manifest_sha256', 'manifest_ref', 'verification_ref',
                                       'identity', 'audit'), 'invalid_historical_replacement_account_fields')
        require(projected[name]['account_id'] == aid
                and projected[name]['manifest_sha256'] == manifest_ref['sha256']
                and projected[name]['manifest_ref'] == manifest_ref
                and projected[name]['verification_ref'] == verification_ref
                and projected[name]['identity'] == account_manifest['identity']
                and projected[name]['audit'] == account_manifest['audit'],
                'historical_replacement_projected_account_differs')
        accounts[name] = {'account_id': aid, 'manifest_sha256': manifest_ref['sha256'],
                          'identity': account_manifest['identity'], 'audit': account_manifest['audit'],
                          'original_account_id': original_role['account_id'], 'role': role[0], 'scenario': role[1],
                          'manifest_ref': path_ref(manifest_ref), 'verification_ref': path_ref(verification_ref),
                          'tables': {key: path_ref(ref) for key, ref in tables.items()},
                          'table_schemas': account_manifest['tables']}
    return {'manifest': manifest, 'accounts': accounts, 'account_root': str(store.archive_root), 'original': original,
            'cohort': execution['cohort'], 'original_result_ref': layer['original_result_ref'],
            'qualification': qualification, 'qualification_source': layer['qualification_source']}


def _resolved_json(resolved, ref):
    raw = resolved[ref['sha256']].read_bytes()
    require(sha256(raw).hexdigest() == ref['sha256'] and len(raw) == ref['bytes'],
            'historical_replacement_member_changed')
    return parse_json(raw)
