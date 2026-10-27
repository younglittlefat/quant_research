"""Prepare and qualify an actual FIRE role family without projecting roles away."""
from copy import deepcopy
from pathlib import Path
import json
import time

STAGE_VERSION = 1


def _read(ctx, ref):
    from ..contracts import verify_ref
    return json.loads(verify_ref(ref, ctx.workspace).read_bytes())


def prepare_family(ctx, q):
    """Original Source/Pure, jobs and full NIs; no dispatch or central writes."""
    from unittest.mock import patch
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, json_value, write_json
    from quant_research.continuity import session, provider_pool
    from ..central_ledger import MySQLResearchLedger
    from ..provider_binding import load_binding
    from ..cell_spec import nas_output, pinned
    from ..cell_pipeline import reference
    from ..contracts import runtime_identity, environment_identity, verify_ref
    from quant_research.core.experiment import canonical_hash

    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    assert q['Root_original_Source_and_Pure_reviewed'] is True and q['Root_source_judgment'].strip()
    contract = _read(ctx, q['contract_ref'])
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert contract['Source_version'] == status['state']['active_version']
    assert contract['body_revision'] == revision and ledger._preflight(status['state'])['status'] == 'passed'
    assert 0 < len(contract['rows']) <= 10
    previous = body['provider_execution_ref']
    old, old_pool, old_jobs = load_binding(previous, ctx.workspace, lane=body['lane'])
    out = nas_output(q['output_root']); assert not out.exists(); out.mkdir(parents=True)
    def save(name, value):
        path = out/name; assert not path.exists(); write_json(path, value); return reference(path)
    source = save('Source-Pure-inheritance.json', dict(author='/root', contract_ref=q['contract_ref'],
        original_registered_provider=contract['provider'], Root_literal_judgment=q['Root_source_judgment'],
        financial_calls=0, scientific_promotion=False))
    core = dict(schema='provider_pool_execution_v2', purpose='research', runtime=runtime_identity(),
        environment=environment_identity(), max_workers=old_pool.core['max_workers'], approved_models={})
    auth, cells, failures = {}, [], deepcopy(contract['failures'])
    inventory = dict(schema='native_provider_execution_jobs_v2', comparisons={})
    family = ctx.module('batch')
    def deny(*args, **kwargs):
        raise AssertionError('FIRE family preparation cannot execute accounts')
    with patch.object(runner, 'execute_account', deny), patch.object(runner, 'run_campaign', deny), Snapshot.reuse_scope():
        for row in contract['rows']:
            try:
                prepared = family.prepare_one(ctx, ledger, status, body, contract, row)
                card = family.feasibility(row, q['contract_ref'], source, body)
                plan, cid = ctx.module('original_M').preview_campaign_plan(ledger, prepared, card)
                assert cid not in {s['comparison_id'] for s in body['comparisons']}, 'registered campaign must resume'
                plan_ref = save(row['item']+'-plan.json', plan)
                feasibility_ref = save(row['item']+'-feasibility.json', card)
                entry = dict(model_key=None, jobs={}, job_models={})
                groups, seen = [], set()
                for target, direction in prepared['adapter'].target_directions.items():
                    scenarios = []
                    for role, key, cost, delay, withdrawal in prepared['adapter'].account_jobs:
                        if key != target: continue
                        ni = prepared['native'][role]
                        if ni['account_id'] in seen: continue
                        seen.add(ni['account_id'])
                        scenarios.append(dict(name=role, cost=cost, delay=delay, withdrawal=withdrawal,
                                              expected_identity=ni['identity']))
                    if scenarios:
                        actual = {**prepared['prepared'], 'targets':prepared['targets'][target][0],
                                  'details':prepared['targets'][target][1]}
                        groups.append((target, dict(key=prepared['adapter'].keys[0], direction=direction),
                                       scenarios, actual, deepcopy(prepared['native_request']), 'native'))
                separate = []
                for role, ni in prepared['base'].items():
                    if ni['account_id'] in seen: continue
                    seen.add(ni['account_id']); identity = ni['identity']
                    separate.append(dict(name=role.replace(':','_'), cost=identity['cost'], delay=identity['delay'],
                                         withdrawal=identity['withdrawal'], expected_identity=identity))
                if separate:
                    from ..execution import prepare
                    actual = prepare(contract['provider'], prepared['base_request'], ctx.workspace)
                    groups.append(('true_Base', None, separate, actual, deepcopy(prepared['base_request']), 'continuity'))
                assert seen == {x['account_id'] for x in [*prepared['native'].values(), *prepared['base'].values()]}
                for target, selection, scenarios, actual, request, mode in groups:
                    if q.get('fixture_account_cache'):
                        assert ctx.spec['purpose'] == 'engineering_fixture'
                        cache = nas_output(q['fixture_account_cache'])
                        assert cache.resolve().is_relative_to(nas_output(ctx.parameters['fixture_root']).resolve())
                        request['account_cache'] = str(cache); request['mandate']['account_cache'] = str(cache)
                    job = dict(schema='provider_pool_job_v1', job_id='FIRE_'+row['candidate_id'][:16]+'_'+row['cohort']+'_'+target,
                        cell_id=row['candidate_id']+':'+row['cohort']+':'+target, model_key='pending', lane=body['lane'],
                        provider=contract['provider'], provider_sha256=canonical_hash(contract['provider']), request=request,
                        selection=selection, scenarios=scenarios, computation_mode=mode)
                    mechanics = json_value(provider_pool.derive_execution_contract(actual, job, ['execution_rules']))
                    tag = row['cohort'].removeprefix('cash_start_')
                    model = 'FIRE'+tag+'_'+('Base' if mode == 'continuity' else 'Native')+str(len(scenarios))+'_'+canonical_hash(mechanics)[:10]
                    spec = dict(lane=body['lane'], execution_contract=mechanics)
                    assert model not in core['approved_models'] or core['approved_models'][model] == spec
                    core['approved_models'][model] = spec; job['model_key'] = model
                    job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
                    graph = {}
                    for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                        actual_path = verify_ref(dict(path=path, sha256=sha), ctx.workspace)
                        graph[(path,sha)] = dict(path=path, sha256=sha, bytes=actual_path.stat().st_size)
                    job['input_refs'] = list(graph.values())
                    authorization = auth.setdefault(model, dict(provider_sha256=[], financial_contract_sha256=[]))
                    for name in authorization:
                        if job[name] not in authorization[name]: authorization[name].append(job[name])
                    provider_pool._validate_job(job, core, authorization, rehash_inputs=False)
                    entry['jobs'][target] = save(job['job_id']+'.json', job)
                    entry['job_models'][target] = model
                    if target == 'candidate': entry['model_key'] = model
                assert entry['model_key']
                if cells: assert entry['model_key'] == cells[0]['pool_inventory']['model_key'], 'one family per batch'
                inventory['comparisons'][cid] = entry
                cells.append(dict(item=row['item'], execution_item_id=row['execution_item_id'], candidate_id=row['candidate_id'],
                    comparison_id=cid, cohort=row['cohort'], window=row['window'], plan_ref=plan_ref,
                    feasibility_ref=feasibility_ref, native=prepared['native'], true_Base=prepared['base'],
                    pool_inventory=entry, contract_row=row))
            except Exception:
                import traceback
                failure = dict(item=row['item'], stage='FIRE_family_prepare', financial_calls=0,
                               automatic_retry=False, error=traceback.format_exc())
                failures.append(dict(item=row['item'], failure_ref=save(row['item']+'-STOP.json', failure)))
    assert cells and ledger.status() == status
    assert session.load_session(ledger, materialize_accounts=False)[0] == body
    execution_ref = save('execution-core.json', core)
    groups = {}
    for model in core['approved_models']:
        key = model+'_Pool3_persistent_shared_NAS'
        acceptance = dict(schema='performance_gate_acceptance_v1', author='/root', lane=body['lane'],
            comparable_key=key, stage='compute', entry_version=execution_ref['sha256'], max_inflight=core['max_workers'],
            parallel_pilot=True, status='passed', correctness_passed=True, preparation_source_ref=source,
            basis='Exact actual Source/Pure, full NI and frozen financial engine; private full runner chain precedes production adoption. First-five timing remains original record-only policy.')
        groups[model] = dict(lane=body['lane'], comparable_key=key, stage='compute',
                            acceptance_ref=save(model+'-acceptance.json', acceptance), baseline_ref=None)
    # Reused mechanical models retain their original baseline reference and pilot settings.
    for model in groups.keys() & old_pool.envelope['groups'].keys():
        previous_group = old_pool.envelope['groups'][model]
        assert old_pool.core['approved_models'][model] == core['approved_models'][model]
        groups[model]['baseline_ref'] = previous_group['baseline_ref']
        old_acceptance = _read(ctx, previous_group['acceptance_ref'])
        assert old_acceptance.get('parallel_pilot', False) is True
    profile = dict(schema='provider_pool_profile_v2', execution_ref=execution_ref,
        gate_root=old_pool.envelope['gate_root'], output_root=str(out/'Pool-output'),
        parent_writer_authority_ref=old_pool.envelope['parent_writer_authority_ref'], groups=groups, authorizations=auth)
    profile_ref = save('profile.json', profile)
    primary = cells[0]['pool_inventory']['model_key']; delivery_key=primary+'_original_comparison_delivery'
    acceptance = dict(schema='performance_gate_acceptance_v1', author='/root', lane=body['lane'],
        comparable_key=delivery_key, stage='research_delivery', entry_version=execution_ref['sha256'],
        max_inflight=1, parallel_pilot=False, status='passed', correctness_passed=True, preparation_source_ref=source)
    binding = dict(schema='native_provider_execution_binding_v1', profile_ref=profile_ref,
        jobs_ref=save('jobs.json', inventory), pilot=old['pilot'], closure_group=dict(lane=body['lane'], model_key=primary,
            comparable_key=delivery_key, entry_version=execution_ref['sha256'],
            acceptance_ref=save('delivery-acceptance.json', acceptance), baseline_ref=None,
            max_inflight=1, output_root=str(out/'delivery-observations')))
    result = dict(schema='native_FIRE_execution_family_preparation_v1', status='passed_readonly_preparation', author='/root',
        cells=cells, failures=failures, cohort=cells[0]['cohort'], window=cells[0]['window'], contract_ref=q['contract_ref'],
        binding_ref=save('binding.json', binding), previous_binding_ref=previous, financial_calls=0, Source_changes=0,
        execution_ref=execution_ref, execution_contracts=core['approved_models'], original_gate_root=profile['gate_root'])
    save('result.json', result)
    return result


