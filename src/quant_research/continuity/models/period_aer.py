"""Original AER stages; immutable code dependencies are injected by cell spec.

Technical preparation and saved N/PUBLIC use explicit dependencies. Historical
requests, successful accounts and original financial implementations stay pinned.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import sys
import time
import traceback
STAGE_VERSION = 12


def _stage_reference(path):
    import hashlib
    path = Path(path).resolve(strict=True)
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            digest.update(block)
    return dict(path=str(path), sha256=digest.hexdigest(), bytes=path.stat().st_size)


def _stage_read(reference):
    from ..cell_spec import pinned
    return json.loads(pinned(reference).read_text(encoding='utf-8-sig'))


def _stage_entry_reference(ctx, legacy_dependency):
    """Deterministic saved fixtures retain output provenance, never authority.

    Actual executing code is independently pinned by StageContext. Only an
    engineering fixture may reproduce the historical producer's output fields;
    production always identifies this src module as the stage entry.
    """
    historical = ctx.parameters.get('saved_output_identity_refs', {}).get(ctx.stage['name'])
    if historical is None:
        historical = ctx.parameters.get('saved_output_identity_ref')
    if historical is not None:
        assert ctx.spec['purpose'] == 'engineering_fixture'
        backend = getattr(ctx, 'isolated_backend', None)
        assert backend is not None and backend.formal_writes_forbidden is True
        assert historical == ctx.ref(legacy_dependency)
        _stage_read_code(historical)
        return dict(historical)
    return dict(ctx.stage_ref)


def _stage_read_code(reference):
    from ..cell_spec import pinned
    return pinned(reference).read_text(encoding='utf-8-sig')


def _original_runtime_bridge(reference):
    """Resolve missing aliases only from two agreeing, pinned original facts.

    Nothing is written back. Existing aliases are checked too, so a conflicting
    alias is rejected instead of being silently repaired.
    """
    bridge = _stage_read(reference)
    assert bridge['author'] == '/root'
    assert bridge['status'] == 'passed_original_AER_runtime_chain'
    checkpoint = bridge['after_checkpoint']
    expected = dict(after_head=checkpoint['ledger_sha256'],
                    after_sequence=checkpoint['ledger_sequence'])
    missing = set(expected) - bridge.keys()
    if missing:
        receipt = _stage_read(bridge['technical_result_ref'])
        assert receipt['author'] == '/root'
        assert receipt['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
        assert receipt['after_checkpoint'] == checkpoint
        assert receipt['current_runtime'] == bridge['current_runtime']
        assert receipt['financial_replays'] == receipt['new_M_N_PUBLIC'] == 0
        assert receipt['changed_mandate_fields'] == []
        assert receipt['all_seven_original_tables_exact'] is True
        assert all(receipt[key] == value for key, value in expected.items())
    for key, value in expected.items():
        assert key not in bridge or bridge[key] == value, 'Conflicting original runtime bridge: ' + key
    return {**bridge, **expected}


def _effective_runtime_bridge(ctx, reference):
    bridge = _original_runtime_bridge(reference)
    continuation_ref = ctx.parameters.get('technical_continuation_ref')
    if continuation_ref is None:
        return bridge
    continuation = _stage_read(continuation_ref)
    assert continuation['author'] == '/root'
    assert continuation['status'] == 'passed_original_AER_same_mandate_cached_runtime_only'
    assert continuation['financial_replays'] == continuation['new_M_N_PUBLIC'] == 0
    assert continuation['changed_mandate_fields'] == []
    assert continuation['all_seven_original_tables_exact'] is True
    assert continuation['original_timing_prefix_exact'] is True
    assert continuation['future_financial_authorized'] is continuation['automatic_retry'] is False
    if continuation['current_runtime'] == bridge['current_runtime']:
        assert bridge['Source_version'] == continuation['after_checkpoint']['Source_version']
        assert bridge['after_head'] == continuation['after_head']
        assert bridge['after_sequence'] == continuation['after_sequence']
        return bridge
    assert continuation['old_runtime'] == bridge['current_runtime']
    assert continuation['before_checkpoint']['Source_version'] == bridge['Source_version']
    assert continuation['before_checkpoint']['ledger_sha256'] == bridge['after_head']
    assert continuation['before_checkpoint']['ledger_sequence'] == bridge['after_sequence']
    assert continuation['financial_replays'] == continuation['new_M_N_PUBLIC'] == 0
    assert continuation['new_research_Source_values'] == continuation['new_Pure'] == 0
    assert continuation['changed_mandate_fields'] == []
    assert continuation['all_seven_original_tables_exact'] is True
    assert continuation['original_timing_prefix_exact'] is True
    assert continuation['future_financial_authorized'] is continuation['automatic_retry'] is False
    assert set(continuation['changed_session_fields']) <= {
        'history_ref', 'runtime_location', 'mandate_sha256', 'validation_ref'}
    before, after = continuation['before_checkpoint'], continuation['after_checkpoint']
    for key in ('run_id', 'started_at', 'comparisons', 'deliveries'):
        assert before[key] == after[key]
    assert after['Source_version'] == before['Source_version'] + 1
    assert continuation['after_head'] == after['ledger_sha256']
    assert continuation['after_sequence'] == after['ledger_sequence']
    return {**bridge, 'Source_version': after['Source_version'],
        'after_checkpoint': after, 'after_head': after['ledger_sha256'],
        'after_sequence': after['ledger_sequence'],
        'current_runtime': continuation['current_runtime'],
        '_saved_M_runtime': bridge['current_runtime'],
        '_continuation_ref': continuation_ref}


def _require_saved_checkpoint(ctx, saved, current):
    if saved == current:
        return
    continuation = _stage_read(ctx.parameters['technical_continuation_ref'])
    assert saved == continuation['before_checkpoint']
    assert current == continuation['after_checkpoint']
    assert continuation['changed_mandate_fields'] == []
    assert continuation['all_seven_original_tables_exact'] is True
    assert continuation['financial_replays'] == continuation['new_M_N_PUBLIC'] == 0


def _original_numeric(ctx):
    import ast
    import numpy as np
    import pandas as pd
    from quant_research import runner
    from quant_research.continuity.account_summary import account_pnl
    from quant_research.core.evaluation import metrics
    from quant_research.markets.etf_account import share_quantity_after
    reference = ctx.ref('numeric')
    path = Path(reference['path'])
    tree = ast.parse(_stage_read_code(reference), filename=str(path))
    name = ctx.dependencies['numeric']['function']
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
    assert len(nodes) == 1 and not nodes[0].decorator_list
    assert [nodes[0].lineno, nodes[0].end_lineno] == ctx.parameters['numeric_function_bounds']
    namespace = dict(np=np, pd=pd, runner=runner, account_pnl=account_pnl,
                     metrics=metrics, share_quantity_after=share_quantity_after)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace[name]


def _require_migration_admission(ctx, acceptance):
    result = _stage_read(acceptance['migration_result_ref'])
    assert result['schema'] == 'round13_full_stage_migration_AB_v1'
    assert result['status'] == 'passed'
    assert result['model_ref'] == ctx.stage_ref
    assert result['legacy_n_ref'] == ctx.ref('legacy_n')
    assert result['legacy_public_ref'] == ctx.ref('legacy_public')
    assert result['pair_count'] >= 3 and result['paired_median_B_over_A'] <= 1.05
    assert result['all_fields_including_nonfinancial_exact'] is True
    assert result['all_downstream_prewrite_barriers_passed'] is True
    assert result['financial_replays'] == result['formal_PUBLIC_calls'] == 0
    return result


def preflight_saved_stage(ctx, request):
    """Reject the repeated bridge/profile failures before Central or any Gate."""
    name = ctx.stage['name']
    assert name in ('N', 'PUBLIC')
    bridge_ref = request['runtime_bridge_ref' if name == 'N' else 'technical_result_ref']
    bridge = _effective_runtime_bridge(ctx, bridge_ref)
    profile = _stage_read(request['performance_profile_ref'])
    dependency = 'legacy_n' if name == 'N' else 'legacy_public'
    actual_entry = _stage_entry_reference(ctx, dependency)
    assert profile['reader_ref'] == actual_entry
    assert request['reader_ref' if name == 'N' else 'helper_ref'] == actual_entry
    assert profile['entry_version'] == actual_entry['sha256']
    assert profile['Source_version'] == bridge['Source_version']
    assert profile['runtime_identity'] == bridge['current_runtime']
    acceptance = _stage_read(profile['acceptance_ref'])
    assert acceptance['entry_version'] == actual_entry['sha256']
    assert acceptance['correctness_passed'] is True and acceptance['status'] == 'passed'
    if name == 'N':
        assert acceptance['reader_ref'] == request['reader_ref']
        assert acceptance['original_numeric_ref'] == request['original_numeric_ref'] == ctx.ref('numeric')
    if actual_entry == ctx.stage_ref:
        _require_migration_admission(ctx, acceptance)
    if name == 'PUBLIC':
        _public_binder(ctx)
    return bridge


def _public_binder(ctx):
    module = ctx.module('binder')
    assert _stage_reference(module.__file__) == ctx.ref('binder')
    assert callable(getattr(module, 'ref', None)) and callable(getattr(module, 'bind', None))
    if getattr(module, 'BINDER_PORT', None) is None:
        assert Path(module.ROOT).resolve() == ctx.workspace.resolve()
    else:
        assert module.BINDER_PORT == 1
    return module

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
    point_model_ref = None
    if prep.get('point_model_preparation'):
        point_request = prep['point_model_preparation']
        validation_ref = request['point_model_validation_ref']
        validation = read(validation_ref)
        model = 'AER2024_true_Base3_054ad8556b'
        assert validation['schema'] == 'native_point_model_validation_v1'
        assert validation['model_key'] == model and validation['contract_ref'] == point_request['contract_ref']
        assert validation['all_fields_exact'] is validation['timing_gate_passed'] is \
               validation['all_downstream_prewrite_passed'] is True
        for key in ('exact_result_ref', 'timing_result_ref', 'downstream_result_ref'):
            assert read(validation[key])['status'] == 'passed'
        key = 'AER2024_true_Base3_054ad8556b_original_first5'
        assert not gate._folder(u.LANE, key).exists(), 'Point admission cannot reset an existing Base group'
        acceptance_ref = save(model+'-acceptance.json', dict(schema='performance_gate_acceptance_v1',
            lane=u.LANE, comparable_key=key, stage='compute', entry_version=core_ref['sha256'],
            max_inflight=old_pool.core['max_workers'], parallel_pilot=False,
            status='passed', correctness_passed=True, point_model_validation_ref=validation_ref))
        new_group = dict(lane=u.LANE, comparable_key=key, stage='compute',
                         acceptance_ref=acceptance_ref, baseline_ref=None)
        gate.register(u.LANE, key, core_ref['sha256'], acceptance_ref,
                      stage='compute', max_inflight=old_pool.core['max_workers'])
        groups[model] = new_group
        point_model_ref = save('point-model-admission.json', dict(
            schema='native_provider_point_model_admission_v1', author='/root', model_key=model,
            authorization_ref=point_request['authorization_ref'], contract_ref=point_request['contract_ref'],
            new_group_ref=save('point-model-group.json', new_group), validation_ref=validation_ref))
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
        if point_model_ref is not None and model == 'AER2024_true_Base3_054ad8556b':
            continue  # Genuinely new group; original groups alone require STOP/recover.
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
    if point_model_ref is not None:
        packet.update(schema='native_provider_execution_model_admission_v1',
                      model_admission_ref=point_model_ref)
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
    prior_bridge = _original_runtime_bridge(old['runtime_bridge_ref'])
    assert original_request['runtime'] == prior_bridge['old_runtime']
    assert prior_bridge['current_runtime'] == technical['old_runtime']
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
        before_checkpoint=prior_bridge['before_checkpoint'], after_checkpoint=before,
        after_head=before['ledger_sha256'], after_sequence=before['ledger_sequence'],
        old_runtime=original_request['runtime'], current_runtime=runtime,
        technical_result_ref=request['technical_result_ref'], changed_mandate_fields=[],
        all_seven_original_tables_exact=True, financial_replays=0, new_research_Source_values=0,
        new_Pure=0, new_M_N_PUBLIC=0, future_financial_authorized=False, automatic_retry=False)
    bridge_ref = save('runtime-chain.json', bridge)
    prepare_cell = ctx.function('prepare_current_cell')
    remaining = set(request['remaining_items'])
    assert remaining <= {c['item'] for c in old['cells']}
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
    if request.get('phase') in ('N', 'PUBLIC'):
        return prepare_saved_spec(ctx, request)
    """Freeze one M request with current injected identities; never signs it."""
    import re
    import subprocess
    from ..cell_spec import nas_output, pinned
    from ..cell_pipeline import reference
    u = ctx.module('utility')
    read, ref = u.read, u.ref
    assert request['phase'] == 'M' and re.fullmatch(r'AER\d{3}-\d{2}R?', request['item'])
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
    src_m = ctx.parameters.get('m_entry_implementation', 'legacy') == 'src'
    if src_m:
        assert _stage_reference(ctx.ref('m_archive')['path']) == ctx.ref('m_archive')
    m_entry = dict(ctx.stage_ref) if src_m else ctx.ref('legacy_m')
    q.update(actual_owner_PID=owner, binding_result_ref=request['binding_result_ref'],
             identity_ref=identity_ref, helper_ref=m_entry, utility_ref=ctx.ref('utility'),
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
    if src_m:
        stage.pop('entrypoint_ref')
        stage.pop('function')
        stage.update(call_style='context', module_ref=m_entry,
                     function_ref=dict(module=__name__, function='run_m', stage_version=STAGE_VERSION))
        spec['dependencies'] = deepcopy(ctx.spec['dependencies'])
        spec['parameters'] = deepcopy(ctx.parameters)
        spec['parameters']['m_preparation_call_style'] = 'src_context'
    if request.get('timing') is not None:
        stage['timing'] = deepcopy(request['timing'])
        for rule in stage['timing']['rules']:
            pinned(rule['module_ref'])
    cell['stages'] = [stage]
    # The financial stage remains the original frozen v1 entry during R13-1.
    spec.update(schema='research_cell_batch_v2' if src_m else 'research_cell_batch_v1', cells=[cell])
    if not src_m:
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


def prepare_saved_M_context(ctx, q, money, cell, request, benchmark, bridge):
    """Use exactly the successful M's frozen provider/request and inner receipt."""
    from quant_research.adapters.storage import json_value
    from quant_research.continuity.contracts import canonical_hash, environment_identity
    from quant_research.continuity.execution import prepare

    read, file_ref = _stage_read, _stage_reference
    P = ctx.workspace
    WORK = Path(ctx.parameters['working_root'])
    binding = read(money['binding_ref'])
    assert binding['schema'] == 'native_provider_execution_binding_v1'
    inventory = read(binding['jobs_ref'])
    assert inventory['schema'] == 'native_provider_execution_jobs_v2'
    job_refs = inventory['comparisons'][q['comparison_id']]['jobs']
    expected_base = {row['role']: row['actual_execution_Base'] for row in cell['true_Base']}
    native_ids = {value['account_id'] for value in cell['execution_native_full_NI'].values()}
    distinct_base = {value['account_id'] for value in expected_base.values()} - native_ids
    assert len(distinct_base) in (0, 3)
    expected_jobs = {'candidate', 'control', 'reverse'} | ({'true_Base'} if distinct_base else set())
    assert set(job_refs) == expected_jobs
    jobs = {key: read(rr) for key, rr in job_refs.items()}
    job = jobs['candidate']
    provider = job['provider']
    actual_request = job['request']
    expected_request = {**request, 'runtime': bridge.get('_saved_M_runtime', bridge['current_runtime']), 'environment': environment_identity(),
        'account_cache': str(WORK / 'storage-nas-first-20261018/aer-native-account-cache'),
        'implementation_checks': True}
    assert canonical_hash(actual_request) == canonical_hash(expected_request)
    utility = ctx.module("native_utility")
    selector = ctx.ref("selector")
    pure = read(q['pure_result_ref'])
    expected_provider = utility.native_provider(benchmark, pure['scope_ref'], selector)
    assert canonical_hash(provider) == canonical_hash(expected_provider)
    identities = []
    for key, frozen in jobs.items():
        if key == 'true_Base':
            assert frozen['lane'] == 'adaptive_etf_rotation' and frozen['computation_mode'] == 'continuity'
            assert frozen['model_key'] == 'AER2024_true_Base3_054ad8556b' and frozen['selection'] is None
            assert frozen['provider'] == benchmark and frozen['provider_sha256'] == canonical_hash(benchmark)
            mandate = actual_request['mandate']
            expected_base_request = dict(lane=actual_request['lane'], window=actual_request['window'],
                execution=mandate['execution'], constraints=mandate['constraints'], mandate=mandate,
                experiment=actual_request['experiment'], data_refs=benchmark.get('reference_refs', []),
                runtime=actual_request['runtime'], environment=actual_request['environment'],
                account_cache=actual_request['account_cache'])
            assert frozen['request'] == expected_base_request
            assert len(frozen['scenarios']) == 3 and {s['name'] for s in frozen['scenarios']} == set(expected_base)
            for scenario in frozen['scenarios']:
                assert scenario['expected_identity'] == expected_base[scenario['name']]['identity']
                assert canonical_hash(scenario['expected_identity']) == expected_base[scenario['name']]['account_id']
                assert scenario['expected_identity']['computation_files'] == \
                       {**actual_request['runtime'], 'provider': canonical_hash(benchmark)}
            continue
        assert frozen['lane'] == 'adaptive_etf_rotation' and frozen['computation_mode'] == 'native'
        assert canonical_hash(frozen['provider']) == canonical_hash(provider) == frozen['provider_sha256']
        assert canonical_hash(frozen['request']) == canonical_hash(actual_request)
        assert frozen['selection'] == {'direction': {'candidate': 0, 'control': 1, 'reverse': 2}[key], 'key': q['item']}
        assert len(frozen['scenarios']) == 3
        assert {s['name'] for s in frozen['scenarios']} == {key, key+'_cost', key+'_delay'}
        for scenario in frozen['scenarios']:
            assert canonical_hash(scenario['expected_identity']) == canonical_hash(
                cell['execution_native_full_NI'][scenario['name']]['identity'])
        identities.extend(s['expected_identity'] for s in frozen['scenarios'])
    assert len(identities) == 9 and len({canonical_hash(i) for i in identities}) == 9
    assert sorted(canonical_hash(i) for i in identities) == sorted(
        canonical_hash(row['identity']) for row in cell['execution_native_full_NI'].values())
    prepared = prepare(provider, actual_request, P, role='deployed')
    receipt = prepared['_original_benchmark_dependency_receipt']
    assert receipt['shared_runtime'] == bridge['current_runtime']
    assert canonical_hash({k: v for k, v in receipt.items() if k != 'shared_runtime'}) == \
        canonical_hash({k: v for k, v in cell['dependency_receipt'].items() if k != 'shared_runtime'})
    assert cell['dependency_receipt']['shared_runtime'] == bridge['old_runtime']
    adapter = prepared['adapter']
    assert type(adapter).__name__ == 'PeriodAER' and adapter.initial_cash == 50000
    assert adapter.item_id == q['item'] and adapter.cohort == q['cohort']
    assert adapter.role_names == cell['role_names'] and len(adapter.sessions) == 242
    assert json_value(adapter.account_jobs) == cell['account_jobs']
    assert adapter.target_directions == cell['target_directions']
    assert adapter.specs[0].to_dict() == request['experiment']
    evidence = [money['binding_ref'], binding['jobs_ref'], *job_refs.values(), ctx.ref('native_utility'), selector]
    return adapter, receipt, evidence

