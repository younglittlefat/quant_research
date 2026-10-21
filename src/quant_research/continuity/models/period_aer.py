"""Original AER stages; immutable code dependencies are injected by cell spec.

Only technical continuation is migrated in the R13-1 prerequisite. Financial
M/N/review/PUBLIC migration follows the two measured normal cells.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys
import time
import traceback
STAGE_VERSION = 4

def install_runtime_binding(ctx, request):
    """Original evidence-bound repair APIs; retain every sample and byte prefix.

    Saved-only validation is explicitly limited. It does not certify fresh
    computation speed, replace an existing baseline, or authorize expansion.
    """
    from quant_research.adapters.storage import write_json, read_json
    from quant_research.adapters.performance_gate import DispatchBlocked
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity import session
    from quant_research.continuity.provider_binding import load_binding, require_binding
    from quant_research.continuity.contracts import runtime_identity
    from ..cell_spec import nas_output
    u = ctx.module('utility')
    read, ref, point = u.read, u.ref, u.point
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['funding_authorized'] is request['PUBLIC_authorized'] is request['automatic_retry'] is False
    guard = ctx.module('guard')
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    prep = read(request['preparation_ref'])
    finite = read(request['saved_worker_validation_ref'])
    delivery = read(request['saved_delivery_validation_ref'])
    assert prep['status'] == 'passed_original_full_NI_and_plan_runtime_only_preparation'
    assert finite['status'] == 'passed_saved_original_worker_runtime'
    assert finite['financial_replays'] == finite['PUBLIC_calls'] == finite['production_Gate_mutations'] == 0
    assert delivery['status'] == 'passed' and delivery['full_NI_audit_and_financial_review_exact'] is True
    assert finite['current_runtime'] == runtime_identity() == read(prep['new_execution_ref'])['runtime']
    ledger = MySQLResearchLedger(u.LANE, workspace=ctx.workspace)
    status, body, before = point(ledger)
    assert before == prep['before_checkpoint'] and body['provider_execution_ref'] == prep['original_binding_ref']
    old = read(prep['old_binding_result_ref'])
    old_binding, old_pool, old_jobs = load_binding(old['binding_ref'], ctx.workspace, lane=u.LANE)
    output = nas_output(request['output_root'])
    output.mkdir(exist_ok=False)

    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return ref(path)

    source = before['Source_version']
    core_ref = prep['new_execution_ref']
    groups, transitions = {}, []
    gate = old_pool.gate
    for model, old_group in [*old_pool.envelope['groups'].items(),
                              ('delivery', {**old_binding['closure_group'], 'stage': 'research_delivery'})]:
        if model == 'delivery':
            samples = [dict(wall_seconds=delivery['wall_seconds'], evidence_ref=request['saved_delivery_validation_ref'])]
        else:
            samples = [dict(wall_seconds=row['wall_seconds'], evidence_ref=row['worker_result']['clock_ref'])
                       for row in finite['results'] if row['model_key'] == model]
        assert samples, 'Each unchanged compute group needs actual closed cached-worker validation'
        snapshot = gate._load(gate._folder(old_group['lane'], old_group['comparable_key']))
        old_state = snapshot['state']
        assert not old_state['pending'] and old_state['block'] is None
        if old_state['baseline'] is not None:
            from statistics import median
            assert median(s['wall_seconds'] for s in samples) <= old_state['baseline']['median_seconds'] * 1.2
        acceptance = deepcopy(read(old_group['acceptance_ref']))
        acceptance.update(entry_version=core_ref['sha256'], current_Source_version=source,
            saved_worker_validation_ref=request['saved_worker_validation_ref'],
            original_NI_preparation_ref=request['preparation_ref'],
            boundary='Same original worker/provider/complete NI; cache-only, replay forbidden. Limited validation only; no fresh-compute or whole-flow speed claim, no expansion.')
        acceptance_ref = save(model+'-acceptance.json', acceptance)
        group = {**old_group, 'acceptance_ref': acceptance_ref}
        if model == 'delivery':
            group.update(entry_version=core_ref['sha256'], output_root=str(output/'delivery-observations'))
        groups[model] = group
    profile = {**deepcopy(old_pool.envelope), 'execution_ref': core_ref,
               'output_root': str(output/'Pool-output'),
               'groups': {k:v for k,v in groups.items() if k != 'delivery'},
               'authorizations': prep['authorizations']}
    profile_ref = save('profile.json', profile)
    binding = {**old_binding, 'profile_ref': profile_ref, 'jobs_ref': prep['new_inventory_ref'],
               'closure_group': {k:v for k,v in groups['delivery'].items() if k != 'stage'}}
    binding_ref = save('binding.json', binding)
    carry_refs = {}
    for link in prep['comparison_links']:
        old_id, new_id = link['old_comparison_id'], link['new_comparison_id']
        saved_spec = next((s for s in body['comparisons'] if s['comparison_id'] == old_id), None)
        if saved_spec is not None:
            assert old_id == new_id and link['old_plan_ref'] == link['new_plan_ref'] and link['failure_ref'] is None
            completed = next(d for d in body['deliveries'] if d.get('comparison_id') == old_id and
                             d.get('status') == 'completed' and d.get('economic_review_ref'))
            carry_refs[new_id] = save('carry-'+str(len(carry_refs))+'.json',
                dict(schema='native_completed_binding_carry_v1', author='/root',
                     old_binding_ref=old['binding_ref'], new_binding_ref=binding_ref,
                     comparison_id=old_id, workload_ref=saved_spec['workload_ref'], delivery=completed))
        else:
            assert link['failure_ref'] is None
    change_ref = save('change.json', dict(schema='Root_original_AER_injected_runtime_binding_change',
        author='/root', preparation_ref=request['preparation_ref'],
        saved_worker_validation_ref=request['saved_worker_validation_ref'],
        saved_delivery_validation_ref=request['saved_delivery_validation_ref'],
        runtime_chain_ref=prep['runtime_chain_ref'], completed_carry_refs=carry_refs,
        financial_replays=0, normal_samples=0, fresh_compute_performance_proved=False,
        future_financial_authorized=False))
    for model, group in groups.items():
        key, stage = group['comparable_key'], group['stage']
        folder = gate._folder(group['lane'], key)
        try:
            gate.reserve(group['lane'], key, 'Round13-runtime-entry-preflight-'+model, core_ref['sha256'],
                         cell_id='Round13-runtime-entry-preflight-'+model, pilot=True,
                         max_inflight=1 if model == 'delivery' else old_pool.core['max_workers'])
        except DispatchBlocked as error:
            assert str(error) == 'entry_version_drift'
            save(model+'-original-version-STOP.json', dict(status='original_STOP_preserved', exception=str(error)))
        else:
            raise AssertionError('Original version drift did not STOP')
        blocked = gate._load(folder)['state']
        assert blocked['block'] is not None and not blocked['pending']
        # The original repair validator requires the actual blocked snapshot,
        # so that recovery_count increases by exactly this retained block.
        snap = gate._load(folder)
        prefix, before_refs = {}, {}
        for name, field in [('state.json', 'before_state_ref'), ('events.jsonl', 'before_events_ref'), ('completed.jsonl', 'before_index_ref')]:
            raw = (folder/name).read_bytes()
            target = output/(model+'-before-'+name)
            with target.open('xb') as stream:
                stream.write(raw)
            before_refs[field] = ref(target)
            prefix[name] = raw
        common = dict(lane=group['lane'], comparable_key=key, stage=stage, block_id=blocked['block']['id'],
                      old_entry_version=old_pool.entry_version, new_entry_version=core_ref['sha256'])
        repair_ref = save(model+'-repair.json', dict(schema='performance_gate_repair_v1', **common,
            repair_id='Round13-runtime-'+model+'-'+core_ref['sha256'][:12], change_ref=change_ref,
            new_acceptance_ref=group['acceptance_ref']))
        actual_samples = ([dict(wall_seconds=delivery['wall_seconds'], evidence_ref=request['saved_delivery_validation_ref'])]
                          if model == 'delivery' else
                          [dict(wall_seconds=row['wall_seconds'], evidence_ref=row['worker_result']['clock_ref'])
                           for row in finite['results'] if row['model_key'] == model])
        samples = []
        for index, sample in enumerate(actual_samples):
            sample_id = 'Round13-saved-runtime-'+model+'-'+str(index)
            evidence = save(model+'-sample-'+str(index)+'.json', dict(schema='performance_gate_validation_sample_v1',
                lane=group['lane'], comparable_key=key, stage=stage, entry_version=core_ref['sha256'],
                sample_id=sample_id, wall_seconds=sample['wall_seconds'], status='completed',
                correctness_passed=True, observation_complete=True, measured_evidence_ref=sample['evidence_ref'],
                normal_dispatch_sample=False, financial_replays=0,
                boundary='Saved cache-only worker or original saved delivery validation; not fresh compute or full-flow speed'))
            samples.append(dict(sample_id=sample_id, wall_seconds=sample['wall_seconds'], evidence_ref=evidence))
        validation_ref = save(model+'-validation.json', dict(schema='performance_gate_validation_v1', **common,
            repair_ref=repair_ref, correctness_passed=True, observation_complete=True,
            limited_validation=True, performance_recovered=True, bounded_pilot_only=True, samples=samples,
            scope='Only original bounded pilot reopens; original first5 and all history retained; saved path timing only'))
        decision = gate.recover(group['lane'], key, repair_ref=repair_ref, validation_ref=validation_ref)
        assert decision['allowed'] and decision['pending_count'] == 0
        for name in ('successful_cells', 'failed_attempts', 'unknown_attempts'):
            assert decision[name] == snap['state'][name]
        baseline = snap['state']['baseline']
        assert decision['baseline_median_seconds'] == (baseline['median_seconds'] if baseline else None)
        assert (folder/'events.jsonl').read_bytes().startswith(prefix['events.jsonl'])
        assert (folder/'completed.jsonl').read_bytes().startswith(prefix['completed.jsonl'])
        save(model+'-recovery-result.json', decision)
        transitions.append(dict(comparable_key=key, **before_refs, transition_ref=validation_ref))
    packet = dict(schema='native_provider_execution_repair_v3', author='/root',
        previous_binding_ref=old['binding_ref'], next_binding_ref=binding_ref,
        reason='Only current runtime metadata and unchanged saved Native identities; original version STOP/recover, fixed baselines and history. Reopen bounded pilot only.',
        change_ref=change_ref, gate_transitions=transitions, comparison_links=prep['comparison_links'],
        resume_refs={}, completed_carry_refs=carry_refs, unsubmitted_repair_refs={})
    packet_ref = save('provider-execution-repair.json', packet)
    guard.no_financial_process()
    assert point(ledger) == (status, body, before)
    session.prepare_session(ledger, run_id=u.RUN, resume=True,
        provider_execution_ref=binding_ref, provider_execution_repair_ref=packet_ref)
    after_status, after_body, after = point(ledger)
    excluded = {'provider_execution_ref', 'provider_execution_history', 'provider_execution_repairs'}
    assert after_status == status
    assert {k:v for k,v in after_body.items() if k not in excluded} == {k:v for k,v in body.items() if k not in excluded}
    require_binding(after_body, ledger.mandate(status['state']), ctx.workspace, dispatch=True)
    guard.no_financial_process()
    result = dict(schema='Root_AER_original_finite_Pool_binding_v1', author='/root', status='passed',
        binding_ref=binding_ref, profile_ref=profile_ref, execution_ref=core_ref, jobs_ref=prep['new_inventory_ref'],
        cells=prep['cells'], checkpoint_before=before, checkpoint_after=after, Pure_ref=prep['Pure_ref'],
        Root_Pure_adoption_ref=request['Root_Pure_adoption_ref'], Root_Source_adoption_ref=old['Root_Source_adoption_ref'],
        runtime_bridge_ref=prep['runtime_chain_ref'], completed_origin_Source_version=technical_before_source(prep, read),
        completed_carry_refs=carry_refs, unsubmitted_repair_refs={}, zero_account_repair_refs={},
        repair_ref=packet_ref, Source_changes=0, financial_calls=0, N_calls=0, PUBLIC_calls=0,
        normal_samples_added=0, automatic_retry=False, new_subagents=0)
    result_ref = save('result.json', result)
    ctx.function('archive')(ledger.store, [ref(p) for p in output.iterdir() if p.is_file()],
        output/'independent-readback', output/'archive.json', dict(proof_ref=result_ref, financial_calls=0, Source_changes=0))
    return result


def technical_before_source(preparation, read):
    return read(preparation['runtime_chain_ref'])['before_checkpoint']['Source_version']

def validate_saved_delivery(ctx, request):
    """Original complete comparison inspection and review, no PUBLIC or funds."""
    from quant_research.adapters.storage import read_json, write_json
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.delivery import inspect_comparison, build_review, verify_review, _review_source_refs
    from quant_research.continuity import session
    from quant_research.core.experiment import canonical_hash
    from ..cell_spec import nas_output
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    ledger = MySQLResearchLedger(u.LANE, workspace=ctx.workspace)
    status, body, before = u.point(ledger)
    root = nas_output(request['output_root'])
    root.mkdir(exist_ok=False)
    tick = time.perf_counter()
    checked = []
    for case in request['cases']:
        money = read(case['M_ref'])
        selected = next(c for c in body['comparisons'] if c['comparison_id'] == money['comparison_id'])
        spec = session.materialize_session_body({**body, 'comparisons': [selected]}, ctx.workspace)['comparisons'][0]
        actual_delivery = next(d for d in body['deliveries'] if d.get('comparison_id') == spec['comparison_id'] and
                               d.get('status') == 'completed' and d.get('economic_review_ref'))
        previous = read_json(session.verify_ref(actual_delivery['economic_review_ref'], ctx.workspace))
        observed, eligible, evidence = inspect_comparison(spec, body, status['state'], ctx.workspace)
        assert eligible and observed['complete'] and not observed['errors']
        review = build_review(spec, report_ref=previous['report_ref'], analysis=previous['analysis'],
            evidence_refs=_review_source_refs(previous['evidence_refs'], ctx.workspace),
            output=root/(case['item']+'-saved-review.json'), workspace=ctx.workspace, observed=observed)
        verify_review(review, spec, observed, ctx.workspace)
        current = read_json(review['path'])
        assert canonical_hash({k:v for k,v in current.items() if k != 'evidence_refs'}) == canonical_hash(
            {k:v for k,v in previous.items() if k != 'evidence_refs'})
        checked.append(dict(item=case['item'], comparison_id=spec['comparison_id'],
            complete_financial_payload_sha256=canonical_hash({k:v for k,v in current.items() if k != 'evidence_refs'}),
            new_review_ref=ref(review['path']), original_review_ref=actual_delivery['economic_review_ref'], evidence_refs=evidence))
    guard.no_financial_process()
    assert u.point(ledger) == (status, body, before)
    result = dict(status='passed', full_NI_audit_and_financial_review_exact=True,
        cases=checked, wall_seconds=time.perf_counter()-tick, financial_replays=0, PUBLIC_calls=0,
        normal_samples_added=0, scope='Saved complete comparison/review only, no registration, M or PUBLIC')
    write_json(root/'result.json', result)
    return result


def validate_saved_worker_runtime(ctx, request):
    """Full original worker path with verified saved books and replay forbidden.

    Engineering fixture only. Original provider/selection/implementation/NI and
    execution-contract checks run before the cache is seeded. The ordinary
    account entry audits and rereads the cache; a missing cache cannot replay.
    Production Gate keys, counters and PUBLIC are never opened here.
    """
    from unittest.mock import patch
    from quant_research.adapters.storage import RunStore, write_json, file_hash
    from quant_research.continuity import provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.core.experiment import canonical_hash
    from ..cell_spec import nas_output
    import pandas as pd
    assert ctx.spec['purpose'] == 'engineering_fixture'
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['financial_replay_authorized'] is request['PUBLIC_authorized'] is False
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    guard = ctx.module('guard')
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    root = nas_output(request['output_root'])
    root.mkdir(exist_ok=False)
    results, replay_attempts = [], []
    current_runtime, current_environment = runtime_identity(), environment_identity()
    original_execute = provider_pool.execute_account

    def save(path, value):
        assert not path.exists()
        write_json(path, value)
        return ref(path)

    for case in request['cases']:
        money, numeric = read(case['M_ref']), read(case['N_ref'])
        summary = read(money['summary_ref'])
        spec = read(summary['comparison_spec_ref'])
        binding, inventory = read(money['binding_ref']), None
        inventory = read(binding['jobs_ref'])
        entry = inventory['comparisons'][money['comparison_id']]
        profile = deepcopy(read(binding['profile_ref']))
        core = deepcopy(read(profile['execution_ref']))
        core.update(purpose='engineering_fixture', runtime=current_runtime, environment=current_environment)
        for model in core['approved_models'].values():
            model['execution_contract']['shared_account_cache'] = False
        case_root = root/case['item']
        case_root.mkdir()
        profile.update(execution_ref=save(case_root/'execution-core.json', core),
                       parent_writer_authority_ref=None, output_root=str(case_root/'workers'))
        Path(profile['output_root']).mkdir()
        assert core['max_workers'] <= 3

        def cached_only(adapter, store, events, aid, identity, targets, details, **options):
            original = numeric['unique_accounts'][aid]
            assert original['identity'] == identity
            source = RunStore(spec['account_root'])
            saved_books, saved_manifest = source.load_account(aid, identity, required=True)
            assert saved_manifest['audit']['status'] == 'passed'
            store.copy_account_from(source, aid, identity)
            copied, manifest = store.load_account(aid, identity, required=True)
            assert manifest['identity'] == saved_manifest['identity'] and set(copied) == set(saved_books)
            for name in saved_books:
                pd.testing.assert_frame_equal(copied[name], saved_books[name], check_exact=True)
            old_replay = adapter.replay

            def forbidden(*args, **kwargs):
                replay_attempts.append(aid)
                raise AssertionError('Round13 saved-worker validation forbids financial replay')

            try:
                adapter.replay = forbidden
                result = original_execute(adapter, store, events, aid, identity, targets, details, **options)
            finally:
                adapter.replay = old_replay
            assert result[1]['reused'] is True and result[1]['cache_origin'] == 'run'
            return result

        jobs = []
        for role, old_ref in entry['jobs'].items():
            old_job = read(old_ref)
            job = deepcopy(old_job)
            assert old_job['request']['mandate']['purpose'] == 'research'
            assert old_job['request']['environment'] == current_environment
            job['request'].update(runtime=current_runtime, environment=current_environment, account_cache=None)
            job['request']['mandate'].update(purpose='engineering_fixture', account_cache=None)
            job['job_id'] += 'Round13SavedOnly'
            job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
            graph = {}
            for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                physical = ref(path)
                assert physical['sha256'] == sha
                graph[(str(Path(path).absolute()).casefold(), sha)] = dict(path=path, sha256=sha, bytes=physical['bytes'])
            job['input_refs'] = list(graph.values())
            fixture_original = deepcopy(old_job)
            fixture_original['request']['account_cache'] = None
            fixture_original['request']['mandate'].update(purpose='engineering_fixture', account_cache=None)
            assert canonical_hash(provider_pool._resume_financial_projection(fixture_original)) == canonical_hash(provider_pool._resume_financial_projection(job))
            for key, values in profile['authorizations'][job['model_key']].items():
                if job[key] not in values:
                    values.append(job[key])
            jobs.append((role, save(case_root/(role+'-job.json'), job)))
        profile_ref = save(case_root/'profile.json', profile)
        for role, job_ref in jobs:
            tick = time.perf_counter()
            with patch.object(provider_pool, 'execute_account', cached_only):
                result = provider_pool._execute_job(job_ref, profile_ref, ctx.workspace)
            elapsed = time.perf_counter()-tick
            assert result['status'] == 'completed', result
            output = read(result['result_ref'])
            job = read(job_ref)
            assert set(output['accounts']) == {s['name'] for s in job['scenarios']}
            for account in output['accounts'].values():
                assert account['reused'] is True and account['cache_origin'] == 'run'
                assert account['audit']['status'] == 'passed'
            results.append(dict(item=case['item'], role=role, model_key=job['model_key'],
                                worker_result=result, wall_seconds=elapsed,
                                all_full_NI_original_checks_passed=True, saved_full_books_exact=True,
                                cached_only=True, financial_replays=0))
    assert not replay_attempts and len(request['cases']) >= 2
    guard.no_financial_process()
    result = dict(status='passed_saved_original_worker_runtime', results=results,
                  current_runtime=current_runtime, current_environment=current_environment,
                  financial_replays=0, replay_attempts=replay_attempts, PUBLIC_calls=0,
                  production_Gate_mutations=0, normal_samples_added=0,
                  scope='Original full worker path, saved native cache only; not new native computation or full-flow speed')
    save(root/'result.json', result)
    return result

def prepare_runtime_binding(ctx, request):
    """Reprepare unchanged saved Pure identities and unstarted finite jobs.

    This prepares evidence only. It cannot revise Source, recover a Gate,
    install a binding, register a comparison, or execute an account.
    """
    from quant_research.adapters.storage import Snapshot, write_json
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.provider_binding import load_binding
    from quant_research.continuity import provider_pool
    from quant_research.core.experiment import canonical_hash
    from ..cell_spec import nas_output
    u = ctx.module('utility')
    read, ref, point = u.read, u.ref, u.point
    guard = ctx.module('guard')
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['financial_calls_authorized'] is request['automatic_retry'] is False
    old = read(request['old_binding_result_ref'])
    technical = read(request['technical_result_ref'])
    assert technical['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
    assert technical['financial_replays'] == technical['new_M_N_PUBLIC'] == 0
    assert technical['changed_mandate_fields'] == [] and technical['all_seven_original_tables_exact'] is True
    ledger = MySQLResearchLedger(u.LANE, workspace=ctx.workspace)
    status, body, before = point(ledger)
    assert before == technical['after_checkpoint']
    assert body['provider_execution_ref'] == old['binding_ref']
    old_binding, old_pool, old_inventory = load_binding(old['binding_ref'], ctx.workspace, lane=u.LANE)
    pure = read(old['Pure_ref'])
    authority = read(pure['authority_ref'])
    original_request = read(authority['requests'][0]['request_ref'])
    runtime = runtime_identity()
    assert runtime == technical['current_runtime'] and technical['old_runtime'] == old_pool.core['runtime']
    assert original_request['runtime'] == technical['old_runtime']
    output = nas_output(request['output_root'])
    output.mkdir(exist_ok=False)
    tick = time.perf_counter()

    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return ref(path)

    bridge = dict(schema='Root_original_AER_runtime_chain_v1', author='/root',
        status='passed_original_AER_runtime_chain', Source_version=before['Source_version'],
        before_checkpoint=technical['before_checkpoint'], after_checkpoint=before,
        old_runtime=original_request['runtime'], current_runtime=runtime,
        technical_result_ref=request['technical_result_ref'], changed_mandate_fields=[],
        all_seven_original_tables_exact=True, financial_replays=0, new_research_Source_values=0,
        new_Pure=0, new_M_N_PUBLIC=0, future_financial_authorized=False, automatic_retry=False)
    bridge_ref = save('runtime-chain.json', bridge)
    prepare_cell = ctx.function('prepare_current_cell')
    remaining = set(request['remaining_items'])
    assert remaining and remaining <= {c['item'] for c in old['cells']}
    registered = {c['comparison_id']: c for c in body['comparisons']}
    assert all(c['comparison_id'] not in registered for c in old['cells'] if c['item'] in remaining)
    prepared_cells = {}
    with Snapshot.reuse_scope():
        for row in pure['rows']:
            prepared = prepare_cell(ledger, status, body, pure, row['item'], ctx.ref('selector'), runtime_bridge_ref=bridge_ref)
            assert prepared['native'] == row['execution_native_full_NI']
            assert prepared['base'] == {v['role']: v['actual_execution_Base'] for v in row['true_Base']}
            if row['item'] in remaining:
                prepared_cells[row['item']] = prepared
    same_pure = deepcopy(pure)
    same_pure.update(Source_version=before['Source_version'], UTC=datetime.now(timezone.utc).isoformat(),
                     same_current_runtime_full_NI_repreparation_exact=True,
                     technical_runtime_repreparation_ref=bridge_ref)
    # Complete financial rows, source definitions, original authorizations and
    # receipts remain byte-for-byte JSON values; only technical metadata moves.
    assert same_pure['rows'] == pure['rows']
    pure_ref = save('same-financial-Pure-current-runtime.json', same_pure)
    inventory = deepcopy(old_inventory)
    authorizations = deepcopy(old_pool.envelope['authorizations'])
    cells, links = deepcopy(old['cells']), []
    for cell in cells:
        old_id, old_plan_ref = cell['comparison_id'], cell['plan_ref']
        if cell['item'] in remaining:
            prepared = prepared_cells[cell['item']]
            plan, new_id = u.plan_preview(ledger, prepared, read(cell['feasibility_ref']))
            old_plan = read(old_plan_ref)
            for excluded, left, right in [({'code_files', 'delivery_contract'}, plan, old_plan),
                    ({'version'}, plan['delivery_contract'], old_plan['delivery_contract'])]:
                assert canonical_hash({k:v for k,v in left.items() if k not in excluded}) == canonical_hash({k:v for k,v in right.items() if k not in excluded})
            cell['comparison_id'] = new_id
            cell['plan_ref'] = save(cell['item']+'-plan.json', plan)
            entry = inventory['comparisons'].pop(old_id)
            for role, job_ref in entry['jobs'].items():
                original_job = read(job_ref)
                job = deepcopy(original_job)
                job['request']['runtime'] = runtime
                job['job_id'] += 'Round13Source'+str(before['Source_version'])
                job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
                graph = {}
                for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                    actual = ref(path)
                    assert actual['sha256'] == sha
                    graph[(str(Path(path).absolute()).casefold(), sha)] = dict(path=path, sha256=sha, bytes=actual['bytes'])
                job['input_refs'] = list(graph.values())
                assert canonical_hash(provider_pool._resume_financial_projection(original_job)) == canonical_hash(provider_pool._resume_financial_projection(job))
                entry['jobs'][role] = save(job['job_id']+'.json', job)
                auth = authorizations[job['model_key']]
                for key in auth:
                    if job[key] not in auth[key]:
                        auth[key].append(job[key])
            inventory['comparisons'][new_id] = entry
            cell.update(aliases=prepared['aliases'], native=prepared['native'], true_Base=prepared['base'])
        links.append(dict(old_comparison_id=old_id, new_comparison_id=cell['comparison_id'],
                          old_plan_ref=old_plan_ref, new_plan_ref=cell['plan_ref'], failure_ref=None))
    # An append result lists its newly appended cells, while the immutable job
    # inventory still contains earlier completed families. Carry every one;
    # the original repair API rejects an incomplete comparison mapping.
    mapped = {row['old_comparison_id'] for row in links}
    from quant_research.continuity.contracts import verify_ref
    for comparison_id in old_inventory['comparisons']:
        if comparison_id in mapped:
            continue
        original_spec = registered[comparison_id]
        assert any(d.get('comparison_id') == comparison_id and d.get('status') == 'completed' and
                   d.get('economic_review_ref') for d in body['deliveries'])
        plan_ref = ref(verify_ref(original_spec['plan_ref'], ctx.workspace))
        assert plan_ref['sha256'] == original_spec['plan_ref']['sha256']
        links.append(dict(old_comparison_id=comparison_id, new_comparison_id=comparison_id,
                          old_plan_ref=plan_ref, new_plan_ref=plan_ref, failure_ref=None))
    core = {**deepcopy(old_pool.core), 'runtime': runtime}
    assert {k:v for k,v in core.items() if k != 'runtime'} == {k:v for k,v in old_pool.core.items() if k != 'runtime'}
    result = dict(status='passed_original_full_NI_and_plan_runtime_only_preparation',
        author='/root', before_checkpoint=before, old_binding_result_ref=request['old_binding_result_ref'],
        original_binding_ref=old['binding_ref'], old_inventory_ref=old['jobs_ref'],
        Pure_ref=pure_ref, previous_Pure_ref=old['Pure_ref'], runtime_chain_ref=bridge_ref,
        new_inventory_ref=save('jobs-inventory.json', inventory),
        new_execution_ref=save('execution-core.json', core), authorizations=authorizations,
        original_cells=old['cells'], cells=cells, comparison_links=links,
        complete_Pure_financial_rows_exact=True, remaining_items=sorted(remaining),
        financial_calls=0, normal_samples=0, new_subagents=0,
        wall_seconds=time.perf_counter()-tick)
    guard.no_financial_process()
    assert point(ledger) == (status, body, before)
    save('preparation.json', result)
    return result

def prepare_spec(ctx, request):
    """Freeze one M request with current injected identities; never signs it."""
    import re
    import subprocess
    from ..cell_spec import nas_output, pinned
    from ..cell_pipeline import reference
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    assert request['phase'] == 'M' and re.fullmatch(r'AER\d{3}-\d{2}', request['item'])
    owner = request['actual_owner_PID']
    assert type(owner) is int and owner > 0
    command = ("Get-CimInstance Win32_Process -Filter 'ProcessId=" + str(owner) +
               "' | Select-Object ProcessId,ExecutablePath,CommandLine | ConvertTo-Json -Compress")
    actual = json.loads(subprocess.check_output(
        ['powershell.exe', '-NoProfile', '-Command', command], text=True))
    assert actual['ProcessId'] == owner
    assert actual['ExecutablePath'] == ctx.parameters['python_executable']
    assert 'tools/run_frozen_cells_owner.py' in actual['CommandLine']
    binding = read(request['binding_result_ref'])
    assert binding['status'] == 'passed' and binding['financial_calls'] == 0
    selected = [c for c in binding['cells'] if c['item'] == request['item']]
    assert len(selected) == 1
    pure = read(binding['Pure_ref'])
    first_ref = request['first_family_closure_ref']
    assert (pure['rows'][0]['item'] == request['item']) == (first_ref is None)
    if first_ref is not None:
        read(first_ref)
    spec = read(request['template_spec_ref'])
    q = deepcopy(read(spec['cells'][0]['stages'][0]['request_ref']))
    identity_ref = request['identity_ref']
    identity = read(identity_ref)
    q.update(actual_owner_PID=owner, binding_result_ref=request['binding_result_ref'],
             identity_ref=identity_ref, helper_ref=ctx.ref('legacy_m'), utility_ref=ctx.ref('utility'),
             guard_receipt_ref=request['guard_receipt_ref'], Pure_ref=binding['Pure_ref'],
             Root_Pure_adoption_ref=binding['Root_Pure_adoption_ref'], item=request['item'],
             registered_zero_account_repair_ref=None, first_family_closure_ref=first_ref,
             saved_stage_profile_refs=request['saved_stage_profile_refs'])
    receipt = read(q['guard_receipt_ref'])
    assert receipt['author'] == '/root' and receipt['Root_actual_CIM_full_tuples_and_parent_read'] is True
    assert receipt['future_process_authorized'] is False
    version = binding['checkpoint_after']['Source_version']
    for profile_ref in q['saved_stage_profile_refs'].values():
        profile = read(profile_ref)
        assert profile['Source_version'] == version
        assert profile['runtime_identity'] == identity['runtime_identity']
        assert profile['environment_identity'] == identity['environment_identity']
    slug = request['item'].replace('-', '')
    leaf = f'Root-{slug}-original2024-Pool-M-current{version}-solo-Round13-owner{owner}-attempt01'
    q['output_root'] = str(nas_output(ctx.parameters['working_root']) / leaf)
    assert not Path(q['output_root']).exists()
    root = nas_output(request['output_root'])
    root.mkdir(exist_ok=False)

    def save(name, value):
        path = root/name
        with path.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
        return reference(path)

    qref = save('request.json', q)
    cell = deepcopy(spec['cells'][0])
    cell.update(cell_id=f'{slug}_original2024_current{version}_M', definition_ref=binding['Pure_ref'],
                base_lineage_ref=binding['Root_Pure_adoption_ref'],
                roles={**selected[0]['native'], **selected[0]['true_Base']})
    stage = dict(name='M', call_style='reference', function='main', entrypoint_ref=q['helper_ref'],
                 request_ref=qref, request_required_fields=['actual_owner_PID', 'Root_current_context_read_authorized'],
                 request_non_null_fields=['binding_result_ref', 'Pure_ref', 'Root_Pure_adoption_ref', 'saved_stage_profile_refs'],
                 result_path=str(Path(q['output_root'])/'result.json'),
                 accepted_status='passed_STOP_before_saved_N_Root_six_independent_review_and_PUBLIC')
    if request.get('timing') is not None:
        stage['timing'] = deepcopy(request['timing'])
        for rule in stage['timing']['rules']:
            pinned(rule['module_ref'])
    cell['stages'] = [stage]
    # The financial stage remains the original frozen v1 entry during R13-1.
    spec.update(schema='research_cell_batch_v1', cells=[cell])
    for name in ('dependencies', 'parameters'):
        spec.pop(name, None)
    spec_ref = save('spec.json', spec)
    return dict(status='passed', spec_ref=spec_ref, request_ref=qref, M_output=q['output_root'],
                funds_authorized=False, new_subagents=0, migrated_scope='spec preparation only')

def technical_continue(ctx, request):
    P = ctx.workspace
    assert __debug__ and (not sys.flags.optimize) and (Path.cwd().resolve() == P)
    assert Path(sys.executable).resolve() == Path(ctx.parameters['python_executable']).resolve()
    u = ctx.module('utility')
    (read, ref) = (u.read, u.ref)
    qref = ctx.stage['request_ref']
    q = request
    assert q == read(qref)
    assert set(q) == {'schema', 'author', 'actual_owner_PID', 'helper_ref', 'utility_ref', 'guard_receipt_ref', 'before_snapshot_ref', 'old_runtime_request_ref', 'preparation_ref', 'identity_ref', 'QA_ref', 'output_root', 'reason', 'Root_adopted_exact_runtime_changes', 'Root_same_mandate_technical_revision_authorized', 'financial_replay_authorized', 'new_research_Source_Pure_M_N_PUBLIC_authorized', 'automatic_retry'}
    assert q['schema'] == 'Root_AER_cached_runtime_continuation_v1'
    assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
    assert q['helper_ref'] == ctx.stage_ref and q['utility_ref'] == ref(ctx.ref('utility')['path'])
    assert q['Root_adopted_exact_runtime_changes'] is q['Root_same_mandate_technical_revision_authorized'] is True
    assert q['financial_replay_authorized'] is q['new_research_Source_Pure_M_N_PUBLIC_authorized'] is q['automatic_retry'] is False
    assert ctx.ref('guard')['sha256'] == u.GUARD_SHA
    guard_module = ctx.module('guard')
    guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
    guard = guard_module.no_financial_process
    guard()
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.representative import validate_delivery
    from quant_research.core.nas_paths import resolved_nas_unc
    import pandas as pd
    identity = read(q['identity_ref'])
    (code, runtime, environment) = (runner.code_identity(), runtime_identity(), environment_identity())
    assert identity['code_identity'] == code and identity['runtime_identity'] == runtime
    assert identity['environment_identity'] == environment
    qa = read(q['QA_ref'])
    assert qa['status'] == 'passed' and qa['runtime_identity'] == runtime
    assert qa['code_identity'] == code and qa['new_financial_calls'] == 0
    previous = read(q['before_snapshot_ref'])
    store = CentralStore()
    ledger = MySQLResearchLedger(u.LANE, workspace=P, store=store)
    (status, body, before) = u.point(ledger)
    assert before == previous['checkpoint']
    source_before = previous['expected_active_Source']
    assert type(source_before) is int and before['Source_version'] == source_before
    assert body == read(previous['compact_body_ref'])
    state = status['state']
    old_version = state['versions'][source_before]
    mandate = deepcopy(ledger.mandate(state))
    assert not state.get('lease') and (not state.get('pending')) and (not body.get('pending'))
    assert not any((t['status'] in ('planned', 'running', 'retryable') for t in state['trials'].values()))
    assert mandate['account_cache'] == str(u.CACHE) and resolved_nas_unc(u.CACHE) is not None
    assert old_version['environment'] == environment and old_version['runtime'] != runtime
    delta = {name: {'before': old_version['runtime'].get(name), 'after': runtime.get(name)} for name in sorted(set(old_version['runtime']) | set(runtime)) if old_version['runtime'].get(name) != runtime.get(name)}
    assert delta and set(delta) == set(qa['changed_runtime_files'])
    assert q['reason'] and body['provider_execution_ref'] is not None
    prep = read(q['preparation_ref'])
    original = read(q['old_runtime_request_ref'])
    assert original['runtime'] == old_version['runtime'] and original['mandate'] == mandate
    request = {**deepcopy(original), 'runtime': runtime}
    assert request['window'] == {'start': '2021-01-04', 'end': '2021-12-31'}
    provider = json.loads(Path(prep['provider_ref']['path']).read_text('utf-8-sig'))
    assert ref(prep['provider_ref']['path'])['sha256'] == prep['provider_ref']['sha256']
    expected_ni = json.loads(Path(prep['identity_ref']['path']).read_text('utf-8-sig'))
    assert ref(prep['identity_ref']['path'])['sha256'] == prep['identity_ref']['sha256']
    economic = expected_ni['computation_files']
    assert all((code[name] == sha for (name, sha) in economic.items()))
    assert qa['economic_code_identity'] == economic and (not set(delta).intersection(economic))
    aid = ctx.parameters['representative_account_id']
    assert prep['account_id'] == aid and prep['table_count'] == 7
    output = Path(q['output_root'])
    assert output.parent == u.W and (not output.exists()) and (resolved_nas_unc(output) is not None)
    timing = Path(body['timing_path'])
    assert resolved_nas_unc(timing) is not None
    before_clock = ref(timing)
    output.mkdir()
    (tick, cpu) = (time.perf_counter(), time.process_time())
    write_json(output / 'before-stored-body.json', body, compact=True)
    write_json(output / 'explicit-runtime-only-delta.json', dict(runtime_differences=delta, old_runtime=old_version['runtime'], new_runtime=runtime, mandate_unchanged=True, code_identity=code, economic_code_identity=economic, environment_unchanged=True, before_checkpoint=before, old_timing_ref=before_clock, original_failure_ref=previous['old_failure_ref'], old_performance_blocks_unchanged=True, new_financial_calls=0))
    write_json(output / 'current-runtime-request.json', request)
    gate = dict(schema='Root_AER_cached_same_mandate_runtime_only_gate_v1', author='/root', request_ref=qref, original_run_id=u.RUN, original_started_at=u.START, original_full_NI=aid, runtime_delta_ref=ref(output / 'explicit-runtime-only-delta.json'), financial_replay_forbidden=True, changed_mandate_fields=[], reason=q['reason'])
    write_json(output / 'gate.json', gate)
    archiver = ctx.module('technical_archive')
    gate_members = [qref, ctx.stage_ref, q['utility_ref'], q['guard_receipt_ref'], q['before_snapshot_ref'], q['old_runtime_request_ref'], q['preparation_ref'], q['identity_ref'], q['QA_ref'], ref(output / 'gate.json'), ref(output / 'explicit-runtime-only-delta.json'), ref(output / 'current-runtime-request.json')]
    closeout = read(qa['before_Source_closeout_manifest_ref'])
    assert closeout['status'] == 'passed_frozen_original_failure_clocks_Git_and_QA'
    for item in closeout['references']:
        assert ref(item['path']) == item
        gate_members.append(item)
    archiver.archive(store, gate_members, output / 'gate-readback', output / 'gate-archive.json', dict(proof_ref=ref(output / 'gate.json'), financial_calls=0, Source_changes=0))
    phase = 'cached_seven_steps'
    try:

        def forbidden(*args, **kwargs):
            raise AssertionError('AER_RUNTIME_FINANCIAL_REPLAY_FORBIDDEN')
        with Snapshot.reuse_scope(), session._session_timing_scope(body, P / 'artifacts/research-sessions' / u.RUN / 'session.json'):
            prepared = prepare(provider, request, P, role='benchmark')
            adapter = prepared['adapter']
            adapter.replay = forbidden
            ni = json_value(runner.account_identity(adapter, prepared['targets'], prepared['details'], cost=1.0, delay=1, withdrawal=False))
            assert ni == expected_ni and runner.canonical_hash(ni) == aid
            (books, manifest) = RunStore(prep['current_saved_account_root']).load_account(aid, ni, required=True)
            (independent, other) = RunStore(prep['reference_root']).load_account(aid, ni, required=True)
            assert set(books) == set(independent) == set(adapter.account_tables) and len(books) == 7
            for name in books:
                pd.testing.assert_frame_equal(books[name], independent[name], check_exact=True)
            audit = adapter.audit(books, prepared['targets'], 1.0)
            assert audit['status'] == 'passed'
            seed = RunStore(output / 'delivery/accounts')
            seed.save_account(aid, books, ni, audit)

            def callback():
                assert (runner.code_identity(), runtime_identity(), environment_identity()) == (code, runtime, environment)
                return prepared
            rr = validate_delivery(callback, root=output / 'delivery', reference_root=prep['reference_root'], reference_account={'account_id': aid, 'identity': ni, 'manifest_sha256': prep['reference_manifest_ref']['sha256']}, cost=1.0, delay=1, store=store, bindings={'gate_ref': ref(output / 'gate.json'), 'gate_archive_ref': ref(output / 'gate-archive.json'), 'financial_replay_forbidden': True, 'original_full_NI': aid, 'same_original_seven_books': True})
            receipt = session.validate_representative(rr, P, adapter=adapter)
            assert len(receipt['account_refs']) == 1 and receipt['account_refs'][0]['reused'] is True
            assert receipt['account_refs'][0]['cache_origin'] == 'run'
        write_json(output / 'seven-steps-before-revision.json', dict(status='passed', representative_ref=rr, full_original_NI_exact=True, seven_tables_exact=True, financial_replays=0, original_manifest=manifest, independent_manifest=other))
        guard()
        assert u.point(ledger) == (status, body, before)
        assert (runner.code_identity(), runtime_identity(), environment_identity()) == (code, runtime, environment)
        phase = 'same_mandate_technical_revision'
        changed = ledger.revise({'mandate': mandate, 'reason': q['reason'], 'authorization_ref': ref(output / 'gate.json')})
        expected = deepcopy(state)
        assert changed['state']['versions'][:-1] == state['versions']
        expected['versions'] = changed['state']['versions']
        new = expected['versions'][-1]
        assert new['mandate'] == mandate and new['runtime'] == runtime and (new['environment'] == environment)
        expected.update(active_version=source_before + 1, mode='broad_search', next_reason=q['reason'])
        for row in expected['directions'].values():
            if row['status'] in ('active', 'proposed', 'converged_positive'):
                row['status'] = 'prior_mandate'
        assert changed['state'] == expected
        session.prepare_session(ledger, run_id=u.RUN, resume=True)
        session.record_validation(ledger, rr)
        (final_status, final_body, final) = u.point(ledger)
        assert final_status['state'] == changed['state'] and final_status['sha256'] == changed['sha256']
        assert final_status['sequence'] == changed['sequence'] and final['Source_version'] == source_before + 1
        differences = [key for key in set(body) | set(final_body) if body.get(key) != final_body.get(key)]
        assert set(differences) <= {'history_ref', 'runtime_location', 'mandate_sha256', 'validation_ref'}
        assert final_body['run_id'] == u.RUN and final_body['started_at'] == u.START
        assert final_body['timing_path'] == body['timing_path']
        with timing.open('rb') as stream:
            import hashlib
            digest = hashlib.sha256()
            left = before_clock['bytes']
            while left:
                chunk = stream.read(min(left, 1048576))
                assert chunk
                digest.update(chunk)
                left -= len(chunk)
        assert digest.hexdigest() == before_clock['sha256']
        assert ledger._preflight(final_status['state'])['status'] == 'passed'
        write_json(output / 'after-stored-body.json', final_body, compact=True)
        result = dict(status='passed_original_AER_same_mandate_cached_runtime_only', author='/root', before_checkpoint=before, after_checkpoint=final, old_runtime=old_version['runtime'], current_runtime=runtime, runtime_delta_ref=ref(output / 'explicit-runtime-only-delta.json'), representative_ref=rr, original_full_NI=aid, all_seven_original_tables_exact=True, current_runtime_request_ref=ref(output / 'current-runtime-request.json'), same_run_id=u.RUN, same_started_at=u.START, changed_mandate_fields=[], changed_session_fields=differences, original_timing_prefix_exact=True, financial_replays=0, new_research_Source_values=0, new_Pure=0, new_M_N_PUBLIC=0, gate_recoveries=0, provider_binding_repairs=0, automatic_retry=False, future_financial_authorized=False, after_head=final_status['sha256'], after_sequence=final_status['sequence'], after_body_ref=ref(output / 'after-stored-body.json'))
        write_json(output / 'result.json', result)
        archiver.archive(store, [*gate_members, ref(output / 'result.json'), ref(output / 'after-stored-body.json'), ref(output / 'seven-steps-before-revision.json'), rr], output / 'archive-readback', output / 'archive/archive.json', dict(proof_ref=ref(output / 'result.json'), financial_calls=0, Source_changes=1))
    except BaseException:
        write_json(output / 'failure.json', dict(phase=phase, traceback=traceback.format_exc(), automatic_retry=False))
        raise
    finally:
        write_json(output / 'clock.json', dict(wall_seconds_before_outer_close=time.perf_counter() - tick, CPU_seconds=time.process_time() - cpu, human_seconds=None, financial_replays=0, automatic_retry=False, finished_UTC=datetime.now(timezone.utc).isoformat()))
    return result
