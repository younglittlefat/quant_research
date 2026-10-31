"""Original FIRE batch review/public/native tail, no external process guard.

Financial evaluation and CAS remain the original shared APIs. No production
admission is granted by importing this candidate.
"""
from copy import deepcopy
from contextlib import nullcontext
from pathlib import Path
import json
import time
from quant_research.adapters.storage import write_json
from quant_research.continuity.cell_pipeline import reference
STAGE_VERSION = 1

def _read_dependency(ref,workspace):
    from quant_research.continuity.contracts import verify_ref
    return json.loads(verify_ref(ref,workspace).read_bytes())

def read_json_compat(path):
    return json.loads(Path(path).read_bytes())


def prepare_one(ctx, ledger, status, body, contract, row):
    """Recheck a frozen Pure against the same original registered provider."""
    import pandas as pd
    from quant_research import runner
    from quant_research.adapters.storage import json_value
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import supplement_admission, implementation_constraints
    from quant_research.continuity.campaign_delivery import contract_binding, prepare_base
    from quant_research.continuity.contracts import runtime_identity, environment_identity, verify_ref
    from quant_research.core.experiment import canonical_hash
    read=lambda ref:_read_dependency(ref,ctx.workspace)
    request=read(row['request_ref'])
    mandate=ledger.mandate(status['state'])
    assert request['runtime']==runtime_identity()==status['state']['versions'][status['state']['active_version']]['runtime']
    assert request['environment']==environment_identity() and request['mandate']==mandate
    assert request['candidate_id']==row['candidate_id']
    assert request['historical_admission']==supplement_admission([request['experiment']],body,ctx.workspace)
    assert request['constraints']==implementation_constraints(mandate,body,row['candidate_id'],ctx.workspace,experiment=request['experiment'])
    provider=contract['provider']
    assert provider==mandate['benchmarks'][mandate['target']]
    prepared=prepare(provider,request,ctx.workspace,role='deployed'); adapter=prepared['adapter']
    assert json_value(adapter.account_jobs)==row['account_jobs'] and adapter.target_directions==row['target_directions']
    assert adapter.specs[0].to_dict()==request['experiment'] and adapter.initial_cash==1_000_000
    assert len(prepared['sessions'])==row['sessions'] and adapter.account_window==row['window']
    assert json_value(adapter.sources)==row['sources'] and json_value(adapter.session)==row['session']
    assert json_value(prepared['_dependency_receipt'])==row['original_dependency_receipt']
    targets={}
    for proof in row['directions']:
        role=proof['role']; target,details=adapter.targets(adapter.keys[0],proof['direction'])
        assert json_value(adapter.preflight(target,details))==proof['preflight']
        checked=prepare_check(adapter,target,details,prepared['sessions'],request['constraints'],historical_admission=request['historical_admission'])
        assert json_value(checked)==proof['prepare_check'] and checked['status']=='passed'
        if role=='candidate': details['_implementation_check']=checked
        pd.testing.assert_frame_equal(target,pd.read_parquet(verify_ref(proof['targets_ref'],ctx.workspace)),check_exact=True)
        pd.testing.assert_frame_equal(details['receipt'],pd.read_parquet(verify_ref(proof['receipt_ref'],ctx.workspace)),check_exact=True)
        metadata=json_value({k:v for k,v in details.items() if not isinstance(v,pd.DataFrame)})
        assert metadata==proof['complete_details']['metadata']
        for name,ref in proof['complete_details']['frame_refs'].items():
            pd.testing.assert_frame_equal(details[name],pd.read_parquet(verify_ref(ref,ctx.workspace)),check_exact=True)
        targets[role]=target,details
    native={}
    for role,key,cost,delay,withdrawal in adapter.account_jobs:
        ni=json_value(runner.account_identity(adapter,*targets[key],cost=cost,delay=delay,withdrawal=withdrawal))
        native[role]=dict(account_id=canonical_hash(ni),identity=ni)
    assert native==row['native_full_NI']
    plan=dict(lane=adapter.lane,initial_cash=adapter.initial_cash,account_jobs=adapter.account_jobs,
        delivery_contract=contract_binding(ledger,adapter))
    bases,work,aliases=prepare_base(ledger,adapter,plan,adapter.specs[0],native)
    assert json_value(bases)==row['actual_Base_full_NI'] and json_value(aliases)==row['actual_Base_alias_metadata']
    assert list(work)==row['Base_compute_work_required']
    base_request=dict(lane=mandate['lane'],window=row['window'],execution=mandate['execution'],
        constraints=mandate['constraints'],mandate=mandate,experiment=request['experiment'],
        data_refs=provider.get('reference_refs',[]),runtime=runtime_identity(),environment=environment_identity(),
        account_cache=mandate['account_cache'])
    return dict(adapter=adapter,prepared=prepared,provider=provider,targets=targets,native=native,base=json_value(bases),
        native_request=request,base_request=base_request,historical_admission=request['historical_admission'])


def feasibility(row, contract_ref, source_ref, body):
    count=row['source_only_target_events']['count']
    assert count>0,'Original zero target-difference STOP retained'
    return {row['execution_item_id']:dict(parent_mechanism=_read_dependency(row['request_ref'],Path.cwd())['experiment']['mechanism'],
        history_refs=[contract_ref,source_ref,body['period_plan_ref']],classification='inherited',
        source_status='available',vintage_status='conditional',effective_events=count,
        effective_event_unit=row['source_only_target_events']['unit'],
        coverage=f"Original complete {row['window']['start']}..{row['window']['end']}, {row['sessions']} sessions; all original roles/scenarios and genuine Base.",
        publication_frequency='Formation target differences are not independent releases, fills, activity observations or power blocks.',
        question=_read_dependency(row['request_ref'],Path.cwd())['experiment']['formula'],decision='proceed_historical',
        reason='Frozen admitted native definition and original Source/Pure. Descriptive historical comparison only; original PIT, source, implementation, power, risk, CI/Holm and future-confirmation gates remain.',
        next_step='Original runner and fixed pool; machine all-field N, Root all-summary review and batch signature; original PUBLIC/native closure, no promotion.')}


