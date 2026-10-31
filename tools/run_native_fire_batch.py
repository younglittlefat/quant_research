"""Root's single original FIRE batch entry; large outputs are NAS-only.

Unadopted production stages cannot run. Engineering stores and every writable
projection are structurally isolated; the production capability exposes reads.
"""
import argparse
from contextlib import ExitStack, nullcontext
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import time
import traceback
from unittest.mock import patch
from types import SimpleNamespace
from functools import partial

from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned, nas_output
from quant_research.continuity.stage_context import StageContext
from observe_native_batch import connection_counts, workload


def read(ref):
    return json.loads(pinned(ref).read_bytes())


def save(path, value):
    path = Path(path)
    assert not path.exists(), str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    return reference(path)


def exclude_closed_inputs(q, status_path):
    """Use the current verified projection before preparing fresh FIRE cells."""
    status_path = Path(status_path)
    status = json.loads(status_path.read_bytes())
    assert status['schema'] == 'native_period_status_projection_v2'
    index = read(status['closure_index_ref'])
    lane_ref = index['latest_lane_closure_indexes']['FIRE']
    lane = read(lane_ref)
    assert index['schema'] == 'native_history_closure_index'
    assert lane['schema'] == 'native_FIRE_cumulative_closure_index_v1'
    projected = status['machine_verified_closure']
    assert index['machine_verified_closure']['global_closed'] == projected['global_closed'] == status['confirmed']
    assert lane['closed'] == projected['FIRE']['closed'] == status['lanes']['FIRE']['closed']
    assert len({row['cell_key'] for row in lane['historical_native_closures']}) == lane['closed']
    cohort = q['cohort']
    original = q['contract_request']
    assert original['cohort'] == cohort
    items = original['items']
    assert isinstance(items, list) and items and len(set(items)) == len(items)
    closed = {}
    for row in lane['historical_native_closures']:
        if row['cohort'] == cohort:
            assert row['item'] not in closed, 'ambiguous FIRE item/cohort in closure index'
            closed[row['item']] = row
    skipped = [closed[item] for item in items if item in closed]
    selected = [item for item in items if item not in closed]
    if skipped and (q.get('retained_preparation_ref') or q.get('reuse_saved_M_N_ref')):
        raise ValueError('already-closed inputs require original retained-stage recovery, not a new M')
    adjusted = deepcopy(q)
    adjusted['contract_request']['items'] = selected
    proof = dict(schema='native_FIRE_closed_input_preflight_v1', author='/root',
        status='passed', status_ref=reference(status_path), closure_index_ref=status['closure_index_ref'],
        FIRE_closure_index_ref=lane_ref, cohort=cohort, requested_items=items,
        selected_items=selected, already_closed=[dict(item=row['item'], cell_key=row['cell_key'],
            comparison_id=row['comparison_id']) for row in skipped],
        production_writes=0, financial_calls=0, automatic_retry=False)
    return adjusted, proof


def snapshot(root):
    from round13_fixture_storage import capture_fixture_ledger
    ledger, store, proof = capture_fixture_ledger(root/'capture', lane='bank_fire_cashflow',
        run_id='research-period-fire-20261009', workspace=Path.cwd())
    status = ledger.status()
    seed = read(proof['seed_ref'])
    # The existing capture API supplies full original event bytes, validates
    # the complete chain, and checks fresh production row fingerprints. A
    # signature-only row is deliberately never usable as a ledger seed.
    assert seed['rows'] and all(isinstance(json.loads(row[1]), dict) for row in seed['rows'])
    ref = save(root/'production-readonly-seed.json', dict(**seed, status=status, production_writes=0))
    save(root/'fixture-receipt.json', dict(store_root=str(store.fixture_output_root),
        ledger_head=status['sha256'], ledger_sequence=status['sequence'], session_revision=store.revision,
        production_writes=0))
    print(json.dumps(dict(snapshot_ref=ref, Source=status['state']['active_version'],
        ledger_sequence=status['sequence'], financial_calls=0)), flush=True)
    return ref


def fixture(seed_ref, root):
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger, session
    from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
        ReadOnlyProduction, fixture_session_loader)
    seed = read(seed_ref)
    production = ReadOnlyProduction()
    store = NASFixtureStore(root/'central', seed['session'], seed['revision'], production=production)
    ledger = NASFixtureLedger('bank_fire_cashflow', workspace=Path.cwd(), store=store, seed_rows=seed['rows'])
    return store, ledger, [(central, 'CentralStore', lambda *a, **k:store),
        (central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger),
        (session, 'load_session', fixture_session_loader(session.load_session, store))]


def resume_fixture(receipt_ref):
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger, session
    from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
        ReadOnlyProduction, fixture_session_loader)
    receipt = read(receipt_ref)
    store = NASFixtureStore.resume(receipt['store_root'], production=ReadOnlyProduction())
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=receipt['ledger_head'], expected_sequence=receipt['ledger_sequence'])
    assert store.revision == receipt['session_revision']
    return store, ledger, [(central, 'CentralStore', lambda *a, **k:store),
        (central_ledger, 'MySQLResearchLedger', lambda *a, **k:ledger),
        (session, 'load_session', fixture_session_loader(session.load_session, store))]


