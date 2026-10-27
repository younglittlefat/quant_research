"""Root's single original FIRE batch entry; large outputs are NAS-only.

Unadopted production stages cannot run. Engineering stores and every writable
projection are structurally isolated; the production capability exposes reads.
"""
import argparse
from contextlib import ExitStack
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


def context(root, q, function, request):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    import importlib
    module_name = q.get('stage_module', 'quant_research.continuity.models.period_fire')
    assert module_name in {f'quant_research.continuity.models.{name}' for name in (
        'period_fire', 'period_fire_runtime', 'period_fire_batch')}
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
    q={**q,'stage_module':period_fire_runtime.__name__,'stage_module_ref':reference(period_fire_runtime.__file__)}
    original_binding_load=provider_binding.load_binding
    # Existing transport copies gate bytes and observation identities before
    # the original repair APIs can write. No production gate constructor is
    # delegated to a writer; the actual live reader checks still execute.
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
            actual_src_ref=q['stage_module_ref'],financial_replays=0,production_writes=0,
            central_connections=connection_counts(store,counts)))
        return value,ref
    initial=dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    with ExitStack() as stack:
        for module,name,replacement in patches:
            stack.enter_context(patch.object(module,name,replacement))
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
            worker,worker_ref=invoke('validate_cached_workers',dict(author='/root',financial_replay_authorized=False,
                PUBLIC_authorized=False,cases=q['saved_cases']))
            delivery,delivery_ref=invoke('validate_saved_delivery',dict(author='/root',cases=q['saved_cases']))
            installed,installed_ref=invoke('install_runtime_binding',dict(author='/root',funding_authorized=False,
                PUBLIC_authorized=False,automatic_retry=False,preparation_ref=prep_ref,
                saved_worker_validation_ref=worker_ref,saved_delivery_validation_ref=delivery_ref,
                Root_Pure_adoption_ref=q['original_Pure_adoption_ref']))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    current=ledger.status()
    receipt=save(root/'fixture-receipt.json',dict(store_root=str(store.fixture_output_root),ledger_head=current['sha256'],
        ledger_sequence=current['sequence'],session_revision=store.revision,production_writes=0,runtime_identity=initial['runtime']))
    return dict(status='passed_isolated_FIRE_original_cached_runtime_binding_chain',
        preparation_ref=prep_ref,cached_workers_ref=worker_ref,saved_delivery_ref=delivery_ref,
        installed_binding_ref=installed_ref,fixture_receipt_ref=receipt,production_writes=0,
        financial_replays=0,all_downstream_new_batch_admission_pending=True)