def prepare_pool(ctx, q):
    """Append up to ten actual cells to the unchanged current FIRE core.

    Unknown execution models are isolated, never substituted or squeezed into
    an existing baseline. This entry does not grant a new-model exception.
    """
    from unittest.mock import patch
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, json_value
    from quant_research.continuity import session,provider_pool
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import verify_ref,runtime_identity
    from quant_research.continuity.cell_spec import nas_output,pinned
    from quant_research.continuity.provider_binding import load_binding
    from quant_research.core.experiment import canonical_hash
    assert q==json.loads(pinned(ctx.stage['request_ref']).read_bytes()) and q['author']=='/root'
    assert q['Root_original_Source_and_Pure_reviewed'] is True
    contract=_read_dependency(q['contract_ref'],ctx.workspace)
    assert 1<=len(contract['rows'])<=10
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ctx.workspace,store=CentralStore())
    status=ledger.status(); body,_,revision=session.load_session(ledger,state=status['state'],materialize_accounts=False)
    assert contract['body_revision']==revision and contract['Source_version']==status['state']['active_version']
    assert ledger._preflight(status['state'])['status']=='passed'
    old_ref=body['provider_execution_ref']; binding,pool,old_jobs=load_binding(old_ref,ctx.workspace,lane=body['lane'])
    assert pool.core['runtime']==runtime_identity() and pool.core['max_workers']<=5
    output=nas_output(q['output_root']); assert not output.exists(); output.mkdir(parents=True)
    write_json(output/'Source-Pure-inheritance.json',dict(author='/root',status='passed',contract_ref=q['contract_ref'],
        original_registered_provider=contract['provider'],Root_literal_judgment=q['Root_source_judgment'],
        new_Source_values=0,financial_calls=0,scientific_promotion=False))
    source_ref=reference(output/'Source-Pure-inheritance.json')
    profile=deepcopy(pool.envelope); inventory=deepcopy(old_jobs); cells=[]; failures=list(contract['failures'])
    def deny(*a,**k): raise AssertionError('FIRE prepare_pool cannot execute accounts')
    with patch.object(runner,'execute_account',deny),patch.object(runner,'run_campaign',deny),Snapshot.reuse_scope():
        for row in contract['rows']:
            try:
                prepared=prepare_one(ctx,ledger,status,body,contract,row)
                card=feasibility(row,q['contract_ref'],source_ref,body)
                plan,cid=ctx.module('original_M').preview_campaign_plan(ledger,prepared,card)
                assert cid not in inventory['comparisons'],'already frozen comparison must resume, not append'
                write_json(output/(row['item']+'-plan.json'),plan)
                write_json(output/(row['item']+'-feasibility.json'),card)
                entry=dict(model_key=None,jobs={},job_models={}); seen=set()
                groups=[]
                for target,direction in prepared['adapter'].target_directions.items():
                    jobs=[job for job in prepared['adapter'].account_jobs if job[1]==target]
                    scenarios=[]
                    for role,_,cost,delay,withdrawal in jobs:
                        ni=prepared['native'][role]; aid=ni['account_id']
                        if aid in seen: continue
                        seen.add(aid)
                        scenarios.append(dict(name=role,cost=cost,delay=delay,withdrawal=withdrawal,expected_identity=ni['identity']))
                    if not scenarios: continue
                    actual={**prepared['prepared'],'targets':prepared['targets'][target][0],'details':prepared['targets'][target][1]}
                    groups.append((target,dict(key=prepared['adapter'].keys[0],direction=direction),
                        scenarios,actual,deepcopy(prepared['native_request']),'native'))
                separate=[]
                native_ids={r['account_id'] for r in prepared['native'].values()}
                for role,ni in prepared['base'].items():
                    if ni['account_id'] in native_ids: continue
                    assert ni['account_id'] not in seen; seen.add(ni['account_id'])
                    identity=ni['identity']; separate.append(dict(name=role.replace(':','_'),cost=identity['cost'],
                        delay=identity['delay'],withdrawal=identity['withdrawal'],expected_identity=identity))
                if separate:
                    from quant_research.continuity.execution import prepare
                    actual=prepare(contract['provider'],prepared['base_request'],ctx.workspace)
                    groups.append(('true_Base',None,separate,actual,deepcopy(prepared['base_request']),'continuity'))
                expected={r['account_id'] for r in [*prepared['native'].values(),*prepared['base'].values()]}
                assert seen==expected
                for target,selection,scenarios,actual,request,mode in groups:
                    if q.get('fixture_account_cache'):
                        assert ctx.spec['purpose']=='engineering_fixture'
                        cache=nas_output(q['fixture_account_cache'])
                        assert cache.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
                        request['account_cache']=str(cache); request['mandate']['account_cache']=str(cache)
                    job=dict(schema='provider_pool_job_v1',job_id='FIRE_'+row['candidate_id'][:16]+'_'+row['cohort']+'_'+target,
                        cell_id=row['candidate_id']+':'+row['cohort']+':'+target,model_key='pending',lane=body['lane'],
                        provider=contract['provider'],provider_sha256=canonical_hash(contract['provider']),request=request,
                        selection=selection,scenarios=scenarios,computation_mode=mode)
                    mechanics=json_value(provider_pool.derive_execution_contract(actual,job,['execution_rules']))
                    matches=[key for key,value in pool.core['approved_models'].items() if value==dict(lane=body['lane'],execution_contract=mechanics)]
                    assert len(matches)==1,('separate_original_execution_model_admission_required',row['item'],target)
                    model=matches[0]; job['model_key']=model
                    job['financial_contract_sha256']=canonical_hash(provider_pool._contract(job))
                    graph={}
                    for path,sha in provider_pool._nested_refs(provider_pool._contract(job)):
                        actual_path=verify_ref(dict(path=path,sha256=sha),ctx.workspace)
                        graph[(path,sha)]=dict(path=path,sha256=sha,bytes=actual_path.stat().st_size)
                    job['input_refs']=list(graph.values())
                    auth=profile['authorizations'][model]
                    for key in auth:
                        if job[key] not in auth[key]: auth[key].append(job[key])
                    provider_pool._validate_job(job,pool.core,auth,rehash_inputs=False)
                    path=output/(job['job_id']+'.json'); assert not path.exists(); write_json(path,job)
                    entry['jobs'][target]=reference(path); entry['job_models'][target]=model
                    if target=='candidate': entry['model_key']=model
                assert entry['model_key']==binding['closure_group']['model_key']
                inventory['comparisons'][cid]=entry
                cells.append(dict(item=row['item'],execution_item_id=row['execution_item_id'],candidate_id=row['candidate_id'],comparison_id=cid,cohort=row['cohort'],
                    window=row['window'],plan_ref=reference(output/(row['item']+'-plan.json')),
                    feasibility_ref=reference(output/(row['item']+'-feasibility.json')),native=prepared['native'],
                    true_Base=prepared['base'],pool_inventory=entry,contract_row=row))
            except Exception:
                import traceback
                failure=dict(item=row['item'],stage='FIRE_pool_prepare',error=traceback.format_exc(),financial_calls=0,automatic_retry=False)
                write_json(output/(row['item']+'-STOP.json'),failure)
                failures.append(dict(item=row['item'],failure_ref=reference(output/(row['item']+'-STOP.json'))))
    assert ledger.status()==status and session.load_session(ledger,state=status['state'],materialize_accounts=False)[0]==body
    assert cells,'all prepared cells remain STOP; retain original model admission gate'
    write_json(output/'profile.json',profile); write_json(output/'jobs.json',inventory)
    next_binding={**deepcopy(binding),'profile_ref':reference(output/'profile.json'),'jobs_ref':reference(output/'jobs.json')}
    write_json(output/'binding.json',next_binding)
    with session.session_scope(ledger):
        session.prepare_session(ledger,run_id=body['run_id'],resume=True,provider_execution_ref=reference(output/'binding.json'))
    current,_,_=session.load_session(ledger,materialize_accounts=False)
    assert current['provider_execution_ref']==reference(output/'binding.json') and ledger.status()==status
    result=dict(schema='native_FIRE_batch_preparation_v1',status='passed',author='/root',cells=cells,failures=failures,
        cohort=contract['rows'][0]['cohort'],window=contract['rows'][0]['window'],contract_ref=q['contract_ref'],
        binding_ref=reference(output/'binding.json'),previous_binding_ref=old_ref,financial_calls=0,Source_changes=0,
        original_execution_models_unchanged=True,original_gate_root=profile['gate_root'])
    write_json(output/'result.json',result)
    return result