def validate_production_admission(q):
    """Consume actual component/full-chain evidence before any live write."""
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    admission=read(q['production_admission_ref'])
    if admission.get('schema') == 'Root_FIRE_pipeline_golden_admission_v1':
        return validate_pipeline_admission(q, admission)
    assert admission['schema']=='Root_FIRE_production_component_admission_v1'
    assert admission['author']=='/root' and admission['status']=='passed'
    assert os.environ.get('QUANT_RESEARCH_OWNER_PID')==str(os.getpid())
    assert os.environ.get('QUANT_RESEARCH_OWNER_LOCK')==str(nas_output(q['owner_lock_path']).resolve())
    assert admission['Root_entry_ref']==reference(__file__)
    assert admission['runtime']==runtime_identity() and admission['environment']==environment_identity()
    for ref in admission['actual_Src_refs'].values():
        pinned(ref)
    financial=read(admission['financial_source_check_ref'])['files']
    assert len(financial)==38
    for entry in financial:
        assert reference(entry['path'])['sha256']==entry['baseline_sha256']
    for ref in admission['saved_numeric_pairs']:
        value=read(ref)
        assert value['status']=='passed' and value['all_fields_and_all_three_payload_bytes_exact']
        assert value['historical_full_payloads_typed_exact']
        assert value['financial_replays']==value['production_writes']==0
    full=read(admission['full_runner_chain_ref'])
    assert full['status']=='passed_isolated_original_FIRE_batch_PUBLIC_and_native'
    assert full['fixture_closed_cells']>=1 and full['formal_closed_cells']==full['production_writes']==0
    assert read(full['native_ref'])['newly_closed']==full['fixture_closed_cells']
    public=read(full['PUBLIC_ref'])
    assert public['status']=='passed' and read(public['archive_ref'])['status']=='passed'
    for ref in admission['saved_preparation_pairs']:
        value=read(ref)
        assert value['status']=='passed' and value['full_producer_contract_exact']
        assert value['financial_calls']==value['production_writes']==0
    workers=read(admission['current_cached_worker_ref'])
    assert workers['status']=='passed_saved_original_worker_runtime'
    assert workers['current_runtime']==runtime_identity()
    assert workers['current_environment']==admission['environment']==environment_identity()
    assert workers['financial_replays']==workers['PUBLIC_calls']==workers['production_Gate_mutations']==0
    assert all(row['saved_full_books_exact'] and row['all_full_NI_original_checks_passed'] for row in workers['results'])
    assert read(admission['current_saved_delivery_ref'])['full_NI_audit_and_financial_review_exact']
    if admission.get('model_family_qualification_ref'):
        # Two saved cells qualify the narrow model transition library. The
        # user's production batch policy additionally requires the full first
        # ten-cell batch, including its original PUBLIC/native downstream.
        first=read(admission['model_family_first_batch_ref'])
        assert first['schema']=='Root_FIRE_family_first_batch_v1' and first['author']=='/root'
        assert first['status']=='passed' and len(first['expected_cell_keys'])==10
        seen=set()
        for result_ref in first['full_chain_refs']:
            chain=read(result_ref)
            assert chain['status']=='passed_isolated_original_FIRE_batch_PUBLIC_and_native'
            assert chain['formal_closed_cells']==chain['production_writes']==0
            assert read(read(chain['PUBLIC_ref'])['archive_ref'])['status']=='passed'
            checked=read(chain['native_ref'])
            assert checked['newly_closed']==chain['fixture_closed_cells']
            request=read(reference(Path(chain['native_ref']['path']).parents[1]/'stage-request.json'))
            computed=read(request['M_N_result_ref'])
            prepared=read(computed['preparation_ref'])
            profile=read(read(prepared['binding_ref'])['profile_ref'])
            assert profile['execution_ref']==first['execution_ref']
            keys={row['cell_key'] for row in checked['cells']}
            assert not seen.intersection(keys)
            seen.update(keys)
        assert seen==set(first['expected_cell_keys'])
        qualification=read(admission['model_family_qualification_ref'])
        qualified=read(qualification['preparation_ref'])
        assert read(qualified['execution_ref'])['runtime']==runtime_identity()
        assert first['execution_ref']==qualified['execution_ref']
    assert read(admission['owner_lock_validation_ref'])['status']=='passed'
    assert read(admission['blocking_wait_validation_ref'])['status']=='passed'
    scope=admission['scope']
    if q['mode']=='prepare_compute':
        assert q['cohort']==scope['cohort'] and q['contract_request']['window']==scope['window']
        assert q['contract_request']['registered_provider_ref']==scope['registered_provider_ref']
        if q.get('retained_preparation_ref'):
            retained=read(admission['retained_preparation_chain_ref'])
            assert retained['status']=='passed_isolated_original_FIRE_batch_PUBLIC_and_native'
            assert retained['formal_closed_cells']==retained['production_writes']==0
            assert retained['fixture_closed_cells']>=1
            assert read(retained['native_ref'])['newly_closed']==retained['fixture_closed_cells']
    if q['mode']=='resume_saved_batch':
        saved=read(admission['saved_tail_qualification_ref'])
        assert saved['status']=='passed' and saved['schema']=='Root_FIRE_saved_tail_admission_v1'
        assert saved['Root_entry_ref']==reference(__file__) and saved['runtime']==runtime_identity()
        assert saved['full_fields_exact'] and saved['producer_clock_mapping_explicit']
        assert saved['successful_accounts_recomputed']==saved['production_writes']==0
        assert saved['regression_passed'] and saved['full_runner_chain_ref']==admission['full_runner_chain_ref']
    return admission


def validate_pipeline_admission(q, admission):
    """Round13 section44: qualify pipeline changes without repeating model admission.

    The old complete model/cohort evidence remains pinned. The fixed golden
    batch validates the changed pipeline; this path cannot admit a new family,
    change a financial source, or treat an unresolved N finding as cleared.
    """
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.financial_identity import check_contract
    from quant_research.continuity.models import period_fire_numeric, period_fire_fifo, period_fire_saved
    import ast
    assert admission['author']=='/root' and admission['status']=='passed'
    assert q['mode'] in ('technical','resume_saved_batch','publish_close','prepare_contract',
                         'prepare_compute','runtime_binding_chain','refresh_representative')
    assert os.environ.get('QUANT_RESEARCH_OWNER_PID')==str(os.getpid())
    assert os.environ.get('QUANT_RESEARCH_OWNER_LOCK')==str(nas_output(q['owner_lock_path']).resolve())
    assert admission['Root_entry_ref']==reference(__file__)
    assert admission['runtime']==runtime_identity() and admission['environment']==environment_identity()
    assert 1 <= q['max_workers'] <= admission['M_worker_ceiling'] == 5
    assert admission['N_workers']==2
    for ref in admission['actual_Src_refs'].values():
        pinned(ref)
    pinned(admission['user_goal_ref'])
    financial=read(admission['financial_source_check_ref'])['files']
    assert len(financial)==38
    for row in financial:
        assert reference(row['path'])['sha256']==row['baseline_sha256']
    previous=read(admission['previous_production_admission_ref'])
    assert previous['schema']=='Root_FIRE_production_component_admission_v1'
    assert previous['status']=='passed' and previous['author']=='/root'
    assert admission['scope']==previous['scope']
    chain=read(previous['full_runner_chain_ref'])
    assert chain['status']=='passed_isolated_original_FIRE_batch_PUBLIC_and_native'
    assert chain['fixture_closed_cells']>=1 and chain['formal_closed_cells']==chain['production_writes']==0
    assert read(chain['native_ref'])['newly_closed']==chain['fixture_closed_cells']
    original_summary=read(admission['saved_summary_comparison_ref'])
    assert original_summary['status']=='passed' and original_summary['all_full_fields_exact']
    assert original_summary['runtime_refs']['candidate']==reference(period_fire_saved.__file__)
    assert original_summary['financial_replays']==original_summary['production_writes']==0
    M=read(admission['M_golden_ref']);N=read(admission['N_golden_ref'])
    assert M['status']==N['status']=='passed' and M['full_fields_exact']
    assert M['cells']==len(N['comparisons'])==9
    assert M['financial_replays']==M['production_writes']==N['financial_replays']==N['production_writes']==0
    assert M['phases']['A3']['configured_workers']==3 and M['phases']['B5']['configured_workers']==5
    assert M['code_refs']['saved_summary']==reference(period_fire_saved.__file__)
    assert all(r['all_summary_fields_exact'] and r['ten_books_and_all_original_NI_verified'] for r in M['records'])
    assert all(r['all_payload_bytes_exact'] for r in N['comparisons'])
    assert {r['item'] for r in M['records']}=={r['item'] for r in N['comparisons']}
    manifest=read(admission['manifest_golden_ref'])
    assert manifest['status']=='passed' and manifest['financial_replays']==manifest['production_writes']==0
    assert len(manifest['comparisons'])==9
    assert {r['item'] for r in manifest['comparisons']}=={r['item'] for r in M['records']}
    assert all(r['status']=='passed' and r['all_books_and_numeric_fields_exact'] for r in manifest['comparisons'])
    for ref in manifest['code_refs'].values():
        pinned(ref)
    assert all(arm['all_archived_payload_bytes_exact'] for arm in manifest['archives'].values())
    sampled=read(manifest['archives']['B']['receipt_ref'])
    assert sampled['status']=='passed' and sampled['readback_fraction']==.05
    attested=read(admission['N_actual_entry_attestation_ref'])
    pinned(attested['stage']['module_ref'])
    for name in ('numeric','fifo_tax'):
        pinned(attested['spec']['dependencies'][name]['module_ref'])
    def definition(path):
        tree=ast.parse(Path(path).read_bytes())
        return ast.unparse(next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='fifo_tax'))
    assert check_contract(definition(period_fire_numeric.__file__))==check_contract(definition(period_fire_fifo.__file__))
    tests=read(admission['resource_and_identity_tests_ref'])
    assert tests['status']=='passed' and tests['failed']==0
    for ref in tests['code_refs'].values():
        pinned(ref)
    if q['mode']=='prepare_compute':
        scope=admission['scope']
        assert q['cohort']==scope['cohort'] and q['contract_request']['window']==scope['window']
        assert q['contract_request']['registered_provider_ref']==scope['registered_provider_ref']
    if q.get('parameters',{}).get('N_parallel_workers') is not None:
        assert q['parameters']['N_parallel_workers']==2
    return admission