def install_family(ctx, q):
    """Preserve old gate prefixes, recover shared groups, then one original CAS."""
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from ..central_ledger import MySQLResearchLedger
    from ..provider_binding import load_binding
    from ..cell_spec import nas_output, pinned
    from ..cell_pipeline import reference
    from .. import session
    from quant_research.core.experiment import canonical_hash

    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes()) and q['author'] == '/root'
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    # prepare_session validates the complete materialized history. Sign that
    # same projection here; compact account sidecars are a different schema.
    status=ledger.status(); body,_,_=session.load_session(ledger, state=status['state'], materialize_accounts=True)
    prepared=_read(ctx,q['preparation_ref']); previous=body['provider_execution_ref']
    assert previous == prepared['previous_binding_ref'] and prepared['financial_calls'] == 0
    old, old_pool, _ = load_binding(previous,ctx.workspace,lane=body['lane'])
    new, pool, _ = load_binding(prepared['binding_ref'],ctx.workspace,lane=body['lane'])
    out=nas_output(q['output_root']); assert not out.exists(); out.mkdir(parents=True)
    def save(name,value):
        path=out/name; assert not path.exists(); write_json(path,value); return reference(path)
    snapshots={}
    for group in [*old_pool.envelope['groups'].values(),old['closure_group']]:
        key=group['comparable_key']; folder=old_pool.gate._folder(group['lane'],key)
        snapshots[key]={}
        for filename,refkey in (('state.json','state_ref'),('events.jsonl','events_ref'),('completed.jsonl','completed_ref')):
            dest=out/'before-gates'/key/filename; dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes((folder/filename).read_bytes()); snapshots[key][refkey]=reference(dest)
    proof=dict(schema='native_FIRE_execution_family_transition_v1',author='/root',purpose=ctx.spec['purpose'],
        previous_binding_ref=previous,next_binding_ref=prepared['binding_ref'],Source_version=status['state']['active_version'],
        run_id=body['run_id'],started_at=body['started_at'],comparisons_sha256=canonical_hash(body['comparisons']),
        deliveries_sha256=canonical_hash(body['deliveries']),policy_ref=q['policy_ref'],preparation_ref=q['preparation_ref'],
        financial_source_check_ref=q['financial_source_check_ref'],old_gate_snapshots=snapshots,
        fixture_root=ctx.parameters.get('fixture_root'),output_root=str(out),qualification_ref=q.get('qualification_ref'))
    proof_ref=save('model-transition.json',proof)
    # Validate private isolation / production full-chain evidence before any
    # gate recovery mutates its append-only history.
    from ..model_transition import transition_models
    transition_models(previous,prepared['binding_ref'],body,status['state'],ctx.workspace,proof_ref,
                      store=ledger.store,allow_pending_shared_recovery=True)
    # Shared compute groups keep their original baselines and cumulative counts.
    common=pool.envelope['groups'].keys() & old_pool.envelope['groups'].keys()
    for model in common:
        assert pool.core['approved_models'][model] == old_pool.core['approved_models'][model]
        _recover_shared(ctx, old_pool, pool, model, q['shared_worker_validation_ref'],out/model)
    with session.session_scope(ledger):
        session.prepare_session(ledger,run_id=body['run_id'],resume=True,
            provider_execution_ref=prepared['binding_ref'],provider_execution_model_ref=proof_ref)
    result={**prepared,'schema':'native_FIRE_batch_preparation_v1','status':'passed',
        'model_transition_ref':proof_ref,'family_preparation_ref':q['preparation_ref']}
    assert ledger.status()==status
    save('result.json',result)
    return result