def read_saved_books(ctx, request):
    adapter, spec, observed = (request[k] for k in ('adapter', 'spec', 'observed'))
    account_root, numeric, output, no_financial_process = (request[k] for k in ('account_root', 'numeric', 'output', 'guard'))
    file_ref = _stage_reference
    save = _saved_book_json
    TABLES = set(ctx.parameters['account_tables'])
    """Same original numeric and full seven-book checks, reusable for finite validation."""
    from quant_research.adapters.storage import RunStore
    from quant_research import runner

    unique, rolemap, evidence = {}, {}, []
    for role, row in spec['accounts'].items():
        no_financial_process()
        identity, aid = row['identity'], row['account_id']
        rolemap[role] = aid
        if aid in unique:
            assert unique[aid]['identity'] == identity
            continue
        books, manifest = RunStore(account_root).load_account(aid, identity, required=True)
        assert set(books) == TABLES == set(adapter.account_tables)
        assert manifest['audit']['status'] == manifest['audit']['sources']['status'] == 'passed'
        assert identity['sources'] == adapter.sources
        folder = account_root / 'accounts' / aid
        raw = {name: file_ref(folder / table['file']) for name, table in manifest['tables'].items()}
        numbers = numeric(books, identity, adapter)
        assert numbers['metrics'] == observed['period_analysis'][role]['periods']['continuous']['metrics']
        numeric_ref = save(output / (aid + '-numeric.json'), numbers)
        unique[aid] = {'identity': identity, 'manifest_ref': file_ref(folder / 'manifest.json'),
            'numeric_ref': numeric_ref, 'raw_seven_table_refs': raw,
            'schemas': {name: {'columns': list(frame.columns),
                'dtypes': {str(k): str(v) for k, v in frame.dtypes.items()},
                'rows': len(frame), 'frame_identity': runner.frame_identity(frame)}
                for name, frame in books.items()}}
        evidence.extend([unique[aid]['manifest_ref'], *raw.values(), numeric_ref])
    assert set(unique) == set(rolemap.values())
    assert len(rolemap) == 12 and len(unique) == len({row['account_id'] for row in spec['accounts'].values()})
    return unique, rolemap, evidence

def _saved_book_json(path, value):
    from quant_research.adapters.storage import json_value
    assert not path.exists(), "Keep the prior N result or failure; no overwrite/retry"
    path.write_text(json.dumps(json_value(value), ensure_ascii=False, indent=2,
        allow_nan=False) + "\n", encoding="utf-8")
    return _stage_reference(path)

def run_n(ctx, request):
    """Original saved-N checks and original numeric; no account execution."""
    preflight_saved_stage(ctx, request)
    import hashlib
    import importlib.util
    P = ctx.workspace
    WORK = Path(ctx.parameters['working_root'])
    READBACK = Path(ctx.parameters['readback_root'])
    GATE_ROOT = Path(ctx.parameters['gate_root'])
    RUN, START = ctx.parameters['run_id'], ctx.parameters['started_at']
    GUARD_SHA = ctx.ref('guard')['sha256']
    ORIGINAL_NUMERIC = Path(ctx.ref('numeric')['path'])
    ENTRY_FILE = Path(_stage_entry_reference(ctx, 'legacy_n')['path'])
    original_numeric = lambda: _original_numeric(ctx)
    def file_ref(path):
        path = Path(path).resolve(strict=True)
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        return {"path": str(path), "sha256": digest.hexdigest(), "bytes": path.stat().st_size}

    def checked(ref):
        """New Root authority/CP/output references always have all three fields."""
        assert type(ref) is dict and set(ref) == {"path", "sha256", "bytes"}
        assert file_ref(ref["path"]) == ref
        return Path(ref["path"]).resolve(strict=True)

    def read(ref):
        return json.loads(checked(ref).read_text(encoding="utf-8-sig"))

    def read_saved(ref):
        """Existing session/campaign nested refs are path/SHA with optional bytes."""
        assert type(ref) is dict and set(ref) in (
            {"path", "sha256"}, {"path", "sha256", "bytes"})
        path = Path(ref["path"])
        if not path.is_file():
            assert path.suffix.lower() != ".py", "Restore exact Python suffix before import"
            from quant_research.continuity.contracts import verify_ref
            path = verify_ref(ref, P)
        actual = file_ref(path)
        assert actual["sha256"] == ref["sha256"]
        assert "bytes" not in ref or actual["bytes"] == ref["bytes"]
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def save(path, value):
        from quant_research.adapters.storage import json_value
        assert not path.exists(), "Keep the prior N result or failure; no overwrite/retry"
        path.write_text(json.dumps(json_value(value), ensure_ascii=False, indent=2,
            allow_nan=False) + "\n", encoding="utf-8")
        return file_ref(path)

    def checkpoint(ledger, status, compact, revision):
        from quant_research.continuity.contracts import canonical_hash
        return {"ledger_sha256": status["sha256"],
                "ledger_sequence": status["sequence"],
                "full_state_sha256": canonical_hash(status["state"]),
                "metadata_body_sha256": canonical_hash(compact),
                "session_revision": revision, "Source_version": status['state']['active_version'],
                "run_id": compact["run_id"], "started_at": compact["started_at"],
                "comparisons": len(compact["comparisons"]),
                "deliveries": len(compact["deliveries"])}

    def guard_for(q):
        assert q["guard31_ref"]["sha256"] == GUARD_SHA
        assert q["guard31_ref"] == ctx.ref("guard")
        checked(q["guard31_receipt_ref"])
        module = ctx.module("guard")
        module.configure_inspected_receipt(q["guard31_receipt_ref"])
        assert Path(module.RECEIPT).resolve(strict=True) == checked(q["guard31_receipt_ref"])
        module.no_financial_process()
        return module.no_financial_process

    def main(request_ref):
        assert not sys.flags.optimize and Path.cwd().resolve() == P.resolve()
        from quant_research.adapters.central import CentralStore
        from quant_research.adapters.storage import RunStore, Snapshot, json_value, write_json
        from quant_research.continuity import session
        from quant_research.continuity.central_ledger import MySQLResearchLedger
        from quant_research.continuity.contracts import (
            canonical_hash, runtime_identity, environment_identity)
        from quant_research.continuity.execution import prepare
        from quant_research.adapters.performance_gate import PerformanceGate
        from quant_research.core.nas_paths import resolved_nas_unc
        from quant_research import runner
        archive = ctx.function("archive")

        q = read(request_ref)
        assert q["schema"] == "Root_AER_original2024_one_saved_N_v1" and q["author"] == "/root"
        assert type(q["item"]) is str and q["item"].startswith("AER")
        assert q["cohort"] == "cash_start_2024" and type(q["Source_version"]) is int and q["Source_version"] >= 185
        assert q["Root_saved_read_authorized"] is True and q["Root_actual_single_research_PID"] == os.getpid()
        assert all(q[k] is False for k in ("funds_authorized", "Source_authorized",
            "Pure_authorized", "PUBLIC_authorized", "automatic_retry",
            "automatic_next_cell", "scientific_promotion", "production_change"))
        assert q["human_seconds"] is None
        assert q["reader_ref"] == file_ref(ENTRY_FILE)
        assert q["original_numeric_ref"] == file_ref(ORIGINAL_NUMERIC)
        profile = read(q["performance_profile_ref"])
        assert profile["schema"] == "AER_original2024_saved_numeric_profile_v1"
        assert profile["lane"] == "adaptive_etf_rotation"
        assert profile["stage"] == "saved_numeric" and profile["max_inflight"] == 1
        assert profile["parallel_pilot"] is False and profile["baseline_ref"] is None
        assert profile["reader_ref"] == q["reader_ref"]
        assert profile["original_numeric_ref"] == q["original_numeric_ref"]
        assert profile["Source_version"] == q["Source_version"]
        assert profile["entry_version"] == q["reader_ref"]["sha256"]
        assert profile["comparable_key"] == "AER_original2024_12roles9pairs_saved_seven_books_v1"
        assert resolved_nas_unc(profile["gate_root"]) == resolved_nas_unc(GATE_ROOT)
        acceptance = read(profile["acceptance_ref"])
        assert all(acceptance.get(key) == value for key, value in {
            "schema": "performance_gate_acceptance_v1",
            "lane": profile["lane"], "comparable_key": profile["comparable_key"],
            "stage": profile["stage"], "entry_version": profile["entry_version"],
            "max_inflight": 1, "parallel_pilot": False,
            "status": "passed", "correctness_passed": True}.items())
        assert acceptance['reader_ref'] == q['reader_ref']
        assert acceptance['original_numeric_ref'] == q['original_numeric_ref']
        no_financial_process = guard_for(q)
        numeric = original_numeric()

        code_fact = read(q["current_code_fact_ref"])
        assert code_fact["code_identity"] == q["current_code_identity"] == runner.code_identity()
        assert code_fact["runtime_identity"] == q["current_runtime_identity"] == runtime_identity()
        assert code_fact["environment_identity"] == environment_identity()
        assert profile["runtime_identity"] == runtime_identity()
        assert profile["environment_identity"] == environment_identity()
        store = CentralStore()
        ledger = MySQLResearchLedger("adaptive_etf_rotation", workspace=P, store=store)
        status = ledger.status()
        compact, _, revision = session.load_session(
            ledger, state=status["state"], materialize_accounts=False)
        assert status["state"]["active_version"] == q["Source_version"]
        assert ledger._preflight(status["state"])["status"] == "passed"
        assert compact["status"] == "active" and compact["scope"] == "historical_supplement"
        assert (compact["run_id"], compact["started_at"]) == (RUN, START)
        assert not status["state"].get("lease") and not status["state"].get("pending") and not compact.get("pending")
        assert not any(t["status"] in ("planned", "running", "retryable")
                       for t in status["state"]["trials"].values())
        session.require_session(ledger, status["state"])  # Saved N is non-batch; preserve active/hour STOP.
        before = checkpoint(ledger, status, compact, revision)
        assert read(q["current_checkpoint_ref"])["checkpoint"] == before
        assert q["current_checkpoint"] == before
        mandate = read(q["current_mandate_ref"])
        provider = read(q["current_provider_ref"])
        assert mandate == ledger.mandate(status["state"])
        assert mandate["benchmarks"][mandate["target"]] == provider
        assert mandate["execution"]["initial_cash"] == 50000

        pure = read(q["pure_result_ref"])
        assert type(pure["status"]) is str and pure["status"].startswith("actual_")
        assert pure["status"].endswith("_PUBLIC_Pure_original_frames_and_final_Base_NI_NOT_admitted")
        validate = ctx.function("metadata_validator")
        assert acceptance['metadata_validator_ref'] == ctx.ref('metadata_validator')
        validate(pure, _stage_read(q['runtime_bridge_ref'])['Source_version'])
        assert pure["financial_calls"] == pure["PUBLIC_registration_calls"] == 0
        assert pure["authority_ref"] == q["pure_authority_ref"]
        cell = next(row for row in pure["rows"] if row["item"] == q["item"]
                    and row["cohort"] == q["cohort"])
        assert sum(row["item"] == q["item"] and row["cohort"] == q["cohort"]
                   for row in pure["rows"]) == 1
        authority = read(q["pure_authority_ref"])
        entry = next(row for row in authority["requests"] if row["item"] == q["item"]
                     and row["cohort"] == q["cohort"])
        request = read(entry["request_ref"])
        bridge = _effective_runtime_bridge(ctx, q['runtime_bridge_ref'])
        assert bridge['author'] == '/root'
        assert bridge['status'] == 'passed_original_AER_runtime_chain'
        assert bridge['old_runtime'] == request['runtime'] and bridge['current_runtime'] == runtime_identity()
        assert bridge['after_checkpoint']['Source_version'] == q['Source_version']
        assert bridge['after_head'] == status['sha256'] and bridge['after_sequence'] == status['sequence']
        assert bridge['changed_mandate_fields'] == [] and bridge['all_seven_original_tables_exact'] is True
        assert bridge['financial_replays'] == bridge['new_research_Source_values'] == bridge['new_Pure'] == bridge['new_M_N_PUBLIC'] == 0
        assert bridge['future_financial_authorized'] is bridge['automatic_retry'] is False
        assert request["mandate"] == mandate
        request = {**request, 'runtime': runtime_identity()}
        assert q["ordinary_catalog_ref"] == read_saved(pure["plan_ref"])["ordinary_catalog_ref"]
        assert request["experiment"] == read_saved(q["ordinary_catalog_ref"])["items"][q["item"]]["experiment"]
        assert cell["candidate_id"] == q["candidate_id"]

        money = read(q["money_result_ref"])
        _require_saved_checkpoint(ctx, money['after_checkpoint'], before)
        assert money['runtime_bridge_ref'] == q['runtime_bridge_ref']
        assert money['binding_ref'] == compact['provider_execution_ref']
        assert money['Pure_ref'] == q['pure_result_ref']
        money_archive = read(q["money_archive_ref"])
        summary = read(q["money_summary_ref"])
        token = read(q["Root_actual_M_read_token_ref"])
        assert money_archive["status"] == "passed"
        # The ordinary archive API's nested proof_ref is path/SHA, optionally bytes.
        proof = money_archive["proof_ref"]
        assert set(proof) in ({"path", "sha256"}, {"path", "sha256", "bytes"})
        assert Path(proof["path"]).resolve(strict=True) == checked(q["money_result_ref"])
        assert proof["sha256"] == q["money_result_ref"]["sha256"]
        assert "bytes" not in proof or proof["bytes"] == q["money_result_ref"]["bytes"]
        assert type(money["status"]) is str and (
            money["status"] == "completed" or money["status"].startswith(
                ("passed", "machine_material_complete")))
        assert money.get("item", money.get("item_id")) == q["item"]
        assert money.get("cohort", q["cohort"]) == q["cohort"]
        assert money.get("candidate_id", q["candidate_id"]) == q["candidate_id"]
        assert money.get("comparison_id", money.get("delivery_comparison_id")) == q["comparison_id"]
        assert money.get("summary_ref", q["money_summary_ref"]) == q["money_summary_ref"]
        assert token["author"] == "/root"
        assert token["money_result_ref"] == q["money_result_ref"]
        assert token["money_summary_ref"] == q["money_summary_ref"]
        assert token["pure_result_ref"] == q["pure_result_ref"]
        assert token["comparison_id"] == q["comparison_id"]
        assert token["Root_actual_M_full_NI_and_metadata_read"] is True
        assert token["all_raw_rows_manually_recomputed"] is False
        assert summary["comparison_id"] == q["comparison_id"]
        assert summary["complete"] is summary["eligible"] is True and not summary["errors"]
        spec = read_saved(summary["comparison_spec_ref"])
        observed = read_saved(summary["observed_ref"])
        native = read_saved(summary["result_ref"])
        assert spec["comparison_id"] == q["comparison_id"]
        assert observed["complete"] is True and not observed["errors"]
        assert native["status"] == "completed" and native["delivery_comparison_id"] == q["comparison_id"]
        assert len(spec["accounts"]) == 12 and len(spec["pairs"]) == len(observed["comparisons"]) == 9
        assert spec["candidate_id"] == cell["candidate_id"] and spec["item_id"] == q["item"]
        expected = {role: row for role, row in cell["execution_native_full_NI"].items()}
        expected.update({row["role"]: row["actual_execution_Base"] for row in cell["true_Base"]})
        assert len(expected) == 12 and set(spec['accounts']) == set(expected)
        assert set(spec["accounts"]) == set(expected)
        for role, row in spec["accounts"].items():
            assert row["identity"] == expected[role]["identity"]
            assert row["account_id"] == expected[role]["account_id"] == canonical_hash(row["identity"])
        account_root = Path(spec["account_root"]).resolve(strict=True)
        assert account_root.is_relative_to(WORK)
        assert native["accounts"] and native["base_accounts"]
        raw_roles = [*native["accounts"].values(), *native["base_accounts"].values()]
        assert len(raw_roles) == len(spec["accounts"])
        assert {row["account_id"] for row in raw_roles} == {
            row["account_id"] for row in spec["accounts"].values()}

        output = Path(q["output_root"]).resolve()
        assert output.is_relative_to(WORK) and not output.exists()
        output.mkdir(parents=True)
        started_utc = datetime.now(timezone.utc).isoformat()
        tick, cpu = time.perf_counter(), time.process_time()
        performance = PerformanceGate(profile["gate_root"])
        decision = performance.register(profile["lane"], profile["comparable_key"],
            profile["entry_version"], profile["acceptance_ref"],
            stage="saved_numeric", max_inflight=1)
        assert decision["allowed"]
        reservation = performance.reserve(profile["lane"], profile["comparable_key"],
            "AER-original2024-" + q["item"] + "-saved-N-" + str(os.getpid()),
            profile["entry_version"], cell_id=q["comparison_id"],
            pilot=decision["pilot_only"], max_inflight=1)
        completed_result = None
        try:
            with Snapshot.reuse_scope():
                # The original reader prepared market context but never replayed or audited accounts.
                adapter, actual_receipt, preparation_refs = prepare_saved_M_context(
                    ctx, q, money, cell, request, provider, bridge)
                evidence = [
                    request_ref, q["reader_ref"], q["original_numeric_ref"],
                    q["guard31_ref"], q["guard31_receipt_ref"],
                    q["current_checkpoint_ref"], q["current_code_fact_ref"],
                    q["pure_result_ref"], q["pure_authority_ref"],
                    q["money_result_ref"], q["money_archive_ref"], q["money_summary_ref"],
                    q["Root_actual_M_read_token_ref"], summary["comparison_spec_ref"],
                    summary["observed_ref"], summary["result_ref"], *preparation_refs]
                preparation_ref = save(output / 'exact-successful-M-preparation.json', {
                    'status': 'passed', 'inner_dependency_receipt': actual_receipt,
                    'preparation_refs': preparation_refs, 'no_financial_replay': True})
                unique, rolemap, book_refs = read_saved_books(ctx, dict(
                    adapter=adapter, spec=spec, observed=observed, account_root=account_root,
                    numeric=numeric, output=output, guard=no_financial_process))
                evidence.extend([preparation_ref, *book_refs])
                role_summaries = observed["account_summary"]["roles"]
                assert set(role_summaries) == set(rolemap)
                full_new = {
                    role: {"periods": row["periods"], "signal_start": row["signal_start"],
                           "first_execution": row["first_execution"],
                           "new_rule_status": row["new_rule_status"]}
                    for role, row in role_summaries.items()}
                assert all("full_cohort" in row["periods"] for row in full_new.values())
                after_status = ledger.status()
                after_compact, _, after_revision = session.load_session(
                    ledger, state=after_status["state"], materialize_accounts=False)
                assert after_status == status and after_compact == compact and after_revision == revision
                assert checkpoint(ledger, after_status, after_compact, after_revision) == before
                no_financial_process()
                result = save(output / "result.json", {
                    "status": "passed_saved_original_seven_books_pending_independent_economic_review",
                    "item": q["item"], "cohort": q["cohort"], "candidate_id": q["candidate_id"],
                    "comparison_id": q["comparison_id"], "Source_version": q["Source_version"],
                    "runtime_bridge_ref": q['runtime_bridge_ref'],
                    "origin_Source_version": 180, "run_id": RUN, "started_at": START,
                    "before_checkpoint": before, "after_checkpoint": before,
                    "money_result_ref": q["money_result_ref"],
                    "summary_ref": q["money_summary_ref"],
                    "pure_result_ref": q["pure_result_ref"],
                    "unique_accounts": unique, "role_to_account": rolemap,
                    "unique_account_count": len(unique), "physical_table_count": 7 * len(unique),
                    "role_count": len(rolemap), "pair_count": len(spec["pairs"]),
                    "all_pairs": observed["comparisons"],
                    "all_role_summaries": role_summaries,
                    "all_role_full_cohort_and_new_rule": full_new,
                    "full_original_period_analysis_ref": summary["observed_ref"],
                    "original_fixed_market_stages": {
                        role: {k: v for k, v in periods["periods"].items()
                               if k.startswith("regime_")}
                        for role, periods in observed["period_analysis"].items()},
                    "inference": native["inference"], "qualification": native["qualification"],
                    "seven_table_original_refs": evidence,
                    "financial_calls": 0, "new_audit_calls": 0, "Source_changes": 0,
                    "research_ledger_writes": 0, "PUBLIC_calls": 0,
                     "performance_profile_ref": q["performance_profile_ref"],
                    "independent_review_complete": False,
                    "scientific_promotion": False, "automatic_retry": False,
                    "automatic_next_cell": False, "human_seconds": None})
            clock = save(output / "clock.json", {
                "UTC": datetime.now(timezone.utc).isoformat(),
                "saved_N_stage_started_UTC": started_utc,
                "saved_N_wall_seconds_before_archive": time.perf_counter() - tick,
                "CPU_seconds": time.process_time() - cpu,
                "financial_calls": 0, "human_seconds": None})
            back = READBACK / output.parent.parent.name / output.parent.name / output.name
            assert not back.exists()
            archive(store, [result, clock, q['runtime_bridge_ref'], *evidence], back, output / "archive.json",
                    {"proof_ref": session.reference(checked(result)),
                     "actual_agent_reviews": 0, "financial_calls": 0})
            archive_ref = file_ref(output / "archive.json")
            assert read(archive_ref)["status"] == "passed"
            link_path = Path(q["local_result_ref_path"]).resolve()
            assert link_path.is_relative_to(P / "artifacts") and link_path.parent.is_dir()
            assert not link_path.exists()
            save(link_path, {"result_ref": result,
                             "archive_ref": archive_ref,
                             "clock_ref": clock})
            completed_result = result
        except BaseException:
            failure_ref = save(output / "failure.json", {
                "traceback": traceback.format_exc(), "financial_calls": 0,
                "new_audit_calls": 0, "automatic_retry": False})
            wall = max(time.perf_counter() - tick, 1e-9)
            failure_clock = save(output / "performance-clock.json", {
                "started_UTC": started_utc, "finished_UTC": datetime.now(timezone.utc).isoformat(),
                "saved_N_wall_seconds_through_failure": wall,
                "CPU_seconds": time.process_time() - cpu, "human_seconds": None})
            observation = save(output / "performance-observation.json", {
                "schema": "performance_gate_observation_v1", **reservation,
                "stage": "saved_numeric", "entry_version": profile["entry_version"],
                "status": "failed", "wall_seconds": wall, "correctness_passed": False,
                "observation_complete": True, "failure_code": "saved_numeric_failed",
                "failure_ref": failure_ref, "clock_ref": failure_clock,
                "Root_wait_in_this_observation": False})
            performance.observe(reservation, status="failed", wall_seconds=wall,
                correctness_passed=False, observation_complete=True,
                evidence_ref=observation, failure_code="saved_numeric_failed")
            raise
        wall = max(time.perf_counter() - tick, 1e-9)
        completion_clock = save(output / "performance-clock.json", {
            "started_UTC": started_utc, "finished_UTC": datetime.now(timezone.utc).isoformat(),
            "saved_N_wall_seconds_through_archive_and_local_ref": wall,
            "CPU_seconds": time.process_time() - cpu, "human_seconds": None})
        observation = save(output / "performance-observation.json", {
            "schema": "performance_gate_observation_v1", **reservation,
            "stage": "saved_numeric", "entry_version": profile["entry_version"],
            "status": "completed", "wall_seconds": wall, "correctness_passed": True,
            "observation_complete": True, "failure_code": None,
            "result_ref": completed_result, "clock_ref": completion_clock,
            "Root_wait_in_this_observation": False})
        final_decision = performance.observe(reservation, status="completed", wall_seconds=wall,
            correctness_passed=True, observation_complete=True, evidence_ref=observation)
        save(output / "performance-decision.json", final_decision)
        print(json.dumps({"result_ref": completed_result,
            "archive_ref": file_ref(output / "archive.json"),
            "performance_observation_ref": observation,
            "performance_decision": final_decision, "STOP": True}, ensure_ascii=False), flush=True)
        return read(completed_result)

    assert request == read(ctx.stage['request_ref'])
    return main(ctx.stage['request_ref'])