def production_backend(q):
    from quant_research.adapters import central
    from quant_research.continuity import central_ledger,session
    admission=validate_production_admission(q)
    store=central.CentralStore()
    ledger=central_ledger.MySQLResearchLedger('bank_fire_cashflow',workspace=Path.cwd(),store=store)
    current=ledger.status()
    assert not current['state'].get('lease') and not current['state'].get('pending')
    if q['mode']=='technical':
        before=admission['production_before']
        assert (current['state']['active_version'],current['sha256'],current['sequence'])==(
            before['Source_version'],before['ledger_head'],before['ledger_sequence'])
    else:
        assert ledger._preflight(current['state'])['status']=='passed'
    # The same explicit backend injection used by the tested fixture gives all
    # parent readers/writers one real connection scope. Transactions and CAS
    # remain the original APIs; child workers keep their original factories.
    patches=[(central,'CentralStore',lambda *a,**k:store),
        (central_ledger,'MySQLResearchLedger',lambda *a,**k:ledger)]
    return store,ledger,patches


def checkpoint(root,q,store,ledger):
    from quant_research.continuity import session
    from quant_research.continuity.contracts import runtime_identity
    current=ledger.status()
    if q['purpose']=='engineering_fixture':
        value=dict(store_root=str(store.fixture_output_root),ledger_head=current['sha256'],
            ledger_sequence=current['sequence'],session_revision=store.revision,
            production_writes=0,runtime_identity=runtime_identity())
        return 'fixture_receipt_ref',save(root/'fixture-receipt.json',value)
    body,_,revision=session.load_session(ledger,state=current['state'],materialize_accounts=False)
    value=dict(lane=body['lane'],Source_version=current['state']['active_version'],
        ledger_head=current['sha256'],ledger_sequence=current['sequence'],session_revision=revision,
        runtime_identity=runtime_identity(),central_connections=connection_counts(store))
    return 'production_receipt_ref',save(root/'production-receipt.json',value)


def compact_metadata(q,store,ledger,status=None):
    """Use the real session protocol, never fixture attributes in live mode."""
    if q['purpose']=='engineering_fixture':
        return store.body,store.revision
    from quant_research.continuity import session
    status=status or ledger.status()
    body,_,revision=session.load_session(ledger,state=status['state'],materialize_accounts=False)
    return body,revision


def context(root, q, function, request):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    import importlib
    module_name = q.get('stage_module', 'quant_research.continuity.models.period_fire')
    assert module_name in {f'quant_research.continuity.models.{name}' for name in (
        'period_fire', 'period_fire_runtime', 'period_fire_batch', 'period_fire_family', 'period_fire_pipeline',
        'period_fire_binding_tail')}
    model = importlib.import_module(module_name)
    assert q['stage_module_ref'] == reference(model.__file__)
    request = {**deepcopy(request), 'actual_owner_PID':os.getpid()}
    request['identity_ref'] = save(root/'identity.json', dict(code_identity=runner.code_identity(),
        runtime_identity=runtime_identity(), environment_identity=environment_identity()))
    request_ref = save(root/'stage-request.json', request)
    stage = dict(module_ref=q['stage_module_ref'], request_ref=request_ref,
        function_ref=dict(module=model.__name__, function=function, stage_version=model.STAGE_VERSION))
    cell = dict(cell_id=q['batch_id'], lane='bank_fire_cashflow', cohort=q.get('cohort'), stages=[stage])
    config = dict(purpose=q['purpose'], parameters=deepcopy(q['parameters']),
        dependencies=q['dependencies'], cells=[cell])
    save(root/'stage-spec.json', config)
    ctx = StageContext(config, cell, stage)
    if 'utility' in ctx.dependencies:
        # The shared original Src repair reads only these generic metadata
        # functions. Its historical AER producer names confer no lane identity;
        # the actual FIRE ledger, task and spec provide that scope explicitly.
        shared = ctx.module('shared_metadata')
        from quant_research.continuity.contracts import verify_ref
        def original_read(ref):
            resolved = verify_ref(ref, ctx.workspace)
            assert 'bytes' not in ref or resolved.stat().st_size == ref['bytes']
            return json.loads(resolved.read_bytes())
        ctx._modules['utility'] = SimpleNamespace(read=original_read, ref=reference,
            point=shared.point, LANE='bank_fire_cashflow', RUN=request['run_id'],
            START=request['started_at'], GUARD_SHA=ctx.ref('guard')['sha256'])
        # No old guard module or receipt is loaded. Obsolete arguments are
        # transport fields of the unchanged library; they authorize nothing.
        ctx._modules['guard'] = SimpleNamespace(configure_inspected_receipt=lambda obsolete:None,
            no_financial_process=lambda:[], UnexpectedPythonProcessError=RuntimeError)
    if 'archive' in ctx.dependencies:
        archive = ctx.module('archive')
        ctx._modules['archive'] = SimpleNamespace(archive=partial(archive.archive, workspace=ctx.workspace))
    return ctx, request


