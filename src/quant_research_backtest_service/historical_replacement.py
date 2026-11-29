"""Read an adopted historical result through the installed verifier and production archive."""

import os
from hashlib import sha256
from pathlib import Path

from quant_research.core.experiment import canonical_hash

from .historical_replay import logical_account
from .protocol import PlanRegistry, ServiceError, canonical_bytes, exact_fields, parse_json, require, verify_attestation
from .qualification import SCHEMA as QUALIFICATION, historical_qualification


SUPERSESSION = 'qr-historical-service-supersession-v1'
_RESULT_FIELDS = ('plan_id', 'item_id', 'delivery_comparison_id', 'status', 'candidate_id', 'lane',
                  'cohort', 'window', 'initial_cash', 'accounts', 'base_accounts', 'comparisons',
                  'base_comparisons', 'cohorts', 'qualification', 'environment', 'service_run_id',
                  'build_sha256', 'artifact_ref', 'deployment_allowed', 'deployment_qualified', 'service_supersession')
_ALIASES = ('comparison', 'cost_comparison', 'delay_comparison', 'reverse_comparison')
_TREND58_ITEM = 'TREND58-VOLUME-MAGNITUDE'
_TREND58_DEFINITION = '1795fd9656c264faa44ba09341bf00661cbbb3c4c377364e3d8a9e253a740d98'


def historical_store_prefix(plan):
    execution = plan['execution']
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
                return FIRE_RESERVES_PREFIX

            if is_fsta08(plan):
                return 'qr_bt_eng_fsta_salvage_'
            if is_fire53(plan):
                return 'qr_bt_eng_fire53_salvage_'

            return 'qr_bt_eng_fire_salvage_' if is_source_plan(plan) else None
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
            prefix = historical_store_prefix(plan)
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
    execution = plan['execution']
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
        audit_version='historical_exact_native_v1')
    declared = manifest['evaluation']
    proof = execution.get('independent_signal_source_ref')
    if proof:
        entry = _resolved_json(resolved, manifest['artifact_ref'])['files']['independent-signal-proof.json']
        require(entry['sha256'] == proof['sha256'] and entry['byte_size'] == proof['bytes'],
                'historical_replacement_signal_proof_differs')
    original_review = _archived_json(store, layer['original_economic_review_ref'])
    require(manifest['artifact_ref'] == layer['artifact_ref']
            and result['artifact_ref'] == manifest['artifact_ref']
            and result['environment'] == manifest['environment']
            and result['service_run_id'] == manifest['run_id']
            and result['build_sha256'] == manifest['build_sha256']
            and result['lane'] == lane and result['cohort'] == execution['cohort']
            and result['candidate_id'].removeprefix('legacy:') == plan['definition_sha256']
            and (plan['runner'] != 't43_reconstruction' or declared.get('opening_policy') == 'original')
            and declared.get('independent_signal_source_ref') == execution.get('independent_signal_source_ref')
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
    for name, original_role in roles.items():
        role = logical_account(name, frozen_plan)
        signed = by_slot[role]
        registered = layer['account_refs'][name]
        aid = signed['computation_id']
        signed_refs = {ref['path']: ref for ref in signed['evidence']}
        manifest_ref = registered['manifest_ref']
        verification_ref = registered['verification_ref']
        tables = registered['tables']
        stem = f'accounts/{aid}/'
        require(registered['computation_id'] == aid and manifest_ref.get('path') == stem + 'manifest.json'
                and verification_ref.get('path') == stem + f'verification-{original_role["account_id"]}.json'
                and 'daily_equity' in tables and set(frozen_plan['delivery_contract']['required_tables']) <= tables.keys()
                and all(ref == signed_refs.get(ref.get('path')) for ref in (manifest_ref, verification_ref, *tables.values()))
                and {ref['path'] for ref in (manifest_ref, verification_ref, *tables.values())} == signed_refs.keys(),
                'historical_replacement_account_binding_differs')
        account_manifest = _resolved_json(resolved, manifest_ref)
        verification = _resolved_json(resolved, verification_ref)
        require((account_manifest.get('audit') or {}).get('status') == 'passed'
                and canonical_hash(account_manifest['identity']) == aid
                and verification['new_account_id'] == aid
                and verification['original_account_id'] == original_role['account_id']
                and verification['original_manifest_sha256'] == original_role['manifest_sha256']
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
