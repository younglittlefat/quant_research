"""Authorized AER batch stages; frozen financial functions retain their rules.

The preparation stage is the original read-only NI contract with explicit
spec dependencies. Batch transport never changes account identities or books.
"""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import json
import os
import sys
import time

from quant_research.continuity.process_guard import wait_for_original_guard
from quant_research.adapters.storage import write_json
from quant_research.continuity.cell_pipeline import reference

STAGE_VERSION = 2


def project_AER_execution_signature(body, spec, days, workspace, payload):
    """Apply only the user's fixed, evidence-bound parent/finite class projection."""
    from quant_research.continuity.contracts import require, verify_ref
    from quant_research.core.experiment import canonical_hash
    prefix = 'aer-engine-continuity:'
    rows = [row for row in body.get('deliveries', [])
            if row.get('item_id') == prefix+spec['comparison_id'] and row.get('status') == 'completed']
    if not rows:
        return None
    require(body['lane'] == 'adaptive_etf_rotation' and body['scope'] == 'historical_supplement'
            and body['run_id'] == 'research-period-aer-20261006' and len(rows) == 1,
            'AER engine continuity is limited to the original native task')
    row = rows[0]
    require(row.get('classification') == 'inherited' and
            not any(row.get(key) for key in ('trial_id', 'comparison_id', 'economic_review_ref')),
            'AER engine continuity must be an auxiliary evidence delivery')
    read = lambda ref: _read_dependency(ref, workspace)
    document = read(row['result_ref'])
    require(document.get('schema') == 'original_AER_engine_continuity_v1'
            and document.get('author') == '/root' and document.get('status') == 'passed_actual_Root_adoption'
            and document.get('scientific_promotion') is False,
            'AER engine continuity lacks actual Root adoption')
    authorization_ref = document['authorization_ref']
    require(authorization_ref.get('sha256') == '37a686dbcece628d15c9e1f920c82acb15403e11d16c1a0ef74a751b47919b30'
            and authorization_ref.get('bytes') == 769,
            'AER engine continuity needs the exact conditional user authorization')
    authorization = read(authorization_ref)
    require(authorization['user_answer'] == '授权有条件的定点连续性验证与投影',
            'AER engine continuity authorization differs')
    require(document['candidate_id'] == spec['candidate_id']
            and document['comparison_id'] == spec['comparison_id']
            and document['comparison_sha256'] == canonical_hash(spec)
            and document['period_plan_ref'] == body['period_plan_ref']
            and document['calendar_sha256'] == canonical_hash(days)
            and document['original_NI_sha256'] == canonical_hash(spec['accounts'])
            and document['from_engine'] == 'FiniteC889PeriodAER'
            and document['to_engine'] == 'PeriodAER',
            'AER engine continuity changed the comparison, NI, model or calendar')
    validation = read(document['same_input_validation_ref'])
    require(validation.get('status') == 'passed_AER_original_parent_same_input_engine_continuity'
            and all(validation.get(key) is True for key in (
                'all_seven_books_fields_exact', 'all_NI_fields_except_engine_exact',
                'same_frozen_state', 'inherited_financial_methods_identical', 'financial_source38_unchanged'))
            and validation.get('production_writes') == 0 and validation.get('financial_replays_of_production') == 0,
            'AER engine continuity requires exact same-input finite validation')
    models = document['model_refs']
    require(models == validation['model_refs'] and set(models) == {'PeriodAER', 'FiniteC889PeriodAER'},
            'AER engine continuity model references differ')
    from .period_aer_selection import ANNUAL_SHA, FINITE_SHA
    require(models['PeriodAER']['sha256'] == ANNUAL_SHA
            and models['FiniteC889PeriodAER']['sha256'] == FINITE_SHA,
            'AER engine continuity is limited to the two frozen original implementations')
    for ref in models.values():
        verify_ref(ref, workspace)
    financial = read(document['financial_source_check_ref'])
    require(len(financial['files']) == 38, 'AER continuity financial source set changed')
    for source in financial['files']:
        require(reference(source['path'])['sha256'] == source['baseline_sha256'],
                'AER continuity financial source changed')
    require(document['original_signature_payload'] == payload and payload['capital'] == 50000
            and all(role['engine'] == 'FiniteC889PeriodAER' for role in payload['roles'].values()),
            'AER continuity differs from the actual original signature input')
    projected = deepcopy(payload)
    for role in projected['roles'].values():
        role['engine'] = 'PeriodAER'
    require(document['projected_signature_sha256'] == canonical_hash(projected),
            'AER continuity projected more than the authorized model name')
    refs = [row['result_ref'], authorization_ref, document['same_input_validation_ref'],
            document['financial_source_check_ref'], *models.values()]
    return projected, refs


def _AER_engine_continuity_delivery(body, spec, days, workspace, output, validation_ref, financial_ref):
    """Append the fixed authorized name proof without replacing any NI or receipt."""
    from quant_research.continuity import period_coverage
    from quant_research.core.experiment import canonical_hash
    item_id = 'aer-engine-continuity:'+spec['comparison_id']
    existing = [row for row in body['deliveries'] if row['item_id'] == item_id]
    if existing:
        assert len(existing) == 1
        original = _read_dependency(existing[0]['result_ref'], workspace)
        assert original['same_input_validation_ref'] == validation_ref
        # The original verifier, including every fixed source SHA, still runs.
        period_coverage._period_execution_signature(body, spec, days, workspace)
        return existing[0], False
    validation = _read_dependency(validation_ref, workspace)
    assert validation['financial_source_check_ref'] == financial_ref
    payload = {}
    period_coverage._period_execution_signature(body, spec, days, workspace, payload_receiver=payload)
    projected = deepcopy(payload)
    for role in projected['roles'].values():
        assert role['engine'] == 'FiniteC889PeriodAER'
        role['engine'] = 'PeriodAER'
    path = Path(output)/'engine-continuity.json'
    assert not path.exists()
    write_json(path, dict(schema='original_AER_engine_continuity_v1', author='/root',
        status='passed_actual_Root_adoption', scientific_promotion=False,
        authorization_ref=validation['authorization_ref'], same_input_validation_ref=validation_ref,
        financial_source_check_ref=financial_ref, model_refs=validation['model_refs'],
        candidate_id=spec['candidate_id'], comparison_id=spec['comparison_id'],
        comparison_sha256=canonical_hash(spec), period_plan_ref=body['period_plan_ref'],
        calendar_sha256=canonical_hash(days), original_NI_sha256=canonical_hash(spec['accounts']),
        from_engine='FiniteC889PeriodAER', to_engine='PeriodAER',
        original_signature_payload=payload, projected_signature_sha256=canonical_hash(projected)))
    row = dict(item_id=item_id, classification='inherited', status='completed', result_ref=reference(path))
    verified, _ = project_AER_execution_signature(
        {**body, 'deliveries':[*body['deliveries'], row]}, spec, days, workspace, payload)
    assert verified == projected
    return row, True


