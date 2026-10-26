"""Root runs the real M/N/PUBLIC chain in an already isolated NAS fixture."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import subprocess
import shutil
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json, RunStore, Snapshot
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from round13_fixture_storage import NASFixtureStore, NASFixtureLedger, fixture_output_root, fixture_session_loader, readonly_pool_factory
from run_native_aer_batch import read, removed_external_process_guard, removed_process_guard_scope, preload_original_aer
from read_native_aer_saved_n import read_saved_one


def restore_current_binding(q):
    """The common owner's original APIs against structurally private outputs."""
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session,central_ledger,provider_pool
    from round13_fixture_storage import fixture_stage_gate_boundary
    from run_native_aer_batch import restore_binding_input
    from quant_research.core.experiment import canonical_hash
    root=fixture_output_root(q['fixture_root'])
    output=fixture_output_root(q['output_root'])
    resume=bool(q.get('retained_gate_phase_ref'))
    assert q['production_writes_authorized'] is False and output.is_relative_to(root) and output.exists() is resume
    output.mkdir(exist_ok=resume)
    tag=q.get('retained_tail_tag','retained-gate-tail')
    assert len(tag)<64 and tag.replace('-','').isalnum()
    prefix=tag+'-' if resume else ''
    assert not (output/(prefix+'executed-Root-common-binding-fixture.py')).exists()
    (output/(prefix+'executed-Root-common-binding-fixture.py')).write_bytes(Path(__file__).read_bytes())
    (output/(prefix+'executed-common-owner.py')).write_bytes(Path(__import__('run_native_aer_batch').__file__).read_bytes())
    store=NASFixtureStore.resume(root/'central')
    technical=read(q['technical_result_ref'])
    cp=technical['after_checkpoint']
    ledger=NASFixtureLedger.resume(workspace=Path.cwd(),store=store,
        expected_head=cp['ledger_sha256'],expected_sequence=cp['ledger_sequence'])
    config=read(q['context_template_ref'])
    from quant_research.continuity.models import period_aer
    config=deepcopy(config)
    config['cells'][0]['stages'][0].update(module_ref=reference(period_aer.__file__),
        function_ref=dict(module=period_aer.__name__,function='validate_saved_delivery',stage_version=period_aer.STAGE_VERSION))
    ctx=StageContext(config,config['cells'][0],config['cells'][0]['stages'][0])
    guard=ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard=lambda:wait_for_original_guard(guard,output/'external-guard-STOPs')
    check_guard()
    frozen=read(q['preparation_ref'])
    binding=read(frozen['binding_ref'])
    profile=read(binding['profile_ref'])
    gate_root=output/'binding-reader/gates'
    proofs=read_json(output/'original-gate-prefixes.json') if resume else []
    for group in ([] if resume else [*profile['groups'].values(),binding['closure_group']]):
        key=canonical_hash([group['lane'],group['comparable_key']])
        source=Path(profile['gate_root'])/key
        target=gate_root/key
        assert not (source/'dispatch.lock').exists()
        target.mkdir(parents=True,exist_ok=False)
        for name in ('state.json','events.jsonl','completed.jsonl'):
            evidence=reference(source/name)
            shutil.copyfile(source/name,target/name)
            assert reference(target/name)['sha256']==evidence['sha256']
            proofs.append(evidence)
    if not resume:
        write_json(output/'original-gate-prefixes.json',proofs)
    original_pool=provider_pool.ProviderPool
    reader=readonly_pool_factory(provider_pool,PerformanceGate,output/'binding-reader',output_namespace=root)
    def choose_pool(ref,workspace,**kwargs):
        return original_pool(ref,workspace,**kwargs) if Path(ref['path']).resolve().is_relative_to(root) else reader(ref,workspace,**kwargs)
    original_load=session.load_session
    with ExitStack() as stack:
        stack.enter_context(ctx.import_paths(ctx.stage.get('python_paths',())))
        stack.enter_context(fixture_stage_gate_boundary(root))
        stack.enter_context(patch.object(central,'CentralStore',lambda *a,**k:store))
        stack.enter_context(patch.object(central_ledger,'MySQLResearchLedger',lambda *a,**k:ledger))
        stack.enter_context(patch.object(session,'load_session',fixture_session_loader(original_load,store)))
        stack.enter_context(patch.object(provider_pool,'ProviderPool',choose_pool))
        stack.enter_context(authorized_batch(q['policy_ref'],output/'flow',defer_M_deliveries=True,lane=store.body['lane']))
        stack.enter_context(store.batch_connections())
        result=restore_binding_input(q,ledger,output,check_guard)
    for evidence in proofs:
        assert reference(evidence['path'])==evidence
    result.update(production_writes=0,original_runner_guard_reached=False,
        saved_N_PUBLIC_downstream_passed=False,production_gate_prefixes_unchanged=True,
        remaining='Actual next-batch preparation and original runner barrier; saved downstream after restored binding.')
    write_json(output/'binding-readers-ready.json',result)
    print('original v3 binding and readers passed privately; new-M barrier remains pending',flush=True)


def account_input(root):
    """A source has read methods only; RunStore.__init__ would create it."""
    source = SimpleNamespace(root=Path(root))
    source.verify_account_files = lambda name, identity:RunStore.verify_account_files(source, name, identity)
    return source


