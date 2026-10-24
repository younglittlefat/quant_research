"""Bounded NAS-only source preparation using the archived AER generators.

This stage does not admit a source, execute an account, or write a ledger.
Its Base stream and every input substitution are explicit pinned spec inputs.
The original generator's source/definition errors remain per-provider gaps.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import pickle
import socket
import sys
import time
import traceback
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import warnings

from quant_research.adapters.storage import Snapshot, file_hash, json_value, read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import nas_output
from quant_research.continuity.contracts import require, verify_ref
from quant_research.core.experiment import canonical_hash

STAGE_VERSION = 1


def freeze_source_extension(ctx, request):
    """Freeze additive original-source routes; no Source or account writes.

    This uses the already archived full Base and original generator products.
    Old routes, the finite policy and all old catalogues remain unchanged.
    Actual source preflight and complete NI preparation are still mandatory.
    """
    import pandas as pd
    require(request == read_json(verify_ref(ctx.stage['request_ref'], ctx.workspace)), 'request changed')
    require(request['author'] == '/root' and request['financial_calls_authorized'] is False,
            'source extension has no financial authority')
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    from quant_research.continuity.process_guard import wait_for_original_guard
    wait_for_original_guard(guard, Path(request['output_root']).parent/'source-extension-guard-waits')
    out = nas_output(request['output_root'])
    require(not out.exists(), 'preserve source attempt')
    out.mkdir(parents=True)
    read = lambda ref: read_json(verify_ref(ref, ctx.workspace))
    original = read(request['original_mandate_ref'])
    ordinary = read(request['catalog_ref'])
    catalog = deepcopy(read(request['Base_catalog_ref']))
    cohort = request['cohort']
    window = catalog['cohorts'][cohort]['window']
    require(window == request['window'], 'source extension changed full cohort')
    benchmark = original['benchmarks'][original['target']]
    require(benchmark['entrypoint']['sha256'] ==
            '87b1fa242ec436d38e5d93e99275a25e88bc8bac606592e63ba57c1e9112e6e4',
            'original finite dispatch changed')
    base = pd.read_parquet(verify_ref(catalog['base_targets_ref'], ctx.workspace)).set_index('formation_date')
    base.index = pd.to_datetime(base.index)
    calendar = base.loc[window['start']:window['end']].index
    products, refs = {}, []
    for result_ref in request['generation_result_refs']:
        result = read(result_ref)
        require(result['financial_calls'] == result['production_writes'] == 0 and
                result['cohort'] == cohort and result['window'] == window,
                'source product belongs to another cohort')
        refs.append(result_ref)
        for pid, row in result['providers'].items():
            require(pid not in products or products[pid] == row, 'source products conflict')
            products[pid] = row
    accepted, failures, provider_checks = [], [], {}
    for item in request['items']:
        require(item not in catalog['items'], 'never replace a frozen finite definition')
        definition = ordinary['items'][item]
        gaps = [dict(provider=pid, original_error=products.get(pid))
                for pid in definition['providers'].values()
                if products.get(pid, {}).get('status') != 'prepared']
        if gaps:
            failures.append(dict(item=item, stage='original_source_generation', gaps=gaps))
            continue
        for pid in definition['providers'].values():
            row = products[pid]
            target = pd.read_parquet(verify_ref(row['target_ref'], ctx.workspace)).set_index('formation_date')
            target.index = pd.to_datetime(target.index)
            receipt = pd.read_parquet(verify_ref(row['receipt_ref'], ctx.workspace))
            receipt.formation_date = pd.to_datetime(receipt.formation_date)
            details = read(row['details_ref'])
            require(target.index.equals(calendar) and target.index.is_unique and
                    pd.DatetimeIndex(receipt.formation_date).equals(calendar),
                    'source product calendar differs', item=item, provider=pid)
            require(set(target) <= set(catalog['codes']) and target.ge(-1e-12).all().all()
                    and target.sum(axis=1).le(1+1e-8).all(), 'source product violates original scope')
            require(pd.DatetimeIndex(details['decisions']).equals(calendar), 'source decision calendar differs')
            timing = {}
            for field in ('source_date_max', 'source_trade_date_max', 'model_score_date', 'latest_decision_basis_date'):
                if field in receipt:
                    observed = pd.to_datetime(receipt[field])
                    require((observed.isna() | observed.le(receipt.formation_date)).all(),
                            'original source date is in the future', item=item, field=field)
                    timing[field] = dict(checked_rows=int(observed.notna().sum()), future_rows=0)
            provider_checks[pid] = dict(sessions=len(calendar), time_fields=timing,
                original_result=row, financial_calls=0, fresh_account_preflight_required=True)
            catalog['cohorts'][cohort]['providers'][pid] = deepcopy(row)
        catalog['items'][item] = deepcopy(definition)
        accepted.append(item)
    require(accepted, 'no original-source product available')
    catalog['batch_source_generation_refs'] = refs
    write_json(out/'source-checks.json', dict(providers=provider_checks, failures=failures,
        original_Base_catalog_ref=request['Base_catalog_ref'], financial_calls=0,
        qualification='Source generation/calendar/time checks only; actual preflight, implementation and full NI remain required.'))
    catalog['batch_source_calendar_checks_ref'] = reference(out/'source-checks.json')
    write_json(out/'catalog.json', catalog)
    catalog_ref = reference(out/'catalog.json')
    mandate = deepcopy(original)
    routes = mandate['benchmarks'][mandate['target']]['config']['finite_routes']
    for item in accepted:
        row = ordinary['items'][item]
        require(not any(r['candidate_id'] == row['candidate_id'] and r['window'] == window for r in routes),
                'do not overwrite an old Source route')
        routes.append(dict(item_id=item, candidate_id=row['candidate_id'], cohort=cohort, window=window,
            experiment_sha256=canonical_hash(row['experiment']), config=dict(catalog_ref=catalog_ref)))
    write_json(out/'mandate.json', mandate)
    result = dict(schema='native_AER_additive_original_Source_extension_v1', author='/root',
        status='frozen_pending_actual_preflight_and_Source_adoption', policy_ref=request['policy_ref'],
        original_mandate_ref=request['original_mandate_ref'], mandate_ref=reference(out/'mandate.json'),
        catalog_ref=catalog_ref, original_Base_catalog_ref=request['Base_catalog_ref'],
        source_checks_ref=reference(out/'source-checks.json'), accepted=accepted, failures=failures,
        cohort=cohort, window=window, old_routes_unchanged=True, old_finite_policy_unchanged=True,
        economic_rules_changed=False, financial_calls=0, production_writes=0)
    write_json(out/'result.json', result)
    return result


def extended_mandate(extension_ref, original, workspace):
    """Verify the precise additive Source delta before original ledger.revise."""
    read = lambda ref: read_json(verify_ref(ref, workspace))
    extension = read(extension_ref)
    require(extension['schema'] == 'native_AER_additive_original_Source_extension_v1'
            and extension['author'] == '/root' and extension['financial_calls'] == extension['production_writes'] == 0,
            'invalid original Source extension')
    require(read(extension['original_mandate_ref']) == original, 'Source extension has another original mandate')
    result = read(extension['mandate_ref'])
    target = original['target']
    old, new = original['benchmarks'][target], result['benchmarks'][target]
    require(old['entrypoint'] == new['entrypoint'] and old['function'] == new['function'], 'Source factory changed')
    old_routes, new_routes = old['config']['finite_routes'], new['config']['finite_routes']
    require(new_routes[:len(old_routes)] == old_routes and len(new_routes) == len(old_routes)+len(extension['accepted']),
            'Source extension changed an old route')
    restored = deepcopy(result)
    restored['benchmarks'][target]['config']['finite_routes'] = deepcopy(old_routes)
    require(restored == original, 'Source extension changed economic/other mandate fields')
    catalog = read(extension['catalog_ref'])
    old_catalog = read(extension['original_Base_catalog_ref'])
    for field in ('c889_policy_ref', 'c889_source_map_ref', 'base_targets_ref', 'base_receipt_ref',
                  'snapshot_root', 'snapshot_identity', 'prefix_config_ref', 'codes'):
        require(catalog[field] == old_catalog[field], 'Source extension changed original Base/policy', field=field)
    for item, row in old_catalog['items'].items():
        require(catalog['items'][item] == row, 'Source extension changed old definition')
    for route in new_routes[len(old_routes):]:
        row = catalog['items'][route['item_id']]
        require(route['item_id'] in extension['accepted'] and route['candidate_id'] == row['candidate_id']
                and route['experiment_sha256'] == canonical_hash(row['experiment'])
                and route['cohort'] == extension['cohort'] and route['window'] == extension['window']
                and route['config'] == dict(catalog_ref=extension['catalog_ref']), 'Source route identity changed')
    return result


def prepare_targets(ctx, request):
    import pandas as pd
    from quant_research import runner
    from quant_research.lanes import aer_actual

    workspace = ctx.workspace
    require(request['author'] == '/root' and request['financial_calls_authorized'] is False,
            'source-only preparation cannot authorize accounts')
    require(request == read_json(verify_ref(ctx.stage['request_ref'], workspace)), 'request changed')
    started = time.perf_counter()
    out = nas_output(request['output_root'])
    require(not out.exists(), 'preserve the existing source attempt; no automatic replay')
    out.mkdir(parents=True)
    (out/'executed-source-stage.py').write_bytes(Path(__file__).read_bytes())
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    from quant_research.continuity.process_guard import wait_for_original_guard
    def check_guard():
        return wait_for_original_guard(guard, out/'external-guard-STOPs')
    check_guard()

    def read(ref):
        return read_json(verify_ref(ref, workspace))

    catalog = read(request['catalog_ref'])
    original = read(request['original_mandate_ref'])
    protocol = read(request['source_protocol_ref'])
    providers_ref = protocol['provider_inputs_ref']
    providers = read(providers_ref)
    base_catalog = read(request['Base_catalog_ref'])
    cohort, window = request['cohort'], request['window']
    require(base_catalog['cohorts'][cohort]['window'] == window, 'Base window differs')
    base = pd.read_parquet(verify_ref(base_catalog['base_targets_ref'], workspace)).set_index('formation_date')
    base.index = pd.to_datetime(base.index)
    base = base.loc[window['start']:window['end']]
    receipt = pd.read_parquet(verify_ref(base_catalog['base_receipt_ref'], workspace))
    receipt.formation_date = pd.to_datetime(receipt.formation_date)
    receipt = receipt[receipt.formation_date.isin(base.index)].reset_index(drop=True)
    require(base.index.is_unique and len(base) and receipt.formation_date.isin(base.index).all(),
            'incomplete original Base calendar')
    signal_manifest = verify_ref(protocol['signal_snapshot_ref'], workspace)
    # Snapshot verifies its manifest and tables itself. Its historical pathname
    # is a retained input; resolve_evidence supplies the existing NAS mapping.
    snapshot_root = Path(protocol['signal_snapshot_ref']['path']).parent
    require(snapshot_root.is_dir(), 'retained signal snapshot tree is unavailable')
    require(file_hash(snapshot_root/'manifest.json') == protocol['signal_snapshot_ref']['sha256'],
            'retained signal snapshot manifest differs')
    snapshot = Snapshot(snapshot_root)
    raw = snapshot.table('base_quotes')
    require(original['execution']['initial_cash'] == 50000, 'AER capital changed')

    overrides = dict(read(protocol['supplementary_inputs_ref'])['overrides'])
    override_refs = [protocol['supplementary_inputs_ref']]
    for key in ('raw_feature_extension_ref', 'economic_extension_ref', 'publication_extension_ref',
                'monthly_extension_ref', 'balance_extension_ref', 'cash_extension_ref', 'boundary_extension_ref'):
        if key in protocol:
            document = read(protocol[key])
            overrides.update(document['overrides'])
            if cohort == 'cash_start_2021' and key == 'boundary_extension_ref':
                overrides.update(document['early_2021_overrides'])
            override_refs.append(protocol[key])
    for ref in [*protocol.get('prefix_extension_refs', []), *protocol.get('final_prefix_extension_refs', [])]:
        overrides.update(read(ref)['overrides'])
        override_refs.append(ref)
    returns = read(protocol['extended_returns_ref'])['input_extensions']
    quotes = read(protocol['extended_quote_variants_ref'])['quote_extensions']
    resolved, substituted, memo, modules, dependency_names = {}, {}, {}, {}, set()

    def materialize(ref):
        digest = ref['sha256']
        if digest not in resolved:
            resolved[digest] = reference(verify_ref(ref, workspace))
        return resolved[digest]

    def substitute(value):
        if isinstance(value, dict):
            if {'path', 'sha256'} <= set(value):
                digest = value['sha256']
                selected = next((mapping[digest]['extended_ref'] for mapping in (overrides, returns, quotes)
                                 if digest in mapping), None)
                if selected is not None:
                    verify_ref(selected, workspace)
                    substituted[digest] = dict(original_ref=value, extended_ref=selected)
                    return selected
                return materialize(value)
            return {key: substitute(member) for key, member in value.items()}
        if isinstance(value, list):
            return [substitute(member) for member in value]
        return value

    def load(name, ref):
        dependency_names.add(name)
        path = verify_ref(materialize(ref), workspace)
        module = ModuleType(name)
        module.__file__ = str(path)
        sys.modules[name] = module
        if b'OLD_PATH=Path(__file__)' in path.read_bytes():
            matches = [candidate for candidate in (workspace/'tools/research').glob('*/provider.py')
                       if file_hash(candidate) == ref['sha256']]
            require(len(matches) == 1, 'original relative dependency layout is unresolved')
            module.__file__ = str(matches[0])
        exec(compile(path.read_bytes(), str(path), 'exec'), module.__dict__)
        if hasattr(module, 'generate'):
            original_generate = module.generate
            def cached(*args, **kwargs):
                key = hashlib.sha256(pickle.dumps((ref['sha256'], args, kwargs), protocol=5)).hexdigest()
                if key not in memo:
                    memo[key] = original_generate(*args, **kwargs)
                return deepcopy(memo[key])
            module.generate = cached
        return module

    def prepare_base(provider_request):
        columns = provider_request['config'].get('execution_codes', sorted(base.columns))
        adapter = SimpleNamespace(snapshot=snapshot, quotes={
            field: raw.pivot(index='trade_date', columns='ts_code', values=field).reindex(
                index=base.index, columns=columns) for field in ('open', 'close', 'pre_close', 'volume')})
        return dict(adapter=adapter, targets=base.reindex(columns=columns, fill_value=0.).copy(),
                    details=dict(decisions=base.index, receipt=receipt.copy()), sessions=base.index,
                    source_preflight=dict(scope='source-only exact retained Base; admission remains pending'))

    def deny(*args, **kwargs):
        raise RuntimeError('source-only generator attempted network/account execution')

    items = request['items']
    require(0 < len(items) <= 10 and len(set(items)) == len(items), 'finite batch of at most ten required')
    selected = {pid for item in items for pid in catalog['items'][item]['providers'].values()}
    require(selected <= set(providers['providers']), 'selected original provider is absent')
    write_json(out/'frozen-source-inputs.json', dict(request_ref=ctx.stage['request_ref'],
        original_stage_ref=ctx.ref('original_source'), Base_catalog_ref=request['Base_catalog_ref'],
        provider_inputs_ref=providers_ref, override_manifest_refs=override_refs,
        financial_calls=0, SOURCE_admitted=False))
    results, previous_digest = {}, None
    saved_modules = dict(sys.modules)
    try:
        with Snapshot.reuse_scope(), patch.object(runner, 'execute_account', deny), patch.object(runner, 'run_campaign', deny):
            for pid in sorted(selected, key=lambda key: (providers['providers'][key]['local_entrypoint']['sha256'], key)):
                check_guard()
                row = providers['providers'][pid]
                tick = time.perf_counter()
                captured = Counter()
                def record_warning(message, category, filename, lineno, file=None, line=None):
                    captured[(category.__name__, str(message), str(filename), int(lineno))] += 1
                folder = out/'providers'/pid
                folder.mkdir(parents=True)
                try:
                    original_provider = row['original_provider']
                    config = substitute(deepcopy(original_provider['config']))
                    config.update(snapshot_root=str(snapshot.root), snapshot_identity=snapshot.identity)
                    call = dict(lane='adaptive_etf_rotation', config=config, workspace=workspace,
                                window=window, constraints=original['constraints'], execution=original['execution'])
                    digest = row['local_entrypoint']['sha256']
                    if digest != previous_digest:
                        modules.clear()
                        memo.clear()
                        previous_digest = digest
                    pending = dict(original_provider.get('dependency_modules', {}))
                    # Resolve archival metadata before denying generator network
                    # access. The generator only sees verified NAS file paths.
                    materialize(row['local_entrypoint'])
                    for dependency in pending.values():
                        materialize(dependency)
                    with warnings.catch_warnings(), patch.object(warnings, 'showwarning', record_warning), \
                         patch.object(aer_actual, 'prepare', prepare_base), patch.object(socket.socket, 'connect', deny), \
                         patch.object(socket, 'create_connection', deny):
                        warnings.simplefilter('always')
                        while pending:
                            advanced = False
                            for name, ref in list(pending.items()):
                                try:
                                    load(name, ref)
                                except ModuleNotFoundError:
                                    continue
                                del pending[name]
                                advanced = True
                            require(advanced, 'original dependency alias graph cannot be loaded')
                        if digest not in modules:
                            modules[digest] = load('_aer_original_'+digest, row['local_entrypoint'])
                        prepared = modules[digest].prepare(call)
                    targets, details = prepared['targets'], prepared['details']
                    require(targets.index.equals(base.index) and targets.index.is_unique, 'target calendar differs')
                    require(targets.ge(-1e-12).all().all() and targets.sum(axis=1).le(1+1e-8).all(),
                            'original targets violate unlevered long-only scope')
                    targets.rename_axis('formation_date').reset_index().to_parquet(folder/'targets.parquet', index=False)
                    details['receipt'].to_parquet(folder/'receipt.parquet', index=False)
                    detail = {key: value for key, value in details.items() if key not in ('receipt', 'decisions')}
                    detail['decisions'] = list(details['decisions'])
                    write_json(folder/'details.json', json_value(detail))
                    results[pid] = dict(status='prepared', original_provider_ref=providers_ref,
                        provider_id=pid, uses=row['uses'], target_ref=reference(folder/'targets.parquet'),
                        receipt_ref=reference(folder/'receipt.parquet'), details_ref=reference(folder/'details.json'),
                        sessions=len(targets), seconds=time.perf_counter()-tick,
                        config_identity=canonical_hash(config),
                        memo_entries=len(memo))
                except Exception as exc:
                    results[pid] = dict(status='source_or_definition_gap', provider_id=pid, uses=row['uses'],
                        error_type=type(exc).__name__, error=str(exc), traceback=traceback.format_exc(),
                        seconds=time.perf_counter()-tick)
                write_json(folder/'warnings.json', [dict(category=key[0], message=key[1], filename=key[2],
                    line=key[3], count=count) for key, count in captured.items()])
                results[pid]['warnings_ref'] = reference(folder/'warnings.json')
                write_json(out/'progress.json', dict(providers=results, account_calls=0, SOURCE_admitted=False))
                print(json.dumps(dict(provider=pid, status=results[pid]['status'], seconds=results[pid]['seconds'])), flush=True)
    finally:
        for name in set(sys.modules).difference(saved_modules):
            if name in dependency_names:
                sys.modules.pop(name, None)
        for name, module in saved_modules.items():
            if name in sys.modules and sys.modules[name] is not module:
                sys.modules[name] = module
    write_json(out/'resolved-inputs.json', dict(resolved=resolved, substitutions=substituted))
    check_guard()
    result = dict(schema='AER_batch_source_generation_v1', status='source_generated_pending_admission',
        author='/root', cohort=cohort, window=window,
        items=items, providers=results, request_ref=ctx.stage['request_ref'], module_ref=ctx.stage_ref,
        counts=dict(Counter(row['status'] for row in results.values())), financial_calls=0,
        SOURCE_admitted=False, production_writes=0, wall_seconds=time.perf_counter()-started)
    write_json(out/'result.json', result)
    return result