def prepare_contract(ctx, request):
    P = ctx.workspace
    utility = ctx.module('utility')
    read, ref, native_provider = utility.read, utility.ref, utility.native_provider
    GUARD, CACHE = Path(ctx.ref('guard')['path']), Path(ctx.parameters['account_cache'])
    request_ref = ctx.stage['request_ref']
    assert request == read(request_ref)
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, write_json, json_value
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import canonical_hash, runtime_identity, environment_identity
    from quant_research.continuity.delivery import candidate_identity
    from quant_research.continuity.execution import prepare
    from quant_research.continuity.implementation import prepare_check
    from quant_research.continuity.period_coverage import supplement_admission, implementation_constraints
    from quant_research.continuity.campaign_delivery import contract_binding, prepare_base
    from quant_research.core.nas_paths import resolved_nas_unc
    from quant_research import runner
    import pandas as pd

    q = read(request_ref)
    assert q['schema'] == 'Root_original_AER_readonly_contract_request_v1' and q['author'] == '/root'
    assert q['actual_owner_PID'] == os.getpid() and q['Root_readonly_preparation_authorized'] is True
    assert all(q[k] is False for k in ('funds_authorized', 'PUBLIC_authorized', 'Source_adopted', 'automatic_retry'))
    assert Path.cwd().resolve() == P and not sys.flags.optimize
    identity = read(q['identity_ref'])
    assert runner.code_identity() == identity['code_identity'] and runtime_identity() == identity['runtime_identity']
    assert environment_identity() == identity['environment_identity']
    out = Path(q['output_root'])
    assert resolved_nas_unc(out) is not None and not out.exists()
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    wait_for_original_guard(guard, out.parent/(out.name+'-guard-waits'))
    tick = time.perf_counter()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=P, store=CentralStore())
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed'
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert status['state']['active_version'] == q['Source_version'] and not status['state'].get('lease')
    assert not status['state'].get('pending') and not body.get('pending')
    assert revision == q['expected_body_revision']
    # No dispatch, Source/Pure adoption or task mutation is possible here.
    # Real entrypoints retain full live session/hour/representative Gates.
    # Fresh source preflight and exact compact revision remain checked here.
    mandate = ledger.mandate(status['state'])
    assert mandate['purpose'] == 'research' and mandate['execution']['initial_cash'] == 50000
    template = read(q['request_template_ref'])
    catalog = read(q['ordinary_catalog_ref'])
    out.mkdir()
    cases, requests = [], []
    for item in q['items']:
        row = catalog['items'][item]
        experiment = row['experiment']
        assert candidate_identity(experiment) == row['candidate_id']
        cases.append({'item': item, 'candidate_id': row['candidate_id'], 'cohort': q['cohort'],
                      'window': q['window'], 'experiment': experiment})
        request = {**deepcopy(template), 'experiment': experiment, 'window': q['window'], 'mandate': mandate,
                   'runtime': runtime_identity(), 'environment': environment_identity(), 'account_cache': str(CACHE),
                   'execution': mandate['execution'], 'implementation_checks': True,
                   'historical_admission': supplement_admission([experiment], body, P),
                   'constraints': implementation_constraints(mandate, body, row['candidate_id'], P, experiment=experiment)}
        write_json(out/(item+'-request.json'), request)
        requests.append({'item': item, 'candidate_id': row['candidate_id'], 'cohort': q['cohort'],
                         'request_ref': ref(out/(item+'-request.json'))})
    scope = {'schema': 'Root_original_AER_finite_readonly_selection_v1', 'author': '/root', 'cases': cases,
             'ordinary_catalog_ref': q['ordinary_catalog_ref'], 'Source_version': q['Source_version'],
             'financial_calls': 0, 'Source_adopted': False, 'future_financial_authorized': False}
    write_json(out/'scope.json', scope)
    scope_ref = ref(out/'scope.json')
    selector_ref = ctx.ref('selector')
    from . import period_aer_selection
    assert selector_ref == ref(period_aer_selection.__file__)
    provider = native_provider(mandate['benchmarks'][mandate['target']], scope_ref, selector_ref)
    rows = []
    # These account entrypoints are forbidden throughout the read-only preparation.
    with patch.object(runner, 'execute_account', side_effect=AssertionError('Read-only contract: account execution forbidden')), \
         patch.object(runner, 'run_campaign', side_effect=AssertionError('Read-only contract: campaign execution forbidden')), \
         Snapshot.reuse_scope():
        for case, request_row in zip(cases, requests):
            request = read(request_row['request_ref'])
            prepared = prepare(provider, request, P, role='deployed')
            adapter = prepared['adapter']
            period_aer_selection.require_original_class(adapter)
            assert adapter.specs[0].to_dict() == case['experiment']
            assert adapter.initial_cash == 50000 and not getattr(adapter, 'initial_positions', {})
            targets, directions, native = {}, [], {}
            folder = out/case['item']
            folder.mkdir()
            for key, direction in adapter.target_directions.items():
                target, details = adapter.targets(adapter.keys[0], direction)
                preflight = adapter.preflight(target, details)
                assert preflight['status'] == 'passed'
                check = None
                if key == 'candidate':
                    check = prepare_check(adapter, target, details, adapter.sessions, request['constraints'],
                                          historical_admission=request['historical_admission'])
                    assert check['status'] == 'passed'
                    details['_implementation_check'] = check
                target.to_parquet(folder/(key+'-targets.parquet'), index=True)
                details['receipt'].to_parquet(folder/(key+'-receipt.parquet'), index=False)
                detail_frames = {}
                for name, value in details.items():
                    if isinstance(value, pd.DataFrame):
                        path = folder/(key+'-details-'+name+'.parquet')
                        value.to_parquet(path, index=True)
                        detail_frames[name] = ref(path)
                targets[key] = target, details
                directions.append({'key': key, 'direction': direction, 'preflight': preflight,
                                   'implementation_check': json_value(check),
                                   'targets_ref': ref(folder/(key+'-targets.parquet')),
                                   'receipt_ref': ref(folder/(key+'-receipt.parquet')),
                                   'targets_identity': runner.frame_identity(target),
                                   'receipt_identity': runner.frame_identity(details['receipt']),
                                   'complete_details': {
                                       'metadata': json_value({k: v for k, v in details.items() if not isinstance(v, pd.DataFrame)}),
                                       'frame_refs': detail_frames}})
            for role, key, cost, delay, withdrawal in adapter.account_jobs:
                ni = json_value(runner.account_identity(adapter, *targets[key], cost=cost, delay=delay, withdrawal=withdrawal))
                native[role] = {'identity': ni, 'account_id': canonical_hash(ni)}
            base_plan = {'lane': 'adaptive_etf_rotation', 'initial_cash': adapter.initial_cash,
                         'account_jobs': adapter.account_jobs, 'delivery_contract': contract_binding(ledger, adapter)}
            bases, work, aliases = prepare_base(ledger, adapter, base_plan, adapter.specs[0], native)
            rows.append({'item': case['item'], 'candidate_id': case['candidate_id'], 'cohort': case['cohort'],
                         'sessions': len(adapter.sessions), 'native_full_NI': native,
                         'actual_Base_full_NI': json_value(bases), 'actual_Base_alias_metadata': json_value(aliases),
                         'Base_compute_work_required': list(work), 'directions': directions,
                         'account_jobs': json_value(adapter.account_jobs), 'role_names': adapter.role_names,
                         'target_directions': adapter.target_directions, 'sources': adapter.sources,
                         'original_dependency_receipt': json_value(prepared['_original_benchmark_dependency_receipt'])})
    after = ledger.status()
    current, _, current_revision = session.load_session(ledger, state=after['state'], materialize_accounts=False)
    assert after == status and current == body and current_revision == revision
    wait_for_original_guard(guard, out.parent/(out.name+'-guard-waits'))
    write_json(out/'result.json', {'status': 'prepared_readonly_contract_pending_Source_adoption_and_real_Pure',
        'schema': 'Root_original_AER_readonly_contract_result_v1', 'author': '/root', 'rows': rows,
        'request_refs': requests, 'scope_ref': scope_ref, 'provider': provider, 'request_ref': request_ref,
        'Source_version': q['Source_version'], 'body_revision': revision,
        'financial_calls': 0, 'new_accounts': 0, 'research_ledger_writes': 0, 'Source_adopted': False,
        'PUBLIC_calls': 0, 'new_subagents': 0, 'normal_samples_added': 0, 'wall_seconds': time.perf_counter()-tick,
        'human_seconds': None, 'UTC': datetime.now(timezone.utc).isoformat()})
    print(json.dumps({'result_ref': ref(out/'result.json'), 'rows': len(rows), 'financial_calls': 0}), flush=True)


    return read(ref(out/'result.json'))


