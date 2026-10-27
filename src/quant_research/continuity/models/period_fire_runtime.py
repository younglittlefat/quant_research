"""FIRE runtime transport over original closed jobs; no financial replay.

The shared, unchanged Src repair/delivery validators are explicit dependencies.
They retain every original gate, baseline, counter and completed comparison.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import time

STAGE_VERSION = 1


def _read(ctx, ref):
    from quant_research.continuity.contracts import verify_ref
    return json.loads(verify_ref(ref, ctx.workspace).read_bytes())


def prepare_runtime_binding(ctx, q):
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.provider_binding import load_binding
    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['financial_calls_authorized'] is q['automatic_retry'] is False
    technical = _read(ctx, q['technical_result_ref'])
    assert technical['status'] == 'passed_original_FIRE_same_mandate_cached_technical_continuation'
    assert technical['financial_replays'] == technical['new_Source_Pure_M_N_PUBLIC'] == 0
    assert technical['all_ten_original_tables_exact'] and technical['mandate_unchanged']
    utility = ctx.module('utility')
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status, body, before = utility.point(ledger)
    assert before['Source_version'] == technical['after_Source']
    assert before['ledger_sha256'] == technical['after_head'] and before['ledger_sequence'] == technical['after_sequence']
    binding_ref = body['provider_execution_ref']
    old_binding, old_pool, inventory = load_binding(binding_ref, ctx.workspace, lane=body['lane'])
    runtime = runtime_identity()
    assert runtime == technical['current_runtime'] and old_pool.core['runtime'] != runtime
    output = nas_output(q['output_root'])
    assert not output.exists()
    output.mkdir(parents=True)
    target_workers=q.get('target_workers',old_pool.core['max_workers'])
    transition_ref=q.get('worker_transition_ref')
    assert (target_workers == old_pool.core['max_workers']) == (transition_ref is None)
    core = {**deepcopy(old_pool.core), 'runtime':runtime,'max_workers':target_workers}
    assert {k:v for k,v in core.items() if k not in ('runtime','max_workers')} == {
        k:v for k,v in old_pool.core.items() if k not in ('runtime','max_workers')}
    specifications = {row['comparison_id']:row for row in body['comparisons']}
    links, cells = [], []
    for comparison_id in inventory['comparisons']:
        spec = specifications[comparison_id]
        delivered = [row for row in body['deliveries'] if row.get('comparison_id') == comparison_id
                     and row.get('status') == 'completed' and row.get('economic_review_ref')]
        assert delivered, 'old unclosed FIRE jobs require their original recovery'
        plan_ref = reference(Path(_read_plan_path(ctx, spec['plan_ref'])))
        links.append(dict(old_comparison_id=comparison_id, new_comparison_id=comparison_id,
            old_plan_ref=plan_ref, new_plan_ref=plan_ref, failure_ref=None))
        cells.append(dict(item=spec['item_id'], comparison_id=comparison_id, plan_ref=plan_ref))
    pure_ref = q['original_Pure_ref']
    old_context = dict(binding_ref=binding_ref, jobs_ref=old_binding['jobs_ref'],
        Pure_ref=pure_ref, Root_Source_adoption_ref=q['original_Source_adoption_ref'],
        scope='Original Source56 closed jobs only; immutable completed carry, never dispatch again.')
    def save(name, value):
        path=output/name; write_json(path,value); return reference(path)
    # The schema name belongs to the unchanged shared repair producer. Lane,
    # actual models, complete jobs and every output remain explicitly FIRE.
    execution_ref=save('execution-core.json', core)
    if transition_ref is not None:
        from ..resource_control import verify_worker_transition
        verify_worker_transition(transition_ref,old_entry=old_pool.entry_version,new_entry=execution_ref['sha256'],
            old_workers=old_pool.core['max_workers'],new_workers=target_workers,gate_root=old_pool.gate.root)
    result = dict(status=('passed_original_full_NI_and_plan_runtime_worker_preparation' if transition_ref else
                          'passed_original_full_NI_and_plan_runtime_only_preparation'),
        author='/root', lane=body['lane'], before_checkpoint=before,
        old_binding_result_ref=save('original-binding-context.json', old_context),
        original_binding_ref=binding_ref, old_inventory_ref=old_binding['jobs_ref'],
        Pure_ref=pure_ref, previous_Pure_ref=pure_ref,
        runtime_chain_ref=save('runtime-chain.json', dict(before_checkpoint=dict(
            Source_version=technical['before_Source']), technical_result_ref=q['technical_result_ref'],
            financial_replays=0)),
        new_inventory_ref=save('unchanged-completed-inventory.json', inventory),
        new_execution_ref=execution_ref,**({'worker_transition_ref':transition_ref} if transition_ref else {}),
        authorizations=deepcopy(old_pool.envelope['authorizations']),
        cells=cells, comparison_links=links, remaining_items=[],
        complete_Pure_financial_rows_exact=True, financial_calls=0, normal_samples=0)
    assert utility.point(ledger) == (status, body, before)
    write_json(output/'preparation.json', result)
    write_json(output/'result.json', result)
    return result


def _read_plan_path(ctx, ref):
    from quant_research.continuity.contracts import verify_ref
    return verify_ref(ref, ctx.workspace)


def validate_cached_workers(ctx, q):
    """Exercise original worker/NI/audit paths with verified saved ten books.

    A genuine Base may change only computation_files under the same original
    technical association rule. Its financial NI and every saved table stay
    exact. All worker/cache destinations are in the fixture namespace.
    """
    from unittest.mock import patch
    import pandas as pd
    from quant_research.adapters.storage import RunStore, write_json
    from quant_research.continuity import provider_pool
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.cell_pipeline import reference
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.core.experiment import canonical_hash
    assert ctx.spec['purpose'] == 'engineering_fixture'
    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['financial_replay_authorized'] is False
    assert q['PUBLIC_authorized'] is False and len(q['cases']) >= 2
    root = nas_output(q['output_root'])
    assert root.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
    assert not root.exists(); root.mkdir(parents=True)
    runtime, environment = runtime_identity(), environment_identity()
    original_execute = provider_pool.execute_account
    results, replay_attempts = [], []
    def save(path, value):
        assert not path.exists(); write_json(path,value); return reference(path)
    for case in q['cases']:
        if 'batch_summary_ref' in case:
            # Current batch results already bind the actual campaign, complete
            # comparison and ten-table N.  Read them in place; never construct
            # a production-path alias or rewrite a saved result.
            summary = _read(ctx, case['batch_summary_ref'])
            numeric = _read(ctx, case['N_ref'])
            preparation = _read(ctx, case['batch_preparation_ref'])
            comparison = _read(ctx, summary['comparison_spec_ref'])
            campaign = _read(ctx, summary['result_ref'])
            assert summary['item'] == numeric['item'] == case['item']
            assert summary['comparison_id'] == numeric['comparison_id'] == comparison['comparison_id']
            assert numeric['status'] == 'passed_saved_original_ten_books_pending_economic_review'
            assert summary['complete'] and summary['eligible'] and not summary['errors']
            assert campaign['status'] == 'completed' and campaign['delivery_comparison_id'] == summary['comparison_id']
            assert comparison['accounts'] == summary['full_role_NI'] and len(comparison['required_tables']) == 10
            binding = _read(ctx, preparation['binding_ref'])
            inventory = _read(ctx, binding['jobs_ref'])['comparisons'][summary['comparison_id']]
            source = RunStore(comparison['account_root'])
        else:
            money = _read(ctx, case['M_ref'])
            campaign = _read(ctx, money['campaign_result_ref'])
            numeric = _read(ctx, case['N_ref'])
            assert numeric['money_result_ref'] == case['M_ref'] and numeric['machine_all_ten_tables_read']
            gate = _read(ctx, money['gate_ref'])
            binding = _read(ctx, gate['profile_binding_ref'])
            inventory = _read(ctx, binding['jobs_ref'])['comparisons'][money['comparison_id']]
            source = RunStore(Path(case['M_ref']['path']).parent/'campaign/_accounts')
        original_profile = _read(ctx, binding['profile_ref'])
        profile = deepcopy(original_profile)
        core = deepcopy(_read(ctx, profile['execution_ref']))
        assert core['environment'] == environment and core['max_workers'] <= 8
        # Use the actual research worker branch, including its original native
        # I/O/NI/authorization gates. Central is structurally an isolated store;
        # only declared evidence resolves through read-only production access.
        # The offline synthetic branch cannot resolve archived logical refs.
        core.update(runtime=runtime)
        assert core['purpose']=='research'
        folder = root/case['item']; folder.mkdir()
        profile.update(execution_ref=save(folder/'core.json',core),output_root=str(folder/'workers'))
        cache_root=folder/'shared-cache'
        assert cache_root.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
        Path(profile['output_root']).mkdir()
        old_accounts = {**campaign['accounts'],**campaign['base_accounts']}
        old_by_id = {row['account_id']:row for row in old_accounts.values()}
        expected_sources = {}
        jobs=[]
        for role, job_ref in inventory['jobs'].items():
            original_job = _read(ctx, job_ref)
            job=deepcopy(original_job)
            job['request'].update(runtime=runtime,environment=environment,account_cache=str(cache_root))
            job['request']['mandate'].update(account_cache=str(cache_root))
            job['job_id'] += '_saved_runtime_only'
            for scenario in job['scenarios']:
                old = scenario['expected_identity']; old_id=canonical_hash(old)
                assert old_by_id[old_id]['identity'] == old
                if job['computation_mode'] == 'continuity':
                    new = {**deepcopy(old),'computation_files':{**runtime,'provider':canonical_hash(job['provider'])}}
                    assert {k:v for k,v in old.items() if k != 'computation_files'} == {k:v for k,v in new.items() if k != 'computation_files'}
                    assert old['computation_files']['provider'] == new['computation_files']['provider']
                    scenario['expected_identity']=new
                expected_sources[canonical_hash(scenario['expected_identity'])] = old_by_id[old_id]
            job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
            graph={}
            from quant_research.continuity.contracts import verify_ref
            for path,sha in provider_pool._nested_refs(provider_pool._contract(job)):
                actual=verify_ref(dict(path=path,sha256=sha),ctx.workspace)
                graph[(path,sha)]=dict(path=path,sha256=sha,bytes=actual.stat().st_size)
            job['input_refs']=list(graph.values())
            for key,values in profile['authorizations'][job['model_key']].items():
                if job[key] not in values: values.append(job[key])
            jobs.append((role,save(folder/(role+'-job.json'),job)))
        profile_ref=save(folder/'profile.json',profile)
        def cached_only(adapter, store, events, aid, identity, targets, details, **options):
            old=expected_sources[aid]
            tables,manifest=source.load_account(old['account_id'],old['identity'],required=True)
            assert len(tables)==10 and manifest['audit']['status']=='passed'
            assert {k:v for k,v in identity.items() if k!='computation_files'} == {k:v for k,v in old['identity'].items() if k!='computation_files'}
            if aid==old['account_id']:
                store.copy_account_from(source,aid,identity)
            else:
                store.save_account(aid,tables,identity,manifest['audit'])
            copied,_=store.load_account(aid,identity,required=True)
            for name in tables: pd.testing.assert_frame_equal(copied[name],tables[name],check_exact=True)
            before=adapter.replay
            def forbidden(*args,**kwargs):
                replay_attempts.append(aid); raise AssertionError('FIRE saved worker cannot replay')
            try:
                adapter.replay=forbidden
                result=original_execute(adapter,store,events,aid,identity,targets,details,**options)
            finally:
                adapter.replay=before
            assert result[1]['reused'] and result[1]['cache_origin']=='run'
            return result
        for role,job_ref in jobs:
            tick=time.perf_counter()
            with patch.object(provider_pool,'execute_account',cached_only):
                result=provider_pool._execute_job(job_ref,profile_ref,ctx.workspace)
            elapsed=time.perf_counter()-tick
            assert result['status']=='completed',result
            payload=_read(ctx,result['result_ref']); job=_read(ctx,job_ref)
            assert set(payload['accounts'])=={s['name'] for s in job['scenarios']}
            assert all(a['reused'] and a['audit']['status']=='passed' for a in payload['accounts'].values())
            results.append(dict(item=case['item'],role=role,model_key=job['model_key'],worker_result=result,
                wall_seconds=elapsed,all_full_NI_original_checks_passed=True,saved_full_books_exact=True,
                cached_only=True,financial_replays=0))
    assert not replay_attempts
    result=dict(status='passed_saved_original_worker_runtime',lane='bank_fire_cashflow',results=results,
        current_runtime=runtime,current_environment=environment,financial_replays=0,replay_attempts=[],
        PUBLIC_calls=0,production_Gate_mutations=0,normal_samples_added=0,
        scope='Actual original saved worker and ten-table path only; no fresh compute speed or whole-cell claim.')
    write_json(root/'result.json',result)
    return result


def validate_saved_delivery(ctx, q):
    return ctx.function('saved_delivery_library')(ctx,q)


def install_runtime_binding(ctx, q):
    return ctx.function('runtime_binding_library')(ctx,q)