def compute_batch(ctx,q):
    # The resource controller is an explicit, pinned stage dependency.  It
    # limits dispatch only and never terminates a running financial worker.
    with ctx.function('resource_control')(ctx, q) as resource:
        return _compute_batch(ctx, q, resource)


def _compute_batch(ctx,q,resource):
    """One batch owner: original M for all cells, one M readback, then N.

    The M-tree archive is the original N readback correctness prerequisite; the
    later single PUBLIC archive covers its proof and N/review documents. Never
    replace this prerequisite with a path alias or unverified cache.
    """
    import os
    import traceback
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_spec import nas_output,pinned
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.delivery import inspect_comparison
    from quant_research.continuity.provider_binding import require_binding
    from quant_research.continuity.contracts import verify_ref
    assert q==json.loads(pinned(ctx.stage['request_ref']).read_bytes()) and q['author']=='/root'
    assert q['Root_batch_financial_authorized'] and q['max_workers']<=5
    frozen=_read_dependency(q['preparation_ref'],ctx.workspace)
    contract=_read_dependency(frozen['contract_ref'],ctx.workspace)
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ctx.workspace,store=CentralStore())
    status=ledger.status(); assert ledger._preflight(status['state'])['status']=='passed'
    body,_,_=session.load_session(ledger,state=status['state'],materialize_accounts=False)
    assert body['provider_execution_ref']==frozen['binding_ref']
    require_binding(body,ledger.mandate(status['state']),ctx.workspace,dispatch=True)
    output=nas_output(q['output_root']); assert not output.exists(); output.mkdir(parents=True)
    if q.get('fixture_account_cache'):
        seed_fixture_cache(ctx,q,frozen,output/'cache-seed.json')
    mroot=output/'M'; mroot.mkdir()
    records=[]; completed=[]; failures=list(frozen['failures']); began=time.perf_counter()
    if 'cached_M' in ctx.dependencies:
        # One shared guard for the frozen batch; the original fresh-M path
        # retains its own per-cell guards. A stale shared receipt stops here.
        session.require_session(ledger,status['state'],batch=True)
    for cell in frozen['cells']:
        folder=output/'items'/cell['item']; folder.mkdir(parents=True)
        try:
            with session.session_scope(ledger),Snapshot.reuse_scope():
                status=ledger.status(); body,_,_=session.load_session(ledger,state=status['state'],materialize_accounts=False)
                shared=q.get('fixture_account_cache',ctx.parameters['account_cache'])
                campaign=mroot/cell['item']/'campaign'
                prepared=None
                cached=('cached_M' in ctx.dependencies and len(cell['native']) in (16,21)
                        and ctx.module('cached_M').cache_complete(cell,shared))
                if cached:
                    tick=time.perf_counter()
                    def register_plan(ref):
                        session.register_campaign(ledger,plan_ref={key:ref[key] for key in ('path','sha256')})
                    def register_comparison(plan_ref,workload_ref,account_root):
                        return session.register_campaign_comparison(ledger,
                            plan_ref={key:plan_ref[key] for key in ('path','sha256')},
                            workload_ref={key:workload_ref[key] for key in ('path','sha256')},
                            account_root=account_root)
                    cached_result,_=ctx.function('cached_M')(cell,shared,campaign,
                        workspace=ctx.workspace,summary_context=ctx,
                        summarize_saved=ctx.function('saved_summary'),
                        register_plan=register_plan,register_comparison=register_comparison)
                    session.record_delivery(ledger,item_id=cell['comparison_id'],comparison_id=cell['comparison_id'],
                        classification='inherited',status='completed',result_ref=session.reference(cached_result))
                    elapsed=time.perf_counter()-tick
                else:
                    prepared=prepare_one(ctx,ledger,status,body,contract,cell['contract_row'])
                    assert prepared['native']==cell['native'] and prepared['base']==cell['true_Base']
                    session.require_session(ledger,status['state'],batch=True)
                    tick=time.perf_counter()
                    with (ctx.function('profile')(ctx, 'M', folder) if 'profile' in ctx.dependencies else nullcontext()):
                        runner.run_campaign(prepared['adapter'],campaign,
                            feasibility=_read_dependency(cell['feasibility_ref'],ctx.workspace),
                            account_cache=q.get('fixture_account_cache',ctx.parameters['account_cache']))
                    elapsed=time.perf_counter()-tick
            result_path=campaign/'bank_fire_cashflow/items'/cell['execution_item_id']/'result.json'
            result=read_json_compat(result_path)
            assert result['status']=='completed' and result['delivery_comparison_id']==cell['comparison_id']
            actual={role:{key:row[key] for key in ('account_id','identity')} for role,row in {**result['accounts'],**result['base_accounts']}.items()}
            assert actual=={**cell['native'],**cell['true_Base']}
            write_json(folder/'M-clock.json',dict(wall_seconds=elapsed,financial_replay_successes_never_repeated=True))
            completed.append((cell,folder,result_path))
            del prepared
        except Exception as error:
            resource.observe_error(error, stage='M')
            failure=dict(status='blocked',item=cell['item'],delivery_comparison_id=cell['comparison_id'],stage='M',error=traceback.format_exc(),
                automatic_retry=False,successful_accounts_preserved=True)
            write_json(folder/'M-STOP.json',failure)
            failures.append(dict(item=cell['item'],failure_ref=reference(folder/'M-STOP.json')))
        write_json(output/'progress.json',dict(stage='M',completed=len(completed),failures=failures,formal_PUBLIC=0,
            wall_seconds=time.perf_counter()-began))
    if 'M_archive' in ctx.dependencies:
        readback=ctx.function('M_archive')(ledger.store,mroot,output)
    else:
        tick=time.perf_counter()
        archive=ledger.store.freeze_tree(mroot)
        write_json(output/'M-tree-archive.json',archive)
        readback=output/'M-readback'; ledger.store.restore_tree(archive['sha256'],readback)
        manifest=read_json_compat(ledger.store.resolve(archive['sha256']))
        from quant_research.adapters.storage import file_hash
        assert all(file_hash(readback/name)==value['sha256'] for name,value in manifest['files'].items())
        write_json(output/'M-readback-clock.json',dict(wall_seconds=time.perf_counter()-tick,files=len(manifest['files']),
            correctness_prerequisite='Original ten-table N requires an independently archived/read-back M tree.',archive_ref=reference(output/'M-tree-archive.json')))

    return _finish_numbers(ctx,q,resource,ledger,body,contract,frozen,output,completed,failures,began,readback)