def prepare_pool(ctx, q):
    """Freeze one actual cohort and its complete jobs, without dispatch or CAS."""
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, json_value, write_json
    from quant_research.continuity import session, provider_pool
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference as ref
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.contracts import runtime_identity, environment_identity, verify_ref
    from quant_research.continuity.provider_binding import load_binding
    from quant_research.core.experiment import canonical_hash
    from quant_research.continuity.models import period_aer_source
    from quant_research.continuity.batch_policy import current_policy_ref
    assert q == json.loads(Path(ctx.stage['request_ref']['path']).read_bytes())
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    assert q['Root_source_and_NI_checks_reviewed'] is True and q['Root_source_judgment'].strip()
    policy = current_policy_ref()
    assert policy == q['policy_ref']
    out = nas_output(q['output_root'])
    assert not out.exists()
    out.mkdir(parents=True)
    read = lambda reference: json.loads(verify_ref(reference, ctx.workspace).read_bytes())
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda: wait_for_original_guard(guard, out/'external-guard-STOPs')
    check_guard()
    contract = read(q['contract_ref'])
    assert contract['status'] == 'prepared_readonly_contract_pending_Source_adoption_and_real_Pure'
    assert contract['financial_calls'] == contract['new_accounts'] == contract['research_ledger_writes'] == 0
    assert 0 < len(contract['rows']) <= 10
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    utility = ctx.module('utility')
    status, body, before = utility.point(ledger)
    assert contract['Source_version'] == before['Source_version'] and contract['body_revision'] == before['session_revision']
    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(), environment_identity=environment_identity())
    assert identity == read(q['identity_ref'])
    session.require_session(ledger, status['state'])
    original_request = read(contract['request_refs'][0]['request_ref'])
    cohort, window = contract['rows'][0]['cohort'], original_request['window']
    rows = []
    for row in contract['rows']:
        assert row['cohort'] == cohort and len(row['native_full_NI']) == 9 and len(row['actual_Base_full_NI']) == 3
        assert not row['Base_compute_work_required'] and len(row['actual_Base_alias_metadata']) == 3
        rows.append(dict(item=row['item'], candidate_id=row['candidate_id'], cohort=cohort, window=window,
            sessions=row['sessions'], account_jobs=row['account_jobs'], role_names=row['role_names'],
            target_directions=row['target_directions'], dependency_receipt=row['original_dependency_receipt'],
            execution_native_full_NI=row['native_full_NI'],
            directions=[dict(key=d['key'], direction=d['direction'], targets=d['targets_identity'],
                receipt=d['receipt_identity'], implementation_check=d['implementation_check']) for d in row['directions']],
            true_Base=[dict(role=role, actual_execution_Base=value,
                original_native_alias=row['actual_Base_alias_metadata'][role])
                for role, value in row['actual_Base_full_NI'].items()]))
    write_json(out/'Source-adoption.json', dict(schema='Root_AER_admitted_cohort_source_inheritance_v1',
        author='/root', status='passed', cohort=cohort, window=window,
        contract_ref=q['contract_ref'], current_readonly_contract_ref=q['contract_ref'],
        Root_literal_judgment=q['Root_source_judgment'], financial_calls=0, new_source_claim=False,
        scientific_promotion=False, independent_reviewer=False))
    source_ref = ref(out/'Source-adoption.json')
    write_json(out/'Pure-authority.json', dict(requests=contract['request_refs'], Source_adoption_ref=source_ref))
    write_json(out/'plan.json', dict(selected_items=[row['item'] for row in rows], window=window, cohort=cohort))
    pure = dict(schema='Root_original_AER_current_complete_Pure_v1', rows=rows,
        authority_ref=ref(out/'Pure-authority.json'), scope_ref=contract['scope_ref'],
        plan_ref=ref(out/'plan.json'), Source_adoption_ref=source_ref, Source_version=before['Source_version'],
        financial_calls=0, PUBLIC_registration_calls=0)
    write_json(out/'Pure.json', pure)
    pure_ref = ref(out/'Pure.json')
    write_json(out/'Root-Pure-adoption.json', dict(author='/root', Pure_result_ref=pure_ref,
        actual_machine_full_NI_checks_reviewed=True, Root_sampling='1-2 full cells; all summaries and exceptions',
        independent_reviewer=False, policy_ref=policy))
    adoption_ref = ref(out/'Root-Pure-adoption.json')
    old_ref = body['provider_execution_ref']
    old_binding, old_pool, old_jobs = load_binding(old_ref, ctx.workspace, lane=body['lane'])
    previous_preparation = read(q['previous_preparation_ref']) if q.get('previous_preparation_ref') else None
    same_cohort = previous_preparation is not None
    if same_cohort:
        assert previous_preparation['binding_ref'] == old_ref and previous_preparation['cohort'] == cohort
        assert previous_preparation['window'] == window and old_pool.core['runtime'] == identity['runtime_identity']
    core = deepcopy(old_pool.core)
    core.update(runtime=identity['runtime_identity'], environment=identity['environment_identity'])
    if not same_cohort:
        core['approved_models'] = {}
    authorizations = deepcopy(old_pool.envelope['authorizations']) if same_cohort else {}
    comparisons = deepcopy(old_jobs['comparisons']) if same_cohort else {}
    cells, failures = [], []
    ctx._prepared_batch = {}
    def deny(*args, **kwargs):
        raise AssertionError('batch preparation cannot execute accounts')
    with Snapshot.reuse_scope(), patch.object(runner, 'execute_account', deny), patch.object(runner, 'run_campaign', deny):
        for row in rows:
            item = row['item']
            try:
                prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, item, ctx.ref('selector'))
                ctx._prepared_batch[item] = prepared
                feasibility = utility.feasibility_for(prepared, pure_ref, adoption_ref, source_ref, body)
                card = feasibility[item]
                card['coverage'] = f"Original complete {window['start']}..{window['end']}/{row['sessions']} sessions, all controls, scenarios and true Base."
                card['next_step'] = 'Authorized batch M/N, per-cell exact checks, Root all-summary review and batch registration; original scientific gates remain.'
                plan, cid = utility.plan_preview(ledger, prepared, feasibility)
                write_json(out/(item+'-plan.json'), plan)
                write_json(out/(item+'-feasibility.json'), feasibility)
                inventory = dict(model_key=None, jobs={}, job_models={})
                for target in prepared['adapter'].target_directions:
                    jobs = [job for job in prepared['adapter'].account_jobs if job[1] == target]
                    assert len(jobs) == 3
                    job = dict(schema='provider_pool_job_v1', job_id=item+'_'+cohort+'_'+target,
                        cell_id=row['candidate_id']+':'+cohort+':'+target, model_key='pending', lane=body['lane'],
                        provider=prepared['provider'], provider_sha256=canonical_hash(prepared['provider']),
                        request=prepared['native_request'], selection=dict(key=prepared['adapter'].keys[0],
                            direction=prepared['adapter'].target_directions[target]),
                        scenarios=[dict(name=role, cost=cost, delay=delay, withdrawal=withdrawal,
                            expected_identity=prepared['native'][role]['identity']) for role, _, cost, delay, withdrawal in jobs],
                        computation_mode='native')
                    if q.get('fixture_account_cache'):
                        assert ctx.spec['purpose'] == 'engineering_fixture'
                        fixture_root = nas_output(ctx.parameters['fixture_root'])
                        cache = nas_output(q['fixture_account_cache'])
                        assert cache.is_relative_to(fixture_root)
                        job['request'] = deepcopy(job['request'])
                        job['request']['account_cache'] = str(cache)
                        job['request']['mandate']['account_cache'] = str(cache)
                    actual = {**prepared['prepared'], 'targets':prepared['targets'][target][0], 'details':prepared['targets'][target][1]}
                    mechanics = json_value(provider_pool.derive_execution_contract(actual, job, ['execution_rules']))
                    model = 'AER_'+cohort+'_'+target+'3_'+canonical_hash(mechanics)[:10]
                    definition = dict(lane=body['lane'], execution_contract=mechanics)
                    assert model not in core['approved_models'] or core['approved_models'][model] == definition
                    core['approved_models'][model] = definition
                    job['model_key'] = model
                    job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
                    inputs = {}
                    for path, sha in provider_pool._nested_refs(provider_pool._contract(job)):
                        physical = verify_ref(dict(path=path, sha256=sha), ctx.workspace)
                        inputs[(path,sha)] = dict(path=path, sha256=sha, bytes=physical.stat().st_size)
                    job['input_refs'] = list(inputs.values())
                    auth = authorizations.setdefault(model, dict(provider_sha256=[], financial_contract_sha256=[]))
                    for key in auth:
                        if job[key] not in auth[key]:
                            auth[key].append(job[key])
                    provider_pool._validate_job(job, core, auth, rehash_inputs=False)
                    job_path = out/(job['job_id']+'.json')
                    write_json(job_path, job)
                    inventory['jobs'][target] = ref(job_path)
                    inventory['job_models'][target] = model
                    if target == 'candidate':
                        inventory['model_key'] = model
                comparisons[cid] = inventory
                cells.append(dict(item=item, candidate_id=row['candidate_id'], comparison_id=cid,
                    cohort=cohort, plan_ref=ref(out/(item+'-plan.json')), feasibility_ref=ref(out/(item+'-feasibility.json')),
                    native=prepared['native'], true_Base=prepared['base'], pool_inventory=inventory))
            except Exception as exc:
                import traceback
                failure = dict(item=item, stage='batch_preparation', error_type=type(exc).__name__,
                    error=str(exc), traceback=traceback.format_exc(), financial_calls=0)
                write_json(out/(item+'-STOP.json'), failure)
                failures.append(failure)
    assert utility.point(ledger) == (status, body, before)
    check_guard()
    assert cells, 'all cells STOP; preserve preparation evidence'
    write_json(out/'core.json', core)
    entry_version = ref(out/'core.json')['sha256']
    groups = deepcopy(old_pool.envelope['groups']) if same_cohort else {}
    for model in core['approved_models']:
        if same_cohort:
            assert core == old_pool.core and model in groups, 'append cannot reset an existing model/baseline'
            continue
        key = model+'_native_compute'
        path = out/(model+'-acceptance.json')
        write_json(path, dict(schema='performance_gate_acceptance_v1', lane=body['lane'],
            comparable_key=key, stage='compute', entry_version=entry_version, max_inflight=3,
            status='passed', correctness_passed=True, parallel_pilot=True,
            scope='Same original admitted financial mechanics; actual cohort full NI prepared; fresh outputs require audit/N before PUBLIC.'))
        groups[model] = dict(lane=body['lane'], comparable_key=key, stage='compute', acceptance_ref=ref(path), baseline_ref=None)
    primary = cells[0]['pool_inventory']['model_key']
    assert all(cell['pool_inventory']['model_key'] == primary for cell in cells)
    closure_key = 'AER_'+cohort+'_original9_batch_review_delivery'
    write_json(out/'closure-acceptance.json', dict(schema='performance_gate_acceptance_v1', lane=body['lane'],
        comparable_key=closure_key, stage='research_delivery', entry_version=entry_version, max_inflight=1,
        status='passed', correctness_passed=True, parallel_pilot=False))
    write_json(out/'Root-batch-writer.json', dict(author='/root', policy_ref=policy, sole_writer='/root',
        scope='User-authorized original 480/3840 remaining batches; exact frozen jobs and live CAS still required.', max_workers=3))
    profile = dict(schema='provider_pool_profile_v2', execution_ref=ref(out/'core.json'),
        gate_root=q['gate_root'], output_root=q['worker_output_root'], groups=groups,
        parent_writer_authority_ref=ref(out/'Root-batch-writer.json'), authorizations=authorizations)
    write_json(out/'profile.json', profile)
    write_json(out/'jobs.json', dict(schema='native_provider_execution_jobs_v2', comparisons=comparisons))
    binding = dict(schema='native_provider_execution_binding_v1', profile_ref=ref(out/'profile.json'),
        jobs_ref=ref(out/'jobs.json'), pilot=True, closure_group=dict(lane=body['lane'], model_key=primary,
            comparable_key=closure_key, entry_version=entry_version, acceptance_ref=ref(out/'closure-acceptance.json'),
            baseline_ref=None, max_inflight=1, output_root=q['delivery_output_root']))
    if same_cohort:
        for key in ('gate_root', 'output_root', 'groups', 'parent_writer_authority_ref'):
            profile[key] = deepcopy(old_pool.envelope[key])
        write_json(out/'profile.json', profile)
        binding.update(profile_ref=ref(out/'profile.json'), pilot=old_binding['pilot'],
                       closure_group=deepcopy(old_binding['closure_group']))
    write_json(out/'binding.json', binding)
    result = dict(schema='native_AER_batch_preparation_v1', status='passed', author='/root',
        cohort=cohort, window=window, runtime=identity['runtime_identity'], environment=identity['environment_identity'],
        cells=cells, failures=failures, execution_contracts=core['approved_models'], Pure_ref=pure_ref,
        previous_binding_ref=old_ref, binding_ref=ref(out/'binding.json'), checkpoint=before,
        financial_calls=0, Source_changes=0, selector_ref=ctx.ref('selector'),
        binding_mode='append' if same_cohort else 'cohort_transition')
    stage_profiles = {}
    for name, stage in (('N', 'saved_numeric'), ('PUBLIC_batch', 'saved_economic_PUBLIC_batch')):
        if same_cohort:
            stage_profiles[name] = deepcopy(previous_preparation['stage_profiles'][name])
            continue
        key = 'AER_'+cohort+'_9NI_7books_'+name
        acceptance = out/(name+'-acceptance.json')
        write_json(acceptance, dict(schema='performance_gate_acceptance_v1', lane=body['lane'],
            comparable_key=key, stage=stage, entry_version=ctx.stage_ref['sha256'], max_inflight=1,
            status='passed', correctness_passed=True, parallel_pilot=False))
        descriptor = dict(lane=body['lane'], comparable_key=key, stage=stage,
            entry_version=ctx.stage_ref['sha256'], max_inflight=1,
            acceptance_ref=ref(acceptance), baseline_ref=None, gate_root=q['gate_root'])
        stage_profiles[name] = descriptor
    result['stage_profiles'] = stage_profiles
    write_json(out/'result.json', result)
    terminal = sorted({row['comparison_id'] for row in body['deliveries'] if row.get('comparison_id')
                       and (row['status'] == 'blocked' or row.get('economic_review_ref'))})
    write_json(out/'prior-terminal-comparisons.json', terminal)
    write_json(out/'cohort-transition.json', dict(schema='native_provider_cohort_transition_v1', author='/root',
        policy_ref=policy, previous_binding_ref=old_ref, next_binding_ref=ref(out/'binding.json'),
        Source_version=before['Source_version'], run_id=body['run_id'], started_at=body['started_at'],
        comparisons_sha256=canonical_hash(body['comparisons']), deliveries_sha256=canonical_hash(body['deliveries']),
        financial_source_check_ref=q['financial_source_check_ref'], preparation_ref=ref(out/'result.json'),
        prior_terminal_comparisons_ref=ref(out/'prior-terminal-comparisons.json'),
        **(dict(selection_migration_ref=q['selection_migration_ref']) if q.get('selection_migration_ref') else {})))
    return result