def qualify_current_binding_runtime(q):
    """Exercise the existing saved-worker stage; no binding or financial write."""
    from quant_research.continuity.models import period_aer
    from round13_fixture_storage import fixture_stage_gate_boundary
    from quant_research.adapters import central
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research.adapters.storage import Snapshot
    import os
    root = fixture_output_root(q['output_root'])
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    assert not root.exists()
    root.mkdir(parents=True)
    (root/'executed-original-worker-qualification.py').write_bytes(Path(__file__).read_bytes())
    computed = read(q['M_N_result_ref'])
    frozen = read(q['preparation_ref'])
    records = {row['item']:row for row in computed['records']}
    assert 2 <= len(q['items']) <= 10
    cases = []
    for item in q['items']:
        record = records[item]
        summary = read(record['summary_ref'])
        spec = read(summary['comparison_spec_ref'])
        numeric = read(record['N_ref'])
        assert summary['complete'] and not summary['errors'] and numeric['financial_calls'] == 0
        assert Path(spec['account_root']).is_dir()
        context_path = root/(item+'-saved-M-context.json')
        write_json(context_path, dict(schema='Root_verified_saved_original_M_context_v1',author='/root',
            summary_ref=record['summary_ref'], binding_ref=frozen['binding_ref'],
            comparison_id=record['comparison_id'], original_N_ref=record['N_ref'],
            context_only=True, new_financial_calls=0))
        cases.append(dict(item=item,M_ref=reference(context_path),N_ref=record['N_ref']))
    request = dict(author='/root',actual_owner_PID=__import__('os').getpid(),
        financial_replay_authorized=False,PUBLIC_authorized=False,
        guard_receipt_ref=q['guard_receipt_ref'],cases=cases,output_root=str(root/'original-worker-stage'))
    request_path = root/'request.json'
    write_json(request_path,request)
    config = deepcopy(read(q['context_template_ref']))
    config['purpose']='engineering_fixture'
    config['parameters'].update(fixture_root=str(root), account_cache=str(root/'account-cache'))
    stage=config['cells'][0]['stages'][0]
    stage.update(module_ref=reference(period_aer.__file__),request_ref=reference(request_path),
        function_ref=dict(module=period_aer.__name__,function='validate_saved_worker_runtime',stage_version=period_aer.STAGE_VERSION))
    write_json(root/'spec.json',config)
    context=StageContext(config,config['cells'][0],stage)
    original_module=StageContext.module
    def guarded_module(ctx,name):
        module=original_module(ctx,name)
        if name!='guard':
            return module
        return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
            no_financial_process=lambda:wait_for_original_guard(module,root/'external-guard-STOPs'),
            UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
    # The frozen source catalog retains original addresses; production's
    # verified CAS resolver reads the corresponding immutable NAS bytes.
    # Resolve those actual provider reads before entering the original offline
    # worker. This is a read-only transport, never an output redirection.
    original_resolver=central.resolve_evidence
    resolved={}
    def key(ref,workspace):
        return str((Path(workspace)/ref['path']).absolute()).casefold(),ref['sha256']
    def capture(ref,workspace):
        path=original_resolver(ref,workspace)
        actual=reference(path)
        assert actual['sha256']==ref['sha256']
        if 'bytes' in ref:
            assert actual['bytes']==ref['bytes']
        resolved[key(ref,workspace)]=actual
        return path
    def frozen_reader(ref,workspace):
        if os.environ.get('QR_STORAGE_BACKEND')!='offline':
            return capture(ref,workspace)
        value=resolved.get(key(ref,workspace))
        assert value is not None,'offline provider requested an undeclared immutable input'
        assert reference(value['path'])==value
        return Path(value['path'])
    logical_inputs={}
    for item in q['items']:
        cell=next(row for row in frozen['cells'] if row['item']==item)
        for job_ref in cell['pool_inventory']['jobs'].values():
            for evidence in read(job_ref)['input_refs']:
                address=str(Path(evidence['path']).resolve()).casefold()
                assert address not in logical_inputs or logical_inputs[address]==evidence
                logical_inputs[address]=evidence
    # This fixture needs the byte length of frozen logical inputs while keeping
    # their literal addresses. It has no output redirection or production writer.
    utility=context.module('utility')
    original_ref=utility.ref
    def logical_input_metadata(path):
        if Path(path).is_file():
            return original_ref(path)
        evidence=logical_inputs.get(str(Path(path).resolve()).casefold())
        assert evidence is not None,'missing undeclared input in saved-worker fixture'
        actual=reference(frozen_reader(evidence,Path.cwd()))
        assert actual['sha256']==evidence['sha256'] and actual['bytes']==evidence['bytes']
        return dict(path=str(Path(path).resolve()),sha256=actual['sha256'],bytes=actual['bytes'])
    with patch.object(StageContext,'module',guarded_module),fixture_stage_gate_boundary(root), \
         context.import_paths(stage.get('python_paths',())),central.read_evidence_operation(),Snapshot.reuse_scope():
        guard=context.module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        guard.no_financial_process()
        with patch.object(central,'resolve_evidence',capture):
            for item in q['items']:
                cell=next(row for row in frozen['cells'] if row['item']==item)
                for job_ref in cell['pool_inventory']['jobs'].values():
                    job=read(job_ref)
                    warm=deepcopy(job['request'])
                    warm.update(runtime=runtime_identity(),environment=environment_identity(),account_cache=None)
                    warm['mandate'].update(purpose='engineering_fixture',account_cache=None)
                    prepared=prepare(job['provider'],warm,Path.cwd())
                    choice=job['selection']
                    if choice is not None:
                        frame,details=prepared['adapter'].targets(choice['key'],choice['direction'])
                        prepared['adapter'].preflight(frame,details)
                        from quant_research.continuity.provider_pool import _selected_original_implementation_check
                        details=_selected_original_implementation_check(prepared,job,frame,details)
                        from quant_research.runner import account_identity
                        from quant_research.adapters.storage import json_value
                        for scenario in job['scenarios']:
                            actual=json_value(account_identity(prepared['adapter'],frame,details,
                                cost=scenario['cost'],delay=scenario['delay'],withdrawal=scenario['withdrawal']))
                            assert actual==scenario['expected_identity']
        write_json(root/'verified-immutable-offline-inputs.json',dict(
            schema='Root_verified_original_address_to_NAS_bytes_v1',author='/root',
            inputs=[dict(original_path=k[0],sha256=k[1],resolved_ref=v) for k,v in resolved.items()],
            financial_source_identity_changed=False,production_writes=0))
        with patch.object(central,'resolve_evidence',frozen_reader), \
             patch.object(utility,'ref',logical_input_metadata):
            result=context.callable()(context,request)
    assert result['financial_replays'] == result['PUBLIC_calls'] == result['production_Gate_mutations'] == 0
    delivery_request=dict(author='/root',actual_owner_PID=__import__('os').getpid(),
        guard_receipt_ref=q['guard_receipt_ref'],cases=cases,output_root=str(root/'original-delivery-stage'))
    write_json(root/'delivery-request.json',delivery_request)
    delivery_config=deepcopy(config)
    delivery_stage=delivery_config['cells'][0]['stages'][0]
    delivery_stage.update(request_ref=reference(root/'delivery-request.json'),
        function_ref=dict(module=period_aer.__name__,function='validate_saved_delivery',stage_version=period_aer.STAGE_VERSION))
    write_json(root/'delivery-spec.json',delivery_config)
    delivery_context=StageContext(delivery_config,delivery_config['cells'][0],delivery_stage)
    with patch.object(StageContext,'module',guarded_module),fixture_stage_gate_boundary(root), \
         delivery_context.import_paths(delivery_stage.get('python_paths',())),central.read_evidence_operation():
        delivery_result=delivery_context.callable()(delivery_context,delivery_request)
    assert delivery_result['status']=='passed' and delivery_result['full_NI_audit_and_financial_review_exact']
    write_json(root/'result.json',dict(status='passed_existing_original_saved_worker_stage',
        original_result_ref=reference(root/'original-worker-stage/result.json'),
        saved_delivery_result_ref=reference(root/'original-delivery-stage/result.json'),
        candidate_groups=sorted({row['model_key'] for row in result['results']}),
        cases=q['items'],production_writes=0,financial_replays=0,binding_installed=False))
    print('existing original cached-worker stage passed; no production binding installed',flush=True)