def run_runtime_binding_chain(root,q,store,ledger,patches):
    """Keep the whole cached transport repair in one isolated owner."""
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import provider_pool,provider_binding
    from quant_research.continuity.models import period_fire_runtime
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research import runner
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity.batch_policy import authorized_batch
    from round13_fixture_storage import readonly_pool_factory,fixture_binding_transport
    # Every attempt gets its own exact history copy. A failed copy/attempt is
    # immutable and cannot be mistaken for a fresh gate history on resumption.
    namespace=root.resolve()
    engineering=q['purpose']=='engineering_fixture'
    q={**q,'stage_module':period_fire_runtime.__name__,'stage_module_ref':reference(period_fire_runtime.__file__)}
    original_binding_load=provider_binding.load_binding
    # Existing transport copies gate bytes and observation identities before
    # the original repair APIs can write. No production gate constructor is
    # delegated to a writer; the actual live reader checks still execute.
    if engineering:
        isolated_load,evidence_identity=fixture_binding_transport(original_binding_load,namespace)
    def invoke(name,request):
        folder=root/name; folder.mkdir()
        request={**request,'run_id':q['run_id'],'started_at':q['started_at'],
            'guard_receipt_ref':None,'output_root':str(folder/'output')}
        ctx,actual=context(folder,q,name,request)
        counts=connection_counts(store)
        tick=time.perf_counter()
        value=ctx.callable()(ctx,actual)
        result_file=Path(actual['output_root'])/('preparation.json' if name=='prepare_runtime_binding' else 'result.json')
        ref=reference(result_file)
        save(folder/'phase-clock.json',dict(wall_seconds=time.perf_counter()-tick,result_ref=ref,
            actual_src_ref=q['stage_module_ref'],financial_replays=0,production_writes=0 if engineering else None,
            central_connections=connection_counts(store,counts)))
        return value,ref
    initial=dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    with ExitStack() as stack:
        for module,name,replacement in patches:
            stack.enter_context(patch.object(module,name,replacement))
        if engineering:
            stack.enter_context(patch.object(provider_pool,'ProviderPool',readonly_pool_factory(
                provider_pool,PerformanceGate,namespace/'binding-reader',output_namespace=namespace)))
            stack.enter_context(patch.object(provider_binding,'load_binding',isolated_load))
            stack.enter_context(patch.object(provider_binding,'reference',evidence_identity))
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'],q['observation_root'],lane='bank_fire_cashflow'))
        with store.batch_connections():
            preparation,prep_ref=invoke('prepare_runtime_binding',dict(author='/root',financial_calls_authorized=False,
                automatic_retry=False,technical_result_ref=q['technical_result_ref'],
                original_Pure_ref=q['original_Pure_ref'],original_Source_adoption_ref=q['original_Source_adoption_ref']))
            if q.get('qualified_cached_worker_ref'):
                worker_ref=q['qualified_cached_worker_ref']; worker=read(worker_ref)
                delivery_ref=q['qualified_saved_delivery_ref']; delivery=read(delivery_ref)
                assert worker['current_runtime']==runtime_identity()
                assert worker['status']=='passed_saved_original_worker_runtime'
                assert worker['financial_replays']==worker['PUBLIC_calls']==worker['production_Gate_mutations']==0
                assert delivery['status']=='passed' and delivery['full_NI_audit_and_financial_review_exact']
                save(root/'retained-cached-validation.json',dict(worker_ref=worker_ref,delivery_ref=delivery_ref,
                    same_current_runtime=True,financial_replays=0))
            else:
                assert engineering,'Live binding consumes already qualified isolated worker evidence'
                worker,worker_ref=invoke('validate_cached_workers',dict(author='/root',financial_replay_authorized=False,
                    PUBLIC_authorized=False,cases=q['saved_cases']))
                delivery,delivery_ref=invoke('validate_saved_delivery',dict(author='/root',cases=q['saved_cases']))
            installed,installed_ref=invoke('install_runtime_binding',dict(author='/root',funding_authorized=False,
                PUBLIC_authorized=False,automatic_retry=False,preparation_ref=prep_ref,
                saved_worker_validation_ref=worker_ref,saved_delivery_validation_ref=delivery_ref,
                Root_Pure_adoption_ref=q['original_Pure_adoption_ref']))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    receipt_key,receipt=checkpoint(root,q,store,ledger)
    return dict(status='passed_isolated_FIRE_original_cached_runtime_binding_chain' if engineering else 'passed_original_FIRE_cached_runtime_binding_chain',
        preparation_ref=prep_ref,cached_workers_ref=worker_ref,saved_delivery_ref=delivery_ref,
        installed_binding_ref=installed_ref,**{receipt_key:receipt},production_writes=0 if engineering else None,
        financial_replays=0,all_downstream_new_batch_admission_pending=True)