def _recover_shared(ctx, old_pool, pool, model, validation_ref, out):
    """The original drift STOP and finite recover, using real cached worker clocks."""
    from statistics import median
    from quant_research.adapters.performance_gate import DispatchBlocked
    from quant_research.adapters.storage import write_json
    from ..cell_pipeline import reference
    from quant_research.core.experiment import canonical_hash
    out.mkdir()
    def save(name,value):
        path=out/name; assert not path.exists();write_json(path,value);return reference(path)
    finite=_read(ctx,validation_ref)
    assert finite['status']=='passed_saved_original_worker_runtime'
    assert finite['current_runtime']==pool.core['runtime']
    rows=[r for r in finite['results'] if r['model_key']==model]
    assert rows and all(r['saved_full_books_exact'] and r['all_full_NI_original_checks_passed'] for r in rows)
    group=old_pool.envelope['groups'][model]; target=pool.envelope['groups'][model]; gate=old_pool.gate
    before=gate._load(gate._folder(group['lane'],group['comparable_key']))['state']
    assert not before['pending'] and before['block'] is None
    assert target['baseline_ref']==group['baseline_ref']
    if before['entry_version']==pool.entry_version:
        assert before['acceptance_ref']==target['acceptance_ref']
        return
    try:
        gate.reserve(group['lane'],group['comparable_key'],'FIRE-family-entry-preflight-'+model,
            pool.entry_version,cell_id='FIRE-family-entry-preflight-'+model,pilot=True,max_inflight=pool.core['max_workers'])
    except DispatchBlocked as error:
        assert str(error)=='entry_version_drift'
    else:
        raise AssertionError('Shared group entry drift must STOP')
    blocked=gate._load(gate._folder(group['lane'],group['comparable_key']))['state']
    common=dict(lane=group['lane'],comparable_key=group['comparable_key'],stage=group['stage'],
        block_id=blocked['block']['id'],old_entry_version=old_pool.entry_version,new_entry_version=pool.entry_version)
    change=save('change.json',dict(author='/root',model=model,validation_ref=validation_ref,
        old_profile_ref=old_pool.profile_ref,new_profile_ref=pool.profile_ref,unchanged_execution_contract=pool.core['approved_models'][model]))
    repair=save('repair.json',dict(schema='performance_gate_repair_v1',repair_id=canonical_hash(common),
        **common,change_ref=change,new_acceptance_ref=target['acceptance_ref'],quarantined_cells={}))
    samples=[]
    for i,row in enumerate(rows):
        value=dict(schema='performance_gate_validation_sample_v1',lane=group['lane'],comparable_key=group['comparable_key'],
            stage=group['stage'],entry_version=pool.entry_version,sample_id='saved-worker-'+str(i),
            wall_seconds=row['wall_seconds'],status='completed',correctness_passed=True,observation_complete=True,
            actual_worker_clock_ref=row['worker_result']['clock_ref'],actual_validation_ref=validation_ref)
        samples.append(dict(sample_id=value['sample_id'],wall_seconds=value['wall_seconds'],evidence_ref=save('sample-'+str(i)+'.json',value)))
    validation=save('validation.json',dict(schema='performance_gate_validation_v1',**common,repair_ref=repair,
        correctness_passed=True,observation_complete=True,limited_validation=True,performance_recovered=True,
        bounded_pilot_only=before['baseline'] is None,samples=samples))
    if before['baseline'] is not None:
        assert median(r['wall_seconds'] for r in rows)<=1.2*before['baseline']['median_seconds']
    gate.recover(group['lane'],group['comparable_key'],repair_ref=repair,validation_ref=validation)