def precheck_original_lot_predicate(cell, campaign, folder, numeric_ref):
    """Evaluate the unchanged current N assertion before reserving its stage."""
    import pandas as pd
    from quant_research.adapters.storage import json_value
    from quant_research.core.experiment import EvidenceError
    evidence = []
    unique = {r['account_id']:r for r in {**cell['native'], **cell['true_Base']}.values()}
    for aid, row in unique.items():
        base = campaign/'_accounts/accounts'/aid
        manifest = read_json(base/'manifest.json')
        assert manifest['identity'] == json_value(row['identity'])
        table = manifest['tables']['order_ledger']
        path = base/table['file']
        assert path.resolve().is_relative_to(base.resolve())
        raw = reference(path)
        assert raw['sha256'] == table['sha256']
        orders = pd.read_parquet(path)
        invalid = (orders.requested_shares % 100 != 0) | (orders.filled_shares % 100 != 0)
        if invalid.any():
            evidence.append(dict(account_id=aid, manifest_ref=reference(base/'manifest.json'),
                order_ledger_ref=raw, non_round_rows=int(invalid.sum()),
                examples=json_value(orders.loc[invalid].head(6).to_dict('records'))))
    if evidence:
        target = folder/'original-lot-predicate-preflight-STOP.json'
        assert not target.exists()
        write_json(target, dict(status='STOP', item=cell['item'], delivery_comparison_id=cell['comparison_id'],
            original_numeric_ref=numeric_ref, unchanged_predicate='requested_shares%100 == filled_shares%100 == 0',
            evidence=evidence, M_success_preserved=True, N_executed=False, gate_waiver=False))
        raise EvidenceError('original_N_lot_predicate', 'current numeric rejects these saved orders; retain STOP, no retry', evidence_ref=reference(target))