def _finish_numbers(ctx,q,resource,ledger,body,contract,frozen,output,completed,failures,began,readback):
    # Shared unchanged N/PUBLIC preparation tail for fresh and saved M.
    import traceback
    from quant_research import runner
    from quant_research.continuity import session
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity.delivery import inspect_comparison
    if (output/'M-content-manifest.json').exists():
        ctx.parameters['M_content_manifest_ref']=reference(output/'M-content-manifest.json')
    records=[]
    n_began=time.perf_counter()
    n_parallel=ctx.parameters.get('N_parallel_workers',1)
    assert type(n_parallel) is int and 1<=n_parallel<=2
    jobs,slots,n_errors,resource_seen={},{},{},{}
    if n_parallel>1:
        from quant_research.continuity.contracts import runtime_identity,environment_identity
        attestation=dict(financial=runner.code_identity(),runtime=runtime_identity(),environment=environment_identity())
        for cell,folder,result_path in completed:
            try:
                inputs=_numeric_inputs(ctx,contract,cell,read_json_compat(result_path),
                    str(result_path.parents[3]/'_accounts'),readback,
                    _read_dependency(body['period_plan_ref'],ctx.workspace))
                write_json(folder/'N-worker-inputs.json',inputs)
                request=dict(author='/root',financial_replays=0,
                    frozen_numeric_inputs_ref=reference(folder/'N-worker-inputs.json'),
                    output_root=str(folder/'N-numbers'))
                write_json(folder/'N-worker-request.json',request)
                module=ctx.module('numbers')
                stage=dict(module_ref=ctx.ref('numbers'),request_ref=reference(folder/'N-worker-request.json'),
                    function_ref=dict(module=module.__name__,function='read_saved_numbers',stage_version=module.STAGE_VERSION))
                nested=deepcopy(ctx.spec)
                nested_cell=dict(cell_id=cell['item'],lane='bank_fire_cashflow',stages=[stage])
                slots[cell['item']]=len(jobs)
                jobs[len(jobs)]=dict(spec=nested,cell=nested_cell,stage=stage,request=request,attestation=attestation)
            except Exception as error:
                n_errors[cell['item']]=error
        numeric_results={}
        n_resource=ctx.module('numbers_pool').phase_resource(ctx,resource,output)
        numeric_iter=iter(ctx.function('numbers_pool')(
            list(jobs.values()),max_workers=n_parallel,resource=n_resource))
        def parallel_result(item,original_inputs,original_request):
            if item in n_errors:
                raise n_errors[item]
            slot=slots[item]
            frozen=json.loads(Path(jobs[slot]['request']['frozen_numeric_inputs_ref']['path']).read_bytes())
            typed=lambda value:json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False)
            assert typed(frozen)==typed(original_inputs)
            assert jobs[slot]['request']['output_root']==original_request['output_root']
            while slot not in numeric_results:
                index,value,error=next(numeric_iter)
                if error is not None:
                    n_resource.observe_error(error,stage='N_numeric')
                    resource.target=min(resource.target,n_resource.target)
                    resource_seen[id(error)]=error
                numeric_results[index]=(value,error)
            value,error=numeric_results.pop(slot)
            if error is not None:
                raise error
            return value

    for cell,folder,result_path in completed:
        try:
            tick=time.perf_counter(); state=ledger.status()['state']
            with session.readonly_session_reads():
                body,_,_=session.load_session(ledger,state=state,materialize_accounts=False)
                compact=next(row for row in body['comparisons'] if row['comparison_id']==cell['comparison_id'])
                selected=session.materialize_session_body({**body,'comparisons':[compact]},ctx.workspace)
                spec=selected['comparisons'][0]
                assert spec['accounts']=={**cell['native'],**cell['true_Base']} and len(spec['required_tables'])==10
                proposed=pending_read_input(selected,spec,observation_root=q['compute_observation_root'],policy_ref=q['policy_ref'],workspace=ctx.workspace)
                observed,eligible,evidence=inspect_comparison(spec,proposed,state,ctx.workspace)
            assert eligible and observed['complete'] and not observed['errors']
            write_json(folder/'comparison-spec.json',spec); write_json(folder/'observed.json',observed)
            inputs=_numeric_inputs(ctx,contract,cell,read_json_compat(result_path),
                spec['account_root'],readback,_read_dependency(body['period_plan_ref'],ctx.workspace))
            accounts=inputs['accounts']
            write_json(folder/'N-inputs.json',inputs)
            request=dict(author='/root',financial_replays=0,frozen_numeric_inputs_ref=reference(folder/'N-inputs.json'),output_root=str(folder/'N-numbers'))
            write_json(folder/'N-request.json',request)
            entry=ctx.ref('numbers'); module=ctx.module('numbers')
            stage=dict(module_ref=entry,request_ref=reference(folder/'N-request.json'),function_ref=dict(
                module=module.__name__,function='read_saved_numbers',stage_version=module.STAGE_VERSION))
            nested=deepcopy(ctx.spec); nested_cell=dict(cell_id=cell['item'],lane='bank_fire_cashflow',stages=[stage])
            nested_ctx=StageContext(nested,nested_cell,stage)
            if n_parallel>1:
                value=parallel_result(cell['item'],inputs,request)
                numbers=value['numbers']
                write_json(folder/'N-numeric-worker-clock.json',dict(
                    wall_seconds=value['numeric_wall_seconds'],
                    scope='Original numeric function elapsed in its independent process; may overlap other cells.'))
            else:
                numbers=nested_ctx.callable()(nested_ctx,request)
            summaries=_read_dependency(numbers['output_refs']['account-numbers.json'],ctx.workspace)
            assert set(summaries)==set(accounts)
            summary=dict(item=cell['item'],cohort=cell['cohort'],candidate_id=cell['candidate_id'],comparison_id=cell['comparison_id'],
                complete=True,eligible=True,errors=[],comparison_spec_ref=reference(folder/'comparison-spec.json'),
                observed_ref=reference(folder/'observed.json'),result_ref=reference(result_path),full_role_NI=spec['accounts'],
                logical_roles=len(accounts),pairs=len(spec['pairs']),distinct_accounts=len({r['account_id'] for r in accounts.values()}))
            write_json(folder/'summary.json',summary)
            refs=[]
            for account in {r['account_id']:r for r in accounts.values()}.values():
                path=Path(spec['account_root'])/'accounts'/account['account_id']/'manifest.json'
                refs.append(reference(path)); man=read_json_compat(path)
                refs.extend(reference(path.parent/t['file']) for t in man['tables'].values())
            n=dict(status='passed_saved_original_ten_books_pending_economic_review',item=cell['item'],cohort=cell['cohort'],
                candidate_id=cell['candidate_id'],comparison_id=cell['comparison_id'],ten_table_original_refs=refs,
                numeric_result=numbers,numeric_payload_refs=numbers['output_refs'],all_pairs=observed['comparisons'],
                all_role_summaries=observed['account_summary']['roles'],full_original_period_analysis_ref=reference(folder/'observed.json'),
                financial_calls=0,independent_reviewer=False,scientific_promotion=False)
            write_json(folder/'N.json',n); write_json(folder/'N-clock.json',dict(wall_seconds=time.perf_counter()-tick,clock='N_machine'))
            records.append(dict(item=cell['item'],cohort=cell['cohort'],comparison_id=cell['comparison_id'],
                summary_ref=reference(folder/'summary.json'),N_ref=reference(folder/'N.json'),qualification_ref=reference(result_path),
                numeric_payload_refs=numbers['output_refs'],status='awaiting_Root_batch_economic_review'))
        except Exception as error:
            if id(error) not in resource_seen:
                resource.observe_error(error, stage='N')
            if n_parallel>1:
                n_resource.target=min(n_resource.target,resource.target)
            failure=dict(status='blocked',item=cell['item'],delivery_comparison_id=cell['comparison_id'],stage='N',error=traceback.format_exc(),
                automatic_retry=False,successful_accounts_preserved=True)
            write_json(folder/'N-STOP.json',failure)
            failures.append(dict(item=cell['item'],failure_ref=reference(folder/'N-STOP.json')))
        write_json(output/'progress.json',dict(stage='N',records=records,failures=failures,formal_PUBLIC=0,wall_seconds=time.perf_counter()-began))
    if n_parallel>1:
        # Exhaust the generator to close the pool; never terminate running jobs.
        for index,value,error in numeric_iter:
            if error is not None and id(error) not in resource_seen:
                n_resource.observe_error(error,stage='N_numeric_unaccepted')
                resource.target=min(resource.target,n_resource.target)
        write_json(output/'N-batch-clock.json',dict(wall_seconds=time.perf_counter()-n_began,
            N_parallel_workers=n_parallel,scope='All numeric input freezing, original parent checks, child compute, output assembly and pool shutdown. Per-cell original parent clocks and extra child clocks overlap differently; use this full span.'))
    result=dict(schema='native_FIRE_batch_M_N_v1',status='awaiting_Root_review',records=records,failures=failures,
        preparation_ref=q['preparation_ref'],formal_PUBLIC=0,closed_cells=0,wall_seconds=time.perf_counter()-began,
        original_M_archive_prerequisite_ref=reference(output/'M-tree-archive.json'))
    write_json(output/'result.json',result)
    return result


