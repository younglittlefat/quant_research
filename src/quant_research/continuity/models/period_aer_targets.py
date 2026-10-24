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