def run_family_binding_chain(root,q,store,ledger,patches):
    """One owner qualifies/installs one actual FIRE execution family."""
    required={'batch','original_M','numeric','numbers','runtime_binding_library','saved_delivery_library'}
    assert required <= q['dependencies'].keys(), ('missing_family_dependencies',sorted(required-q['dependencies'].keys()))
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import provider_pool,provider_binding
    from quant_research.continuity.models import period_fire_family,period_fire_runtime
    from quant_research.continuity.batch_policy import authorized_batch
    from round13_fixture_storage import readonly_pool_factory,fixture_binding_transport
    engineering=q['purpose']=='engineering_fixture'
    namespace=root.resolve()
    original_load=provider_binding.load_binding
    if engineering:
        transported,identity=fixture_binding_transport(original_load,namespace)
        def isolated_load(ref,workspace,*,lane):
            binding=read(ref); envelope=read(binding['profile_ref'])
            if (Path(envelope['gate_root']).resolve().is_relative_to(namespace)
                    and Path(envelope['output_root']).resolve().is_relative_to(namespace)
                    and Path(binding['closure_group']['output_root']).resolve().is_relative_to(namespace)):
                return original_load(ref,workspace,lane=lane)
            return transported(ref,workspace,lane=lane)
    def invoke(module,name,request):
        folder=root/name;folder.mkdir()
        scope={**q,'stage_module':module.__name__,'stage_module_ref':reference(module.__file__)}
        request={**request,'run_id':q['run_id'],'started_at':q['started_at'],
                 'guard_receipt_ref':None,'output_root':str(folder/'output')}
        ctx,actual=context(folder,scope,name,request)
        began=time.perf_counter()
        with (ctx.function('profile')(ctx, name, folder) if 'profile' in ctx.dependencies else nullcontext()):
            value=ctx.callable()(ctx,actual)
        save(folder/'phase-clock.json',dict(wall_seconds=time.perf_counter()-began,
            actual_src_ref=scope['stage_module_ref'],production_writes=0 if engineering else None))
        return value,reference(Path(actual['output_root'])/'result.json')
    with ExitStack() as stack:
        for module,name,replacement in patches:
            stack.enter_context(patch.object(module,name,replacement))
        if engineering:
            stack.enter_context(patch.object(provider_pool,'ProviderPool',readonly_pool_factory(
                provider_pool,PerformanceGate,root/'binding-reader',output_namespace=namespace)))
            stack.enter_context(patch.object(provider_binding,'load_binding',isolated_load))
            stack.enter_context(patch.object(provider_binding,'reference',identity))
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'],q['observation_root'],lane='bank_fire_cashflow'))
        with store.batch_connections():
            prepared,prep_ref=invoke(period_fire_family,'prepare_family',dict(author='/root',contract_ref=q['contract_ref'],
                financial_calls_authorized=False,Root_original_Source_and_Pure_reviewed=True,
                Root_source_judgment=q['Root_source_judgment'],**({'fixture_account_cache':q['fixture_account_cache']} if engineering else {})))
            admitted_transport_ref=None
            if q.get('admitted_family_transport'):
                from quant_research.continuity.models import period_fire_cohort
                cfg=q['admitted_family_transport']
                assert reference(period_fire_cohort.__file__)==cfg['module_ref']
                prepared,prep_ref=period_fire_cohort.transport_family(prep_ref,
                    cfg['admitted_binding_ref'],root/'admitted-family-transport',
                    workspace=Path.cwd(),purpose=q['purpose'],
                    authorization_ref=cfg['authorization_ref'])
                admitted_transport_ref=prepared['admitted_family_transport_ref']
            if engineering and not q.get('qualified_cached_worker_ref'):
                worker,worker_ref=invoke(period_fire_runtime,'validate_cached_workers',dict(author='/root',
                    financial_replay_authorized=False,PUBLIC_authorized=False,cases=q['saved_cases']))
            else:
                worker_ref=q['qualified_cached_worker_ref']
                worker=read(worker_ref)
                from quant_research.continuity.contracts import runtime_identity
                assert worker['status']=='passed_saved_original_worker_runtime' and worker['current_runtime']==runtime_identity()
            if engineering and not q.get('qualified_saved_delivery_ref'):
                delivery,delivery_ref=invoke(period_fire_runtime,'validate_saved_delivery',dict(author='/root',cases=q['saved_cases']))
            else:
                delivery_ref=q['qualified_saved_delivery_ref']
            installed,installed_ref=invoke(period_fire_family,'install_family',dict(author='/root',preparation_ref=prep_ref,
                policy_ref=q['policy_ref'],financial_source_check_ref=q['financial_source_check_ref'],
                shared_worker_validation_ref=worker_ref,qualification_ref=q.get('qualification_ref')))
    receipt_key,receipt=checkpoint(root,q,store,ledger)
    result=dict(status='passed_isolated_FIRE_execution_family_binding' if engineering else 'passed_FIRE_execution_family_binding',
        preparation_ref=prep_ref,installed_preparation_ref=installed_ref,cached_workers_ref=worker_ref,
        saved_delivery_ref=delivery_ref,**{receipt_key:receipt},production_writes=0 if engineering else None)
    if admitted_transport_ref is not None:
        result['admitted_family_transport_ref']=admitted_transport_ref
    save(root/'binding-result.json',result)
    if q.get('follow_prepare_compute_template_ref'):
        batch=read(q['follow_prepare_compute_template_ref'])
        assert batch['purpose']==q['purpose'] and batch['author']=='/root'
        batch={**batch,'retained_preparation_ref':installed_ref}
        folder=root/'first-batch';folder.mkdir()
        result=run_prepare_compute(folder,batch,store,ledger,patches)
        result['family_binding_result_ref']=reference(root/'binding-result.json')
    return result