def _read_dependency(ref, workspace):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.contracts import verify_ref
    return read_json(verify_ref(ref, workspace))

def pending_read_input(body, spec, *, observation_root, policy_ref, workspace):
    from quant_research.continuity.batch_policy import current_policy_ref, completed_M_delivery_proposal
    from quant_research.continuity.campaign_delivery import final_result
    assert current_policy_ref() == policy_ref and policy_ref is not None
    row = completed_M_delivery_proposal(observation_root, lane=body['lane'], policy_ref=policy_ref,
        comparison_id=spec['comparison_id'])
    assert row['item_id'] == spec['comparison_id'] and row['status'] == 'completed'
    assert not row.get('economic_review_ref')
    final_result(spec, workspace, result=_read_dependency(row['result_ref'], workspace))
    assert Path(row['result_ref']['path']).resolve() == Path(spec['result_path']).resolve()
    accepted = [r for r in body['deliveries'] if r['item_id'] == row['item_id']]
    assert not accepted or accepted == [row]
    result = body if accepted else {**body, 'deliveries': [*body['deliveries'], row]}
    return result


def read_saved_one(ctx, q, *, ledger, frozen, cell, prepared, folder, result_path, check_guard, numeric):
    """Supply an explicit proposed read set to unchanged inspectors and N core."""
    from quant_research.continuity import session
    from quant_research.continuity.delivery import inspect_comparison
    from quant_research.continuity.models import period_aer, period_aer_batch
    item, comparison = cell['item'], cell['comparison_id']
    expected = {**cell['native'], **cell['true_Base']}
    after = ledger.status()
    with session.readonly_session_reads():
        compact, _, revision = session.load_session(ledger, state=after['state'], materialize_accounts=False)
        chosen = next(row for row in compact['comparisons'] if row['comparison_id'] == comparison)
        selected = session.materialize_session_body({**compact, 'comparisons': [chosen]}, ctx.workspace)
        spec = selected['comparisons'][0]
        assert spec['accounts'] == expected and len(spec['pairs']) == 9 and len(spec['required_tables']) == 7
        read_set = pending_read_input(selected, spec, observation_root=q['compute_observation_root'],
                                      policy_ref=q['policy_ref'], workspace=ctx.workspace)
        observed, eligible, evidence = inspect_comparison(spec, read_set, after['state'], ctx.workspace)
    # The authoritative session has not been changed or claimed as accepted.
    assert not observed['errors'] and observed['complete'] and eligible, (eligible, observed['complete'], observed['errors'])
    write_json(folder/'comparison-spec.json', spec)
    write_json(folder/'observed.json', observed)
    summary = dict(item=item, cohort=frozen['cohort'], candidate_id=cell['candidate_id'],
        comparison_id=comparison, complete=True, eligible=True, errors=[],
        comparison_spec_ref=reference(folder/'comparison-spec.json'), observed_ref=reference(folder/'observed.json'),
        result_ref=reference(result_path), full_role_NI=expected, logical_roles=12, pairs=9, distinct_accounts=9)
    write_json(folder/'summary.json', summary)
    n_root = folder/'N'
    assert not (n_root/'result.json').exists(), 'reuse a completed N by reference; never overwrite it'
    n_root.mkdir(exist_ok=False)
    tick = time.perf_counter()
    group = frozen['stage_profiles']['N']
    attempt = item+'-N-'+ctx.stage['request_ref']['sha256'][:12]
    reservation = period_aer_batch.reserve_stage(group, attempt, cell['candidate_id']+':'+frozen['cohort'])
    try:
        unique, rolemap, raw_evidence = period_aer.read_saved_books(ctx, dict(
            adapter=prepared['adapter'], spec=spec, observed=observed,
            account_root=Path(spec['account_root']), numeric=numeric, output=n_root, guard=check_guard))
    except Exception as error:
        period_aer_batch.observe_stage(group, reservation, n_root, time.perf_counter()-tick,
                                      correct=False, failure_code=type(error).__name__)
        raise
    write_json(n_root/'result.json', dict(status='passed_saved_original_seven_books_pending_economic_review',
        item=item, cohort=frozen['cohort'], candidate_id=cell['candidate_id'], comparison_id=comparison,
        unique_accounts=unique, role_to_account=rolemap, seven_table_original_refs=raw_evidence,
        all_pairs=observed['comparisons'], all_role_summaries=observed['account_summary']['roles'],
        full_original_period_analysis_ref=reference(folder/'observed.json'), financial_calls=0,
        independent_reviewer=False, scientific_promotion=False))
    write_json(n_root/'clock.json', dict(wall_seconds=time.perf_counter()-tick, clock='N_machine'))
    period_aer_batch.observe_stage(group, reservation, n_root, time.perf_counter()-tick, correct=True)
    return dict(item=item, cohort=frozen['cohort'], comparison_id=comparison,
        summary_ref=reference(folder/'summary.json'), N_ref=reference(n_root/'result.json'),
        status='awaiting_Root_batch_economic_review', qualification_ref=reference(result_path))