def bind_public(ctx, request):
    """Original one-cell PUBLIC orchestration and live gates; dependencies pinned."""
    preflight_saved_stage(ctx, request)
    import hashlib
    import importlib.util
    P = ctx.workspace
    W = Path(ctx.parameters['working_root'])
    H = Path(ctx.ref('binder')['path']).parent
    GATE_ROOT = Path(ctx.parameters['gate_root'])
    PUBLIC_KEY = ctx.parameters['public_comparable_key']
    PUBLIC_STAGE = 'saved_economic_PUBLIC'
    LANE = ctx.cell['lane']
    RUN, START = ctx.parameters['run_id'], ctx.parameters['started_at']
    BINDER, ARCHIVER, GUARD = (Path(ctx.ref(name)['path']) for name in ('binder', 'public_archive', 'guard'))
    BINDER_SHA, ARCHIVER_SHA, GUARD_SHA = (ctx.ref(name)['sha256'] for name in ('binder', 'public_archive', 'guard'))
    ENTRY_FILE = Path(_stage_entry_reference(ctx, 'legacy_public')['path'])
    def ref(path):
        path = Path(path).resolve(strict=True)
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1048576), b''):
                digest.update(block)
        return {'path': str(path), 'sha256': digest.hexdigest(), 'bytes': path.stat().st_size}

    def checked(row):
        assert type(row) is dict and set(row) == {'path', 'sha256', 'bytes'}
        assert type(row['bytes']) is int and row['bytes'] > 0
        assert ref(row['path']) == row
        return Path(row['path'])

    def read(row):
        return json.loads(checked(row).read_text('utf-8-sig'))

    def nested_proof(proof, actual):
        """An original archive/API may use path+SHA without a bytes field."""
        assert type(proof) is dict and set(proof) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
        assert Path(proof['path']).resolve(strict=True) == checked(actual).resolve(strict=True)
        assert proof['sha256'] == actual['sha256']
        assert 'bytes' not in proof or proof['bytes'] == actual['bytes']

    def point(status, body, revision, canonical_hash):
        return {'Source_version': status['state']['active_version'],
            'ledger_sha256': status['sha256'], 'ledger_sequence': status['sequence'],
            'full_state_sha256': canonical_hash(status['state']),
            'run_id': body['run_id'], 'started_at': body['started_at'],
            'comparisons': len(body['comparisons']), 'deliveries': len(body['deliveries']),
            'session_revision': revision, 'metadata_body_sha256': canonical_hash(body)}

    def family_review_complete(first):
        legacy = first.get('actual_Agent_and_Root_economic_reviews_completed') is True
        solo = (first.get('actual_Root_solo_economic_review_completed') is True and
                first.get('review_mode') == 'root_solo_user_authorized' and
                first.get('independent_reviewer') is False)
        return legacy or solo

    def verify_solo_review(q, adoption, typed, policy):
        assert policy['schema'] == 'Root_solo_economic_review_user_policy_v1'
        assert policy['author'] == '/root'
        assert policy['user_requires_no_subagents'] is True
        assert policy['review_mode'] == adoption['review_mode'] == 'root_solo_user_authorized'
        assert policy['independent_reviewer'] is adoption['independent_reviewer'] is False
        assert adoption['M_ref'] == typed['M_ref'] == q['M_ref']
        assert adoption['N_ref'] == typed['N_ref'] == q['N_ref']
        assert typed['schema'] == 'Root_solo_complete_financial_review_verification_v1'
        assert typed['author'] == '/root' and typed['status'] == 'passed'
        assert typed['analysis_ref'] == q['Root_analysis_ref']
        assert typed['review_ref'] == q['Root_review_ref']
        assert typed['full_original_NI_numeric_metadata_reviewed'] is True
        assert typed['all_financial_fields_typed_exact'] is True
        assert typed['financial_differences'] == [] and typed['scientific_promotion'] is False
        assert typed['new_funds'] == 0 and typed['new_subagents'] == 0
        assert adoption['new_subagents'] == 0
        assert not any(key.startswith('Agent_') for key in q)

    def verify_first_saved_N_profile_transition(first, numeric, technical):
        """Keep the original first closure and verify a technical-only N transition."""
        old_ref, current_ref = first['saved_N_performance_profile_ref'], numeric['performance_profile_ref']
        if old_ref == current_ref:
            return
        import ast
        previous, current = read(old_ref), read(current_ref)
        for key in ('schema', 'lane', 'stage', 'comparable_key', 'max_inflight', 'parallel_pilot', 'baseline_ref', 'original_numeric_ref'):
            assert previous[key] == current[key], 'First saved-N financial/clock contract changed: ' + key
        assert previous['Source_version'] == first['Source_version'] == technical['before_checkpoint']['Source_version']
        assert current['Source_version'] == technical['Source_version'] == numeric['Source_version']
        assert current['runtime_identity'] == technical['current_runtime']
        assert checked(previous['original_numeric_ref']) == checked(current['original_numeric_ref'])
        acceptance = read(current['acceptance_ref'])
        assert acceptance['correctness_passed'] is True and acceptance['status'] == 'passed'
        assert acceptance['entry_version'] == current['entry_version'] == current['reader_ref']['sha256']
        assert current['entry_version'] != previous['entry_version']
        functions = ('original_numeric', 'prepare_saved_M_context', 'read_original_books')
        old_tree = ast.parse(checked(previous['reader_ref']).read_text(encoding='utf-8-sig'))
        backend_ref = current['reader_ref']
        if backend_ref == ctx.stage_ref:
            _require_migration_admission(ctx, acceptance)
            backend_ref = ctx.ref('legacy_n')
        new_tree = ast.parse(checked(backend_ref).read_text(encoding='utf-8-sig'))
        for name in functions:
            old = [n for n in old_tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
            new = [n for n in new_tree.body if isinstance(n, ast.FunctionDef) and n.name == name]
            assert len(old) == len(new) == 1 and ast.dump(old[0], include_attributes=False) == ast.dump(new[0], include_attributes=False), name

    def run(request_path, request_sha, request_bytes):
        outer_tick, outer_cpu = time.perf_counter(), time.process_time()
        assert __debug__ and not sys.flags.optimize
        assert Path.cwd().resolve() == P
        assert Path(sys.executable).resolve() == Path(ctx.parameters['python_executable']).resolve()
        assert Path(os.environ['PYTHONPATH']).resolve() == P/'src'
        assert os.environ['PYTHONHASHSEED'] == '20261020'
        assert all(os.environ[name] == '1' for name in
                   ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
        qref = {'path': str(request_path), 'sha256': request_sha, 'bytes': request_bytes}
        q = read(qref)
        required = {'schema', 'author', 'actual_owner_PID', 'helper_ref', 'guard_receipt_ref',
            'identity_ref', 'technical_result_ref', 'Pure_ref', 'Root_Pure_adoption_ref',
            'binding_ref', 'M_ref', 'M_archive_ref', 'N_ref', 'N_archive_ref',
            'Root_M_read_token_ref', 'Root_prior_seal_ref', 'review_policy_ref',
            'Root_analysis_ref', 'Root_review_ref',
            'Root_typed_verification_ref', 'adoption_ref', 'adoption_archive_ref',
            'performance_profile_ref',
            'item', 'cohort', 'first_family_closure_ref', 'output_leaf', 'material_leaf',
            'tag', 'Root_actual_M_N_full_NI_and_reviews_read',
            'Root_prior_and_full_typed_solo_review_read',
            'Root_context_read_authorized', 'PUBLIC_authorized', 'financial_calls_authorized',
            'new_Source_Pure_M_N_authorized', 'automatic_retry',
            'future_financial_authorized', 'scientific_promotion'}
        assert set(q) == required and q['schema'] == 'Root_AER_original2024_one_saved_review_PUBLIC_solo_bootstrap_v1'
        assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
        assert q['helper_ref'] == ref(ENTRY_FILE) and q['cohort'] == 'cash_start_2024'
        assert q['Root_actual_M_N_full_NI_and_reviews_read'] is True
        assert q['Root_prior_and_full_typed_solo_review_read'] is True
        assert q['Root_context_read_authorized'] is True
        assert all(q[key] is False for key in ('PUBLIC_authorized', 'financial_calls_authorized',
            'new_Source_Pure_M_N_authorized', 'automatic_retry',
            'future_financial_authorized', 'scientific_promotion'))
        assert ref(GUARD)['sha256'] == GUARD_SHA
        guard_module = ctx.module('guard')
        guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
        guard = guard_module.no_financial_process
        guard()

        pure, money, numeric = read(q['Pure_ref']), read(q['M_ref']), read(q['N_ref'])
        money_archive, numeric_archive = read(q['M_archive_ref']), read(q['N_archive_ref'])
        adoption, adoption_archive = read(q['adoption_ref']), read(q['adoption_archive_ref'])
        prior, policy = read(q['Root_prior_seal_ref']), read(q['review_policy_ref'])
        typed = read(q['Root_typed_verification_ref'])
        root_analysis = read(q['Root_analysis_ref'])
        # User explicitly requires Root solo review; no new Agent report is claimed.
        checked(q['Root_review_ref'])
        technical = _effective_runtime_bridge(ctx, q['technical_result_ref'])
        identity = read(q['identity_ref'])
        pure_adoption = read(q['Root_Pure_adoption_ref'])
        m_token = read(q['Root_M_read_token_ref'])
        profile = read(q['performance_profile_ref'])
        assert technical['author'] == '/root'
        assert technical['status'] == 'passed_original_AER_runtime_chain'
        assert technical['after_checkpoint']['Source_version'] == technical['Source_version'] >= 185
        assert technical['changed_mandate_fields'] == [] and technical['all_seven_original_tables_exact'] is True
        assert technical['financial_replays'] == technical['new_research_Source_values'] == technical['new_M_N_PUBLIC'] == technical['new_Pure'] == 0
        assert technical['future_financial_authorized'] is technical['automatic_retry'] is False
        assert money['runtime_bridge_ref'] == numeric['runtime_bridge_ref'] == q['technical_result_ref']
        validate = ctx.function('metadata_validator')
        assert read(profile['acceptance_ref'])['metadata_validator_ref'] == ctx.ref('metadata_validator')
        validate(pure, _stage_read(q['technical_result_ref'])['Source_version'])
        assert pure['financial_calls'] == pure['PUBLIC_registration_calls'] == 0
        assert pure_adoption['author'] == '/root' and pure_adoption['Pure_result_ref'] == q['Pure_ref']
        assert pure_adoption['actual_full_NI_read_and_adopted'] is True
        selected = [row for row in pure['rows'] if row['item'] == q['item'] and row['cohort'] == q['cohort']]
        assert len(selected) == 1 and len(pure['rows']) == 5
        cell = selected[0]
        first_item = pure['rows'][0]['item']
        assert first_item.endswith('-01') and q['item'].split('-')[0] == first_item.split('-')[0]
        if q['item'] == first_item:
            assert q['first_family_closure_ref'] is None
        else:
            first = read(q['first_family_closure_ref'])
            assert first['author'] == '/root' and first['item'] == first_item
            assert first['cohort'] == q['cohort'] and first['Source_version'] in (technical['Source_version'], technical['before_checkpoint']['Source_version'])
            assert first['status'] == 'passed_actual_first2024_economic_PUBLIC_and_NAS'
            assert family_review_complete(first)
            assert first['actual_economic_PUBLIC_binding_completed'] is True
            assert first['new_funds'] == first['Source_changes'] == 0
            assert first['future_financial_authorized'] is first['scientific_promotion'] is False
            for key in ('Root_adoption_ref', 'PUBLIC_result_ref', 'PUBLIC_archive_ref', 'NAS_six_archive_ref'):
                read(first[key])
            first_public, first_archive, six = (read(first[key]) for key in
                ('PUBLIC_result_ref', 'PUBLIC_archive_ref', 'NAS_six_archive_ref'))
            assert first_public['actual_reviewed_comparisons'] == 1 and first_public['new_funds'] == 0
            assert first_archive['status'] == six['status'] == 'passed' and six['files'] == 6
            nested_proof(first_archive['proof_ref'], first['PUBLIC_result_ref'])
            if first['PUBLIC_performance_profile_ref'] != q['performance_profile_ref']:
                assert first['PUBLIC_performance_profile_ref'] == policy['previous_PUBLIC_profile_ref']
                assert read(policy['previous_PUBLIC_profile_ref'])['entry_version'] == policy['previous_PUBLIC_helper_ref']['sha256']
                assert policy['same_PUBLIC_comparable_key'] == PUBLIC_KEY
                checked(policy['previous_PUBLIC_helper_ref'])
            verify_first_saved_N_profile_transition(first, numeric, technical)
            first_decision = read(first['PUBLIC_performance_decision_ref'])
            assert first_decision['allowed'] is True and first_decision['block'] is None
        assert money['schema'] == 'Root_AER_original_one_Pool_M_result_v1'
        assert money['status'] == 'passed_STOP_before_saved_N_Root_six_independent_review_and_PUBLIC'
        assert money['item'] == numeric['item'] == q['item']
        assert money['cohort'] == numeric['cohort'] == q['cohort']
        assert money['candidate_id'] == numeric['candidate_id'] == cell['candidate_id']
        assert money['comparison_id'] == numeric['comparison_id']
        assert money['Pure_ref'] == q['Pure_ref'] and money['binding_ref'] == q['binding_ref']
        assert money['financial_stage_calls'] == 1 and money['N_calls'] == money['PUBLIC_calls'] == 0
        assert money_archive['status'] == numeric_archive['status'] == 'passed'
        nested_proof(money_archive['proof_ref'], q['M_ref'])
        nested_proof(numeric_archive['proof_ref'], q['N_ref'])
        assert numeric['status'] == 'passed_saved_original_seven_books_pending_independent_economic_review'
        assert (numeric['Source_version'], numeric['origin_Source_version']) == (technical['Source_version'], 180)
        assert (numeric['run_id'], numeric['started_at']) == (RUN, START)
        assert numeric['money_result_ref'] == q['M_ref']
        assert numeric['summary_ref'] == money['summary_ref']
        assert numeric['pure_result_ref'] == q['Pure_ref']
        assert numeric['role_count'] == 12 and numeric['pair_count'] == 9
        assert numeric['unique_account_count'] == len(numeric['unique_accounts'])
        assert numeric['financial_calls'] == numeric['PUBLIC_calls'] == 0
        assert m_token['author'] == '/root' and m_token['money_result_ref'] == q['M_ref']
        assert m_token['money_summary_ref'] == money['summary_ref']
        assert m_token['pure_result_ref'] == q['Pure_ref']
        assert m_token['comparison_id'] == money['comparison_id']
        assert m_token['Root_actual_M_full_NI_and_metadata_read'] is True
        assert adoption['schema'] == 'Root_AER_original2024_solo_economic_adoption_v1'
        assert adoption['author'] == '/root' and adoption['status'] == 'passed'
        assert adoption['lane'] == LANE and adoption['run_id'] == RUN
        assert adoption['item'] == q['item'] and adoption['cohort'] == q['cohort']
        assert adoption['M_ref'] == q['M_ref'] and adoption['N_ref'] == q['N_ref']
        assert adoption['Root_prior_seal_ref'] == q['Root_prior_seal_ref']
        assert adoption['review_policy_ref'] == q['review_policy_ref']
        assert adoption['review_mode'] == 'root_solo_user_authorized'
        assert adoption['typed_verification_ref'] == q['Root_typed_verification_ref']
        assert adoption['Root_six_and_original_financial_material_reviewed'] is True
        assert adoption['Root_actual_full_M_N_analysis_MD_and_typed_read_and_adopted'] is True
        assert adoption['PUBLIC_calls_so_far'] == adoption['new_funds'] == 0
        assert adoption['scientific_promotion'] is False
        assert type(prior) is dict and prior['author'] == '/root'
        verify_solo_review(q, adoption, typed, policy)
        assert type(root_analysis) is dict and root_analysis
        assert typed['status'] == 'passed'
        assert adoption_archive['status'] == 'passed'
        nested_proof(adoption_archive['proof_ref'], q['adoption_ref'])
        assert len(adoption['binding_rows']) == 1
        row = adoption['binding_rows'][0]
        assert row['item'] == q['item'] and row['cohort'] == q['cohort']
        assert row['comparison_id'] == money['comparison_id']
        assert row['summary_ref'] == money['summary_ref']
        assert row['analysis_ref'] == q['Root_analysis_ref']
        assert row['review_ref'] == q['Root_review_ref']
        assert type(row['evidence_refs']) is list and row['evidence_refs']
        for evidence_ref in row['evidence_refs']:
            checked(evidence_ref)

        guard()
        assert ref(BINDER)['sha256'] == BINDER_SHA and ref(ARCHIVER)['sha256'] == ARCHIVER_SHA
        sys.path.insert(0, str(H))
        from quant_research.adapters.central import CentralStore
        from quant_research.adapters.performance_gate import PerformanceGate
        from quant_research.adapters.storage import write_json
        from quant_research.continuity import session
        from quant_research.continuity.central_ledger import MySQLResearchLedger
        from quant_research.continuity.contracts import environment_identity, runtime_identity, verify_ref
        from quant_research.continuity.provider_binding import require_binding
        from quant_research.core.experiment import canonical_hash
        from quant_research.core.nas_paths import resolved_nas_unc
        from quant_research.runner import code_identity
        original = _public_binder(ctx)
        archive_exact = ctx.function('public_archive')
        if getattr(original, 'BINDER_PORT', None) is None:
            assert original.ROOT.resolve() == P and original.O == P/'artifacts/all-lane-period-coverage-20261006'
        assert code_identity() == identity['code_identity']
        assert runtime_identity() == identity['runtime_identity']
        assert environment_identity() == identity['environment_identity']
        assert set(profile) == {'schema', 'lane', 'stage', 'comparable_key',
            'entry_version', 'max_inflight', 'parallel_pilot', 'baseline_ref',
            'reader_ref', 'Source_version', 'code_identity', 'runtime_identity',
            'environment_identity', 'gate_root', 'acceptance_ref'}
        assert profile['schema'] == 'AER_original2024_saved_economic_PUBLIC_profile_v1'
        assert profile['lane'] == LANE and profile['stage'] == PUBLIC_STAGE
        assert profile['comparable_key'] == PUBLIC_KEY
        assert profile['entry_version'] == profile['reader_ref']['sha256'] == ref(ENTRY_FILE)['sha256']
        assert profile['reader_ref'] == q['helper_ref']
        assert profile['max_inflight'] == 1 and profile['parallel_pilot'] is False
        assert profile['baseline_ref'] is None and profile['Source_version'] == technical['Source_version']
        assert profile['code_identity'] == code_identity()
        assert profile['runtime_identity'] == runtime_identity()
        assert profile['environment_identity'] == environment_identity()
        assert resolved_nas_unc(profile['gate_root']) == resolved_nas_unc(GATE_ROOT)
        acceptance = read(profile['acceptance_ref'])
        if profile['reader_ref'] == ctx.stage_ref:
            _require_migration_admission(ctx, acceptance)
        assert all(acceptance.get(key) == value for key, value in {
            'schema': 'performance_gate_acceptance_v1', 'lane': LANE,
            'comparable_key': PUBLIC_KEY, 'stage': PUBLIC_STAGE,
            'entry_version': profile['entry_version'], 'max_inflight': 1,
            'parallel_pilot': False, 'status': 'passed',
            'correctness_passed': True}.items())
        ledger = MySQLResearchLedger(LANE, workspace=P, store=CentralStore())
        store = ledger.store
        status = ledger.status()
        state = status['state']
        assert state['active_version'] == technical['Source_version'] and status['sha256'] == technical['after_head']
        assert status['sequence'] == technical['after_sequence']
        assert ledger._preflight(state)['status'] == 'passed'
        body, _, revision = session.load_session(ledger, state=state, materialize_accounts=False)
        assert body['run_id'] == RUN and body['started_at'] == START
        assert body['status'] == 'active' and body['scope'] == 'historical_supplement'
        assert body['provider_execution_ref'] == q['binding_ref']
        assert not state.get('lease') and not state.get('pending') and not body.get('pending')
        assert not any(trial['status'] in ('planned', 'running', 'retryable')
                       for trial in state['trials'].values())
        binding, _, inventory = require_binding(body, ledger.mandate(state), P)
        assert binding is not None and money['comparison_id'] in inventory['comparisons']
        before = point(status, body, revision, canonical_hash)
        _require_saved_checkpoint(ctx, money['after_checkpoint'], before)
        assert numeric['before_checkpoint'] == numeric['after_checkpoint'] == before
        summary = read(money['summary_ref'])
        spec = read(summary['comparison_spec_ref'])
        observed = read(summary['observed_ref'])
        assert summary['item'] == q['item'] and summary['cohort'] == q['cohort']
        assert summary['comparison_id'] == money['comparison_id']
        assert summary['complete'] is summary['eligible'] is True and not summary['errors']
        assert observed['complete'] is True and not observed['errors']
        assert spec['comparison_id'] == money['comparison_id']
        assert spec['candidate_id'] == cell['candidate_id'] and spec['item_id'] == q['item']
        assert len(spec['accounts']) == 12 and len(spec['pairs']) == len(observed['comparisons']) == 9
        expected = dict(cell['execution_native_full_NI'])
        expected.update({base['role']: base['actual_execution_Base'] for base in cell['true_Base']})
        assert len(expected) == 12
        assert spec['accounts'] == expected
        assert set(numeric['unique_accounts']) == {value['account_id'] for value in expected.values()}
        assert row['role_account_ids'] == {role: value['account_id'] for role, value in expected.items()}
        selected_spec = [value for value in body['comparisons']
                         if value['comparison_id'] == money['comparison_id']]
        assert len(selected_spec) == 1
        assert not any(delivery.get('comparison_id') == money['comparison_id']
                       and delivery.get('economic_review_ref') for delivery in body['deliveries'])
        # Normal hour/efficiency review plus the publication form of the original
        # batch representative gate; no new Pool dispatch is requested by PUBLIC.
        with session.readonly_session_reads():
            verified_body = session.require_session(ledger, state)
            materialized = [value for value in verified_body['comparisons']
                            if value['comparison_id'] == money['comparison_id']]
            assert materialized == [spec]
            session.require_session(ledger, state, batch=True, publication=True)
        del verified_body, materialized
        guard()
        assert ledger.status() == status
        leaf, material_leaf, tag = q['output_leaf'], q['material_leaf'], q['tag']
        assert all(type(value) is str and value.replace('-', '').isalnum()
                   for value in (leaf, material_leaf, tag))
        assert leaf.startswith('Root-AER') and material_leaf.startswith('Root-AER')
        assert tag.isalnum()
        output = W/leaf
        material = W/'storage-nas-first-20261018'/material_leaf
        back = Path(store.archive_root)/'quant_research/period_readbacks/all-lane-period-coverage-20261006'
        assert resolved_nas_unc(output) is not None and resolved_nas_unc(material) is not None
        assert not output.exists() and not material.exists()
        output.mkdir()
        material.mkdir()
        api_started = False
        performance = None
        reservation = None
        observation_attempted = False
        root_wait = None
        stage_tick = stage_cpu = None
        stage_started_utc = None
        try:
            performance = PerformanceGate(profile['gate_root'])
            registration = performance.register(LANE, PUBLIC_KEY, profile['entry_version'],
                profile['acceptance_ref'], stage=PUBLIC_STAGE, max_inflight=1)
            write_json(output/'performance-registration-decision.json', registration)
            assert registration['allowed']
            reservation = performance.reserve(LANE, PUBLIC_KEY,
                'AER-original2024-' + q['item'] + '-PUBLIC-' + str(os.getpid()),
                profile['entry_version'], cell_id=money['comparison_id'],
                pilot=registration['pilot_only'], max_inflight=1)
            stage_started_utc = datetime.now(timezone.utc).isoformat()
            stage_tick, stage_cpu = time.perf_counter(), time.process_time()
            write_json(output/'performance-reservation.json', reservation)
            context = {'schema': 'Root_AER_original2024_saved_PUBLIC_actual_context_v1',
                'author': '/root', 'actual_owner_PID': os.getpid(), 'checkpoint': before,
                'item': q['item'], 'cohort': q['cohort'], 'comparison_id': money['comparison_id'],
                'M_ref': q['M_ref'], 'N_ref': q['N_ref'], 'adoption_ref': q['adoption_ref'],
                'binding_ref': q['binding_ref'],
                'performance_profile_ref': q['performance_profile_ref'],
                'performance_registration_decision_ref': ref(output/'performance-registration-decision.json'),
                'performance_reservation_ref': ref(output/'performance-reservation.json'),
                'financial_calls': 0, 'PUBLIC_calls': 0}
            write_json(output/'actual-context-before-Root-PUBLIC-signature.json', context)
            context_ref = ref(output/'actual-context-before-Root-PUBLIC-signature.json')
            print(json.dumps({'STOP_FOR_Root_fresh_CP10_hour_guard_and_one_PUBLIC_signature': True,
                              'context_ref': context_ref}), flush=True)
            wait_tick = time.perf_counter()
            incoming = json.loads(input())
            root_wait = time.perf_counter() - wait_tick
            if set(incoming) == {'Root_sign_request_ref'}:
                signed = sign(ctx, _stage_read(incoming['Root_sign_request_ref']))
                incoming = {'Root_PUBLIC_authority_ref': signed['Root_PUBLIC_authority_ref']}
            write_json(output/'Root-dispatch-input.json', incoming)
            assert set(incoming) == {'Root_PUBLIC_authority_ref'}
            authority_ref = incoming['Root_PUBLIC_authority_ref']
            authority = read(authority_ref)
            assert set(authority) == {'schema', 'author', 'actual_owner_PID', 'helper_ref',
                'context_ref', 'fresh_CP10_ref', 'Root_actual_current_CP_hour_guard_read',
                'one_original_PUBLIC_authorized', 'financial_calls_authorized',
                'new_Source_Pure_M_N_authorized', 'automatic_retry',
                'future_financial_authorized', 'scientific_promotion'}
            assert authority['schema'] == 'Root_AER_original2024_one_PUBLIC_dispatch_v1'
            assert authority['author'] == '/root' and authority['actual_owner_PID'] == os.getpid()
            assert authority['helper_ref'] == ref(ENTRY_FILE) and authority['context_ref'] == context_ref
            assert authority['Root_actual_current_CP_hour_guard_read'] is True
            assert authority['one_original_PUBLIC_authorized'] is True
            assert all(authority[key] is False for key in
                ('financial_calls_authorized', 'new_Source_Pure_M_N_authorized',
                 'automatic_retry', 'future_financial_authorized', 'scientific_promotion'))
            cp = read(authority['fresh_CP10_ref'])
            assert cp['author'] == '/root' and cp['actual_owner_PID'] == os.getpid()
            assert cp['checkpoint'] == before
            observed_time = datetime.fromisoformat(cp['observed_UTC'].replace('Z', '+00:00'))
            assert observed_time.tzinfo is not None and observed_time.utcoffset().total_seconds() == 0
            def fresh():
                assert 0 <= (datetime.now(timezone.utc) - observed_time).total_seconds() <= 600
                guard()
                current_status = ledger.status()
                current_body, _, current_revision = session.load_session(
                    ledger, state=current_status['state'], materialize_accounts=False)
                assert current_status == status and current_body == body and current_revision == revision
                assert point(current_status, current_body, current_revision, canonical_hash) == before
                # These checks consume task/contract/history/hour/representative
                # metadata only. Keep every predicate, with fresh Central reads.
                # The initial check and the original mutation API independently
                # verify the complete account inventory; no cache crosses them.
                with session.readonly_session_reads():
                    session.require_session(ledger, current_status['state'], materialize_accounts=False)
                    session.require_session(ledger, current_status['state'], batch=True,
                                            publication=True, materialize_accounts=False)
                require_binding(current_body, ledger.mandate(current_status['state']), P)
            fresh()
            refs = [qref, ref(ENTRY_FILE), ref(BINDER), ref(ARCHIVER), q['guard_receipt_ref'],
                q['identity_ref'], q['technical_result_ref'], q['Pure_ref'],
                q['Root_Pure_adoption_ref'], q['binding_ref'], q['M_ref'], q['M_archive_ref'],
                q['N_ref'], q['N_archive_ref'], q['Root_M_read_token_ref'],
                q['Root_prior_seal_ref'], q['review_policy_ref'],
                q['Root_analysis_ref'], q['Root_review_ref'], q['Root_typed_verification_ref'],
                q['adoption_ref'], q['adoption_archive_ref'],
                q['performance_profile_ref'], profile['acceptance_ref'],
                ref(output/'performance-registration-decision.json'),
                ref(output/'performance-reservation.json'), authority_ref,
                authority['fresh_CP10_ref'], context_ref, money['summary_ref'],
                summary['comparison_spec_ref'], summary['observed_ref'], summary['result_ref']]
            refs.extend(row['evidence_refs'])
            if q['first_family_closure_ref'] is not None:
                refs.append(q['first_family_closure_ref'])
            adoption_path = checked(q['adoption_ref'])
            binder_proof = session.reference(adoption_path)
            assert set(binder_proof) == {'path', 'sha256'}
            assert binder_proof == original.ref(adoption_path)
            assert binder_proof == {key: q['adoption_ref'][key] for key in ('path', 'sha256')}
            # Historical non-Python refs may resolve through the registered CAS.
            # The signed adoption row stays unchanged; archive verified physical bytes.
            physical_refs = []
            for evidence_ref in refs:
                literal = Path(evidence_ref['path'])
                if literal.is_file():
                    physical = literal
                else:
                    assert literal.suffix.lower() != '.py'
                    physical = Path(verify_ref(evidence_ref, P))
                actual = ref(physical)
                assert actual['sha256'] == evidence_ref['sha256']
                assert 'bytes' not in evidence_ref or actual['bytes'] == evidence_ref['bytes']
                physical_refs.append(actual)
            back.mkdir(parents=True, exist_ok=True)
            archive_exact(store, physical_refs, back/(leaf+'-adoption'), output/'adoption-archive.json',
                          {'proof_ref': binder_proof, 'new_funds': 0, 'Source_changes': 0})
            archived = read(ref(output/'adoption-archive.json'))
            assert archived['status'] == 'passed' and archived['proof_ref'] == binder_proof
            assert ref(archived['proof_ref']['path']) == q['adoption_ref']
            migrated_binder = getattr(original, 'BINDER_PORT', None) is not None
            if not migrated_binder:
                original.O = material
                assert original.ROOT.resolve() == P and original.bind.__globals__['O'] == material
            fresh()
            api_started = True
            if migrated_binder:
                original.bind(ctx, lane=LANE, run_id=RUN, tag=tag,
                    adoption_path=adoption_path, archive_path=output/'adoption-archive.json',
                    output_root=material)
            else:
                original.bind(lane=LANE, run_id=RUN, tag=tag,
                              adoption_path=adoption_path, archive_path=output/'adoption-archive.json')
            after_status = ledger.status()
            after, _, after_revision = session.load_session(
                ledger, state=after_status['state'], materialize_accounts=False)
            assert after_status == status
            assert {key: value for key, value in after.items() if key != 'deliveries'} == {
                key: value for key, value in body.items() if key != 'deliveries'}
            assert after['deliveries'][:-1] == body['deliveries']
            assert len(after['deliveries']) == len(body['deliveries']) + 1
            added = after['deliveries'][-1]
            published_path = material/(tag+'-complete-actual-binding/result.json')
            publication_archive_path = material/(tag+'-complete-binding-archive.json')
            published_ref, publication_archive_ref = ref(published_path), ref(publication_archive_path)
            published, publication_archive = read(published_ref), read(publication_archive_ref)
            assert published['status'] == publication_archive['status'] == 'passed'
            assert published['new_funds'] == 0 and published['actual_reviewed_comparisons'] == len(published['bindings']) == 1
            nested_proof(publication_archive['proof_ref'], published_ref)
            assert added['comparison_id'] == money['comparison_id'] and added['status'] == 'completed'
            assert added['economic_review_ref'] == published['bindings'][0]['review_ref']
            after_cp = point(after_status, after, after_revision, canonical_hash)
            assert after_cp['Source_version'] == technical['Source_version'] and after_cp['comparisons'] == before['comparisons']
            assert after_cp['deliveries'] == before['deliveries'] + 1
            assert (after_cp['run_id'], after_cp['started_at']) == (RUN, START)
            seal_ref = None
            if q['item'] == first_item:
                seal = {'author': '/root', 'status': 'passed_actual_first2024_economic_PUBLIC',
                    'Source_version': technical['Source_version'], 'item': first_item, 'cohort': q['cohort'],
                    'run_id': RUN, 'started_at': START, 'M_ref': q['M_ref'], 'N_ref': q['N_ref'],
                    'Root_review_ref': q['Root_review_ref'], 'Root_adoption_ref': q['adoption_ref'],
                    'PUBLIC_result_ref': published_ref, 'PUBLIC_archive_ref': publication_archive_ref,
                    'actual_Root_solo_economic_review_completed': True,
                    'review_mode': 'root_solo_user_authorized', 'independent_reviewer': False,
                    'review_policy_ref': q['review_policy_ref'],
                    'actual_economic_PUBLIC_binding_completed': True,
                    'future_financial_authorized': False, 'new_funds': 0,
                    'Source_changes': 0, 'scientific_promotion': False}
                write_json(output/'first2024-economic-PUBLIC-seal.json', seal)
                seal_ref = ref(output/'first2024-economic-PUBLIC-seal.json')
            write_json(output/'result.json', {'status': 'passed_actual_one_original2024_economic_PUBLIC_and_NAS',
                'item': q['item'], 'cohort': q['cohort'], 'comparison_id': money['comparison_id'],
                'before': before, 'after': after_cp, 'M_ref': q['M_ref'], 'N_ref': q['N_ref'],
                'Root_adoption_ref': q['adoption_ref'], 'PUBLIC_result_ref': published_ref,
                'PUBLIC_archive_ref': publication_archive_ref, 'first_seal_ref': seal_ref,
                'actual_reviewed_comparisons': 1, 'new_funds': 0,
                'new_Source_Pure_M_N': 0, 'scientific_promotion': False,
                'automatic_retry': False, 'future_financial_authorized': False})
            write_json(output/'clock.json', {'driver_wall_seconds_including_Root_wait': time.perf_counter() - outer_tick,
                'CPU_seconds': time.process_time() - outer_cpu, 'Root_wait_seconds': root_wait,
                'financial_calls': 0, 'human_seconds': None})
            if seal_ref is not None:
                six = [ref(output/'result.json'), seal_ref, published_ref,
                       publication_archive_ref, q['adoption_ref'], ref(ENTRY_FILE)]
                archive_exact(store, six, back/(leaf+'-PUBLIC-six'),
                              output/'archive.json', {'proof_ref': ref(output/'result.json'),
                                                      'new_funds': 0, 'Source_changes': 0,
                                                      'actual_reviews': 1})
                six_ref = ref(output/'archive.json')
                six_archive = read(six_ref)
                assert six_archive['status'] == 'passed' and six_archive['files'] == 6
                nested_proof(six_archive['proof_ref'], ref(output/'result.json'))
            else:
                post_refs = [ref(output/'result.json'), published_ref, publication_archive_ref,
                             q['adoption_ref'], ref(ENTRY_FILE), ref(output/'clock.json')]
                archive_exact(store, post_refs, back/(leaf+'-PUBLIC'),
                              output/'archive.json', {'proof_ref': ref(output/'result.json'),
                                                      'new_funds': 0, 'Source_changes': 0,
                                                      'actual_reviews': 1})
                closure_ref = None
            guard()
            assert ledger.status() == status
            final, _, final_revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
            assert final == after and final_revision == after_revision
        except BaseException:
            write_json(output/'failure.json', {'traceback': traceback.format_exc(),
                'PUBLIC_API_started': api_started,
                'binding_outcome_requires_Root_inspection': api_started,
                'automatic_retry': False, 'new_funds': 0})
            failure_ref = ref(output/'failure.json')
            if reservation is not None and not observation_attempted:
                wall = max(time.perf_counter() - stage_tick, 1e-9)
                clock_ref = ref(output/'performance-clock.json') if (output/'performance-clock.json').exists() else None
                if clock_ref is None:
                    write_json(output/'performance-clock.json', {
                        'stage': PUBLIC_STAGE, 'started_UTC': stage_started_utc,
                        'finished_UTC': datetime.now(timezone.utc).isoformat(),
                        'saved_PUBLIC_wall_seconds_through_failure': wall,
                        'CPU_seconds': time.process_time() - stage_cpu,
                        'Root_wait_seconds': root_wait, 'human_seconds': None})
                    clock_ref = ref(output/'performance-clock.json')
                write_json(output/'performance-observation.json', {
                    'schema': 'performance_gate_observation_v1', **reservation,
                    'stage': PUBLIC_STAGE, 'entry_version': profile['entry_version'],
                    'status': 'failed', 'wall_seconds': wall, 'correctness_passed': False,
                    'observation_complete': True, 'failure_code': 'saved_economic_PUBLIC_failed',
                    'failure_ref': failure_ref, 'clock_ref': clock_ref,
                    'Root_wait_seconds': root_wait})
                observation_ref = ref(output/'performance-observation.json')
                observation_attempted = True
                final_decision = performance.observe(reservation, status='failed',
                    wall_seconds=wall, correctness_passed=False,
                    observation_complete=True, evidence_ref=observation_ref,
                    failure_code='saved_economic_PUBLIC_failed')
                write_json(output/'performance-decision.json', final_decision)
            raise
        else:
            try:
                wall = max(time.perf_counter() - stage_tick, 1e-9)
                write_json(output/'performance-clock.json', {
                    'stage': PUBLIC_STAGE, 'started_UTC': stage_started_utc,
                    'finished_UTC': datetime.now(timezone.utc).isoformat(),
                    'saved_PUBLIC_wall_seconds_through_final_state_validation': wall,
                    'CPU_seconds': time.process_time() - stage_cpu,
                    'Root_wait_seconds': root_wait, 'human_seconds': None})
                clock_ref = ref(output/'performance-clock.json')
                write_json(output/'performance-observation.json', {
                    'schema': 'performance_gate_observation_v1', **reservation,
                    'stage': PUBLIC_STAGE, 'entry_version': profile['entry_version'],
                    'status': 'completed', 'wall_seconds': wall, 'correctness_passed': True,
                    'observation_complete': True, 'failure_code': None,
                    'result_ref': ref(output/'result.json'), 'archive_ref': ref(output/'archive.json'),
                    'clock_ref': clock_ref, 'Root_wait_seconds': root_wait})
                observation_ref = ref(output/'performance-observation.json')
                observation_attempted = True
                final_decision = performance.observe(reservation, status='completed',
                    wall_seconds=wall, correctness_passed=True,
                    observation_complete=True, evidence_ref=observation_ref)
                write_json(output/'performance-decision.json', final_decision)
                decision_ref = ref(output/'performance-decision.json')
                if not final_decision['allowed']:
                    write_json(output/'performance-STOP.json', {
                        'reason': final_decision['reason'], 'decision_ref': decision_ref,
                        'PUBLIC_API_started': api_started,
                        'binding_outcome_requires_Root_inspection': True,
                        'automatic_retry': False})
                    raise RuntimeError('saved economic PUBLIC performance gate blocked')
                closure_ref = None
                if seal_ref is not None:
                    closure = {'schema': 'Root_AER_original2024_first_family_closure_v1',
                        'author': '/root', 'status': 'passed_actual_first2024_economic_PUBLIC_and_NAS',
                        'item': first_item, 'cohort': q['cohort'], 'Source_version': technical['Source_version'],
                        'run_id': RUN, 'started_at': START,
                        'actual_Root_solo_economic_review_completed': True,
                        'review_mode': 'root_solo_user_authorized', 'independent_reviewer': False,
                        'review_policy_ref': q['review_policy_ref'],
                        'actual_economic_PUBLIC_binding_completed': True,
                        'Root_adoption_ref': q['adoption_ref'],
                        'PUBLIC_result_ref': published_ref,
                        'PUBLIC_archive_ref': publication_archive_ref,
                        'NAS_six_archive_ref': six_ref,
                        'first_seal_ref': seal_ref,
                        'PUBLIC_performance_profile_ref': q['performance_profile_ref'],
                        'PUBLIC_performance_decision_ref': decision_ref,
                        'saved_N_performance_profile_ref': numeric['performance_profile_ref'],
                        'new_funds': 0, 'Source_changes': 0,
                        'future_financial_authorized': False, 'scientific_promotion': False}
                    write_json(output/'first-family-closure.json', closure)
                    closure_ref = ref(output/'first-family-closure.json')
                print(json.dumps({'result_ref': ref(output/'result.json'),
                    'archive_ref': ref(output/'archive.json'),
                    'performance_observation_ref': observation_ref,
                    'performance_decision_ref': decision_ref,
                    'first_family_closure_ref': closure_ref}), flush=True)
            except BaseException:
                write_json(output/'failure.json', {'traceback': traceback.format_exc(),
                    'PUBLIC_API_started': api_started,
                    'binding_outcome_requires_Root_inspection': api_started,
                    'performance_observation_attempted': observation_attempted,
                    'automatic_retry': False, 'new_funds': 0})
                raise
        finally:
            write_json(output/'outer-clock.json', {
                'wall_seconds_including_Root_wait': time.perf_counter() - outer_tick,
                'CPU_seconds': time.process_time() - outer_cpu,
                'PUBLIC_API_started': api_started, 'human_seconds': None})
        return read(ref(output/'result.json'))

    assert request == read(ctx.stage['request_ref'])
    reference = ctx.stage['request_ref']
    return run(reference['path'], reference['sha256'], reference['bytes'])


def prepare_saved_spec(ctx, request):
    """Freeze saved N/PUBLIC inside its actual owner; no second Python needed."""
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from ..cell_spec import nas_output
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['phase'] in ('N', 'PUBLIC')
    assert request['funding_authorized'] is request['automatic_retry'] is False
    phase = request['phase']
    read, ref = _stage_read, _stage_reference
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(request['guard_receipt_ref'])
    guard.no_financial_process()
    original_spec = read(request['M_owner_spec_ref'])
    assert len(original_spec['cells']) == len(original_spec['cells'][0]['stages']) == 1
    bootstrap = read(original_spec['cells'][0]['stages'][0]['request_ref'])
    handoff = read(request['M_handoff_ref'])
    money = read(handoff['money_result_ref'])
    proof = read(handoff['full_typed_metadata_proof_ref'])
    assert money['financial_stage_calls'] == 1 and money['N_calls'] == money['PUBLIC_calls'] == 0
    assert proof['author'] == '/root' and proof['all_12_roles_full_typed_exact'] is True
    summary = read(money['summary_ref'])
    expected_unique = {row['account_id'] for row in summary['full_role_NI'].values()}
    assert proof['distinct_NI'] == len(expected_unique) and proof['table_count'] == 7 * len(expected_unique)
    assert proof['independent_reviewer'] is False and proof['new_subagents'] == 0
    profile = read(request['performance_profile_ref'])
    identity = read(request['identity_ref'])
    assert profile['reader_ref'] == ctx.stage_ref
    assert profile['runtime_identity'] == identity['runtime_identity']
    ledger = MySQLResearchLedger(ctx.cell['lane'], workspace=ctx.workspace)
    _, body, checkpoint = ctx.module('native_utility').point(ledger)
    _require_saved_checkpoint(ctx, money['after_checkpoint'], checkpoint)
    assert checkpoint['Source_version'] == profile['Source_version']
    assert body['provider_execution_ref'] == money['binding_ref']
    output = nas_output(request['output_root'])
    output.mkdir(exist_ok=False)

    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return ref(path)

    q = deepcopy(read(request['template_request_ref']))
    item, owner = money['item'], request['actual_owner_PID']
    pure = read(money['Pure_ref'])
    if phase == 'N':
        assert q['schema'] == 'Root_AER_original2024_one_saved_N_v1'
        q.update(item=item, candidate_id=money['candidate_id'], comparison_id=money['comparison_id'],
            Source_version=profile['Source_version'], Root_actual_single_research_PID=owner,
            reader_ref=ctx.stage_ref, performance_profile_ref=request['performance_profile_ref'],
            guard31_receipt_ref=request['guard_receipt_ref'], current_code_fact_ref=request['identity_ref'],
            current_code_identity=identity['code_identity'], current_runtime_identity=identity['runtime_identity'],
            current_checkpoint=checkpoint, current_checkpoint_ref=save('current-checkpoint.json',
                dict(author='/root', checkpoint=checkpoint, actual_M_result_ref=handoff['money_result_ref'],
                     future_financial_authorized=False)),
            runtime_bridge_ref=money['runtime_bridge_ref'], pure_result_ref=money['Pure_ref'],
            pure_authority_ref=pure['authority_ref'], money_result_ref=handoff['money_result_ref'],
            money_archive_ref=handoff['money_archive_ref'], money_summary_ref=handoff['money_summary_ref'],
            Root_actual_M_read_token_ref=handoff['Root_actual_M_read_token_ref'],
            ordinary_catalog_ref=read(pure['plan_ref'])['ordinary_catalog_ref'],
            output_root=str(nas_output(request['stage_output_root'])))
        pointer = ctx.workspace/'artifacts/round13-saved-stage-pointers'/(item+'-N-'+str(owner)+'.json')
        pointer.parent.mkdir(parents=True, exist_ok=True)
        assert not pointer.exists()
        q['local_result_ref_path'] = str(pointer)
        function = 'run_n'
        accepted = 'passed_saved_original_seven_books_pending_independent_economic_review'
        result_path = Path(q['output_root'])/'result.json'
    else:
        assert q['schema'] == 'Root_AER_original2024_one_saved_review_PUBLIC_solo_bootstrap_v1'
        numeric_ref = request['N_result_ref']
        numeric = read(numeric_ref)
        assert numeric['money_result_ref'] == handoff['money_result_ref']
        assert numeric['runtime_bridge_ref'] == money['runtime_bridge_ref']
        assert numeric['before_checkpoint'] == numeric['after_checkpoint'] == checkpoint
        review = read(request['review_handoff_ref'])
        assert review['status'] == 'passed' and review['item'] == item
        assert review['financial_differences'] == [] and review['new_subagents'] == 0
        q.update(actual_owner_PID=owner, helper_ref=ctx.stage_ref,
            guard_receipt_ref=request['guard_receipt_ref'], identity_ref=request['identity_ref'],
            technical_result_ref=money['runtime_bridge_ref'], Pure_ref=money['Pure_ref'],
            Root_Pure_adoption_ref=bootstrap['Root_Pure_adoption_ref'], binding_ref=money['binding_ref'],
            M_ref=handoff['money_result_ref'], M_archive_ref=handoff['money_archive_ref'],
            N_ref=numeric_ref, N_archive_ref=request['N_archive_ref'],
            Root_M_read_token_ref=handoff['Root_actual_M_read_token_ref'],
            performance_profile_ref=request['performance_profile_ref'], item=item,
            first_family_closure_ref=bootstrap['first_family_closure_ref'],
            output_leaf=request['output_leaf'], material_leaf=request['material_leaf'], tag=request['tag'])
        for key in ('adoption_ref', 'adoption_archive_ref', 'Root_prior_seal_ref',
                    'Root_analysis_ref', 'Root_review_ref', 'Root_typed_verification_ref'):
            q[key] = review[key]
        adoption = read(review['adoption_ref'])
        assert adoption['M_ref'] == q['M_ref'] and adoption['N_ref'] == q['N_ref']
        q['review_policy_ref'] = adoption['review_policy_ref']
        function = 'bind_public'
        accepted = 'passed_actual_one_original2024_economic_PUBLIC_and_NAS'
        result_path = Path(ctx.parameters['working_root'])/q['output_leaf']/'result.json'
    preflight_saved_stage(ctx, q)
    assert not result_path.parent.exists()
    request_ref = save('request.json', q)
    spec = deepcopy(ctx.spec)
    cell = deepcopy(original_spec['cells'][0])
    cell['cell_id'] = item.replace('-', '')+'_saved_'+phase
    stage = dict(name=phase, module_ref=ctx.stage_ref,
        function_ref=dict(module=__name__, function=function, stage_version=STAGE_VERSION),
        request_ref=request_ref, result_path=str(result_path), accepted_status=accepted,
        python_paths=list(ctx.stage.get('python_paths', ())))
    if request.get('timing') is not None:
        stage['timing'] = request['timing']
    cell['stages'] = [stage]
    spec.update(schema='research_cell_batch_v2', cells=[cell])
    spec_ref = save('spec.json', spec)
    from ..cell_spec import load_spec
    load_spec(spec_ref)
    result = dict(status='prepared_original_saved_stage_spec', phase=phase, item=item,
        actual_owner_PID=owner, request_ref=request_ref, spec_ref=spec_ref,
        result_path=str(result_path), financial_calls=0, PUBLIC_calls=0,
        new_subagents=0, automatic_retry=False)
    save('result.json', result)
    return result


def sign(ctx, request):
    """Original Root CP10/CIM signature, executed inside the waiting owner."""
    import hashlib
    import subprocess
    assert request['schema'] == 'Root_AER_solo_PUBLIC_context_personally_read_v1'
    assert request['author'] == '/root' and request['actual_owner_PID'] == os.getpid()
    assert request['Root_actual_context_and_complete_adoption_read'] is True
    q = _stage_read(request['PUBLIC_request_ref'])
    output = Path(request['PUBLIC_root'])
    context_ref = _stage_reference(output/'actual-context-before-Root-PUBLIC-signature.json')
    assert request['context_ref'] == context_ref
    context = _stage_read(context_ref)
    assert context['actual_owner_PID'] == q['actual_owner_PID'] == os.getpid()
    assert context['item'] == q['item']
    assert context['financial_calls'] == context['PUBLIC_calls'] == 0
    numeric, adoption, typed = (_stage_read(q[key]) for key in
        ('N_ref', 'adoption_ref', 'Root_typed_verification_ref'))
    assert adoption['item'] == q['item'] and adoption['review_mode'] == 'root_solo_user_authorized'
    assert adoption['independent_reviewer'] is False
    assert adoption['Root_actual_full_M_N_analysis_MD_and_typed_read_and_adopted'] is True
    assert typed['all_financial_fields_typed_exact'] is True
    assert typed['financial_differences'] == [] and typed['new_subagents'] == 0
    expected = numeric['after_checkpoint']
    assert len(context['checkpoint']) == len(expected) == 10
    for key in ('Source_version', 'ledger_sha256', 'ledger_sequence', 'full_state_sha256',
                'run_id', 'started_at', 'comparisons', 'deliveries', 'session_revision',
                'metadata_body_sha256'):
        assert type(context['checkpoint'][key]) is type(expected[key])
        assert context['checkpoint'][key] == expected[key]
    receipt = _stage_read(q['guard_receipt_ref'])
    command = [ctx.parameters['powershell_executable'], '-NoProfile', '-NonInteractive', '-Command',
        "@(Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'python*'} | ForEach-Object { "
        "$p=$_; $parent=Get-CimInstance Win32_Process -Filter ('ProcessId='+$p.ParentProcessId); "
        "@{PID=[int]$p.ProcessId;parent_PID=[int]$p.ParentProcessId;executable=$p.ExecutablePath;"
        "creation_date=$p.CreationDate.ToString('o');command_line=$p.CommandLine;"
        "parent_present=($null -ne $parent);parent_command_line=$parent.CommandLine}}) | ConvertTo-Json -Depth 4 -Compress"]
    rows = json.loads(subprocess.check_output(command, text=True, encoding='utf-8-sig'))
    rows = rows if isinstance(rows, list) else [rows]
    unrelated, own = [], []
    for row in rows:
        if row['PID'] == os.getpid():
            assert row['executable'] == ctx.parameters['python_executable']
            assert ctx.parameters['owner_command_marker'] in row['command_line']
            own.append(row)
            continue
        selected = [x for x in receipt['allowed_unrelated'] if x['PID'] == row['PID']]
        assert len(selected) == 1, 'Unknown Python PID; original signature STOP'
        command_sha = hashlib.sha256(row['command_line'].encode('utf-8')).hexdigest()
        actual = {key: row[key] for key in ('PID', 'parent_PID', 'executable', 'creation_date')}
        actual['command_line_sha256'] = command_sha
        assert all(type(selected[0][key]) is type(value) and selected[0][key] == value
                   for key, value in actual.items()), 'Original exact external tuple drift'
        actual.update(parent_present=row['parent_present'], parent_command_line_sha256=
            hashlib.sha256(row['parent_command_line'].encode('utf-8')).hexdigest()
            if row['parent_present'] else None)
        unrelated.append(actual)
    assert len(own) == 1, 'Actual fixed owner absent'
    inspection = _saved_book_json(output/'Root-fresh-current-CIM-exact-tuples-read.json',
        dict(author='/root', actual_owner_PID=os.getpid(), guard_receipt_ref=q['guard_receipt_ref'],
             actual_CIM_and_parent_read=True, exact_unrelated=unrelated,
             new_process_authorized=False, new_subagents=0))
    cp = _saved_book_json(output/'Root-fresh-current-CP10-personal-read.json',
        dict(author='/root', actual_owner_PID=os.getpid(), checkpoint=context['checkpoint'],
             observed_UTC=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
             actual_context_ref=context_ref, Root_current_CIM_inspection_ref=inspection,
             Root_current_CP_and_complete_adoption_read=True, future_financial_authorized=False))
    authority = dict(schema='Root_AER_original2024_one_PUBLIC_dispatch_v1', author='/root',
        actual_owner_PID=os.getpid(), helper_ref=q['helper_ref'], context_ref=context_ref,
        fresh_CP10_ref=cp, Root_actual_current_CP_hour_guard_read=True,
        one_original_PUBLIC_authorized=True, financial_calls_authorized=False,
        new_Source_Pure_M_N_authorized=False, automatic_retry=False,
        future_financial_authorized=False, scientific_promotion=False)
    authority_ref = _saved_book_json(output/'Root-one-original-PUBLIC-personal-authority.json', authority)
    return dict(Root_PUBLIC_authority_ref=authority_ref, fresh_CP10_ref=cp,
                financial_calls=0, new_subagents=0)


def _closure_members(ref, members, cas_seen, object_root, executor):
    """Read every numbered member and distinct CAS; retain original order."""
    numbered_refs = list(executor.map(ref, members))
    missing = {}
    for numbered in numbered_refs:
        sha = numbered['sha256']
        if sha not in cas_seen and sha not in missing:
            missing[sha] = Path(object_root)/sha[:2]/sha[2:4]/sha
    resolved = executor.map(ref, missing.values())
    for sha, cas_ref in zip(missing, resolved):
        cas_seen[sha] = cas_ref
    checked = []
    for numbered in numbered_refs:
        sha = numbered['sha256']
        assert cas_seen[sha]['sha256'] == sha and cas_seen[sha]['bytes'] == numbered['bytes']
        checked.append({'numbered_ref': numbered, 'CAS_ref': cas_seen[sha]})
    return checked


def close(ctx, request):
    """Original full closure, with an explicit saved-M technical continuation."""
    import hashlib
    from concurrent.futures import ThreadPoolExecutor
    from ..cell_spec import nas_output
    assert request == _stage_read(ctx.stage['request_ref'])
    nas_output(request['root'])
    io_workers = ctx.parameters.get('closure_io_workers', 1)
    assert type(io_workers) is int and 1 <= io_workers <= 3
    def ref(path):
        path = Path(path).resolve(strict=True)
        digest = hashlib.sha256()
        with path.open('rb') as stream:
            for block in iter(lambda: stream.read(1048576), b''):
                digest.update(block)
        return {'path': str(path), 'sha256': digest.hexdigest(), 'bytes': path.stat().st_size}

    def pin(value):
        actual = ref(value['path'])
        assert actual['sha256'] == value['sha256'] and actual['bytes'] == value.get('bytes', actual['bytes'])
        return json.loads(Path(value['path']).read_bytes())

    def main():
        root, item = Path(request['root']), request['item']
        request_path = Path(request['PUBLIC_request_ref']['path'])
        assert ref(request_path) == request['PUBLIC_request_ref']
        mode = request['mode']
        assert mode in ('normal', 'recovery')
        assert (mode == 'recovery') == (request.get('original_failed_clock_ref') is not None)
        q = pin(ref(request_path))
        assert q['item'] == item and q['schema'] == 'Root_AER_original2024_one_saved_review_PUBLIC_solo_bootstrap_v1'
        cell = root/'cells'/item
        public_root = Path(ctx.parameters['working_root'])/q['output_leaf']
        assert not (public_root/'failure.json').exists(), 'Inspect the original PUBLIC failure; no implicit close'
        tick = time.perf_counter()
        public_ref = ref(public_root/'result.json')
        public, money, numeric = pin(public_ref), pin(q['M_ref']), pin(q['N_ref'])
        assert public['status'] == 'passed_actual_one_original2024_economic_PUBLIC_and_NAS'
        assert money['item'] == numeric['item'] == public['item'] == item
        assert public['M_ref'] == q['M_ref'] and public['N_ref'] == q['N_ref'] and public['Root_adoption_ref'] == q['adoption_ref']
        assert public['comparison_id'] == money['comparison_id'] == numeric['comparison_id']
        _require_saved_checkpoint(ctx, money['after_checkpoint'], public['before'])
        assert public['before'] == numeric['before_checkpoint'] == numeric['after_checkpoint']
        assert {k: v for k, v in public['before'].items() if k not in ('deliveries', 'metadata_body_sha256', 'session_revision')} == {
            k: v for k, v in public['after'].items() if k not in ('deliveries', 'metadata_body_sha256', 'session_revision')}
        assert public['after']['deliveries'] == public['before']['deliveries'] + 1
        assert public['actual_reviewed_comparisons'] == 1 and public['new_funds'] == public['new_Source_Pure_M_N'] == 0
        assert all(public[k] is False for k in ('scientific_promotion', 'future_financial_authorized', 'automatic_retry'))
        generic = pin(public['PUBLIC_result_ref'])
        assert generic['status'] == 'passed' and generic['actual_reviewed_comparisons'] == 1 and generic['new_funds'] == 0
        assert len(generic['bindings']) == 1 and generic['bindings'][0]['comparison_id'] == money['comparison_id']
        actual_review_ref = generic['bindings'][0]['review_ref']
        actual, pure = pin(actual_review_ref), pin(ref(cell/'Root-review/pure-economic-review.json'))
        pure_evidence, actual_evidence = pure.pop('evidence_refs'), actual.pop('evidence_refs')
        counts = {'nodes': 0, 'leaves': 0}

        def same(a, b):
            counts['nodes'] += 1
            assert type(a) is type(b)
            if isinstance(a, dict):
                assert a.keys() == b.keys()
                for key in a:
                    same(a[key], b[key])
            elif isinstance(a, list):
                assert len(a) == len(b)
                for left, right in zip(a, b):
                    same(left, right)
            else:
                counts['leaves'] += 1
                assert a == b

        same(pure, actual)
        gate_refs = [ref(Path(q['N_ref']['path']).parent/'performance-decision.json'), ref(public_root/'performance-decision.json')]
        for value in gate_refs:
            decision = pin(value)
            assert decision['allowed'] is True and decision['block'] is None and decision['pending_count'] == 0
        pool = pin(ref(Path(q['M_ref']['path']).parent/'campaign/adaptive_etf_rotation/items'/item/'provider-pool-run.json'))
        unique_NI = len(numeric['unique_accounts'])
        assert unique_NI in (9, 12)
        expected_jobs = 4 if unique_NI == 12 else 3
        assert pool['requested'] == pool['submitted'] == len(pool['results']) == expected_jobs
        assert not pool['dispatch_stopped_reason']
        assert all(row['status'] == 'completed' and row['gate_decision']['allowed'] for row in pool['results'])
        six_ref = ref(public_root/'archive.json')
        six = pin(six_ref)
        assert six['files'] == 6 and six['proof_ref']['sha256'] == public_ref['sha256']
        original_archive = pin(public['PUBLIC_archive_ref'])
        assert original_archive['proof_ref']['sha256'] == public['PUBLIC_result_ref']['sha256']
        archive_refs = [q['M_archive_ref'], q['N_archive_ref'], q['adoption_archive_ref'],
                        ref(public_root/'adoption-archive.json'), public['PUBLIC_archive_ref'], six_ref]
        physical, cas_seen = [], {}
        with ThreadPoolExecutor(max_workers=io_workers) as executor:
            for archive_ref in archive_refs:
                archive = pin(archive_ref)
                assert archive['status'] == 'passed'
                back = Path(archive['readback'])
                assert ref(back/'receipt.json')['sha256'] == archive_ref['sha256']
                members = sorted((p for p in back.iterdir() if p.is_file() and p.name.split('-', 1)[0].isdigit()),
                                 key=lambda p: int(p.name.split('-', 1)[0]))
                assert len(members) == archive['files'] and [int(p.name.split('-', 1)[0]) for p in members] == list(range(len(members)))
                checked = _closure_members(ref, members, cas_seen, ctx.parameters['object_root'], executor)
                physical.append({'archive_ref': archive_ref, 'files': len(checked), 'members': checked})
        out = cell/'final-closure'
        out.mkdir(exist_ok=False)

        def save(name, value):
            with (out/name).open('x', encoding='utf-8', newline='\n') as stream:
                json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
                stream.write('\n')
            return ref(out/name)

        delta = save('pure-vs-actual-review-typed-and-provenance.json', {
            'status': 'passed', 'financial_differences': [], 'all_non_evidence_fields_typed_exact': True,
            'typed_counts': counts, 'complete_original_pure_evidence_ordered': pure_evidence,
            'complete_actual_PUBLIC_evidence_ordered': actual_evidence, 'actual_review_ref': actual_review_ref,
            'note': 'Both original evidence arrays retained; binder/provenance references differ, financial fields do not.'})
        physical_ref = save('Root-all-six-archive-numbered-and-CAS-readback.json', {
            'status': 'passed', 'author': '/root', 'independent_reviewer': False, 'new_subagents': 0,
            'archives': physical, 'CAS_objects': len(cas_seen), 'all_numbered_and_CAS_bytes_SHA_exact': True,
            'scope': 'Every numbered member and receipt reread; original pinned archive function performed source/path membership checks.'})
        recovery = None
        if mode == 'recovery':
            begin_ref = ref(Path(request['original_failed_clock_ref']['path']))
            begin = pin(begin_ref)
            assert begin['request']['item'] == item
            observation_ref = ref(Path(request['original_failed_clock_ref']['path']).parent/'observation.json')
            observation = pin(observation_ref)
            assert observation['status'] == 'failed'
            recovery = {'original_begin_ref': begin_ref, 'original_failed_observation_ref': observation_ref,
                        'start_clock_not_reopened': True,
                        'elapsed_UTC_seconds_since_original_preparation': (datetime.now(timezone.utc)-datetime.fromisoformat(begin['started_UTC'])).total_seconds()}
        else:
            begin = pin(ref(cell/'clock/begin.json'))
            assert begin['request']['item'] == item and not (cell/'clock/observation.json').exists()
            assert not list(cell.glob('*-owner*/driver-failure.json'))
        final = save('Root-final-original-PUBLIC-and-NAS-personal-adoption.json', {
            'schema': 'Root_solo_AER_final_original_PUBLIC_personal_adoption_v1', 'author': '/root', 'status': 'passed',
            'item': item, 'M_ref': q['M_ref'], 'N_ref': q['N_ref'], 'PUBLIC_ref': public_ref,
            'Source_version': public['after']['Source_version'], 'complete_review_delta_ref': delta,
            'physical_readback_ref': physical_ref, 'financial_differences': [], 'new_subagents': 0,
            'review_mode': 'root_solo_user_authorized', 'independent_reviewer': False,
            'normal_fullflow_calibration_eligible': mode == 'normal', 'recovery': recovery,
            'new_financial_replays': 0, 'scientific_promotion': False, 'human_seconds': None,
            'observed_UTC': datetime.now(timezone.utc).isoformat(), 'machine_read_wall_seconds': time.perf_counter()-tick})
        closed = save('closed-real-financial-proof.json', {
            'schema': 'Root_solo_native_cell_closure_v1' if mode == 'normal' else 'Root_solo_native_recovered_cell_closure_v1',
            'author': '/root', 'status': 'passed', 'lane': 'adaptive_etf_rotation', 'item': item,
            'comparison_id': money['comparison_id'], 'review_mode': 'root_solo_user_authorized', 'independent_reviewer': False,
            'new_subagents': 0, 'all_original_accounts_and_financial_fields_verified': True,
            'financial_differences': [], 'scientific_promotion': False, 'new_M_calls': 1, 'saved_tail_or_engineering': False,
            'normal_fullflow_calibration_eligible': mode == 'normal', 'M_ref': q['M_ref'], 'N_ref': q['N_ref'],
            'PUBLIC_ref': public_ref, 'PUBLIC_archive_ref': public['PUBLIC_archive_ref'], 'NAS_six_archive_ref': six_ref,
            'Root_final_adoption_ref': final, 'stage_gate_decision_refs': gate_refs,
            'complete_review_delta_ref': delta, 'physical_readback_ref': physical_ref, 'recovery': recovery})
        print(json.dumps({'status': 'passed', 'closed_ref': closed, 'final_adoption_ref': final, 'typed_counts': counts,
                          'physical_archives': len(physical), 'numbered_members': sum(x['files'] for x in physical),
                          'CAS_objects': len(cas_seen), 'normal_fullflow_samples_added': 0}), flush=True)
        return pin(closed)

    return main()

def run_m(ctx, request):
    """Original one-cell M with explicit immutable stage dependencies.

    This migration retains the original cohort, jobs, money barrier, profiles,
    counters and products. General admission changes require separate proof.
    """
    from contextlib import redirect_stdout, redirect_stderr
    P = ctx.workspace
    ENTRY_FILE = Path(_stage_entry_reference(ctx, 'legacy_m')['path'])
    assert _stage_read(ctx.stage['request_ref']) == request
    assert _stage_reference(ctx.ref('m_archive')['path']) == ctx.ref('m_archive')
    if ctx.parameters.get('m_preparation_call_style', 'legacy') == 'src_context':
        def prepare_current_cell(*args, **kwargs):
            return ctx.function('m_preparation')(ctx, *args, **kwargs)
    else:
        prepare_current_cell = ctx.module('m_preparation').prepare_cell
    def check_saved_stage_gates(profile_refs, identity, source_version, *, read, ref):
        """Read both live stage decisions before any later financial dispatch.

        A first-family closure is historical evidence. It cannot authorize another
        M after a later saved-N or economic-PUBLIC observation has blocked.
        """
        from quant_research.adapters.performance_gate import PerformanceGate
        from quant_research.core.nas_paths import resolved_nas_unc
        root = Path(r'\\fnos\backtesting_archive\quant_research\maintenance\native-research-resume-20261020/performance-gates')
        contracts = {
            'saved_numeric': ('AER_original2024_saved_numeric_profile_v1',
                              'AER_original2024_12roles9pairs_saved_seven_books_v1'),
            'saved_economic_PUBLIC': ('AER_original2024_saved_economic_PUBLIC_profile_v1',
                                     'AER_original2024_12roles9pairs_one_economic_PUBLIC_v1')}
        assert set(profile_refs) == set(contracts)
        decisions = {}
        for stage, (schema, key) in contracts.items():
            profile = read(profile_refs[stage])
            assert profile['schema'] == schema and profile['stage'] == stage
            assert profile['lane'] == 'adaptive_etf_rotation' and profile['comparable_key'] == key
            assert profile['Source_version'] == source_version
            assert profile['reader_ref'] == ref(profile['reader_ref']['path'])
            assert profile['entry_version'] == profile['reader_ref']['sha256']
            assert profile['max_inflight'] == 1 and profile['parallel_pilot'] is False
            assert profile['baseline_ref'] is None
            assert resolved_nas_unc(profile['gate_root']) == resolved_nas_unc(root) is not None
            for name in ('runtime_identity', 'environment_identity'):
                assert profile[name] == identity[name]
            if 'code_identity' in profile:
                assert profile['code_identity'] == identity['code_identity']
            acceptance = read(profile['acceptance_ref'])
            assert all(acceptance.get(name) == value for name, value in {
                'schema': 'performance_gate_acceptance_v1', 'lane': profile['lane'],
                'comparable_key': key, 'stage': stage, 'entry_version': profile['entry_version'],
                'max_inflight': 1, 'parallel_pilot': False, 'status': 'passed',
                'correctness_passed': True}.items())
            gate = PerformanceGate(profile['gate_root'])
            decision = gate.register(profile['lane'], key, profile['entry_version'],
                                     profile['acceptance_ref'], stage=stage, max_inflight=1)
            assert decision['allowed'] and decision['pending_count'] == 0, (stage, decision)
            decisions[stage] = decision
        return decisions

    def main(bootstrap_ref):
        assert __debug__ and not sys.flags.optimize
        assert Path.cwd().resolve() == P and Path(sys.executable).resolve() == Path('D:/miniconda3/envs/backtesting/python.exe')
        assert Path(os.environ['PYTHONPATH']).resolve() == P/'src'
        assert os.environ['PYTHONHASHSEED'] == '20261020'
        assert all(os.environ[name] == '1' for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
        utility_path = Path(ctx.ref('utility')['path'])
        utility = ctx.module('utility')
        read, ref, load = utility.read, utility.ref, utility.load
        q = read(bootstrap_ref)
        required = {'schema', 'author', 'actual_owner_PID', 'helper_ref', 'utility_ref', 'guard_receipt_ref',
            'identity_ref', 'binding_result_ref', 'Pure_ref', 'Root_Pure_adoption_ref', 'item',
            'output_root', 'first_family_closure_ref', 'saved_stage_profile_refs', 'registered_zero_account_repair_ref',
            'Root_current_context_read_authorized', 'financial_calls_authorized',
            'N_PUBLIC_authorized', 'automatic_retry'}
        assert set(q) == required and q['schema'] == 'Root_AER_original_one_M_read_only_bootstrap_v1'
        assert q['author'] == '/root' and q['actual_owner_PID'] == os.getpid()
        assert q['helper_ref'] == ref(ENTRY_FILE) and q['utility_ref'] == ref(utility_path)
        assert q['Root_current_context_read_authorized'] is True
        assert q['financial_calls_authorized'] is q['N_PUBLIC_authorized'] is q['automatic_retry'] is False
        assert ref(utility.GUARD)['sha256'] == utility.GUARD_SHA
        guard_module = load(ref(utility.GUARD), '_Root_AER_M_guard31')
        guard_module.configure_inspected_receipt(q['guard_receipt_ref'])
        guard = guard_module.no_financial_process
        guard()
        from quant_research.adapters.central import CentralStore
        from quant_research.adapters.storage import Snapshot, json_value, read_json, write_json
        from quant_research.continuity import session
        from quant_research.continuity.central_ledger import MySQLResearchLedger
        from quant_research.continuity.contracts import runtime_identity, environment_identity
        from quant_research.continuity.delivery import inspect_comparison
        from quant_research.continuity.provider_binding import require_binding, require_native_pool_account_storage
        from quant_research.core.experiment import canonical_hash
        from quant_research.core.nas_paths import resolved_nas_unc
        from quant_research.runner import code_identity, run_campaign
        identity = read(q['identity_ref'])
        assert code_identity() == identity['code_identity'] and runtime_identity() == identity['runtime_identity']
        assert environment_identity() == identity['environment_identity']
        frozen = read(q['binding_result_ref'])
        current_source = frozen['checkpoint_after']['Source_version']
        assert type(current_source) is int and current_source >= 185
        assert frozen['status'] == 'passed' and frozen['Pure_ref'] == q['Pure_ref']
        pure = read(q['Pure_ref'])
        adoption = read(q['Root_Pure_adoption_ref'])
        assert adoption['author'] == '/root' and adoption['Pure_result_ref'] == q['Pure_ref']
        assert adoption['actual_full_NI_read_and_adopted'] is True
        cells = [row for row in frozen['cells'] if row['item'] == q['item']]
        assert len(cells) == 1
        cell = cells[0]
        first_item = pure['rows'][0]['item']
        assert first_item.endswith('-01') and q['item'].split('-')[0] == first_item.split('-')[0]
        if q['item'] == first_item:
            assert q['first_family_closure_ref'] is None
        else:
            first = read(q['first_family_closure_ref'])
            assert first['author'] == '/root' and first['item'] == first_item
            assert first['cohort'] == 'cash_start_2024'
            assert first['Source_version'] in (current_source, frozen['completed_origin_Source_version'])
            assert first['status'] == 'passed_actual_first2024_economic_PUBLIC_and_NAS'
            assert (first.get('actual_Agent_and_Root_economic_reviews_completed') is True or
                    (first.get('actual_Root_solo_economic_review_completed') is True and
                     first.get('review_mode') == 'root_solo_user_authorized' and
                     first.get('independent_reviewer') is False))
            assert first['actual_economic_PUBLIC_binding_completed'] is True
            assert first['new_funds'] == first['Source_changes'] == 0
            assert first['future_financial_authorized'] is first['scientific_promotion'] is False
            for key in ('Root_adoption_ref', 'PUBLIC_result_ref', 'PUBLIC_archive_ref', 'NAS_six_archive_ref'):
                read(first[key])
            first_public = read(first['PUBLIC_result_ref'])
            if first['Source_version'] != current_source:
                assert len(first_public['bindings']) == 1
                first_comparison = first_public['bindings'][0]['comparison_id']
                carry = read(frozen['completed_carry_refs'][first_comparison])
                assert carry['comparison_id'] == first_comparison
                assert carry['new_binding_ref'] == frozen['binding_ref']
            assert first_public['actual_reviewed_comparisons'] == 1 and first_public['new_funds'] == 0
            first_archive = read(first['PUBLIC_archive_ref'])
            assert first_archive['status'] == 'passed'
            assert first_archive['proof_ref']['sha256'] == first['PUBLIC_result_ref']['sha256']
            six = read(first['NAS_six_archive_ref'])
            assert six['status'] == 'passed' and six['files'] == 6
        ledger = MySQLResearchLedger(utility.LANE, workspace=P, store=CentralStore())
        status, body, cp = utility.point(ledger)
        assert cp['Source_version'] == frozen['checkpoint_after']['Source_version'] == current_source
        assert (cp['run_id'], cp['started_at']) == (utility.RUN, utility.START)
        check_saved_stage_gates(q['saved_stage_profile_refs'], identity, cp['Source_version'], read=read, ref=ref)
        assert cp['ledger_sha256'] == frozen['checkpoint_after']['ledger_sha256']
        assert cp['ledger_sequence'] == frozen['checkpoint_after']['ledger_sequence']
        assert cp['full_state_sha256'] == frozen['checkpoint_after']['full_state_sha256']
        assert body['provider_execution_ref'] == frozen['binding_ref']
        assert not status['state'].get('lease') and not status['state'].get('pending') and not body.get('pending')
        assert not any(row['status'] in ('planned', 'running', 'retryable') for row in status['state']['trials'].values())
        previous = [row for row in body['comparisons'] if row['candidate_id'] == cell['candidate_id']
                    and row['window'] == pure['rows'][0]['window']]
        if previous:
            assert len(previous) == 1
            repair_ref = q['registered_zero_account_repair_ref']
            from quant_research.continuity.provider_binding import load_binding, _unsubmitted_repair
            assert frozen['unsubmitted_repair_refs'][cell['comparison_id']] == repair_ref
            packet = read(frozen['repair_ref'])
            link = next(r for r in packet['comparison_links'] if r['new_comparison_id'] == cell['comparison_id'])
            _, prior_pool, prior_jobs = load_binding(packet['previous_binding_ref'], P, lane=utility.LANE)
            _unsubmitted_repair(repair_ref, link, previous[0], body, P,
                                packet['previous_binding_ref'], frozen['binding_ref'], prior_pool,
                                prior_jobs['comparisons'][previous[0]['comparison_id']])
        else:
            assert q['registered_zero_account_repair_ref'] is None
        assert ledger._preflight(status['state'])['status'] == 'passed'
        with Snapshot.reuse_scope():
            prepared = prepare_current_cell(ledger, status, body, pure, q['item'], ref(utility.SELECTOR),
                                            runtime_bridge_ref=frozen['runtime_bridge_ref'])
        feasibility = read(cell['feasibility_ref'])
        plan, comparison = utility.plan_preview(ledger, prepared, feasibility)
        assert plan == read(cell['plan_ref']) and comparison == cell['comparison_id']
        assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
        payload = dict(experiment=prepared['adapter'].specs[0].to_dict(),
            selection_card=dict(classification='inherited', history_refs=feasibility[q['item']]['history_refs']))
        session.require_session(ledger, status['state'], payload=payload, batch=True)
        session.validate_representative(body['validation_ref'], P, adapter=prepared['adapter'])
        binding, pool, inventory = require_binding(body, ledger.mandate(status['state']), P, dispatch=True)
        selected = inventory['comparisons'][comparison]
        expected = {**prepared['native'], **prepared['base']}
        original = {row['account_id']: row['identity'] for row in expected.values()}
        native_original = {row['account_id']: row['identity'] for row in prepared['native'].values()}
        seen = {}
        distinct_base_job = None
        if prepared.get('distinct_base_work'):
            distinct_base_job, base_contract = ctx.module('m_preparation').distinct_base_job(prepared, q['item'])
            assert pool.core['approved_models'][distinct_base_job['model_key']] == \
                   dict(lane=utility.LANE, execution_contract=base_contract)
        base_seen = {}
        for job_ref in selected['jobs'].values():
            job = read(job_ref)
            if job['computation_mode'] == 'continuity':
                assert distinct_base_job is not None
                assert {k:v for k,v in job.items() if k != 'input_refs'} == distinct_base_job
                for scenario in job['scenarios']:
                    ni = scenario['expected_identity']
                    aid = canonical_hash(ni)
                    assert original[aid] == ni and aid not in native_original and aid not in base_seen
                    base_seen[aid] = ni
                continue
            assert job['provider'] == prepared['provider'] and job['request'] == prepared['native_request']
            assert job['computation_mode'] == 'native'
            for scenario in job['scenarios']:
                ni = scenario['expected_identity']
                aid = canonical_hash(ni)
                assert native_original[aid] == ni and aid not in seen
                seen[aid] = ni
        assert seen == native_original and len(native_original) == 9
        expected_jobs = 4 if distinct_base_job is not None else 3
        assert len(expected) == 12 and len(selected['jobs']) == expected_jobs
        assert (seen | base_seen) == original
        assert len(base_seen) == (3 if distinct_base_job is not None else 0)
        assert all(original[aid] == ni for aid, ni in native_original.items())
        guard()
        assert utility.point(ledger) == (status, body, cp)
        output = Path(q['output_root'])
        assert output.parent == utility.W and not output.exists() and resolved_nas_unc(output) is not None
        require_native_pool_account_storage(output/'campaign', output/'campaign/_accounts', utility.CACHE)
        output.mkdir()
        context = dict(schema='Root_AER_original_one_M_actual_context_v1', author='/root',
            actual_owner_PID=os.getpid(), observed_UTC=datetime.now(timezone.utc).isoformat(), checkpoint=cp,
            bootstrap_ref=bootstrap_ref, binding_ref=frozen['binding_ref'], item=q['item'],
            candidate_id=cell['candidate_id'], comparison_id=comparison, full_expected_NI=expected,
            Pure_ref=q['Pure_ref'], plan_ref=cell['plan_ref'], feasibility_ref=cell['feasibility_ref'],
            financial_calls=0, N_calls=0, PUBLIC_calls=0)
        write_json(output/'actual-context-before-Root-money-signature.json', context)
        context_ref = ref(output/'actual-context-before-Root-money-signature.json')
        print(json.dumps(dict(STOP_FOR_Root_current_CP_and_finite_NI_read=True, context_ref=context_ref)), flush=True)
        text = input()
        write_json(output/'Root-dispatch-input.json', json.loads(text))
        money_ref = json.loads(text)['Root_financial_authority_ref']
        authority = read(money_ref)
        assert set(authority) == {'schema', 'author', 'actual_owner_PID', 'helper_ref', 'context_ref',
            'Root_actual_current_CP_source_Pure_and_finite_NI_read', 'one_original_M_authorized',
            'N_PUBLIC_authorized', 'automatic_retry', 'automatic_next_cell', 'scientific_promotion'}
        assert authority['schema'] == 'Root_AER_original_one_Pool_M_authority_v1' and authority['author'] == '/root'
        assert authority['actual_owner_PID'] == os.getpid() and authority['helper_ref'] == ref(ENTRY_FILE)
        assert authority['context_ref'] == context_ref
        assert authority['Root_actual_current_CP_source_Pure_and_finite_NI_read'] is authority['one_original_M_authorized'] is True
        assert all(authority[key] is False for key in ('N_PUBLIC_authorized', 'automatic_retry', 'automatic_next_cell', 'scientific_promotion'))
        observed = datetime.fromisoformat(context['observed_UTC'])
        assert 0 <= (datetime.now(timezone.utc)-observed).total_seconds() <= 600, 'Original AER fresh CP expired'
        guard()
        assert utility.point(ledger) == (status, body, cp)
        archive_path = Path(ctx.ref('m_archive')['path'])
        assert ref(archive_path) == ctx.ref('m_archive')
        archive = load(ref(archive_path), '_Root_AER_M_original_archive')
        gate_inputs = [bootstrap_ref, money_ref, context_ref, ref(ENTRY_FILE), q['utility_ref'],
                       q['guard_receipt_ref'], q['binding_result_ref'], q['Pure_ref'],
                       q['Root_Pure_adoption_ref'], cell['plan_ref'], cell['feasibility_ref']]
        gate_inputs += [frozen['runtime_bridge_ref'], *q['saved_stage_profile_refs'].values()]
        if q['registered_zero_account_repair_ref'] is not None:
            gate_inputs.append(q['registered_zero_account_repair_ref'])
        if q['first_family_closure_ref'] is not None:
            gate_inputs.append(q['first_family_closure_ref'])
        archive.archive(ledger.store, gate_inputs, output/'gate-archive-readback', output/'gate-archive.json',
                        dict(proof_ref=context_ref, financial_calls=0, Source_changes=0))
        assert utility.point(ledger) == (status, body, cp)
        session.require_session(ledger, status['state'], payload=payload, batch=True)
        assert 0 <= (datetime.now(timezone.utc)-observed).total_seconds() <= 600, 'Original AER final pre-M CP expired'
        check_saved_stage_gates(q['saved_stage_profile_refs'], identity, cp['Source_version'], read=read, ref=ref)
        calls, tick, cpu = 0, time.perf_counter(), time.process_time()
        try:
            write_json(output/'financial-call-started.json', dict(authority_ref=money_ref, context_ref=context_ref, automatic_retry=False))
            calls = 1
            with session.session_scope(ledger), (output/'native.log').open('x', encoding='utf-8') as out, \
                    (output/'native.err').open('x', encoding='utf-8') as err, redirect_stdout(out), redirect_stderr(err):
                run_campaign(prepared['adapter'], output/'campaign', feasibility=feasibility, account_cache=str(utility.CACHE))
            guard()
            result_path = output/'campaign'/utility.LANE/'items'/q['item']/'result.json'
            campaign = read_json(result_path)
            assert campaign['status'] == 'completed' and campaign['delivery_comparison_id'] == comparison
            assert read_json(output/'campaign'/utility.LANE/'plan.json') == plan
            pool_path = result_path.parent/'provider-pool-run.json'
            pool_run = read_json(pool_path)
            assert pool_run['requested'] == pool_run['submitted'] == len(pool_run['results']) == expected_jobs
            assert not pool_run['dispatch_stopped_reason']
            assert all(row['status'] == 'completed' and row['gate_decision']['allowed'] for row in pool_run['results'])
            after, compact, after_cp = utility.point(ledger)
            assert after == status and compact['provider_execution_ref'] == body['provider_execution_ref']
            for key in ('comparisons', 'campaigns', 'deliveries'):
                assert compact[key][:-1] == body[key] and len(compact[key]) == len(body[key])+1
            assert {k: v for k, v in compact.items() if k not in ('comparisons', 'campaigns', 'deliveries')} == \
                   {k: v for k, v in body.items() if k not in ('comparisons', 'campaigns', 'deliveries')}
            full_selected = session.materialize_session_body({**compact, 'comparisons': [compact['comparisons'][-1]]}, P)
            spec = full_selected['comparisons'][0]
            assert spec['comparison_id'] == comparison and spec['accounts'] == expected
            assert len(spec['pairs']) == 9 and len(spec['required_tables']) == 7
            observed_result, eligible, evidence = inspect_comparison(spec, full_selected, after['state'], P)
            assert eligible and observed_result['complete'] and not observed_result['errors']
            write_json(output/'comparison-spec.json', spec)
            write_json(output/'observed.json', observed_result)
            write_json(output/'delivery-row.json', compact['deliveries'][-1])
            summary = dict(item=q['item'], cohort='cash_start_2024', candidate_id=cell['candidate_id'],
                comparison_id=comparison, complete=True, eligible=True, errors=[],
                comparison_spec_ref=ref(output/'comparison-spec.json'), observed_ref=ref(output/'observed.json'),
                result_ref=ref(result_path), pool_run_ref=ref(pool_path), pool_outer_clock_ref=pool_run['outer_clock_ref'],
                full_role_NI=expected, logical_roles=12, pairs=9, distinct_accounts=len(original))
            write_json(output/'summary.json', summary)
            write_json(output/'result.json', dict(schema='Root_AER_original_one_Pool_M_result_v1',
                status='passed_STOP_before_saved_N_Root_six_independent_review_and_PUBLIC',
                item=q['item'], cohort='cash_start_2024', candidate_id=cell['candidate_id'], comparison_id=comparison,
                summary_ref=ref(output/'summary.json'), Pure_ref=q['Pure_ref'], binding_ref=frozen['binding_ref'],
                runtime_bridge_ref=frozen['runtime_bridge_ref'],
                context_ref=context_ref, Root_money_authority_ref=money_ref, after_checkpoint=after_cp,
                financial_stage_calls=1, new_Source_or_Pure=0, N_calls=0, PUBLIC_calls=0, automatic_retry=False))
            members = [ref(path) for path in output.iterdir() if path.is_file()]
            members += [bootstrap_ref, money_ref, ref(ENTRY_FILE), q['utility_ref'], q['guard_receipt_ref'],
                        q['binding_result_ref'], q['Pure_ref'], q['Root_Pure_adoption_ref'], ref(result_path),
                        ref(pool_path), *evidence]
            # Evidence returned by the original inspector may use historical two-key refs.
            physical = []
            for row in members:
                original_path = Path(row['path'])
                if original_path.is_file():
                    actual_path = original_path
                else:
                    assert original_path.suffix.lower() != '.py', 'Restore exact Python suffix before any import'
                    from quant_research.continuity.contracts import verify_ref
                    actual_path = verify_ref(row, P)
                physical.append(ref(actual_path))
            for old, actual in zip(members, physical):
                assert old['sha256'] == actual['sha256']
                assert 'bytes' not in old or old['bytes'] == actual['bytes']
            archive.archive(ledger.store, physical, output/'archive-readback', output/'archive/archive.json',
                            dict(proof_ref=ref(output/'result.json'), financial_stage_calls=1, Source_changes=0))
        except BaseException:
            write_json(output/'failure.json', dict(traceback=traceback.format_exc(),
                financial_stage_calls_started=calls, automatic_retry=False))
            raise
        finally:
            write_json(output/'clock.json', dict(wall_seconds=time.perf_counter()-tick,
                CPU_seconds=time.process_time()-cpu, financial_stage_calls_started=calls,
                human_seconds=None, includes_Root_signature_wait=False, automatic_retry=False))

    return main(ctx.stage['request_ref'])