def run_prepare_compute(root,q,store,ledger,patches):
    """Run the full batch continuously to its single Root economic signature."""
    from quant_research import runner
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity.batch_policy import authorized_batch
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research.continuity.models import period_fire,period_fire_batch
    preflight_started = time.perf_counter()
    status_path = Path.cwd()/'reports/native-period-status.json'
    status_snapshot = root/'native-status-at-batch-start.json'
    assert not status_snapshot.exists()
    status_snapshot.write_bytes(status_path.read_bytes())
    q, closed_preflight = exclude_closed_inputs(q, status_snapshot)
    closed_preflight['source_projection_path'] = str(status_path)
    closed_preflight['wall_seconds'] = time.perf_counter()-preflight_started
    closed_preflight_ref = save(root/'closed-input-preflight.json', closed_preflight)
    assert q['contract_request']['items'], 'All requested FIRE cells already closed; preserve preflight evidence'
    initial=dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    def invoke(name,model,request):
        folder=root/name; folder.mkdir()
        scope={**q,'stage_module':model.__name__,'stage_module_ref':reference(model.__file__)}
        if name=='compute_batch' and q['purpose']=='engineering_fixture' and q.get('reuse_saved_M_N_ref'):
            private=nas_output(q['fixture_account_cache'])
            assert private.resolve().is_relative_to(nas_output(q['parameters']['fixture_root']).resolve())
            scope['parameters']={**q['parameters'],'account_cache':str(private)}
        assert q['candidate_stage_refs'][model.__name__]==scope['stage_module_ref']
        request={**request,'run_id':q['run_id'],'started_at':q['started_at'],
            'output_root':str(folder/'output'), 'policy_ref':q['policy_ref']}
        ctx,actual=context(folder,scope,name,request)
        counts=connection_counts(store)
        tick=time.perf_counter()
        with (ctx.function('profile')(ctx, name, folder) if 'profile' in ctx.dependencies else nullcontext()):
            value=ctx.callable()(ctx,actual)
        ref=reference(Path(actual['output_root'])/'result.json')
        save(folder/'phase-clock.json',dict(wall_seconds=time.perf_counter()-tick,result_ref=ref,
            central_connections=connection_counts(store,counts)))
        return value,ref
    with ExitStack() as stack:
        for module,name,replacement in patches:
            stack.enter_context(patch.object(module,name,replacement))
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'],q['observation_root'],
            defer_M_deliveries=True,lane='bank_fire_cashflow'))
        with store.batch_connections():
            current=ledger.status()
            _,revision=compact_metadata(q,store,ledger,current)
            if q.get('retained_preparation_ref'):
                tick=time.perf_counter()
                preparation_ref=q['retained_preparation_ref']
                preparation=read(preparation_ref)
                contract_ref=preparation['contract_ref']; contract=read(contract_ref)
                original=read(contract['request_ref'])
                assert ledger._preflight(current['state'])['status']=='passed'
                assert not current['state'].get('pending') and not current['state'].get('lease')
                assert contract['Source_version']==current['state']['active_version']
                assert preparation['author']=='/root' and preparation['cells']
                assert original['run_id']==q['run_id'] and original['started_at']==q['started_at']
                for key in ('items','cohort','window','registered_provider_ref','catalog_ref'):
                    assert original[key]==q['contract_request'][key], ('retained_contract_scope',key)
                assert preparation['cohort']==q['cohort'] and preparation['window']==original['window']
                from quant_research.continuity import session
                body,_,_=session.load_session(ledger,state=current['state'],materialize_accounts=False)
                assert body['provider_execution_ref']==preparation['binding_ref']
                expected={x['item'] for x in contract['rows']}|{x['item'] for x in contract['failures']}
                assert {x['item'] for x in preparation['cells']}|{x['item'] for x in preparation['failures']}==expected
                for cell in preparation['cells']:
                    assert cell['cohort']==q['cohort'] and cell['window']==original['window']
                save(root/'retained-preparation.json',dict(status='passed',preparation_ref=preparation_ref,
                    contract_ref=contract_ref,Source_version=current['state']['active_version'],
                    session_revision=revision,original_bytes_retained=True,Source_Pure_repeated=False,
                    wall_seconds=time.perf_counter()-tick,financial_calls=0))
            else:
                contract_request=deepcopy(q['contract_request'])
                contract_request.update(Source_version=current['state']['active_version'],expected_body_revision=revision)
                contract,contract_ref=invoke('prepare_contract',period_fire,contract_request)
                if not contract['rows']:
                    raise AssertionError('All batch Source/Pure cells STOP; preserve per-cell evidence')
                pool_request=dict(author='/root',
                    contract_ref=contract_ref,Root_original_Source_and_Pure_reviewed=True,
                    Root_source_judgment=q['Root_source_judgment'])
                if q.get('fixture_account_cache'):
                    pool_request['fixture_account_cache']=q['fixture_account_cache']
                preparation,preparation_ref=invoke('prepare_pool',period_fire_batch,pool_request)
            if q.get('reuse_saved_M_N_ref'):
                from qualified_account_cache import reuse_saved_accounts
                destination=q['fixture_account_cache'] if q['purpose']=='engineering_fixture' else q['parameters']['account_cache']
                reuse_saved_accounts(preparation_ref,q['reuse_saved_M_N_ref'],destination,
                    root/'qualified-NI-cache-transport.json')
            compute_request=dict(author='/root',
                preparation_ref=preparation_ref,Root_batch_financial_authorized=q['Root_batch_financial_authorized'],
                max_workers=q['max_workers'],
                saved_Base_M_ref=q['saved_Base_M_ref'],financial_source_check_ref=q['financial_source_check_ref'],
                policy_ref=q['policy_ref'],compute_observation_root=q['observation_root'])
            if q.get('fixture_account_cache') and not q.get('reuse_saved_M_N_ref'):
                compute_request['fixture_account_cache']=q['fixture_account_cache']
            computed,computed_ref=invoke('compute_batch',period_fire_batch,compute_request)
    packet_ref=make_review_packet(root/'Root-review-packet.json',computed_ref)
    workload_ref=save(root/'M-workload.json',workload(computed_ref,preparation_ref))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    receipt_key,receipt=checkpoint(root,q,store,ledger)
    return dict(status='awaiting_Root_review',contract_ref=contract_ref,preparation_ref=preparation_ref,
        M_N_result_ref=computed_ref,M_workload_ref=workload_ref,Root_review_packet_ref=packet_ref,
        closed_input_preflight_ref=closed_preflight_ref,
        **{receipt_key:receipt},production_writes=0 if q['purpose']=='engineering_fixture' else None,
        records=len(computed['records']),exceptions=len(computed['failures']),formal_PUBLIC=0)


def make_review_packet(path,computed_ref):
    """Preserve every role's economics and every exception for actual Root review."""
    computed=read(computed_ref); cells=[]
    for record in computed['records']:
        summary=read(record['summary_ref']); observed=read(summary['observed_ref']); n=read(record['N_ref'])
        numbers=read(n['numeric_payload_refs']['account-numbers.json'])
        roles=[]
        for role,value in numbers.items():
            keys=('sessions','first_session','last_session','metrics','end','cash_mean','stock_mean','fee','tax',
                'cost','paid','net_paid','withdrawal','unmet','forced','reserve_breaches','turnover','orders','fills',
                'status','partial','odd_lots','capacity_max','stock_net','noncash_right_net','bond_and_other_net','drawdown','bridges')
            roles.append(dict(role=role,account_id=summary['full_role_NI'][role]['account_id'],
                **{key:value[key] for key in keys},
                asset_net=value['asset_net'],monthly=value['monthly'],year_slices=value['year_slices'],
                original_regimes=value['original_regimes'],end_positions=value['end_positions'],
                source_and_rights=value['source_and_rights'],machine_FIFO_tax_read=value['machine_FIFO_tax_read']))
        qualification=read(record['qualification_ref'])
        cells.append(dict(item=record['item'],comparison_id=record['comparison_id'],cohort=record['cohort'],
            summary_ref=record['summary_ref'],N_ref=record['N_ref'],qualification_ref=record['qualification_ref'],
            full_NI_ref=summary['comparison_spec_ref'],logical_roles=summary['logical_roles'],pairs=observed['comparisons'],
            full_original_qualification={key:qualification[key] for key in ('deployment_allowed','qualification','status') if key in qualification},
            roles=roles,machine_errors=observed['errors'],raw_numeric_refs=n['numeric_payload_refs']))
    return save(path,dict(schema='Root_FIRE_batch_reading_packet_v1',author='/root',M_N_result_ref=computed_ref,
        cells=cells,exceptions=computed['failures'],actual_Root_review_completed=False,
        instruction='Root reads every summary/exception and full1-2 cells, writes individual six-section economic conclusions, then one batch signature. This packet is not that signature.'))