def compute_batch(ctx, q):
    """One owner executes the frozen batch and verifies each cell independently."""
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, write_json
    from quant_research.continuity import session
    from quant_research.continuity.batch_policy import current_policy_ref
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_pipeline import reference as ref
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.contracts import verify_ref
    from quant_research.continuity.delivery import inspect_comparison
    from quant_research.continuity.models import period_aer, period_aer_source
    from quant_research.continuity.provider_binding import require_binding
    from quant_research.core.experiment import canonical_hash
    assert q == json.loads(Path(ctx.stage['request_ref']['path']).read_bytes())
    assert q['author'] == '/root' and q['policy_ref'] == current_policy_ref()
    read = lambda reference: json.loads(verify_ref(reference, ctx.workspace).read_bytes())
    frozen = read(q['preparation_ref'])
    assert frozen['schema'] == 'native_AER_batch_preparation_v1' and frozen['status'] == 'passed'
    authority = read(q['Root_batch_financial_authority_ref'])
    assert authority['author'] == '/root' and authority['policy_ref'] == q['policy_ref']
    assert authority['preparation_ref'] == q['preparation_ref'] and authority['financial_calls_authorized'] is True
    assert authority['scientific_promotion'] is False
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    utility = ctx.module('utility')
    status, body, cp = utility.point(ledger)
    assert body['provider_execution_ref'] == frozen['binding_ref']
    assert status['state']['active_version'] == frozen['checkpoint']['Source_version']
    assert ledger._preflight(status['state'])['status'] == 'passed'
    binding, pool, inventory = require_binding(body, ledger.mandate(status['state']), ctx.workspace, dispatch=True)
    pure = read(frozen['Pure_ref'])
    root = nas_output(q['output_root'])
    root.mkdir(parents=True, exist_ok=True)
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda: wait_for_original_guard(guard, root/'external-guard-STOPs')
    prepared_cache = getattr(ctx, '_prepared_batch', {})
    records, failures, began = [], [], time.perf_counter()
    numeric = period_aer._original_numeric(ctx)
    for cell in frozen['cells']:
        item = cell['item']
        folder = root/item
        folder.mkdir(exist_ok=True)
        check_guard()
        try:
            status, body, checkpoint = utility.point(ledger)
            assert body['provider_execution_ref'] == frozen['binding_ref']
            assert ledger._preflight(status['state'])['status'] == 'passed'
            session.require_session(ledger, status['state'], batch=True)
            if item in prepared_cache:
                prepared = prepared_cache[item]
            else:
                with Snapshot.reuse_scope():
                    prepared = period_aer_source.prepare_cell(ctx, ledger, status, body, pure, item, ctx.ref('selector'))
            assert prepared['native'] == cell['native'] and prepared['base'] == cell['true_Base']
            feasibility = read(cell['feasibility_ref'])
            plan, comparison = utility.plan_preview(ledger, prepared, feasibility)
            assert plan == read(cell['plan_ref']) and comparison == cell['comparison_id']
            expected = {**cell['native'], **cell['true_Base']}
            assert len(expected) == 12 and len({row['account_id'] for row in expected.values()}) == 9
            job_ids = set()
            for job_ref in inventory['comparisons'][comparison]['jobs'].values():
                job = read(job_ref)
                assert job['provider'] == prepared['provider'] and job['computation_mode'] == 'native'
                actual_request = deepcopy(prepared['native_request'])
                if q.get('fixture_account_cache'):
                    assert ctx.spec['purpose'] == 'engineering_fixture'
                    actual_request['account_cache'] = q['fixture_account_cache']
                    actual_request['mandate']['account_cache'] = q['fixture_account_cache']
                assert job['request'] == actual_request
                for scenario in job['scenarios']:
                    ni = scenario['expected_identity']
                    aid = canonical_hash(ni)
                    assert aid not in job_ids and any(row == dict(account_id=aid, identity=ni) for row in expected.values())
                    job_ids.add(aid)
            assert job_ids == {row['account_id'] for row in expected.values()}
            write_json(folder/'M-prewrite-context.json', dict(item=item, comparison_id=comparison,
                checkpoint=checkpoint, preparation_ref=q['preparation_ref'], full_expected_NI=expected,
                Root_batch_financial_authority_ref=q['Root_batch_financial_authority_ref']))
            if q.get('prewrite_only'):
                records.append(dict(item=item, status='passed_M_prewrite_barrier', financial_calls=0))
                continue
            campaign_root = folder/'campaign'
            result_path = campaign_root/utility.LANE/'items'/item/'result.json'
            m_clock = folder/'M-clock.json'
            if result_path.exists():
                # Runner reopens its exact saved result and verifies all books;
                # it never re-executes a successful NI on this branch.
                saved = read_json_compat(result_path)
                assert saved['status'] == 'completed' and saved['delivery_comparison_id'] == comparison
            tick = time.perf_counter()
            with session.session_scope(ledger), Snapshot.reuse_scope():
                runner.run_campaign(prepared['adapter'], campaign_root, feasibility=feasibility,
                                    account_cache=q.get('fixture_account_cache', str(utility.CACHE)))
            if not m_clock.exists():
                write_json(m_clock, dict(wall_seconds=time.perf_counter()-tick, clock='M_machine',
                                        includes_Root_wait=False))
            check_guard()
            native = read_json_compat(result_path)
            assert native['status'] == 'completed' and native['delivery_comparison_id'] == comparison
            assert read_json_compat(campaign_root/utility.LANE/'plan.json') == plan
            from quant_research.continuity.batch_policy import current_observation_root
            records.append(read_saved_one(ctx, dict(policy_ref=q['policy_ref'],
                compute_observation_root=q.get('compute_observation_root', current_observation_root())), ledger=ledger, frozen=frozen,
                cell=cell, prepared=prepared, folder=folder, result_path=result_path,
                check_guard=check_guard, numeric=numeric))
        except Exception as exc:
            import traceback
            failure = dict(item=item, delivery_comparison_id=cell['comparison_id'], stage='batch_M_N', error_type=type(exc).__name__, error=str(exc),
                traceback=traceback.format_exc(), automatic_retry=False, completed_accounts_preserved=True)
            failure_path = folder/('STOP-'+str(time.time_ns())+'.json')
            write_json(failure_path, failure)
            failures.append(dict(item=item, failure_ref=ref(failure_path)))
        write_json(root/'progress.json', dict(records=records, failures=failures,
            closed_cells=0, formal_PUBLIC=0, wall_seconds=time.perf_counter()-began))
    result = dict(schema='native_AER_batch_M_N_v1', status='prewrite_only' if q.get('prewrite_only') else 'awaiting_Root_review',
        records=records, failures=failures, preparation_ref=q['preparation_ref'],
        formal_PUBLIC=0, closed_cells=0, wall_seconds=time.perf_counter()-began)
    write_json(root/'result.json', result)
    return result