def run_prepare_compute(root,q,store,ledger,patches):
    """Run the full batch continuously to its single Root economic signature."""
    from quant_research import runner
    from quant_research.adapters.central import read_evidence_operation
    from quant_research.continuity.batch_policy import authorized_batch
    from quant_research.continuity.contracts import runtime_identity,environment_identity
    from quant_research.continuity.models import period_fire,period_fire_batch
    initial=dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    def invoke(name,model,request):
        folder=root/name; folder.mkdir()
        scope={**q,'stage_module':model.__name__,'stage_module_ref':reference(model.__file__)}
        assert q['candidate_stage_refs'][model.__name__]==scope['stage_module_ref']
        request={**request,'run_id':q['run_id'],'started_at':q['started_at'],
            'output_root':str(folder/'output'), 'policy_ref':q['policy_ref']}
        ctx,actual=context(folder,scope,name,request)
        counts=connection_counts(store)
        tick=time.perf_counter()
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
            contract_request=deepcopy(q['contract_request'])
            contract_request.update(Source_version=ledger.status()['state']['active_version'],expected_body_revision=store.revision)
            contract,contract_ref=invoke('prepare_contract',period_fire,contract_request)
            if not contract['rows']:
                raise AssertionError('All batch Source/Pure cells STOP; preserve per-cell evidence')
            preparation,preparation_ref=invoke('prepare_pool',period_fire_batch,dict(author='/root',
                contract_ref=contract_ref,Root_original_Source_and_Pure_reviewed=True,
                Root_source_judgment=q['Root_source_judgment'],fixture_account_cache=q['fixture_account_cache']))
            computed,computed_ref=invoke('compute_batch',period_fire_batch,dict(author='/root',
                preparation_ref=preparation_ref,Root_batch_financial_authorized=q['Root_batch_financial_authorized'],
                max_workers=q['max_workers'],fixture_account_cache=q['fixture_account_cache'],
                saved_Base_M_ref=q['saved_Base_M_ref'],financial_source_check_ref=q['financial_source_check_ref'],
                policy_ref=q['policy_ref'],compute_observation_root=q['observation_root']))
    packet_ref=make_review_packet(root/'Root-review-packet.json',computed_ref)
    workload_ref=save(root/'M-workload.json',workload(computed_ref,preparation_ref))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    current=ledger.status()
    receipt=save(root/'fixture-receipt.json',dict(store_root=str(store.fixture_output_root),ledger_head=current['sha256'],
        ledger_sequence=current['sequence'],session_revision=store.revision,production_writes=0,runtime_identity=initial['runtime']))
    return dict(status='awaiting_Root_review',contract_ref=contract_ref,preparation_ref=preparation_ref,
        M_N_result_ref=computed_ref,M_workload_ref=workload_ref,Root_review_packet_ref=packet_ref,fixture_receipt_ref=receipt,production_writes=0,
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
        stack.enter_context(read_evidence_operation())
        stack.enter_context(authorized_batch(q['policy_ref'],q['observation_root'],lane='bank_fire_cashflow'))
        with store.batch_connections():
            public,public_ref=invoke('publish_batch',dict(author='/root',M_N_result_ref=q['M_N_result_ref'],
                Root_batch_review_authority_ref=q['Root_batch_review_authority_ref'],batch_tag=q['batch_tag'],
                compute_observation_root=q['compute_observation_root']))
            native,native_ref=invoke('verify_closed_batch',dict(author='/root',PUBLIC_ref=public_ref,
                M_N_result_ref=q['M_N_result_ref'],prior_closure_index_ref=q['prior_closure_index_ref']))
    assert initial==dict(code=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
    current=ledger.status()
    receipt=save(root/'fixture-receipt.json',dict(store_root=str(store.fixture_output_root),ledger_head=current['sha256'],
        ledger_sequence=current['sequence'],session_revision=store.revision,production_writes=0,runtime_identity=initial['runtime']))
    return dict(status='passed_isolated_original_FIRE_batch_PUBLIC_and_native',PUBLIC_ref=public_ref,native_ref=native_ref,
        fixture_closed_cells=native['newly_closed'],formal_closed_cells=0,production_writes=0,
        fixture_receipt_ref=receipt,scientific_promotion=False)


def main(path):
    from quant_research import runner
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.adapters.central import read_evidence_operation
    from round13_fixture_storage import fixture_output_root
    q = json.loads(path.read_bytes())
    assert q['author'] == '/root' and q['subagents'] == 0 and 1 <= q['max_workers'] <= 3
    root = nas_output(q['output_root'])
    if q['purpose'] == 'engineering_fixture':
        root = fixture_output_root(root)
    else:
        # This candidate has no production permission yet. Do not substitute a
        # partial numeric proof for the actual runner/central/archive admission.
        raise AssertionError('FIRE production batch entry unadopted; complete fixture admission required')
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
                verify_closed_batch='verify_closed_batch')
            assert q['mode'] in functions or q['mode'] in ('runtime_binding_chain','prepare_compute','publish_close')
            if q.get('fixture_receipt_ref'):
                store, ledger, patches = resume_fixture(q['fixture_receipt_ref'])
            else:
                store, ledger, patches = fixture(q['seed_ref'], root)
            namespace = fixture_output_root(q['parameters'].get('fixture_root', root))
            assert root.resolve().is_relative_to(namespace)
            assert store.fixture_output_root.resolve().is_relative_to(namespace)
            q['parameters']['fixture_root'] = str(namespace)
            if q['mode']=='runtime_binding_chain':
                result=run_runtime_binding_chain(root,q,store,ledger,patches)
                if q.get('follow_prepare_compute_template_ref'):
                    batch=read(q['follow_prepare_compute_template_ref'])
                    assert batch['author']=='/root' and batch['purpose']=='engineering_fixture'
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
            request.setdefault('run_id', q['run_id'])
            request.setdefault('started_at', q['started_at'])
            request.setdefault('output_root', str(root/'stage-output'))
            assert nas_output(request['output_root']).resolve().is_relative_to(root.resolve())
            if q['mode'] == 'technical':
                status = ledger.status()
                before = dict(status=status, compact_body_ref=save(root/'before-compact.json', store.body),
                    session_revision=store.revision)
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
                    scope='Frozen 38-source and saved numerical-component preflight; full integration remains pending.',
                    runtime_identity=runtime, changed_runtime_files=sorted(k for k in set(old['runtime'])|set(runtime)
                        if old['runtime'].get(k) != runtime.get(k)), required_evidence_refs=q['required_evidence_refs'],
                    financial_replays=0, production_writes=0))
            elif q['mode'] == 'prepare_contract':
                request.update(Source_version=ledger.status()['state']['active_version'],
                    expected_body_revision=store.revision)
            ctx, request = context(root, q, functions[q['mode']], request)
            initial = dict(code=runner.code_identity(), runtime=runtime_identity(), environment=environment_identity())
            with ExitStack() as stack:
                for module, name, replacement in patches:
                    stack.enter_context(patch.object(module, name, replacement))
                stack.enter_context(read_evidence_operation())
                if q.get('policy_ref'):
                    from quant_research.continuity.batch_policy import authorized_batch
                    stack.enter_context(authorized_batch(q['policy_ref'], q['observation_root'],
                        defer_M_deliveries=q['mode']=='compute_batch', lane='bank_fire_cashflow'))
                result = ctx.callable()(ctx, request)
            assert initial == dict(code=runner.code_identity(), runtime=runtime_identity(), environment=environment_identity())
            current = ledger.status()
            receipt = save(root/'fixture-receipt.json', dict(store_root=str(store.fixture_output_root),
                ledger_head=current['sha256'], ledger_sequence=current['sequence'], session_revision=store.revision,
                production_writes=0, runtime_identity=initial['runtime']))
            result = dict(status='passed_isolated_stage_only', stage=q['mode'],
                stage_result_ref=reference(Path(request['output_root'])/'result.json'),
                fixture_receipt_ref=receipt, production_writes=0, financial_replays=0)
        result['owner_wall_seconds'] = time.perf_counter()-began
        save(root/'result.json', result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    except BaseException:
        save(root/'STOP.json', dict(status='STOP', mode=q['mode'], error=traceback.format_exc(),
            owner_wall_seconds=time.perf_counter()-began, automatic_retry=False,
            production_writes=0, UTC=datetime.now(timezone.utc).isoformat()))
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