def run_publish_close(root,q,store,ledger,patches):
    from quant_research import runner
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity.batch_policy import authorized_batch
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research.continuity.models import period_fire_batch
    initial=dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    authority=read(q['Root_batch_review_authority_ref'])
    assert authority['author']=='/root' and authority['actual_Root_all_summaries_and_exceptions_reviewed']
    assert authority['M_N_result_ref']==q['M_N_result_ref'] and authority['independent_reviewer'] is False
    assert authority['scientific_promotion'] is False
    scope={**q,'stage_module':period_fire_batch.__name__,'stage_module_ref':reference(period_fire_batch.__file__)}
    assert q['candidate_stage_ref']==scope['stage_module_ref']
    def invoke(name,request):
        folder=root/name; folder.mkdir()
        request={**request,'run_id':q['run_id'],'started_at':q['started_at'],
            'output_root':str(folder/'output'),'policy_ref':q['policy_ref']}
        ctx,actual=context(folder,scope,name,request)
        counts=connection_counts(store)
        tick=time.perf_counter(); value=ctx.callable()(ctx,actual)
        result_ref=reference(Path(actual['output_root'])/'result.json')
        save(folder/'phase-clock.json',dict(wall_seconds=time.perf_counter()-tick,result_ref=result_ref,
            central_connections=connection_counts(store,counts)))
        return value,result_ref
    with ExitStack() as stack:
        for module,name,replacement in patches:
            stack.enter_context(patch.object(module,name,replacement))
        private_delivery_binding = False
        if q['purpose']=='engineering_fixture' and 'fixture_delivery_scope' in q['dependencies']:
            scope_context = StageContext(dict(purpose=q['purpose'],parameters=q['parameters'],
                dependencies=q['dependencies']), {}, dict(module_ref=q['candidate_stage_ref']))
            private_delivery_binding = scope_context.function('fixture_delivery_scope')(
                scope_context, store.body['provider_execution_ref'])
        if q['purpose']=='engineering_fixture' and not private_delivery_binding:
            # Saved tails can retain their old binding after a technical
            # continuation. Every gate and delivery writer is explicitly
            # relocated before the original downstream APIs are called.
            from quant_research.continuity import provider_pool,provider_binding
            from quant_research.adapters.performance_gate import PerformanceGate
            from round13_fixture_storage import readonly_pool_factory,fixture_binding_transport
            original_load=provider_binding.load_binding
            isolated_load,evidence_identity=fixture_binding_transport(original_load,root)
            stack.enter_context(patch.object(provider_pool,'ProviderPool',readonly_pool_factory(
                provider_pool,PerformanceGate,root/'binding-reader',output_namespace=root)))
            stack.enter_context(patch.object(provider_binding,'load_binding',isolated_load))
            stack.enter_context(patch.object(provider_binding,'reference',evidence_identity))
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'],q['observation_root'],lane='bank_fire_cashflow'))
        with store.batch_connections():
            public,public_ref=invoke('publish_batch',dict(author='/root',M_N_result_ref=q['M_N_result_ref'],
                Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],batch_tag=q['batch_tag'],
                compute_observation_root=q['compute_observation_root']))
            native,native_ref=invoke('verify_closed_batch',dict(author='/root',PUBLIC_ref=public_ref,
                M_N_result_ref=q['M_N_result_ref'],prior_closure_index_ref=q['prior_closure_index_ref']))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    receipt_key,receipt=checkpoint(root,q,store,ledger)
    engineering=q['purpose']=='engineering_fixture'
    return dict(status='passed_isolated_original_FIRE_batch_PUBLIC_and_native' if engineering else 'passed_original_FIRE_batch_PUBLIC_and_native',
        PUBLIC_ref=public_ref,native_ref=native_ref,
        fixture_closed_cells=native['newly_closed'] if engineering else 0,
        formal_closed_cells=0 if engineering else native['newly_closed'],production_writes=0 if engineering else None,
        **{receipt_key:receipt},scientific_promotion=False)