def _reuse_saved_N_record(record, cell, workspace):
    """Read a completed N by its immutable references; never reserve it again."""
    from quant_research.continuity.contracts import verify_ref
    summary = _read_dependency(record['summary_ref'], workspace)
    numeric = _read_dependency(record['N_ref'], workspace)
    expected = {**cell['native'], **cell['true_Base']}
    assert record['item'] == cell['item'] and record['comparison_id'] == cell['comparison_id']
    assert summary['full_role_NI'] == expected and summary['complete'] and summary['eligible']
    assert not summary['errors'] and numeric['financial_calls'] == 0
    assert numeric['comparison_id'] == cell['comparison_id']
    assert numeric['status'] == 'passed_saved_original_seven_books_pending_economic_review'
    assert numeric['role_to_account'] == {role: row['account_id'] for role, row in expected.items()}
    for row in expected.values():
        saved = numeric['unique_accounts'][row['account_id']]
        assert saved['identity'] == row['identity']
        for ref in (saved['manifest_ref'], saved['numeric_ref'], *saved['raw_seven_table_refs'].values()):
            verify_ref(ref, workspace)
    return record


def recover_saved_M_batch(ctx, q):
    """One common recovery path: retain successful M/N and explicit cell STOPs."""
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import Snapshot, json_value
    from quant_research.continuity import session, provider_pool
    from quant_research.continuity.batch_policy import current_policy_ref
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.cell_spec import nas_output
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.execution import prepare
    import traceback
    assert q == read_json_compat(ctx.stage['request_ref']['path'])
    assert q['author'] == '/root' and q['policy_ref'] == current_policy_ref()
    assert q['financial_calls_authorized'] is False and q['automatic_retry'] is False
    read = lambda ref: _read_dependency(ref, ctx.workspace)
    frozen = read(q['preparation_ref'])
    transition = read(q['technical_result_ref'])
    assert frozen['status'] == 'passed' and transition['current_runtime'] == runtime_identity()
    assert transition['changed_mandate_fields'] == [] and transition['financial_replays'] == 0
    assert transition['all_seven_original_tables_exact'] is True
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    state = ledger.status()['state']
    old_source = frozen['checkpoint']['Source_version']
    assert state['versions'][old_source]['runtime'] == transition['old_runtime']
    assert state['active_version'] == transition['after_checkpoint']['Source_version']
    assert state['versions'][old_source]['mandate'] == ledger.mandate(state)
    assert ledger._preflight(state)['status'] == 'passed'
    profiles = read(q['stage_profiles_ref'])
    assert set(profiles) == set(frozen['stage_profiles'])
    for name, group in profiles.items():
        old = frozen['stage_profiles'][name]
        assert {k: v for k, v in group.items() if k not in ('entry_version', 'acceptance_ref')} == {
            k: v for k, v in old.items() if k not in ('entry_version', 'acceptance_ref')}
        assert group['entry_version'] == reference(__file__)['sha256']
        accepted = read(group['acceptance_ref'])
        assert accepted['status'] == 'passed' and accepted['all_fields_exact']
        assert accepted['entry_ref'] == reference(__file__) and accepted['same_gate_key_and_history'] is True
    frozen = {**frozen, 'stage_profiles': profiles}
    # This operation can only read immutable successful M. Original publication
    # checks allow that tail to finish without authorizing a new pool dispatch.
    with session.readonly_session_reads():
        session.require_session(ledger, state, batch=True, publication=True, materialize_accounts=False)
    cells = {cell['item']: cell for cell in frozen['cells']}
    reused = read(q['reused_N_result_ref'])['records'] if q.get('reused_N_result_ref') else []
    reused = {record['item']: record for record in reused}
    stops, selected = q.get('retained_STOP_refs', {}), set(q['selected_items'])
    assert not (set(reused) & set(stops) or set(reused) & selected or set(stops) & selected)
    assert set(reused) | set(stops) | selected == set(cells)
    root, prior = nas_output(q['output_root']), nas_output(q['saved_M_output_root'])
    assert not root.exists() and prior.is_dir()
    root.mkdir(parents=True)
    binding = read(frozen['binding_ref'])
    inventory = read(binding['jobs_ref'])
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    check_guard = lambda: wait_for_original_guard(guard, root/'external-guard-STOPs')
    from quant_research.continuity.models import period_aer
    numeric = period_aer._original_numeric(ctx)
    records, failures, began = [], [], time.perf_counter()
    for item, cell in cells.items():
        folder = root/item
        folder.mkdir()
        if item in reused:
            records.append(_reuse_saved_N_record(reused[item], cell, ctx.workspace))
        elif item in stops:
            stop = read(stops[item])
            assert stop['item'] == item and stop['delivery_comparison_id'] == cell['comparison_id']
            assert stop['automatic_retry'] is False
            failures.append(dict(item=item, failure_ref=stops[item]))
        else:
            check_guard()
            try:
                result_path = prior/item/'campaign/adaptive_etf_rotation/items'/item/'result.json'
                saved = read_json_compat(result_path)
                assert saved['status'] == 'completed' and saved['delivery_comparison_id'] == cell['comparison_id']
                jobs = {key: read(ref) for key, ref in inventory['comparisons'][cell['comparison_id']]['jobs'].items()}
                job = jobs['candidate']
                request = deepcopy(job['request'])
                request.update(runtime=runtime_identity(), environment=environment_identity())
                with ctx.import_paths(ctx.stage.get('python_paths', ())), Snapshot.reuse_scope():
                    prepared = prepare(job['provider'], request, ctx.workspace, role='deployed')
                    adapter = prepared['adapter']
                    actual, checked = {}, set()
                    for role, target, cost, delay, withdrawal in adapter.account_jobs:
                        frame, details = adapter.targets(adapter.keys[0], adapter.target_directions[target])
                        if target not in checked:
                            provider_pool._selected_original_implementation_check(prepared, jobs[target], frame, details)
                            checked.add(target)
                        ni = json_value(runner.account_identity(adapter, frame, details, cost=cost, delay=delay, withdrawal=withdrawal))
                        actual[role] = dict(account_id=runner.canonical_hash(ni), identity=ni)
                    assert actual == cell['native']
                    assert {k: {f: v[f] for f in ('account_id', 'identity')} for k, v in saved['accounts'].items()} == actual
                    assert {k: {f: v[f] for f in ('account_id', 'identity')} for k, v in saved['base_accounts'].items()} == cell['true_Base']
                    records.append(read_saved_one(ctx, q, ledger=ledger, frozen=frozen, cell=cell,
                        prepared=prepared, folder=folder, result_path=result_path, check_guard=check_guard, numeric=numeric))
            except Exception as error:
                path = folder/'STOP.json'
                write_json(path, dict(item=item, delivery_comparison_id=cell['comparison_id'], stage='saved_M_N_recovery',
                    error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc(),
                    automatic_retry=False, completed_accounts_preserved=True))
                failures.append(dict(item=item, failure_ref=reference(path)))
        write_json(root/'progress.json', dict(records=records, failures=failures, formal_PUBLIC=0,
            closed_cells=0, wall_seconds=time.perf_counter()-began))
    result = dict(schema='native_AER_batch_M_N_v1', status='awaiting_Root_review', records=records,
        failures=failures, preparation_ref=q['preparation_ref'], formal_PUBLIC=0, closed_cells=0,
        saved_M_reused=True, financial_calls=0, wall_seconds=time.perf_counter()-began)
    write_json(root/'result.json', result)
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
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    root = nas_output(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    began = time.perf_counter()
    wait_for_original_guard(guard, root/'external-guard-STOPs')
    state = ledger.status()['state']
    assert ledger._preflight(state)['status'] == 'passed'
    proofs, observations, specs, ids = [], [], [], []
    with session.readonly_session_reads():
        body, _, revision = session.load_session(ledger, state=state, materialize_accounts=False)
        assert all(row in body['deliveries'] for row in accepted)
        loaded = period_coverage.load_plan(body['period_plan_ref'], ctx.workspace,
            lane=body['lane'], started_at=body['started_at'])
        calendars = period_coverage.cohorts(loaded[0])
        aliases, _ = period_coverage.definition_bindings(body, loaded[0], ctx.workspace)
        all_specs = {spec['comparison_id']: spec for spec in body['comparisons']}
        for bound in public['bindings']:
            record = records[bound['comparison_id']]
            selected = session.materialize_session_body(
                {**body, 'comparisons': [all_specs[bound['comparison_id']]]}, ctx.workspace)
            spec = selected['comparisons'][0]
            observed, eligible, _ = inspect_comparison(spec, selected, state, ctx.workspace, loaded_period_plan=loaded)
            assert eligible and observed['complete'] and not observed['errors']
            verify_review(bound['review_ref'], spec, observed, ctx.workspace)
            numeric, summary = read(record['N_ref']), read(record['summary_ref'])
            assert summary['full_role_NI'] == spec['accounts']
            assert numeric['all_pairs'] == observed['comparisons']
            assert numeric['all_role_summaries'] == observed['account_summary']['roles']
            original = aliases.get(spec['candidate_id'], {}).get('inventory_candidate_id', spec['candidate_id'])
            cohort = record['cohort']
            signature, _ = period_coverage._period_execution_signature(body, spec, calendars[cohort], ctx.workspace)
            checked = []
            for old in old_rows:
                if not old['cell_key'].startswith(original+'/'):
                    continue
                previous = session.materialize_session_body(
                    {**body, 'comparisons': [all_specs[old['comparison_id']]]}, ctx.workspace)['comparisons'][0]
                saved_signature, _ = period_coverage._period_execution_signature(
                    body, previous, calendars[old['cohort']], ctx.workspace)
                assert signature == saved_signature, ('cross_cohort_execution_signature', record['item'], old['cohort'])
                checked.append(old['comparison_id'])
            path = root/(record['item']+'-observed.json')
            write_json(path, observed)
            key = original+'/'+cohort
            proofs.append(dict(item=record['item'], cell_key=key, cohort=cohort,
                comparison_id=spec['comparison_id'], observed_ref=reference(path), review_ref=bound['review_ref'],
                N_ref=record['N_ref'], normal_sample=False, execution_signature=signature,
                prior_closed_comparisons_checked=checked, already_in_prior_index=key in old_keys))
            specs.append(spec)
            ids.append(original)
            observations.append(dict(comparison_id=spec['comparison_id'], candidate_id=spec['candidate_id'],
                comparable=True, economic_review=True, cohorts=observed['cohorts'], errors=[],
                period_accounts={role: dict(opening_cash_start=values['opening_cash_start'],
                    calendar_sha256=values['periods']['continuous']['calendar_sha256'])
                    for role, values in observed['period_analysis'].items()}))
        coverage, _ = period_coverage._progress(body, specs, observations, ctx.workspace,
            loaded_plan=loaded, selected_ids=list(dict.fromkeys(ids)))
        assert not coverage['errors'] and coverage['completed'] == len(proofs)
    write_json(root/'original-selected-period-progress.json', coverage)
    result = dict(status='passed_original_batch_native_closure_checks', cells=proofs,
        newly_closed=sum(not row['already_in_prior_index'] for row in proofs),
        prior_closure_index_ref=q['prior_closure_index_ref'], PUBLIC_ref=q['PUBLIC_ref'],
        source_version=state['active_version'], session_revision=revision, financial_calls=0,
        scientific_promotions=0, wall_seconds=time.perf_counter()-began)
    write_json(root/'result.json', result)
    return result


def read_json_compat(path):
    return json.loads(Path(path).read_bytes())


def reserve_stage(group, task_id, cell_id):
    from quant_research.adapters.performance_gate import PerformanceGate
    gate = PerformanceGate(group['gate_root'])
    decision = gate.register(group['lane'], group['comparable_key'], group['entry_version'],
        group['acceptance_ref'], stage=group['stage'], max_inflight=group['max_inflight'],
        baseline_ref=group['baseline_ref'])
    assert decision['allowed'], decision
    return gate.reserve(group['lane'], group['comparable_key'], task_id, group['entry_version'],
                        cell_id=cell_id, pilot=decision['pilot_only'], max_inflight=group['max_inflight'])


def observe_stage(group, reservation, output, elapsed, *, correct, failure_code=None):
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.cell_pipeline import reference
    value = dict(schema='performance_gate_observation_v1', **reservation, stage=group['stage'],
        entry_version=group['entry_version'], status='completed' if correct else 'failed', wall_seconds=elapsed,
        correctness_passed=correct, observation_complete=True, failure_code=failure_code)
    path = Path(output)/'performance-observation.json'
    write_json(path, value)
    return PerformanceGate(group['gate_root']).observe(reservation, status=value['status'], wall_seconds=elapsed,
        correctness_passed=correct, observation_complete=True, evidence_ref=reference(path), failure_code=failure_code)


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
    assert computed['schema'] == 'native_AER_batch_M_N_v1' and computed['status'] == 'awaiting_Root_review'
    authority = read(q['Root_batch_review_authority_ref'])
    assert authority['author'] == '/root' and authority['policy_ref'] == q['policy_ref']
    assert authority['M_N_result_ref'] == q['M_N_result_ref']
    assert authority['actual_Root_all_summaries_and_exceptions_reviewed'] is True
    assert authority['independent_reviewer'] is False and authority['scientific_promotion'] is False
    by_item = {row['item']:row for row in authority['economic_reviews']}
    assert set(by_item) == {row['item'] for row in computed['records']}
    assert 1 <= len(authority['full_review_items']) <= 2 and set(authority['full_review_items']) <= set(by_item)
    assert set(authority['handled_failure_items']) == {row['item'] for row in computed['failures']}
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=ctx.workspace, store=CentralStore())
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    root = nas_output(q['output_root'])
    root.mkdir(parents=True, exist_ok=True)
    check_guard = lambda: wait_for_original_guard(guard, root/'external-guard-STOPs')
    check_guard()
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed'
    references = [ctx.stage['request_ref'], ctx.stage_ref, q['Root_batch_review_authority_ref'], q['M_N_result_ref']]
    base_references = tuple(references)
    pending, bindings = [], []
    prior_bindings, prior_rows = {}, []
    if q.get('prior_PUBLIC_ref'):
        previous = read(q['prior_PUBLIC_ref'])
        assert previous['status'] == 'passed' and previous['scientific_promotion'] is False
        assert read(previous['archive_ref'])['status'] == 'passed'
        prior_rows = read(previous['accepted_deliveries_ref'])['rows']
        prior_bindings = {row['comparison_id']: row for row in previous['bindings']}
        assert len(prior_bindings) == previous['closed']
        references.extend([q['prior_PUBLIC_ref'], previous['archive_ref'], previous['accepted_deliveries_ref']])
    with session.readonly_session_reads():
        body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
        session.require_session(ledger, status['state'], batch=True, publication=True, materialize_accounts=False)
        specs = {row['comparison_id']:row for row in body['comparisons']}
        valid_ids = {row['comparison_id'] for row in computed['records']}
        assert set(prior_bindings) <= valid_ids
        assert all(row in body['deliveries'] for row in prior_rows)
        proposals = load_M_delivery_proposals(q['compute_observation_root'], lane=body['lane'], policy_ref=q['policy_ref'])
        new_ids = valid_ids - set(prior_bindings)
        calendars = None
        if q.get('engine_continuity_validation_ref'):
            from quant_research.continuity import period_coverage
            plan, _ = period_coverage.load_plan(body['period_plan_ref'], ctx.workspace,
                lane=body['lane'], started_at=body['started_at'])
            calendars = period_coverage.cohorts(plan)
        pending.extend(row for row in proposals if row['comparison_id'] in new_ids
                       and row['item_id'] == row['comparison_id'] and row['status'] == 'completed')
        assert len(pending) == len(new_ids) and {row['comparison_id'] for row in pending} == new_ids
        for record in computed['records']:
            item, cid = record['item'], record['comparison_id']
            summary, numeric = read(record['summary_ref']), read(record['N_ref'])
            assert summary['complete'] and summary['eligible'] and not summary['errors']
            assert numeric['comparison_id'] == cid and numeric['financial_calls'] == 0
            spec = specs[cid]
            if 'accounts_digest' in spec:
                spec = {**{key:value for key,value in spec.items() if key != 'accounts_digest'},
                        'accounts':session._workload_accounts(spec, ctx.workspace)}
            assert spec['accounts'] == summary['full_role_NI']
            observed = read(summary['observed_ref'])
            assert observed['complete'] and not observed['errors']
            review = by_item[item]
            assert review['summary_ref'] == record['summary_ref'] and review['N_ref'] == record['N_ref']
            if calendars is not None:
                continuity, append = _AER_engine_continuity_delivery(body, spec,
                    calendars[record['cohort']], ctx.workspace, root/item,
                    q['engine_continuity_validation_ref'], q['financial_source_check_ref'])
                references.append(continuity['result_ref'])
                if append:
                    pending.append(continuity)
            if cid in prior_bindings:
                old = prior_bindings[cid]
                assert old['qualification_ref'] == record['qualification_ref']
                verify_review(old['review_ref'], spec, observed, ctx.workspace)
                bindings.append(deepcopy(old))
                references.extend([record['summary_ref'], record['N_ref'], old['review_ref'], old['qualification_ref']])
                continue
            row_evidence = [record['summary_ref'], record['N_ref'], summary['result_ref'], summary['observed_ref'],
                            *numeric['seven_table_original_refs'], *base_references]
            economic_ref = build_review(spec, report_ref=review['report_ref'], analysis=read(review['analysis_ref']),
                evidence_refs=row_evidence, output=root/item/'economic-review.json', workspace=ctx.workspace,
                observed=observed)
            pending.append(dict(item_id=cid+':'+q['batch_tag']+'-Root-economic-review', comparison_id=cid,
                classification='inherited', status='completed', result_ref=summary['result_ref'],
                economic_review_ref=economic_ref))
            bindings.append(dict(item=item, comparison_id=cid, review_ref=economic_ref,
                qualification_ref=record['qualification_ref'], closed_pending_readback=True))
            references.extend([*row_evidence, economic_ref, review['report_ref'], review['analysis_ref']])
        for failure in computed['failures']:
            value = read(failure['failure_ref'])
            cid = value['delivery_comparison_id']
            references.append(failure['failure_ref'])
            if any(row.get('comparison_id') == cid and row['status'] == 'blocked'
                   and row['result_ref'] == failure['failure_ref'] for row in prior_rows):
                continue
            if cid in specs:
                pending.append(dict(item_id=cid+':'+q['batch_tag']+'-STOP', comparison_id=cid,
                    classification='inherited', status='blocked', result_ref=failure['failure_ref']))
    check_guard()
    accepted_path = root/'accepted-deliveries.json'
    if not accepted_path.exists():
        tick = time.perf_counter()
        # Every row, account, review and Source is rechecked by the original API;
        # its one CAS remains the only authority for the completed batch.
        with session.readonly_session_reads():
            fresh, _, _ = session.load_session(ledger, materialize_accounts=False)
            existing = [row for row in fresh['deliveries'] if row['item_id'] in {entry['item_id'] for entry in pending}]
        legacy = [row for row in existing if row in prior_rows]
        current = [row for row in existing if row not in prior_rows]
        expected = [{key:value for key,value in entry.items() if value is not None} for entry in pending]
        assert all(row in expected for row in existing), 'central delivery differs from the exact proposed row'
        calls = 0
        if current:
            assert len(existing) == len(expected) and all(row in existing for row in expected), 'partial or different central batch; STOP'
            accepted, recovered = expected, True
        else:
            missing = [entry for entry in pending if entry not in legacy]
            if missing:
                with session.session_scope(ledger):
                    newly_accepted = session.record_deliveries(ledger, deliveries=missing)
                calls = 1
                assert all(entry in newly_accepted for entry in missing)
            accepted = expected
            recovered = False
        write_json(accepted_path, dict(status='passed', rows=accepted,
            record_deliveries_calls=calls, recovered_exact_central_rows_without_republishing=recovered,
            wall_seconds=None if recovered else time.perf_counter()-tick))
    else:
        accepted = read_json_compat(accepted_path)['rows']
        current, _, _ = session.load_session(ledger, materialize_accounts=False)
        assert all(row in current['deliveries'] for row in accepted)
        assert {row['item_id'] for row in accepted} == {row['item_id'] for row in pending}
    references.append(ref(accepted_path))
    check_guard()
    archive_path = root/'archive.json'
    if not archive_path.exists():
        unique = {(row['path'],row['sha256']):row for row in references}
        ctx.function('archive')(ledger.store, list(unique.values()), root/'readback', archive_path,
            dict(proof_ref=ref(accepted_path), batch_tag=q['batch_tag'], formal_reviews=len(bindings),
                 financial_calls=0, scientific_promotion=False))
    archived = read_json_compat(archive_path)
    assert archived['status'] == 'passed'
    for row in bindings:
        row['closed_pending_readback'] = False
    result = dict(schema='native_AER_batch_PUBLIC_v1', status='passed', bindings=bindings,
        closed=len(bindings), exceptions=len(computed['failures']),
        record_deliveries_calls=read_json_compat(accepted_path)['record_deliveries_calls'],
        archive_readback_calls=1, accepted_deliveries_ref=ref(accepted_path), archive_ref=ref(archive_path),
        qualification='Per-cell original qualification remains separate; closure is not a strategy pass.',
        scientific_promotion=False, independent_reviewer=False)
    if prior_bindings:
        result.update(prior_PUBLIC_ref=q['prior_PUBLIC_ref'], verified_prior_closed=len(prior_bindings),
                      newly_published=len(bindings)-len(prior_bindings))
    write_json(root/'result.json', result)
    return result