def qualify_repair(q):
    """One NAS-only validation owner for the saved batch's combined Src repair."""
    import ast
    import sys
    import pandas as pd
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.models import period_aer, period_aer_batch, period_aer_numeric
    from round13_batch_admission import exact
    from round13_fixture_storage import capture_fixture_ledger
    from validate_round13_aer_preparation import load
    from validate_round13_dispatch_chain import technical
    from round13_finite_selection import qualify_engine_continuity
    assert q['author'] == '/root' and q['production_writes_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    template = read(q['context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = removed_external_process_guard(q['external_process_policy_ref'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda:wait_for_original_guard(guard, root.parent/(root.name+'-external-guard-STOPs'))
    check_guard()
    began = time.perf_counter()
    ledger, store, captured = capture_fixture_ledger(root, lane='adaptive_etf_rotation',
        run_id='research-period-aer-20261006', workspace=Path.cwd())
    (root/'executed-qualification-driver.py').write_bytes(Path(__file__).read_bytes())
    # NASFixtureStore already binds every mutable timing/report sink beneath
    # central/. Keep that authenticated binding and its original seed intact.
    old_load, old_module, old_pool = session.load_session, StageContext.module, provider_pool.ProviderPool
    def guarded_module(ctx, name):
        module = old_module(ctx, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=check_guard, UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def context(function, request, tag):
        folder = root/'contexts'/tag
        folder.mkdir(parents=True, exist_ok=False)
        write_json(folder/'request.json', request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture'
        config['parameters'].update(fixture_root=str(root), account_cache=q['account_cache'],
            account_tables=q['account_tables'], numeric_function_bounds=[20,114])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        config['dependencies']['archive'] = deepcopy(config['dependencies']['technical_archive'])
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(folder/'request.json'),
            function_ref=dict(module=period_aer_batch.__name__, function=function, stage_version=period_aer_batch.STAGE_VERSION))
        write_json(folder/'spec.json', config)
        value = StageContext(config, config['cells'][0], stage)
        value.isolated_backend = store
        return value
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)))
        stack.enter_context(central.read_evidence_operation())
        read_ctx = context('compute_batch', dict(author='/root', financial_calls_authorized=False), 'read-context')
        stack.enter_context(read_ctx.import_paths(read_ctx.stage.get('python_paths', ())))
        if q.get('technical_only_with_saved_proofs'):
            previous = read(q['saved_combined_validation_input_ref'])
            assert previous['N_candidate_is_src'] is True
            n_ref = q['reuse_N_migration_ref']
            numeric_ref = q['reuse_numeric_compatibility_ref']
            engine_ref = q['reuse_engine_continuity_ref']
            assert read(n_ref)['candidate_ref'] == reference(period_aer_batch.__file__)
            assert read(numeric_ref)['candidate_ref'] == reference(period_aer_numeric.__file__)
            assert read(engine_ref)['status'] == 'passed_AER_original_parent_same_input_engine_continuity'
            assert read(engine_ref)['financial_source_check_ref'] == q['financial_source_check_ref']
            technical_q = {**q, 'seed_Source':captured['Source_version'],
                'old_runtime_request_ref':q['technical_old_runtime_request_template_ref']}
            assert read(technical_q['old_runtime_request_ref'])['window'] == {
                'start':'2021-01-04', 'end':'2021-12-31'}
            technical_ref = technical(template, store, ledger, technical_q, root)
            write_json(root/'technical-complete.json', dict(result_ref=technical_ref, production_writes=0))
            write_json(root/'qualification-result.json', dict(
                status='passed_combined_Src_saved_correctness_and_technical_fixture',
                N_migration_ref=n_ref, numeric_compatibility_ref=numeric_ref,
                engine_continuity_ref=engine_ref, technical_ref=technical_ref,
                candidate_ref=reference(period_aer_batch.__file__), numeric_ref=reference(period_aer_numeric.__file__),
                actual_runtime=runtime_identity(), production_writes=0, production_accounts_replayed=0,
                downstream_PUBLIC_and_native_closure_pending=True, wall_seconds=time.perf_counter()-began))
            print('full original technical fixture passed; saved correctness proofs reused', flush=True)
            return
        helper = load('_combined_saved_N_qualifier', q['saved_N_qualifier_ref']['path'])
        assert reference(helper.__file__) == q['saved_N_qualifier_ref']
        if q.get('reuse_N_migration_ref'):
            n_ref = q['reuse_N_migration_ref']
            previous = read(n_ref)
            assert previous['status'] == 'passed_original_N_consumer_two_saved_cells_full_fields'
            assert previous['candidate_ref'] == reference(period_aer_batch.__file__)
            assert previous['N_core_ref'] == reference(period_aer.__file__)
            assert all(row['all_fields_exact'] and row['one_pair_regression_passed'] for row in previous['cases'])
        else:
            n_ref = helper.qualify(context, store, ledger, q, root/'two-saved-N-migration')
        print('saved N migration passed', flush=True)
        frozen = read(q['production_preparation_ref'])
        cell = next(row for row in frozen['cells'] if row['item'] == q['odd_lot_item'])
        inventory = read(read(frozen['binding_ref'])['jobs_ref'])
        jobs = {key:read(ref) for key,ref in inventory['comparisons'][cell['comparison_id']]['jobs'].items()}
        job = jobs['candidate']
        request = deepcopy(job['request'])
        request.update(runtime=runtime_identity(), environment=environment_identity())
        with Snapshot.reuse_scope():
            prepared = prepare(job['provider'], request, Path.cwd(), role='deployed')
            adapter, checked = prepared['adapter'], set()
            for role, target, cost, delay, withdrawal in adapter.account_jobs:
                frame, details = adapter.targets(adapter.keys[0], adapter.target_directions[target])
                if target not in checked:
                    provider_pool._selected_original_implementation_check(prepared, jobs[target], frame, details)
                    checked.add(target)
                identity = runner.account_identity(adapter, frame, details, cost=cost, delay=delay, withdrawal=withdrawal)
                from quant_research.adapters.storage import json_value
                assert json_value(identity) == cell['native'][role]['identity']
            account_root = Path(q['production_saved_M_root'])/cell['item']/'campaign/_accounts'
            old_numeric_ref = q['odd_lot_reference_ref']
            numeric_config = deepcopy(read_ctx.spec)
            numeric_config['dependencies']['numeric'] = dict(module_ref=old_numeric_ref, function='numeric')
            node = next(n for n in ast.parse(Path(old_numeric_ref['path']).read_text(encoding='utf-8-sig')).body
                        if isinstance(n, ast.FunctionDef) and n.name == 'numeric')
            numeric_config['parameters']['numeric_function_bounds'] = [node.lineno, node.end_lineno]
            old_numeric_ctx = StageContext(numeric_config, numeric_config['cells'][0], numeric_config['cells'][0]['stages'][0])
            original_numeric = period_aer._original_numeric(old_numeric_ctx)
            books_by_id = {}
            for value in {row['account_id']:row for row in cell['native'].values()}.values():
                aid = value['account_id']
                base = account_root/'accounts'/aid
                manifest = read_json(base/'manifest.json')
                assert manifest['identity'] == value['identity']
                tables = {}
                for name, desc in manifest['tables'].items():
                    path = base/desc['file']
                    assert path.resolve().is_relative_to(base.resolve()) and reference(path)['sha256'] == desc['sha256']
                    tables[name] = pd.read_parquet(path)
                books_by_id[aid] = (tables, value['identity'])
            values, clocks = {}, {}
            numeric_root = root/'odd-lot-N-compatibility'
            numeric_root.mkdir()
            if q.get('reuse_numeric_compatibility_ref'):
                previous_numeric = read(q['reuse_numeric_compatibility_ref'])
                assert previous_numeric['all_fields_exact'] and previous_numeric['B_over_A'] <= 1.10
                assert previous_numeric['candidate_ref'] == reference(period_aer_numeric.__file__)
                assert previous_numeric['original_ref'] == old_numeric_ref
                assert previous_numeric['accounts'] == len(books_by_id)
                counts = previous_numeric['comparison_counts']
                clocks = {arm:previous_numeric[arm+'_seconds'] for arm in ('A', 'B')}
            else:
                for arm, function in [('A', original_numeric), ('B', period_aer_numeric.numeric)]:
                    check_guard()
                    tick = time.perf_counter()
                    values[arm] = {aid:json_value(function(books, identity, adapter))
                        for aid,(books,identity) in books_by_id.items()}
                    clocks[arm] = time.perf_counter()-tick
                    write_json(numeric_root/(arm+'.json'), values[arm])
                counts = exact(values['A'], values['B'])
            ratio = clocks['B']/clocks['A']
            assert ratio <= 1.10, 'compatibility regression requires declared AB/BA/AB'
            # Changing a request without changing any fill/ledger used to pass
            # the frozen predicate. The new target-lot invariant must reject it.
            tables, identity = next(iter(books_by_id.values()))
            tampered = {name:frame.copy(deep=True) for name,frame in tables.items()}
            orders = tampered['order_ledger']
            index = orders.index[orders.side.eq('buy')][0]
            orders.at[index, 'requested_shares'] += 1
            try:
                period_aer_numeric.numeric(tampered, identity, adapter)
            except AssertionError as error:
                assert str(error) == 'target_holdings_not_round_lot'
            else:
                raise AssertionError('non-round target was accepted')
            numeric_proof = dict(status='passed_frozen_v5_odd_lot_full_field_compatibility',
                all_fields_exact=True, comparison_counts=counts, accounts=len(books_by_id),
                A_seconds=clocks['A'], B_seconds=clocks['B'], B_over_A=ratio,
                explicit_target_lot_negative_rejected=True, post_filled_sale_round_lot_enforced=True,
                original_ref=old_numeric_ref, candidate_ref=reference(period_aer_numeric.__file__),
                production_writes=0, financial_replays=0)
            if q.get('reuse_numeric_compatibility_ref'):
                assert numeric_proof == previous_numeric
                numeric_result_ref = q['reuse_numeric_compatibility_ref']
                write_json(numeric_root/'reused-original-proof.json', dict(original_ref=numeric_result_ref,
                    source_unchanged=True, numeric_not_rerun=True))
            else:
                write_json(numeric_root/'result.json', numeric_proof)
                numeric_result_ref = reference(numeric_root/'result.json')
            print('split/odd-lot N compatibility passed', flush=True)
            if q.get('reuse_engine_continuity_ref'):
                engine_ref = q['reuse_engine_continuity_ref']
                previous_engine = read(engine_ref)
                assert previous_engine['financial_source_check_ref'] == q['financial_source_check_ref']
                assert previous_engine['authorization_ref'] == q['engine_authorization_ref']
                assert previous_engine['status'] == 'passed_AER_original_parent_same_input_engine_continuity'
                assert previous_engine['all_seven_books_fields_exact'] is True
                assert previous_engine['all_NI_fields_except_engine_exact'] is True
                assert previous_engine['same_frozen_state'] and previous_engine['inherited_financial_methods_identical']
                assert previous_engine['production_writes'] == previous_engine['financial_replays_of_production'] == 0
                identities = read(previous_engine['all_role_NI_ref'])
                assert identities and all(row['B'] == cell['native'][role]['identity']
                    for role, row in identities.items())
                for row in previous_engine['cases']:
                    assert row['all_seven_books_fields_exact'] and row['audit_fields_exact'] and row['original_saved_books_exact']
                    assert row['one_pair_regression_passed'] and row['B_over_A'] <= 1.10
                    assert row['original_account_id'] == cell['native'][row['role']]['account_id']
                    assert reference(row['original_manifest_ref']['path']) == row['original_manifest_ref']
                for model_ref in previous_engine['model_refs'].values():
                    assert reference(model_ref['path']) == model_ref
                write_json(root/'reused-engine-proof.json', dict(original_ref=engine_ref,
                    frozen_accounts_unchanged=True, financial_models_unchanged=True,
                    engineering_financial_replays=0))
            else:
                engine_ref = qualify_engine_continuity(adapter=adapter, frozen_accounts=cell['native'],
                    original_account_root=account_root, financial_source_check_ref=q['financial_source_check_ref'],
                    authorization_ref=q['engine_authorization_ref'], output=root/'engine-continuity', guard=check_guard)
        print('same-input engine continuity passed', flush=True)
        technical_q = {**q, 'seed_Source':captured['Source_version']}
        old_request = deepcopy(read(q['technical_old_runtime_request_template_ref'])
            if q.get('technical_old_runtime_request_template_ref') else job['request'])
        old_request['runtime'] = ledger.status()['state']['versions'][captured['Source_version']]['runtime']
        assert old_request['window'] == {'start':'2021-01-04','end':'2021-12-31'}
        write_json(root/'old-runtime-request.json', old_request)
        technical_q['old_runtime_request_ref'] = reference(root/'old-runtime-request.json')
        technical_ref = technical(template, store, ledger, technical_q, root)
        write_json(root/'technical-complete.json', dict(result_ref=technical_ref, production_writes=0))
        print('full original technical fixture passed', flush=True)
        result = dict(status='passed_combined_Src_saved_correctness_and_technical_fixture',
            N_migration_ref=n_ref, numeric_compatibility_ref=numeric_result_ref,
            engine_continuity_ref=engine_ref, technical_ref=technical_ref,
            candidate_ref=reference(period_aer_batch.__file__), numeric_ref=reference(period_aer_numeric.__file__),
            actual_runtime=runtime_identity(), production_writes=0, production_accounts_replayed=0,
            downstream_PUBLIC_and_native_closure_pending=True, wall_seconds=time.perf_counter()-began)
        write_json(root/'qualification-result.json', result)


def main(path):
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.models import period_aer, period_aer_batch, period_aer_source
    from quant_research.continuity.provider_binding import require_binding
    q = read_json(path)
    if q.get('financial_source_check_ref'):
        preload_original_aer(q['financial_source_check_ref'])
    if q.get('mode') == 'restore_current_binding':
        return restore_current_binding(q)
    if q.get('mode') == 'qualify_current_binding_runtime':
        return qualify_current_binding_runtime(q)
    if q.get('mode') == 'qualify_repair':
        return qualify_repair(q)
    assert q['author'] == '/root' and q['mode'] in ('compute', 'publish')
    root, out = fixture_output_root(q['fixture_root']), fixture_output_root(q['output_root'])
    assert out.is_relative_to(root)
    resume = q.get('resume_before_accounts', False)
    if q['mode'] == 'compute':
        assert out.is_dir() if resume else not out.exists()
        out.mkdir(exist_ok=resume)
    else:
        assert out.is_dir()
    execution_tag = q.get('execution_tag', q['mode'])
    entry = out/(execution_tag+'-executed-Root-fixture.py')
    assert not entry.exists()
    entry.write_bytes(Path(__file__).read_bytes())
    write_json(out/(execution_tag+'-input-ref.json'), reference(path))
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['context_template_ref'])
    flow_root = fixture_output_root(q.get('observation_root', str(out/'flow')))
    assert flow_root.is_relative_to(out)
    if q['mode'] == 'compute' and q.get('seed_completed_M_proposal_refs'):
        proposals = flow_root/'uncommitted-M-delivery-proposals'
        proposals.mkdir(parents=True, exist_ok=False)
        for original_ref in q['seed_completed_M_proposal_refs']:
            proposal = read(original_ref)
            assert proposal['accepted_by_central'] is False and proposal['policy_ref'] == q['policy_ref']
            row = proposal['entry']
            assert row['status'] == 'completed' and row['item_id'] == row['comparison_id']
            target = proposals/Path(original_ref['path']).name
            shutil.copyfile(original_ref['path'], target)
            assert reference(target)['sha256'] == original_ref['sha256']
    old_module, old_pool, old_load = StageContext.module, provider_pool.ProviderPool, session.load_session
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    def choose_pool(ref, workspace, **kwargs):
        return old_pool(ref, workspace, **kwargs) if Path(ref['path']).resolve().is_relative_to(root) else reader(ref, workspace, **kwargs)
    def guarded_module(context, name):
        module = old_module(context, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=lambda:wait_for_original_guard(module, out/'external-guard-STOPs'),
                UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def context(function, request, tag=None):
        tag = execution_tag+'-'+(tag or function)
        write_json(out/(tag+'-request.json'), request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture'
        config['parameters'].update(fixture_root=str(root), account_cache=q['account_cache'],
            numeric_function_bounds=q.get('numeric_function_bounds', [20,114]), account_tables=q['account_tables'])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        config['dependencies']['archive'] = deepcopy(config['dependencies']['technical_archive'])
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(out/(tag+'-request.json')),
            function_ref=dict(module=period_aer_batch.__name__, function=function, stage_version=period_aer_batch.STAGE_VERSION))
        write_json(out/(tag+'-spec.json'), config)
        return StageContext(config, config['cells'][0], stage)
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        if q.get('combined_src_repair'):
            from quant_research.continuity import provider_binding
            from round13_fixture_storage import fixture_binding_transport, fixture_stage_gate_boundary
            stack.enter_context(fixture_stage_gate_boundary(root))
            if q.get('fixture_binding_already_private'):
                current=read(store.body['provider_execution_ref'])
                profile=read(current['profile_ref'])
                for selected in (store.body['provider_execution_ref']['path'],current['profile_ref']['path'],
                        profile['gate_root'],profile['output_root'],current['closure_group']['output_root']):
                    assert fixture_output_root(selected).is_relative_to(root)
            else:
                bound_binding, original_evidence = fixture_binding_transport(provider_binding.load_binding, root)
                stack.enter_context(patch.object(provider_binding, 'load_binding', bound_binding))
                stack.enter_context(patch.object(provider_binding, 'reference', original_evidence))
        stack.enter_context(authorized_batch(q['policy_ref'], flow_root, defer_M_deliveries=True, lane='adaptive_etf_rotation'))
        stack.enter_context(central.read_evidence_operation())
        ctx = context('compute_batch', dict(author='/root', financial_calls_authorized=False), 'Root-read-context')
        stack.enter_context(ctx.import_paths(ctx.stage.get('python_paths', ())))
        guard = ctx.module('guard')
        guard.configure_inspected_receipt(q['guard_receipt_ref'])
        check_guard = lambda:wait_for_original_guard(guard, out/'external-guard-STOPs')
        check_guard()
        state = ledger.status()['state']
        assert ledger._preflight(state)['status'] == 'passed'
        if q['mode'] == 'publish':
            if q.get('common_owner_request_ref'):
                import run_native_aer_batch as owner
                from round13_fixture_storage import fixture_stage_gate_boundary
                common = read(q['common_owner_request_ref'])
                assert common['mode'] == 'publish' and common['production_writes_authorized'] is False
                assert Path(common['engineering_fixture_root']).resolve() == root.resolve()
                assert Path(common['output_root']).resolve().is_relative_to(out.resolve())
                assert common['M_N_result_ref'] == q['M_N_result_ref']
                assert common['Root_batch_review_authority_ref'] == q['Root_batch_review_authority_ref']
                assert common['prior_closure_index_ref'] == q['prior_closure_index_ref']
                assert common.get('PUBLIC_publisher_ref'), 'exercise the actual current Src publisher'
                def no_account_replay(*args, **kwargs):
                    raise AssertionError('private PUBLIC tail cannot replay M/accounts')
                tick = time.perf_counter()
                with fixture_stage_gate_boundary(root), \
                     patch.object(runner, 'execute_account', no_account_replay), \
                     patch.object(runner, 'run_campaign', no_account_replay):
                    owner.main(pinned(q['common_owner_request_ref']))
                result_path = Path(common['output_root'])/'batch-closed.json'
                native_path = Path(common['output_root'])/'native-closure/result.json'
                closed, native = read_json(result_path), read_json(native_path)
                computed = read(q['M_N_result_ref'])
                assert closed['result']['closed'] == native['newly_closed'] == len(computed['records'])
                assert len(computed['records'])+len(computed['failures']) == len(read(q['preparation_ref'])['cells'])
                from quant_research.continuity.models import period_aer_public
                write_json(out/'result.json', dict(
                    status='passed_actual_common_owner_saved_N_PUBLIC_native_tail',
                    private_closed=native['newly_closed'], private_blocked=len(computed['failures']),
                    actual_runtime=runtime_identity(), numeric_ref=q['numeric_ref'],
                    N_entry_ref=reference(period_aer.__file__), PUBLIC_entry_ref=reference(period_aer_batch.__file__),
                    actual_PUBLIC_publisher_ref=reference(period_aer_public.__file__),
                    common_owner_ref=q['common_owner_request_ref'], common_result_ref=reference(result_path),
                    native_closure_ref=reference(native_path), M_N_result_ref=q['M_N_result_ref'],
                    financial_calls=0, production_writes=0, original_accounts_replayed=0,
                    scope='Saved M tail only; original private M computation and new engineering NI counts remain in the separate M receipt.',
                    seconds=time.perf_counter()-tick))
                return
            if q.get('combined_src_repair'):
                qualified = read(q['combined_qualification_ref'])
                assert qualified['status'] == 'passed_combined_Src_saved_correctness_and_technical_fixture'
                assert qualified['actual_runtime'] == runtime_identity()
                assert qualified['candidate_ref'] == reference(period_aer_batch.__file__)
                computed = read(q['M_N_result_ref'])
                frozen = read(q['preparation_ref'])
                completed = {row['item'] for row in computed['records']}
                failures = {row['item'] for row in computed['failures']}
                assert not completed.intersection(failures)
                assert completed | failures == {row['item'] for row in frozen['cells']}
                assert computed['saved_M_reused'] and computed['financial_calls'] == 0
                request = dict(author='/root', policy_ref=q['policy_ref'], M_N_result_ref=q['M_N_result_ref'],
                    Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],
                    compute_observation_root=q['compute_observation_root'], guard_receipt_ref=q['guard_receipt_ref'],
                    batch_tag=q['batch_tag'], output_root=str(out/'PUBLIC'), prior_PUBLIC_ref=q['prior_PUBLIC_ref'],
                    engine_continuity_validation_ref=q['engine_continuity_validation_ref'],
                    financial_source_check_ref=q['financial_source_check_ref'])
                tick = time.perf_counter()
                public_ctx = context('publish_batch', request, 'PUBLIC')
                published = public_ctx.callable()(public_ctx, request)
                public_seconds = time.perf_counter()-tick
                closure_q = dict(author='/root', PUBLIC_ref=reference(out/'PUBLIC/result.json'),
                    M_N_result_ref=q['M_N_result_ref'], prior_closure_index_ref=q['prior_closure_index_ref'],
                    guard_receipt_ref=q['guard_receipt_ref'], output_root=str(out/'native-closure'))
                closure_ctx = context('verify_closed_batch', closure_q, 'native-closure')
                closure = closure_ctx.callable()(closure_ctx, closure_q)
                assert closure['newly_closed'] == published['closed'] == len(completed)
                write_json(out/'result.json', dict(
                    status='passed_combined_Src_recovery_PUBLIC_and_original_native_closure',
                    private_closed=len(completed), private_blocked=len(failures), production_writes=0,
                    financial_replays=0, original_accounts_replayed=0, actual_runtime=runtime_identity(),
                    N_entry_ref=reference(period_aer.__file__), batch_entry_ref=reference(period_aer_batch.__file__),
                    numeric_ref=q['numeric_ref'], PUBLIC_seconds=public_seconds,
                    PUBLIC_ref=reference(out/'PUBLIC/result.json'), native_closure_ref=reference(out/'native-closure/result.json'),
                    original_first10_terminal=True, failed_cells_not_closed=True,
                    prior_successful_N_PUBLIC_reused=True, actual_common_src_entry_exercised=True))
                print('combined Src tail PUBLIC/archive/native closure passed in fixture',flush=True)
                return
            isolation = read(q['readonly_input_recovery_ref'])
            assert isolation['status'] == 'passed_read_only_input_recovery'
            assert isolation['production_input_directory_creations'] == 0
            assert isolation['source_objects_have_no_write_methods'] is True
            assert isolation['all_cache_input_fields_exact'] is True and isolation['prior_payload_ref'] is not None
            request = dict(author='/root', policy_ref=q['policy_ref'], M_N_result_ref=q['M_N_result_ref'],
                Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],
                compute_observation_root=str(flow_root), guard_receipt_ref=q['guard_receipt_ref'],
                batch_tag='engineering-full-original-runner', output_root=str(out/'PUBLIC'))
            public_ctx = context('publish_batch', request, 'PUBLIC')
            computed = read(q['M_N_result_ref'])
            frozen = read(q['preparation_ref'])
            complete_items = {row['item'] for row in computed['records']}
            blocked_items = {row['item'] for row in computed['failures']}
            assert not complete_items.intersection(blocked_items)
            assert complete_items.union(blocked_items) == {row['item'] for row in frozen['cells']}
            assert len(complete_items) == len(computed['records'])
            assert len(blocked_items) == len(computed['failures'])
            assert complete_items, 'No successful N: preserve STOPs without a PUBLIC call'
            tick = time.perf_counter()
            value = public_ctx.callable()(public_ctx, request)
            assert value['closed'] == len(complete_items)
            assert value['exceptions'] == len(blocked_items)
            assert {row['item'] for row in value['bindings']} == complete_items
            from quant_research.continuity.delivery import inspect_comparison, verify_review
            with session.readonly_session_reads():
                body, _, _ = session.load_session(ledger, materialize_accounts=False)
                for row in value['bindings']:
                    chosen = session._comparison(body, comparison_id=row['comparison_id'])
                    selected = session.materialize_session_body({**body, 'comparisons':[chosen]}, Path.cwd())
                    actual = selected['comparisons'][0]
                    observed, eligible, _ = inspect_comparison(actual, selected, ledger.status()['state'], Path.cwd())
                    assert eligible and observed['complete'] and not observed['errors']
                    verify_review(row['review_ref'], actual, observed, Path.cwd())
                accepted = read(value['accepted_deliveries_ref'])['rows']
                for failure in computed['failures']:
                    original = read(failure['failure_ref'])
                    cid = original['delivery_comparison_id']
                    blocked = [row for row in accepted if row.get('comparison_id') == cid
                        and row.get('status') == 'blocked']
                    assert len(blocked) == 1 and blocked[0]['result_ref'] == failure['failure_ref']
                    assert blocked[0] in body['deliveries']
            write_json(out/'result.json', dict(status='passed_full_original_runner_N_PUBLIC_and_downstream',
                private_closed=value['closed'], formal_PUBLIC=0, production_writes=0, financial_replays=0,
                private_blocked=len(blocked_items), completed_items=sorted(complete_items),
                blocked_items=sorted(blocked_items), preparation_ref=q['preparation_ref'],
                original_runner_all_cells_terminal=True, failed_cells_are_not_closed=True,
                M_N_result_ref=q['M_N_result_ref'],
                new_production_closed=0, original_record_deliveries_calls=1, archive_readback_calls=1,
                PUBLIC_seconds=time.perf_counter()-tick, PUBLIC_ref=reference(out/'PUBLIC/result.json'),
                actual_runtime=runtime_identity(), saved_N_core_ref=reference(period_aer.__file__),
                readonly_input_recovery_ref=q['readonly_input_recovery_ref'],
                retained_preparation_isolation_STOP_ref=isolation['retained_failed_prelude_ref'],
                Root_read_input_entry_ref=reference(Path(__file__).with_name('read_native_aer_saved_n.py'))))
            return
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
        frozen = read(q['preparation_ref'])
        authority = read(q['Root_original_financial_authority_ref'])
        assert authority['author'] == '/root' and authority['financial_calls_authorized'] is True
        assert authority['policy_ref'] == q['policy_ref'] and authority['scientific_promotion'] is False
        assert authority['preparation_ref'] == q['production_preparation_ref']
        assert body['provider_execution_ref'] == frozen['binding_ref']
        assert frozen['runtime'] == runtime_identity()
        representative = read(body['validation_ref'])
        expected_engine = q.get('expected_adapter_engine', 'FiniteC889PeriodAER')
        assert expected_engine in ('PeriodAER', 'FiniteC889PeriodAER')
        assert representative['adapter_engine'] == expected_engine and representative['initial_cash'] == 50000
        assert {row['identity']['engine'] for cell in frozen['cells']
                for row in cell['native'].values()} == {expected_engine}
        assert {row['identity']['initial_cash'] for cell in frozen['cells']
                for row in cell['native'].values()} == {50000}
        require_binding(body, ledger.mandate(state), Path.cwd(), dispatch=True)
        for row in read(q['financial_source_check_ref'])['files']:
            assert reference(row['path'])['sha256'] == row['baseline_sha256']
        if q.get('saved_N_input_regression_ref'):
            qualified = read(q['saved_N_input_regression_ref'])
            import read_native_aer_saved_n as root_N
            assert qualified['all_fields_exact'] is True
            assert qualified['candidate_ref'] == reference(root_N.__file__)
            assert qualified['N_core_ref'] == reference(period_aer.__file__)
            assert all(row['one_pair_regression_passed'] for row in qualified['cases'])
            proof = q['saved_N_input_regression_ref']
        else:
            from qualify_saved_n_read_inputs import qualify
            proof = qualify(context, store, ledger, q, out/'saved-N-input-regression')
        regression_receipt = out/'saved-N-input-regression-ref.json'
        if regression_receipt.exists():
            assert read_json(regression_receipt) == dict(result_ref=proof)
        else:
            write_json(regression_receipt, dict(result_ref=proof))
        first_job = read(next(iter(frozen['cells'][0]['pool_inventory']['jobs'].values())))
        cache_root = fixture_output_root(first_job['request']['account_cache'])
        assert cache_root.is_relative_to(root)
        cache = RunStore(cache_root)
        original = read(q['production_preparation_ref'])
        original_cells = {row['item']:row for row in original['cells']}
        copies, missing = [], []
        production_cache = account_input(q['account_cache'])
        source_paths = [Path(q['production_saved_M_root'])/c['item']/'campaign/_accounts' for c in frozen['cells']]
        source_before = {str(p):p.exists() for p in [production_cache.root, *source_paths]}
        assert not any(hasattr(production_cache, method) for method in ('freeze','save_account','copy_account_from'))
        for cell in frozen['cells']:
            old = original_cells[cell['item']]
            assert old['native'] == cell['native'] and old['true_Base'] == cell['true_Base']
            source = account_input(Path(q['production_saved_M_root'])/cell['item']/'campaign/_accounts')
            for aid, row in {r['account_id']:r for r in {**old['native'], **old['true_Base']}.values()}.items():
                origin = next((s for s in (source, production_cache)
                    if (s.root/'accounts'/aid/'manifest.json').is_file()), None)
                if origin is None:
                    assert q.get('allow_missing_original_NI_compute') is True
                    assert cell['item'] in q['original_M_not_started_items']
                    missing.append(dict(item=cell['item'], account_id=aid))
                    continue
                cache.copy_account_from(origin, aid, row['identity'])
                books, manifest = cache.load_account(aid, row['identity'], required=True)
                assert set(books) == set(q['account_tables']) and manifest['audit']['status'] == 'passed'
                copies.append(dict(item=cell['item'], account_id=aid,
                    manifest_ref=reference(cache_root/'accounts'/aid/'manifest.json')))
        cache_proof = out/(execution_tag+'-private-cache-inputs.json')
        write_json(cache_proof, dict(financial_replays=0, copies=copies,
            original_NI_not_yet_calculated=missing, new_compute_only_in_isolated_fixture=True))
        assert source_before == {str(p):p.exists() for p in [production_cache.root, *source_paths]}
        if q.get('prior_cache_input_payload_ref'):
            assert read(q['prior_cache_input_payload_ref']) == read_json(cache_proof)
        write_json(out/(execution_tag+'-readonly-input-proof.json'), dict(status='passed_read_only_input_recovery',
            all_cache_input_fields_exact=True, prior_payload_ref=q.get('prior_cache_input_payload_ref'),
            current_payload_ref=reference(cache_proof), source_path_existence_unchanged=source_before,
            source_objects_have_no_write_methods=True, production_input_directory_creations=0,
            retained_failed_prelude_ref=q.get('input_reader_isolation_STOP_ref')))
        records, failures, calculated, began = [], [], set(), time.perf_counter()
        pure = read(frozen['Pure_ref'])
        utility = ctx.module('utility')
        mn = out/'M-N'
        mn.mkdir(exist_ok=resume)
        if resume:
            saved = {c['item']:reference(mn/c['item']/'campaign/adaptive_etf_rotation/items'/c['item']/'result.json')
                     for c in frozen['cells'] if (mn/c['item']/'campaign/adaptive_etf_rotation/items'/c['item']/'result.json').exists()}
            assert saved == q.get('retained_successful_M_refs', {}), 'resume must pin every successful M and never replay it'
        numeric = period_aer._original_numeric(ctx)
        for cell in frozen['cells']:
            item = cell['item']
            folder = mn/item
            folder.mkdir(exist_ok=resume)
            if item in q.get('retained_N_STOP_refs', {}):
                retained = q['retained_N_STOP_refs'][item]
                assert read(retained)['delivery_comparison_id'] == cell['comparison_id']
                failures.append(dict(item=item, failure_ref=retained))
                write_json(mn/'progress.json', dict(records=records, failures=failures, closed_cells=0,
                    formal_PUBLIC=0, wall_seconds=time.perf_counter()-began))
                continue
            try:
                check_guard()
                with Snapshot.reuse_scope():
                    status, body, checkpoint = utility.point(ledger)
                    assert body['provider_execution_ref'] == frozen['binding_ref']
                    session.require_session(ledger, status['state'], batch=True)
                    prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, item, q['selector_ref'])
                    assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
                    plan, cid = utility.plan_preview(ledger, prepared, read(cell['feasibility_ref']))
                    assert plan == read(cell['plan_ref']) and cid == cell['comparison_id']
                    campaign = folder/'campaign'
                    result_path = campaign/'adaptive_etf_rotation/items'/item/'result.json'
                    if result_path.exists():
                        assert reference(result_path) == q['retained_successful_M_refs'][item]
                        store_for_books = RunStore(campaign/'_accounts')
                        saved = read_json(result_path)
                        for role, account in {**saved['accounts'], **saved['base_accounts']}.items():
                            books, manifest = store_for_books.load_account(account['account_id'], account['identity'], required=True)
                            assert account['manifest_sha256'] == reference(store_for_books.root/'accounts'/account['account_id']/'manifest.json')['sha256']
                            assert manifest['audit']['status'] == 'passed' and set(books) == set(q['account_tables'])
                    else:
                        tick = time.perf_counter()
                        with session.session_scope(ledger):
                            assert first_job['request']['account_cache'] == str(cache_root)
                            runner.run_campaign(prepared['adapter'], campaign, feasibility=read(cell['feasibility_ref']), account_cache=str(cache_root))
                        assert not (folder/'M-clock.json').exists()
                        write_json(folder/'M-clock.json', dict(wall_seconds=time.perf_counter()-tick, clock='M_machine', includes_Root_wait=False))
                    result = read_json(result_path)
                    assert result['status'] == 'completed' and result['delivery_comparison_id'] == cid
                    new = {row['account_id'] for row in {**result['accounts'], **result['base_accounts']}.values() if not row['reused']}
                    assert new <= {row['account_id'] for row in missing if row['item'] == item}
                    calculated.update(new)
                    if q.get('use_original_round_lot_precheck') is True:
                        precheck_original_lot_predicate(cell, campaign, folder, q['numeric_ref'])
                    records.append(read_saved_one(ctx, dict(policy_ref=q['policy_ref'], compute_observation_root=str(flow_root)),
                        ledger=ledger, frozen=frozen, cell=cell, prepared=prepared, folder=folder, result_path=result_path,
                        check_guard=check_guard, numeric=numeric))
            except Exception as error:
                import traceback
                stop = folder/('STOP-'+execution_tag+'.json')
                assert not stop.exists()
                write_json(stop, dict(status='STOP', item=item, delivery_comparison_id=cell['comparison_id'],
                    error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                    automatic_retry=False, completed_accounts_preserved=True, stage='fixture_M_N'))
                failures.append(dict(item=item, failure_ref=reference(stop)))
            write_json(mn/'progress.json', dict(records=records, failures=failures, closed_cells=0,
                formal_PUBLIC=0, wall_seconds=time.perf_counter()-began))
        write_json(mn/'result.json', dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review',
            records=records, failures=failures, preparation_ref=q['preparation_ref'], formal_PUBLIC=0,
            closed_cells=0, wall_seconds=time.perf_counter()-began))
        subprocess.run(['pwsh', '-NoProfile', '-File', str(Path(__file__).with_name('read_native_batch_review_packet.ps1')),
            '-BatchRoot', str(mn), '-Output', str(out/'Root-reading-packet.json')], check=True)
        write_json(out/'awaiting-Root-review.json', dict(M_N_result_ref=reference(mn/'result.json'),
            reading_packet_ref=reference(out/'Root-reading-packet.json'), cases=len(records),
            original_runner_all_gates_executed=True, all_previously_successful_accounts_reused=True,
            new_engineering_NI_calculated=sorted(calculated), production_writes=0,
            financial_replays=0, formal_PUBLIC=0, machine_seconds=time.perf_counter()-began))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    selected = parser.parse_args().input
    with removed_process_guard_scope(read_json(selected)['external_process_policy_ref']):
        main(selected)