def resume_saved_batch(ctx,q):
    """Resume original registered paths; never dispatch or replay an account."""
    import traceback
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import file_hash,json_value
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_spec import nas_output,pinned
    from quant_research.continuity.campaign_delivery import final_result
    from quant_research.continuity.provider_binding import require_binding
    assert q==json.loads(pinned(ctx.stage['request_ref']).read_bytes()) and q['author']=='/root'
    assert q['financial_calls_authorized'] is False and q['automatic_retry'] is False
    read=lambda ref:_read_dependency(ref,ctx.workspace)
    frozen=read(q['preparation_ref']); contract=read(frozen['contract_ref'])
    ledger=MySQLResearchLedger('bank_fire_cashflow',workspace=ctx.workspace,store=CentralStore())
    state=ledger.status()['state']; assert ledger._preflight(state)['status']=='passed'
    body,_,_=session.load_session(ledger,state=state,materialize_accounts=False)
    assert body['provider_execution_ref']==frozen['binding_ref']
    require_binding(body,ledger.mandate(state),ctx.workspace,dispatch=False)
    output=nas_output(q['output_root']); assert not output.exists(); output.mkdir(parents=True)
    mroot=nas_output(q['original_M_root']); assert mroot.is_dir()
    if ctx.spec['purpose']=='engineering_fixture':
        fixture=nas_output(ctx.parameters['fixture_root']).resolve()
        assert mroot.resolve().is_relative_to(fixture) and output.resolve().is_relative_to(fixture)
    else:
        assert ctx.spec['purpose']=='production'
    saved=ctx.module('saved_summary')
    completed=[]; failures=list(frozen['failures']); proofs=[]; began=time.perf_counter()
    with ctx.function('resource_control')(ctx,q) as resource:
        for cell in frozen['cells']:
            folder=output/'items'/cell['item']; folder.mkdir(parents=True)
            try:
                compact=next(row for row in body['comparisons'] if row['comparison_id']==cell['comparison_id'])
                selected=session.materialize_session_body({**body,'comparisons':[compact]},ctx.workspace)
                spec=selected['comparisons'][0]
                expected=mroot/cell['item']/'campaign/bank_fire_cashflow/items'/cell['execution_item_id']/'result.json'
                assert Path(spec['result_path']).resolve()==expected.resolve()
                assert Path(spec['account_root']).resolve()==(expected.parents[3]/'_accounts').resolve()
                if ('cached_M' in ctx.dependencies and (expected.parent/'cached-M-reuse.json').is_file()):
                    inputs=ctx.module('cached_M').saved_cached_inputs(ctx,cell,spec)
                else:
                    inputs=saved.saved_inputs(ctx,cell,spec)
                before=reference(expected) if expected.exists() else None
                tick=time.perf_counter()
                if before:
                    result=read(before)
                    # Existing successful summary stays byte-for-byte intact.
                    final_result(spec,ctx.workspace,result=result)
                    assert {**result['accounts'],**result['base_accounts']}=={**inputs['refs'],**inputs['base_refs']}
                else:
                    # This is a newly finished summary, not a replacement of
                    # an old producer clock. Full owner wall time is separate.
                    result=saved.summarize_saved(ctx,**inputs,producer_elapsed_seconds=0.0)
                    result['elapsed_seconds']=time.perf_counter()-tick
                    result=json_value(result)
                    final_result(spec,ctx.workspace,result=result)
                    with expected.open('x',encoding='utf8') as handle:
                        json.dump(result,handle,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
                        handle.write('\n')
                assert {role:{k:value[k] for k in ('account_id','identity')} for role,value in
                    {**result['accounts'],**result['base_accounts']}.items()}==spec['accounts']
                # Original authorized-batch API appends only an absent proposal;
                # already deferred deliveries are checked without rewriting.
                from quant_research.continuity.batch_policy import load_M_delivery_proposals
                proposals=load_M_delivery_proposals(q['compute_observation_root'],lane=body['lane'],policy_ref=q['policy_ref'])
                existing=[row for row in proposals if row.get('comparison_id')==spec['comparison_id']]
                if existing:
                    assert len(existing)==1
                    prior=existing[0]['result_ref']; current=reference(expected)
                    assert Path(prior['path']).resolve()==expected.resolve() and prior['sha256']==current['sha256']
                    assert 'bytes' not in prior or prior['bytes']==current['bytes']
                else:
                    plan=read(spec['plan_ref'])
                    with session.session_scope(ledger):
                        session.record_delivery(ledger,item_id=spec['comparison_id'],comparison_id=spec['comparison_id'],
                            classification=plan.get('feasibility',{}).get(cell['execution_item_id'],{}).get('classification','unknown'),
                            status='completed',result_ref=session.reference(expected))
                assert before is None or reference(expected)==before
                proof=dict(item=cell['item'],status='passed',existing_summary_ref=before,result_ref=reference(expected),
                    financial_calls=0,successful_accounts_recomputed=0,
                    producer_clock_scope='Original preserved' if before else 'Only recovered summary computation; original M outer clock incomplete')
                write_json(folder/'saved-M-proof.json',proof); proofs.append(proof)
                completed.append((cell,folder,expected))
            except Exception as error:
                resource.observe_error(error,stage='saved_M_tail')
                failure=dict(status='blocked',item=cell['item'],delivery_comparison_id=cell['comparison_id'],
                    stage='saved_M_tail',error=traceback.format_exc(),automatic_retry=False,successful_accounts_preserved=True)
                write_json(folder/'M-STOP.json',failure)
                failures.append(dict(item=cell['item'],failure_ref=reference(folder/'M-STOP.json')))
            write_json(output/'progress.json',dict(stage='saved_M_tail',completed=len(completed),failures=failures,formal_PUBLIC=0))
        write_json(output/'saved-M-proofs.json',proofs)
        if 'M_archive' in ctx.dependencies:
            readback=ctx.function('M_archive')(ledger.store,mroot,output)
        else:
            tick=time.perf_counter(); archive=ledger.store.freeze_tree(mroot)
            write_json(output/'M-tree-archive.json',archive)
            readback=output/'M-readback'; ledger.store.restore_tree(archive['sha256'],readback)
            manifest=read_json_compat(ledger.store.resolve(archive['sha256']))
            assert all(file_hash(readback/name)==value['sha256'] for name,value in manifest['files'].items())
            write_json(output/'M-readback-clock.json',dict(wall_seconds=time.perf_counter()-tick,files=len(manifest['files']),
                archive_ref=reference(output/'M-tree-archive.json')))
        return _finish_numbers(ctx,q,resource,ledger,body,contract,frozen,output,completed,failures,began,readback)


def seed_fixture_cache(ctx,q,preparation,proof_path):
    """Reuse valid full NI cache first; original Base technical association only.

    The latter preserves all ten tables exactly and changes computation_files
    only, under the unchanged saved FIRE Base association procedure. Its new
    manifest is engineering evidence until the full chain is admitted.
    """
    import pandas as pd
    from quant_research.adapters.storage import RunStore
    from quant_research.continuity.cell_spec import nas_output
    assert ctx.spec['purpose']=='engineering_fixture'
    target=nas_output(q['fixture_account_cache'])
    assert target.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
    destination=RunStore(target); original=RunStore(ctx.parameters['account_cache'])
    legacy_root=None; legacy_accounts={}
    if q.get('saved_Base_M_ref'):
        money=_read_dependency(q['saved_Base_M_ref'],ctx.workspace)
        campaign=_read_dependency(money['campaign_result_ref'],ctx.workspace)
        legacy_root=RunStore(Path(q['saved_Base_M_ref']['path']).parent/'campaign/_accounts')
        legacy_accounts=campaign['base_accounts']
    expected={row['account_id']:row for cell in preparation['cells']
        for row in [*cell['native'].values(),*cell['true_Base'].values()]}
    records=[]
    for aid,row in expected.items():
        ni=row['identity']
        if (original.root/'accounts'/aid/'manifest.json').exists():
            tables,manifest=original.load_account(aid,ni,required=True)
            assert manifest['audit']['status']=='passed' and len(tables)==10
            destination.copy_account_from(original,aid,ni)
            records.append(dict(account_id=aid,source='registered_exact_NI_cache',source_account_id=aid))
            continue
        if 'provider' not in ni['computation_files']:
            continue
        matches=[old for old in legacy_accounts.values() if
            {k:v for k,v in old['identity'].items() if k!='computation_files'} ==
            {k:v for k,v in ni.items() if k!='computation_files'}]
        if not matches: continue
        assert len({old['account_id'] for old in matches})==1
        old=matches[0]
        assert old['identity']['computation_files']['provider']==ni['computation_files']['provider']
        financial=_read_dependency(q['financial_source_check_ref'],ctx.workspace)
        assert len(financial['files'])==38
        for source in financial['files']:
            assert reference(source['path'])['sha256']==source['baseline_sha256']
        tables,manifest=legacy_root.load_account(old['account_id'],old['identity'],required=True)
        assert len(tables)==10 and manifest['audit']['status']=='passed'
        destination.save_account(aid,tables,ni,manifest['audit'])
        copied,_=destination.load_account(aid,ni,required=True)
        for name in tables: pd.testing.assert_frame_equal(copied[name],tables[name],check_exact=True)
        records.append(dict(account_id=aid,source='original_Base_runtime_only_association',
            source_account_id=old['account_id'],all_ten_tables_typed_exact=True,
            non_computation_identity_exact=True,financial_replays=0))
    write_json(proof_path,dict(status='passed',expected_distinct_NI=len(expected),seeded=len(records),records=records,
        genuinely_missing_NI=len(expected)-len(records),production_writes=0,financial_replays=0))

def pending_read_input(body, spec, *, observation_root, policy_ref, workspace):
    from quant_research.continuity.batch_policy import current_policy_ref, completed_M_delivery_proposal
    from quant_research.continuity.campaign_delivery import final_result
    assert current_policy_ref() == policy_ref and policy_ref is not None
    row = completed_M_delivery_proposal(observation_root, lane=body['lane'], policy_ref=policy_ref, comparison_id=spec['comparison_id'])
    assert row['item_id'] == spec['comparison_id'] and row['status'] == 'completed'
    assert not row.get('economic_review_ref')
    final_result(spec, workspace, result=_read_dependency(row['result_ref'], workspace))
    assert Path(row['result_ref']['path']).resolve() == Path(spec['result_path']).resolve()
    accepted = [r for r in body['deliveries'] if r['item_id'] == row['item_id']]
    assert not accepted or accepted == [row]
    result = body if accepted else {**body, 'deliveries': [*body['deliveries'], row]}
    return result

def verify_closed_batch(ctx, q):
    """Run original downstream/native gates on this batch, never the whole history."""
    from quant_research.adapters.central import CentralStore
    from quant_research.continuity import session, period_coverage
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.delivery import inspect_comparison, verify_review
    assert q == read_json_compat(ctx.stage['request_ref']['path']) and q['author'] == '/root'
    read = lambda ref: _read_dependency(ref, ctx.workspace)
    public = read(q['PUBLIC_ref'])
    assert public['status'] == 'passed' and public['scientific_promotion'] is False
    assert read(public['archive_ref'])['status'] == 'passed'
    accepted = read(public['accepted_deliveries_ref'])['rows']
    computed = read(q['M_N_result_ref'])
    records = {row['comparison_id']: row for row in computed['records']}
    assert set(records) == {row['comparison_id'] for row in public['bindings']}
    prior = read(q['prior_closure_index_ref'])
    old_rows = [*prior.get('historical_native_closures', []), *prior.get('new_native_closures', [])]
    old_keys = {row['cell_key'] for row in old_rows}
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    root = nas_output(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    began = time.perf_counter()
    state = ledger.status()['state']
    assert ledger._preflight(state)['status'] == 'passed'
    (proofs, observations, specs, ids) = ([], [], [], [])
    with session.readonly_session_reads():
        (body, _, revision) = session.load_session(ledger, state=state, materialize_accounts=False)
        assert all((row in body['deliveries'] for row in accepted))
        loaded = period_coverage.load_plan(body['period_plan_ref'], ctx.workspace, lane=body['lane'], started_at=body['started_at'])
        calendars = period_coverage.cohorts(loaded[0])
        (aliases, _) = period_coverage.definition_bindings(body, loaded[0], ctx.workspace)
        all_specs = {spec['comparison_id']: spec for spec in body['comparisons']}
        for bound in public['bindings']:
            record = records[bound['comparison_id']]
            selected = session.materialize_session_body({**body, 'comparisons': [all_specs[bound['comparison_id']]]}, ctx.workspace)
            spec = selected['comparisons'][0]
            (observed, eligible, _) = inspect_comparison(spec, selected, state, ctx.workspace, loaded_period_plan=loaded)
            assert eligible and observed['complete'] and (not observed['errors'])
            verify_review(bound['review_ref'], spec, observed, ctx.workspace)
            (numeric, summary) = (read(record['N_ref']), read(record['summary_ref']))
            assert summary['full_role_NI'] == spec['accounts']
            assert numeric['all_pairs'] == observed['comparisons']
            assert numeric['all_role_summaries'] == observed['account_summary']['roles']
            original = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
            cohort = record['cohort']
            (signature, _) = period_coverage._period_execution_signature(body, spec, calendars[cohort], ctx.workspace)
            checked = []
            for old in old_rows:
                if not old['cell_key'].startswith(original + '/'):
                    continue
                previous = session.materialize_session_body({**body, 'comparisons': [all_specs[old['comparison_id']]]}, ctx.workspace)['comparisons'][0]
                (saved_signature, _) = period_coverage._period_execution_signature(body, previous, calendars[old['cohort']], ctx.workspace)
                assert signature == saved_signature, ('cross_cohort_execution_signature', record['item'], old['cohort'])
                checked.append(old['comparison_id'])
            path = root / (record['item'] + '-observed.json')
            write_json(path, observed)
            key = original + '/' + cohort
            proofs.append(dict(item=record['item'], cell_key=key, cohort=cohort, comparison_id=spec['comparison_id'], observed_ref=reference(path), review_ref=bound['review_ref'], N_ref=record['N_ref'], normal_sample=False, execution_signature=signature, prior_closed_comparisons_checked=checked, already_in_prior_index=key in old_keys))
            specs.append(spec)
            ids.append(original)
            observations.append(dict(comparison_id=spec['comparison_id'], candidate_id=spec['candidate_id'], comparable=True, economic_review=True, cohorts=observed['cohorts'], errors=[], period_accounts={role: dict(opening_cash_start=values['opening_cash_start'], calendar_sha256=values['periods']['continuous']['calendar_sha256']) for (role, values) in observed['period_analysis'].items()}))
        (coverage, _) = period_coverage._progress(body, specs, observations, ctx.workspace, loaded_plan=loaded, selected_ids=list(dict.fromkeys(ids)))
        assert not coverage['errors'] and coverage['completed'] == len(proofs)
    write_json(root / 'original-selected-period-progress.json', coverage)
    result = dict(status='passed_original_batch_native_closure_checks', cells=proofs, newly_closed=sum((not row['already_in_prior_index'] for row in proofs)), prior_closure_index_ref=q['prior_closure_index_ref'], PUBLIC_ref=q['PUBLIC_ref'], source_version=state['active_version'], session_revision=revision, financial_calls=0, scientific_promotions=0, wall_seconds=time.perf_counter() - began)
    write_json(root / 'result.json', result)
    return result

def publish_batch(ctx, q):
    """One Root review authority, one original batch API, one archive/readback."""
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.batch_policy import current_policy_ref, load_M_delivery_proposals
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference as ref
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.contracts import verify_ref
    from quant_research.continuity.delivery import build_review, verify_review
    from quant_research.core.experiment import canonical_hash
    assert q == read_json_compat(ctx.stage['request_ref']['path'])
    assert q['author'] == '/root' and q['policy_ref'] == current_policy_ref()
    read = lambda reference: json.loads(verify_ref(reference, ctx.workspace).read_bytes())
    computed = read(q['M_N_result_ref'])
    assert computed['schema'] == 'native_FIRE_batch_M_N_v1' and computed['status'] == 'awaiting_Root_review'
    authority = read(q['Root_batch_review_authority_ref'])
    assert authority['author'] == '/root' and authority['policy_ref'] == q['policy_ref']
    assert authority['M_N_result_ref'] == q['M_N_result_ref']
    assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
    assert authority['independent_reviewer'] is False and authority['scientific_promotion'] is False
    by_item = {row['item']: row for row in authority['economic_reviews']}
    assert set(by_item) == {row['item'] for row in computed['records']}
    assert 1 <= len(authority['full_review_items']) <= 2 and set(authority['full_review_items']) <= set(by_item)
    assert set(authority['handled_failure_items']) == {row['item'] for row in computed['failures']}
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    root = nas_output(q['output_root'])
    root.mkdir(parents=True, exist_ok=True)
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed'
    references = [ctx.stage['request_ref'], ctx.stage_ref, q['Root_batch_review_authority_ref'], q['M_N_result_ref']]
    base_references = tuple(references)
    (pending, bindings) = ([], [])
    (prior_bindings, prior_rows) = ({}, [])
    if q.get('prior_PUBLIC_ref'):
        previous = read(q['prior_PUBLIC_ref'])
        assert previous['status'] == 'passed' and previous['scientific_promotion'] is False
        assert read(previous['archive_ref'])['status'] == 'passed'
        prior_rows = read(previous['accepted_deliveries_ref'])['rows']
        prior_bindings = {row['comparison_id']: row for row in previous['bindings']}
        assert len(prior_bindings) == previous['closed']
        references.extend([q['prior_PUBLIC_ref'], previous['archive_ref'], previous['accepted_deliveries_ref']])
    with session.readonly_session_reads():
        (body, _, revision) = session.load_session(ledger, state=status['state'], materialize_accounts=False)
        session.require_session(ledger, status['state'], batch=True, publication=True, materialize_accounts=False)
        specs = {row['comparison_id']: row for row in body['comparisons']}
        valid_ids = {row['comparison_id'] for row in computed['records']}
        assert set(prior_bindings) <= valid_ids
        assert all((row in body['deliveries'] for row in prior_rows))
        proposals = load_M_delivery_proposals(q['compute_observation_root'], lane=body['lane'], policy_ref=q['policy_ref'])
        new_ids = valid_ids - set(prior_bindings)
        pending.extend((row for row in proposals if row['comparison_id'] in new_ids and row['item_id'] == row['comparison_id'] and (row['status'] == 'completed')))
        assert len(pending) == len(new_ids) and {row['comparison_id'] for row in pending} == new_ids
        for record in computed['records']:
            (item, cid) = (record['item'], record['comparison_id'])
            (summary, numeric) = (read(record['summary_ref']), read(record['N_ref']))
            assert summary['complete'] and summary['eligible'] and (not summary['errors'])
            assert numeric['comparison_id'] == cid and numeric['financial_calls'] == 0
            spec = specs[cid]
            if 'accounts_digest' in spec:
                spec = {**{key: value for (key, value) in spec.items() if key != 'accounts_digest'}, 'accounts': session._workload_accounts(spec, ctx.workspace)}
            assert spec['accounts'] == summary['full_role_NI']
            observed = read(summary['observed_ref'])
            assert observed['complete'] and (not observed['errors'])
            review = by_item[item]
            assert review['summary_ref'] == record['summary_ref'] and review['N_ref'] == record['N_ref']
            if cid in prior_bindings:
                old = prior_bindings[cid]
                assert old['qualification_ref'] == record['qualification_ref']
                verify_review(old['review_ref'], spec, observed, ctx.workspace)
                bindings.append(deepcopy(old))
                references.extend([record['summary_ref'], record['N_ref'], old['review_ref'], old['qualification_ref']])
                continue
            row_evidence = [record['summary_ref'], record['N_ref'], summary['result_ref'], summary['observed_ref'], *numeric['ten_table_original_refs'], *numeric['numeric_payload_refs'].values(), computed['original_M_archive_prerequisite_ref'], *base_references]
            economic_ref = build_review(spec, report_ref=review['report_ref'], analysis=read(review['analysis_ref']), evidence_refs=row_evidence, output=root / item / 'economic-review.json', workspace=ctx.workspace, observed=observed)
            pending.append(dict(item_id=cid + ':' + q['batch_tag'] + '-Root-economic-review', comparison_id=cid, classification='inherited', status='completed', result_ref=summary['result_ref'], economic_review_ref=economic_ref))
            bindings.append(dict(item=item, comparison_id=cid, review_ref=economic_ref, qualification_ref=record['qualification_ref'], closed_pending_readback=True))
            references.extend([*row_evidence, economic_ref, review['report_ref'], review['analysis_ref']])
        for failure in computed['failures']:
            value = read(failure['failure_ref'])
            cid = value.get('delivery_comparison_id')
            references.append(failure['failure_ref'])
            if cid is None:
                # A Source/Pure/model preparation failure has no registered
                # economic comparison. Preserve its STOP without inventing one.
                continue
            if any((row.get('comparison_id') == cid and row['status'] == 'blocked' and (row['result_ref'] == failure['failure_ref']) for row in prior_rows)):
                continue
            if cid in specs:
                pending.append(dict(item_id=cid + ':' + q['batch_tag'] + '-STOP', comparison_id=cid, classification='inherited', status='blocked', result_ref=failure['failure_ref']))
    accepted_path = root / 'accepted-deliveries.json'
    if not accepted_path.exists():
        tick = time.perf_counter()
        with session.readonly_session_reads():
            (fresh, _, _) = session.load_session(ledger, materialize_accounts=False)
            existing = [row for row in fresh['deliveries'] if row['item_id'] in {entry['item_id'] for entry in pending}]
        legacy = [row for row in existing if row in prior_rows]
        current = [row for row in existing if row not in prior_rows]
        expected = [{key: value for (key, value) in entry.items() if value is not None} for entry in pending]
        assert all((row in expected for row in existing)), 'central delivery differs from the exact proposed row'
        calls = 0
        if current:
            assert len(existing) == len(expected) and all((row in existing for row in expected)), 'partial or different central batch; STOP'
            (accepted, recovered) = (expected, True)
        else:
            missing = [entry for entry in pending if entry not in legacy]
            if missing:
                with session.session_scope(ledger):
                    newly_accepted = session.record_deliveries(ledger, deliveries=missing)
                calls = 1
                assert all((entry in newly_accepted for entry in missing))
            accepted = expected
            recovered = False
        write_json(accepted_path, dict(status='passed', rows=accepted, record_deliveries_calls=calls, recovered_exact_central_rows_without_republishing=recovered, wall_seconds=None if recovered else time.perf_counter() - tick))
    else:
        accepted = read_json_compat(accepted_path)['rows']
        (current, _, _) = session.load_session(ledger, materialize_accounts=False)
        assert all((row in current['deliveries'] for row in accepted))
        assert {row['item_id'] for row in accepted} == {row['item_id'] for row in pending}
    references.append(ref(accepted_path))
    archive_path = root / 'archive.json'
    if not archive_path.exists():
        unique = {(row['path'], row['sha256']): row for row in references}
        ctx.function('archive')(ledger.store, list(unique.values()), root / 'readback', archive_path, dict(proof_ref=ref(accepted_path), batch_tag=q['batch_tag'], formal_reviews=len(bindings), financial_calls=0, scientific_promotion=False), workspace=ctx.workspace,
                                readback_fraction=ctx.parameters.get('PUBLIC_readback_fraction',1.0))
    archived = read_json_compat(archive_path)
    assert archived['status'] == 'passed'
    for row in bindings:
        row['closed_pending_readback'] = False
    result = dict(schema='native_FIRE_batch_PUBLIC_v1', status='passed', bindings=bindings, closed=len(bindings), exceptions=len(computed['failures']), record_deliveries_calls=read_json_compat(accepted_path)['record_deliveries_calls'], archive_readback_calls=1, accepted_deliveries_ref=ref(accepted_path), archive_ref=ref(archive_path), qualification='Per-cell original qualification remains separate; closure is not a strategy pass.', scientific_promotion=False, independent_reviewer=False)
    if prior_bindings:
        result.update(prior_PUBLIC_ref=q['prior_PUBLIC_ref'], verified_prior_closed=len(prior_bindings), newly_published=len(bindings) - len(prior_bindings))
    write_json(root / 'result.json', result)
    return result

def _numeric_inputs(ctx,contract,cell,campaign,account_root,readback,period_plan):
    """Original input construction, shared by serial and parallel transport."""
    from quant_research.continuity.contracts import verify_ref
    accounts={role:{**row,'root':account_root} for role,row in {**campaign['accounts'],**campaign['base_accounts']}.items()}
    row=cell['contract_row']
    pc=dict(sessions=row['sessions'],Base=row['Base_source_proof'],directions=[dict(role=d['role'],
        targets=d['source_targets_identity'],receipt=d['source_receipt_identity'],decisions=d['decisions'],
        cropped_targets_ref=d['targets_ref'],cropped_receipt_ref=d['receipt_ref']) for d in row['directions']])
    provider=contract['provider']; marketroot=Path(provider['config']['snapshot_root'])/'fire'
    exchange=_read_dependency(provider['config']['share_exchange_ref'],ctx.workspace)
    extras=[provider['config']['share_exchange_ref'],*[exchange[k] for k in ('protocol_ref','source_ref','market_admission_ref')],
        read_json_compat(marketroot/'manifest.json')['protocol_ref']]
    strict=[]
    for ref in extras:
        physical=verify_ref(ref,ctx.workspace); strict.append({**ref,'bytes':physical.stat().st_size})
    inputs=dict(provider=provider,pc=pc,accounts=accounts,cell_full=dict(account_jobs=row['account_jobs']),
        arc=dict(readback=str(readback/cell['item'])),period_plan=period_plan,
        window=cell['window'],expected_logical_roles=len(accounts),
        allowed_input_roots=[str(marketroot),account_root,str(readback/cell['item']),
            str(Path(row['request_ref']['path']).parent)],exact_extra_input_refs=strict)
    if ctx.parameters.get('M_content_manifest_ref'):
        inputs['M_content_manifest_ref']=ctx.parameters['M_content_manifest_ref']
        inputs['exact_extra_input_refs'].append(ctx.parameters['M_content_manifest_ref'])
    return inputs