def main(path):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.adapters.central import read_evidence_operation
    from round13_fixture_storage import fixture_output_root
    q = json.loads(path.read_bytes())
    assert q['author'] == '/root' and q['subagents'] == 0 and 1 <= q['max_workers'] <= 5
    root = nas_output(q['output_root'])
    if q['purpose'] == 'engineering_fixture':
        root = fixture_output_root(root)
    else:
        assert q['purpose']=='production'
        assert q['mode'] in ('technical','runtime_binding_chain','family_binding_chain','prepare_compute','publish_close','prepare_contract',
                             'prepare_family','install_family','resume_saved_batch','refresh_representative')
        validate_production_admission(q)
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'owner-input-ref.json', reference(path))
    (root/'executed-owner.py').write_bytes(Path(__file__).read_bytes())
    began = time.perf_counter()
    try:
        if q['mode'] == 'snapshot':
            result = dict(status='passed_readonly_snapshot', snapshot_ref=snapshot(root))
        else:
            functions = dict(technical='technical_continue', prepare_contract='prepare_contract',
                prepare_runtime_binding='prepare_runtime_binding', validate_cached_workers='validate_cached_workers',
                validate_saved_delivery='validate_saved_delivery', install_runtime_binding='install_runtime_binding',
                prepare_pool='prepare_pool', compute_batch='compute_batch', publish_batch='publish_batch',
                verify_closed_batch='verify_closed_batch', prepare_family='prepare_family', install_family='install_family',
                resume_saved_batch='resume_saved_batch', refresh_representative='refresh_representative')
            assert q['mode'] in functions or q['mode'] in ('runtime_binding_chain','family_binding_chain','prepare_compute','publish_close')
            if q['purpose']=='production':
                store,ledger,patches=production_backend(q)
            elif q.get('fixture_receipt_ref'):
                store, ledger, patches = resume_fixture(q['fixture_receipt_ref'])
            else:
                store, ledger, patches = fixture(q['seed_ref'], root)
            if q['purpose']=='engineering_fixture':
                namespace = fixture_output_root(q['parameters'].get('fixture_root', root))
                assert root.resolve().is_relative_to(namespace)
                assert store.fixture_output_root.resolve().is_relative_to(namespace)
                q['parameters']['fixture_root'] = str(namespace)
            if q['mode']=='family_binding_chain':
                result=run_family_binding_chain(root,q,store,ledger,patches)
                result['owner_wall_seconds']=time.perf_counter()-began
                save(root/'result.json',result)
                print(json.dumps(result,ensure_ascii=False),flush=True)
                return
            if q['mode']=='runtime_binding_chain':
                result=run_runtime_binding_chain(root,q,store,ledger,patches)
                if q.get('follow_prepare_compute_template_ref'):
                    batch=read(q['follow_prepare_compute_template_ref'])
                    assert batch['author']=='/root' and batch['purpose']==q['purpose']
                    batch_root=root/'first-batch'; batch_root.mkdir()
                    save(root/'cached-binding-complete.json',result)
                    result=run_prepare_compute(batch_root,batch,store,ledger,patches)
                    result['cached_binding_result_ref']=reference(root/'cached-binding-complete.json')
                result['owner_wall_seconds']=time.perf_counter()-began
                save(root/'result.json',result)
                print(json.dumps(result,ensure_ascii=False),flush=True)
                return
            if q['mode']=='prepare_compute':
                result=run_prepare_compute(root,q,store,ledger,patches)
                result['owner_wall_seconds']=time.perf_counter()-began
                save(root/'result.json',result)
                print(json.dumps(result,ensure_ascii=False),flush=True)
                return
            if q['mode']=='publish_close':
                result=run_publish_close(root,q,store,ledger,patches)
                result['owner_wall_seconds']=time.perf_counter()-began
                save(root/'result.json',result)
                print(json.dumps(result,ensure_ascii=False),flush=True)
                return
            request = deepcopy(q['stage_request'])
            # Standalone stages use the same envelope as batch dispatch. A
            # missing transport field must not require a bespoke resume spec.
            request.setdefault('run_id', q.get('run_id', request.get('run_id')))
            request.setdefault('started_at', q.get('started_at', request.get('started_at')))
            assert request['run_id'] and request['started_at']
            request.setdefault('output_root', str(root/'stage-output'))
            assert nas_output(request['output_root']).resolve().is_relative_to(root.resolve())
            if q['mode'] == 'technical':
                status = ledger.status()
                compact,revision=compact_metadata(q,store,ledger,status)
                before = dict(status=status, compact_body_ref=save(root/'before-compact.json', compact),
                    session_revision=revision)
                request.update(before_snapshot_ref=save(root/'before-snapshot.json', before))
                old = status['state']['versions'][status['state']['active_version']]
                original = read(q['representative_request_template_ref'])
                original.update(runtime=old['runtime'], environment=old['environment'], mandate=old['mandate'],
                    account_cache=old['mandate']['account_cache'])
                request['old_runtime_request_ref'] = save(root/'registered-old-runtime-request.json', original)
                financial = read(request['financial_source_check_ref'])
                assert len(financial['files']) == 38
                for row in financial['files']:
                    assert reference(row['path'])['sha256'] == row['baseline_sha256']
                runtime = runtime_identity()
                request['qualification_ref'] = save(root/'technical-preflight.json', dict(status='passed',
                    scope='Frozen 38-source and qualified component/full-chain preflight.' if q['purpose']=='production' else 'Frozen 38-source and saved numerical-component preflight; independent fixture only.',
                    runtime_identity=runtime, changed_runtime_files=sorted(k for k in set(old['runtime'])|set(runtime)
                        if old['runtime'].get(k) != runtime.get(k)), required_evidence_refs=q['required_evidence_refs'],
                    financial_replays=0, production_writes=0))
            elif q['mode'] == 'prepare_contract':
                current=ledger.status()
                _,revision=compact_metadata(q,store,ledger,current)
                request.update(Source_version=ledger.status()['state']['active_version'],
                    expected_body_revision=revision)
            ctx, request = context(root, q, functions[q['mode']], request)
            initial = dict(code=runner.code_identity(), runtime=runtime_identity(), environment=environment_identity())
            with ExitStack() as stack:
                for module, name, replacement in patches:
                    stack.enter_context(patch.object(module, name, replacement))
                if q['purpose']=='engineering_fixture' and q['mode'] in ('technical','prepare_contract','resume_saved_batch'):
                    from quant_research.continuity import provider_pool,provider_binding
                    from quant_research.adapters.performance_gate import PerformanceGate
                    from round13_fixture_storage import readonly_pool_factory,fixture_binding_transport
                    original_binding_load=provider_binding.load_binding
                    transport_namespace=root.resolve()
                    isolated_load,evidence_identity=fixture_binding_transport(original_binding_load,transport_namespace)
                    stack.enter_context(patch.object(provider_pool,'ProviderPool',readonly_pool_factory(
                        provider_pool,PerformanceGate,root/'binding-reader',output_namespace=transport_namespace)))
                    stack.enter_context(patch.object(provider_binding,'load_binding',isolated_load))
                    stack.enter_context(patch.object(provider_binding,'reference',evidence_identity))
                stack.enter_context(read_evidence_operation())
                stack.enter_context(store.batch_connections())
                if q.get('policy_ref'):
                    from quant_research.continuity.batch_policy import authorized_batch
                    stack.enter_context(authorized_batch(q['policy_ref'], q['observation_root'],
                        defer_M_deliveries=q['mode'] in ('compute_batch','resume_saved_batch'), lane='bank_fire_cashflow'))
                with (ctx.function('profile')(ctx, functions[q['mode']], root) if 'profile' in ctx.dependencies else nullcontext()):
                    result = ctx.callable()(ctx, request)
            assert initial == dict(code=runner.code_identity(), runtime=runtime_identity(), environment=environment_identity())
            receipt_key,receipt=checkpoint(root,q,store,ledger)
            result = dict(status='passed_isolated_stage_only' if q['purpose']=='engineering_fixture' else 'passed_production_stage', stage=q['mode'],
                stage_result_ref=reference(Path(request['output_root'])/'result.json'),
                **{receipt_key:receipt}, production_writes=0 if q['purpose']=='engineering_fixture' else None, financial_replays=0)
            if q['mode']=='resume_saved_batch':
                computed_ref=result['stage_result_ref']
                computed=read(computed_ref)
                result.update(M_N_result_ref=computed_ref,preparation_ref=request['preparation_ref'],
                    Root_review_packet_ref=make_review_packet(root/'Root-review-packet.json',computed_ref),
                    records=len(computed['records']),exceptions=len(computed['failures']),formal_PUBLIC=0)
        result['owner_wall_seconds'] = time.perf_counter()-began
        save(root/'result.json', result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    except BaseException as error:
        failure_checkpoint={}
        if q['mode'] == 'publish_close' and 'resource_control' in q['dependencies']:
            # PUBLIC is a separate owner.  Persist an actual storage/network
            # resource failure so the following batch cannot silently return
            # to a higher tier; the original STOP and central checks remain.
            try:
                config=dict(purpose=q['purpose'],parameters=q['parameters'],dependencies=q['dependencies'])
                stage=dict(module_ref=q['candidate_stage_ref'])
                resource_ctx=StageContext(config, {}, stage)
                resource_request=dict(max_workers=q['max_workers'],output_root=str(root))
                with resource_ctx.function('resource_control')(resource_ctx,resource_request) as resource:
                    resource.observe_error(error,stage='PUBLIC_or_archive')
            except BaseException as resource_error:
                failure_checkpoint['resource_record_error']=type(resource_error).__name__+': '+str(resource_error)
        if q['purpose']=='engineering_fixture' and 'store' in locals() and 'ledger' in locals():
            try:
                key,value=checkpoint(root/'failure-state',q,store,ledger)
                failure_checkpoint[key]=value
            except BaseException as checkpoint_error:
                failure_checkpoint['checkpoint_error']=type(checkpoint_error).__name__+': '+str(checkpoint_error)
        save(root/'STOP.json', dict(status='STOP', mode=q['mode'], error=traceback.format_exc(),
            owner_wall_seconds=time.perf_counter()-began, automatic_retry=False,
            production_writes=0 if q['purpose']=='engineering_fixture' else None,
            production_state='Isolated fixture only' if q['purpose']=='engineering_fixture' else 'Unknown; inspect original central state before any recovery.',
            UTC=datetime.now(timezone.utc).isoformat(),**failure_checkpoint))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
