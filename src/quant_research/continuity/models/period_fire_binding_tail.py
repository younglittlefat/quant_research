"""Complete a saved FIRE preparation through the original metadata APIs.

The interrupted Source/Pure, full NIs, jobs and original N remain immutable.
This moves the previously used Root recovery into a pinned Src stage.
"""
from pathlib import Path
import json
import time

STAGE_VERSION = 1


def _read(ref, workspace):
    from ..contracts import verify_ref
    return json.loads(verify_ref(ref, workspace).read_bytes())


def saved_preparation(q, previous_ref, workspace):
    """Rebuild only the missing result envelope from verified saved Pure."""
    from .. import provider_pool
    from ..provider_binding import load_binding
    from ..cell_pipeline import reference
    from ..contracts import runtime_identity
    from quant_research.core.experiment import canonical_hash

    contract = _read(q['saved_contract_ref'], workspace)
    saved = Path(q['saved_pool_root'])
    next_ref = reference(saved/'binding.json')
    binding, pool, jobs = load_binding(next_ref, workspace, lane='bank_fire_cashflow')
    assert pool.core['runtime'] == runtime_identity()
    cells, proofs = [], []
    for item in contract['rows']:
        plan_ref = reference(saved/(item['item']+'-plan.json'))
        plan = _read(plan_ref, workspace)
        cid = 'campaign:'+canonical_hash(plan)+':'+item['execution_item_id']
        entry = jobs['comparisons'][cid]
        native, base = item['native_full_NI'], item['actual_Base_full_NI']
        assert len(native) == q['expected_native_roles'] and len(base) == 5
        expected = {x['account_id']: x['identity'] for x in [*native.values(), *base.values()]}
        scenarios = {}
        for job_ref in entry['jobs'].values():
            job = _read(job_ref, workspace)
            provider_pool._validate_job(job, pool.core,
                pool.envelope['authorizations'][job['model_key']], rehash_inputs=True)
            for scenario in job['scenarios']:
                identity = scenario['expected_identity']
                aid = canonical_hash(identity)
                assert aid in expected and expected[aid] == identity
                assert aid not in scenarios
                scenarios[aid] = identity
        assert scenarios == expected
        assert plan['account_jobs'] == item['account_jobs']
        assert {job[0] for job in plan['account_jobs']} == set(native)
        cells.append(dict(item=item['item'], execution_item_id=item['execution_item_id'],
            candidate_id=item['candidate_id'], comparison_id=cid, cohort=item['cohort'],
            window=item['window'], plan_ref=plan_ref,
            feasibility_ref=reference(saved/(item['item']+'-feasibility.json')),
            native=native, true_Base=base, pool_inventory=entry, contract_row=item))
        proofs.append(dict(item=item['item'], native_roles=len(native), Base_roles=5,
            all_full_NI_exact=True, all_original_job_contracts_rehashed=True,
            plan_ref=plan_ref, financial_calls=0))
    assert len(cells) == q['expected_cells'] and not contract['failures']
    return dict(schema='native_FIRE_batch_preparation_v1', status='passed', author='/root',
        cells=cells, failures=[], cohort=contract['rows'][0]['cohort'],
        window=contract['rows'][0]['window'], contract_ref=q['saved_contract_ref'],
        binding_ref=next_ref, previous_binding_ref=previous_ref, financial_calls=0,
        Source_changes=0, original_execution_models_unchanged=True,
        original_gate_root=pool.envelope['gate_root']), proofs


def linked_blocked_result(stop_ref, n_ref, stop):
    """Use the existing blocked-delivery envelope, keeping the N uncertified."""
    return dict(schema='Root_linked_original_N_blocked_delivery_v1', author='/root',
        status='blocked', delivery_comparison_id=stop['original_record']['comparison_id'],
        original_evidence_STOP_ref=stop_ref, original_N_ref=n_ref,
        repairability='pending_classification', raw_data_absence_proved=False,
        successful_M_N_preserved=True, financial_replays=0, formal_closed=0)


def install_family(ctx, q):
    """Record the known blocked observation, then finish the saved binding tail."""
    if q.get('operation') == 'rebind_saved_pipeline_plans':
        return _rebind_saved_pipeline_plans(ctx, q)
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from ..central_ledger import MySQLResearchLedger
    from .. import session
    from ..cell_pipeline import reference
    from ..cell_spec import pinned, nas_output

    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    assert q['automatic_retry'] is False
    out = nas_output(q['output_root'])
    assert not out.exists()
    out.mkdir(parents=True)
    started = time.perf_counter()
    def save(name, value):
        path = out/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)
    for ref in q['prior_owner_end_refs']:
        assert _read(ref, ctx.workspace)['status'] in ('completed', 'STOP')
    failed = _read(q['original_STOP_ref'], ctx.workspace)
    assert 'finish existing comparison observations before extending provider authorization' in failed['error']
    current = _read(q['original_request_ref'], ctx.workspace)
    financial = _read(current['financial_source_check_ref'], ctx.workspace)['files']
    assert len(financial) == 38
    for row in financial:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    original_n = _read(q['original_N_ref'], ctx.workspace)
    numbers = _read(original_n['numeric_payload_refs']['account-numbers.json'], ctx.workspace)
    unresolved = {role for role, value in numbers.items() if
        value['machine_FIFO_tax_read']['status'] == 'unresolved_positive_exchange_requires_separate_ancestry_read'}
    assert unresolved == set(q['unresolved_roles'])
    assert all(numbers[role]['machine_FIFO_tax_read']['FIFO_certified'] is False and
        numbers[role]['machine_FIFO_tax_read']['pending_tax_lots_certified'] is False for role in unresolved)
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    assert status['state']['active_version'] == q['Source']
    assert ledger._preflight(status['state'])['status'] == 'passed'
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert not body.get('pending') and not status['state'].get('pending') and not status['state'].get('lease')
    assert (body['run_id'], body['started_at']) == (current['run_id'], current['started_at'])
    delivered = {row.get('comparison_id') for row in body['deliveries']}
    missing = {row['comparison_id'] for row in body['comparisons'] if row['comparison_id'] not in delivered}
    assert revision == q['expected_body_revision'] and missing == {q['comparison_id']}
    before = save('before-compact.json', body)
    preparation, full_ni = saved_preparation(q, body['provider_execution_ref'], ctx.workspace)
    row = dict(item_id=q['comparison_id']+':'+q['batch_tag']+'-Root-N-evidence-STOP',
        classification='inherited', status='blocked', comparison_id=q['comparison_id'],
        result_ref=q['blocked_delivery_result_ref'])
    tick = time.perf_counter()
    returned = session.record_deliveries(ledger, deliveries=[row])
    blocked_seconds = time.perf_counter()-tick
    assert returned == [row]
    body, _, blocked_revision = session.load_session(ledger, materialize_accounts=False)
    assert all(spec['comparison_id'] in {x.get('comparison_id') for x in body['deliveries']}
        for spec in body['comparisons'])
    blocked = save('blocked-record-receipt.json', dict(status='passed', rows=returned,
        wall_seconds=blocked_seconds, financial_calls=0, native_closures=0,
        scientific_promotions=0, prior_revision=revision, revision=blocked_revision))
    tick = time.perf_counter()
    with session.session_scope(ledger):
        session.prepare_session(ledger, run_id=body['run_id'], resume=True,
            provider_execution_ref=preparation['binding_ref'])
    binding_seconds = time.perf_counter()-tick
    after, _, after_revision = session.load_session(ledger, materialize_accounts=False)
    assert after['provider_execution_ref'] == preparation['binding_ref']
    assert after['deliveries'] == body['deliveries'] and ledger.status() == status
    prep_ref = save('retained-preparation.json', preparation)
    proof_ref = save('saved-binding-tail-proof.json', dict(
        schema='Root_original_saved_pool_binding_tail_v1', author='/root', status='passed',
        original_owner_STOP_ref=q['original_STOP_ref'], saved_contract_ref=q['saved_contract_ref'],
        saved_pool_binding_ref=preparation['binding_ref'], retained_preparation_ref=prep_ref,
        blocked_observation_receipt_ref=blocked, full_NI_proofs=full_ni, previous_body_ref=before,
        original_N_ref=q['original_N_ref'], original_N_unchanged=True, Source_version=q['Source'],
        financial_calls=0, successful_M_recomputed=0, formal_closed=0,
        binding_seconds=binding_seconds, blocked_seconds=blocked_seconds, after_revision=after_revision,
        scope='Original record_deliveries(blocked) and prepare_session/extend_binding only; saved Source/Pure, plans, jobs and full NI verified.'))
    result = dict(status='passed_original_blocked_observation_and_saved_binding_tail',
        retained_preparation_ref=prep_ref, proof_ref=proof_ref, formal_closed=0,
        financial_calls=0, Source_version=q['Source'], wall_seconds=time.perf_counter()-started)
    save('result.json', result)
    return result


def rebound_preparation(original, code_files, output, workspace):
    """Append plan metadata for current pipeline bytes; reuse every frozen job."""
    from copy import deepcopy
    from quant_research.adapters.storage import write_json
    from quant_research.core.experiment import canonical_hash
    from ..cell_pipeline import reference
    from ..provider_binding import load_binding
    from .. import provider_pool

    binding, pool, jobs = load_binding(original['binding_ref'], workspace,
        lane='bank_fire_cashflow')
    inventory, cells, proofs = deepcopy(jobs), [], []
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    for cell in original['cells']:
        plan = _read(cell['plan_ref'], workspace)
        previous_id = 'campaign:'+canonical_hash(plan)+':'+cell['execution_item_id']
        assert previous_id == cell['comparison_id']
        assert jobs['comparisons'][previous_id] == cell['pool_inventory']
        actual = {**plan, 'code_files': code_files}
        assert {k:v for k,v in actual.items() if k != 'code_files'} == {
            k:v for k,v in plan.items() if k != 'code_files'}
        next_id = 'campaign:'+canonical_hash(actual)+':'+cell['execution_item_id']
        assert next_id != previous_id and next_id not in inventory['comparisons']
        expected = {r['account_id']:r['identity'] for r in [
            *cell['native'].values(), *cell['true_Base'].values()]}
        scenarios = {}
        entry = deepcopy(cell['pool_inventory'])
        job_transport = []
        job_folder = output/(cell['item']+'-jobs')
        job_folder.mkdir()
        for role, job_ref in cell['pool_inventory']['jobs'].items():
            job = _read(job_ref, workspace)
            provider_pool._validate_job(job, pool.core,
                pool.envelope['authorizations'][job['model_key']], rehash_inputs=True)
            copied = job_folder/(role+'.json')
            from ..contracts import verify_ref
            copied.write_bytes(verify_ref(job_ref, workspace).read_bytes())
            copied_ref = reference(copied)
            assert copied_ref['sha256'] == job_ref['sha256']
            entry['jobs'][role] = copied_ref
            job_transport.append(dict(role=role, previous_ref=job_ref, next_ref=copied_ref,
                original_job_bytes_exact=True))
            for scenario in job['scenarios']:
                identity = scenario['expected_identity']
                aid = canonical_hash(identity)
                assert aid in expected and expected[aid] == identity and aid not in scenarios
                scenarios[aid] = identity
        assert scenarios == expected
        plan_path = output/(cell['item']+'-plan.json')
        write_json(plan_path, actual)
        inventory['comparisons'][next_id] = entry
        cells.append({**deepcopy(cell), 'plan_ref':reference(plan_path),
            'comparison_id':next_id, 'pool_inventory':entry})
        proofs.append(dict(item=cell['item'], previous_comparison_id=previous_id,
            comparison_id=next_id, previous_plan_ref=cell['plan_ref'],
            plan_ref=reference(plan_path), all_non_code_plan_fields_exact=True,
            all_full_NI_and_original_job_contracts_exact=True,
            original_job_transport=job_transport,
            financial_calls=0, successful_accounts_recomputed=0))
    jobs_path = output/'jobs.json'
    write_json(jobs_path, inventory)
    next_binding = {**deepcopy(binding), 'jobs_ref':reference(jobs_path)}
    binding_path = output/'binding.json'
    write_json(binding_path, next_binding)
    for cell in cells:
        refs = list(cell['pool_inventory']['jobs'].values())
        payloads = [_read(ref, workspace) for ref in refs]
        selected = provider_pool._validate_binding(next_binding, pool.profile_ref,
            refs, payloads, binding['pilot'], pool.core,
            pool.envelope['groups'], pool.entry_version)
        assert selected == cell['comparison_id']
    return {**deepcopy(original), 'cells':cells,
        'binding_ref':reference(binding_path),
        'previous_binding_ref':original['binding_ref']}, proofs


def _rebind_saved_pipeline_plans(ctx, q):
    """Finish original metadata binding after an evidenced pre-worker STOP."""
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from ..central_ledger import MySQLResearchLedger
    from ..contracts import runtime_identity
    from ..cell_pipeline import reference
    from ..cell_spec import pinned, nas_output
    from .. import session

    assert q == json.loads(pinned(ctx.stage['request_ref']).read_bytes())
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    assert q['automatic_retry'] is False
    out = nas_output(q['output_root'])
    assert not out.exists()
    out.mkdir(parents=True)
    started = time.perf_counter()
    original = _read(q['retained_preparation_ref'], ctx.workspace)
    incident = _read(q['incident_ref'], ctx.workspace)
    exited = _read(q['owner_exit_observation_ref'], ctx.workspace)
    assert incident['completed_M'] == incident['provider_pool_receipts'] == 0
    assert incident['successful_account_manifests'] == 0 and not incident['worker_peak_rows']
    failures = [_read(ref, ctx.workspace) for ref in q.get('registered_M_failure_refs', [])]
    blocked_ids = {row['delivery_comparison_id'] for row in failures}
    assert set(incident['actual_batch_registered_comparisons']) == blocked_ids
    for row in failures:
        assert row['status'] == 'blocked' and row['stage'] == 'M'
        assert row['successful_accounts_preserved'] and row['automatic_retry'] is False
        assert 'run jobs do not exactly match one parent comparison group' in row['error']
    assert exited['OS_handle_exit_observed'] and exited['financial_workers_terminated'] == 0
    financial = _read(q['financial_source_check_ref'], ctx.workspace)['files']
    assert len(financial) == 38
    actual_files = runner.code_identity()
    for row in financial:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
        relative = str(Path(row['path']).relative_to(Path(runner.__file__).parent)).replace('\\', '/')
        assert actual_files[relative] == row['baseline_sha256']
        for cell in original['cells']:
            assert _read(cell['plan_ref'], ctx.workspace)['code_files'][relative] == row['baseline_sha256']
    ledger = MySQLResearchLedger('bank_fire_cashflow', workspace=ctx.workspace, store=CentralStore())
    status = ledger.status()
    assert ledger._preflight(status['state'])['status'] == 'passed'
    assert status['state']['versions'][status['state']['active_version']]['runtime'] == runtime_identity()
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    assert revision == q['expected_body_revision'] and not body.get('pending')
    assert not status['state'].get('pending') and not status['state'].get('lease')
    assert body['provider_execution_ref'] == original['binding_ref']
    assert (body['run_id'], body['started_at']) == (q['run_id'], q['started_at'])
    before_ref = reference(out/'before-compact.json') if (out/'before-compact.json').exists() else None
    assert before_ref is None
    write_json(out/'before-compact.json', body)
    if failures:
        delivered = {row.get('comparison_id') for row in body['deliveries']}
        missing = {row['comparison_id'] for row in body['comparisons']
            if row['comparison_id'] not in delivered}
        assert missing == blocked_ids
        rows = [dict(item_id=row['delivery_comparison_id']+':original-preworker-STOP',
            comparison_id=row['delivery_comparison_id'], classification='inherited',
            status='blocked', result_ref=ref)
            for row, ref in zip(failures, q['registered_M_failure_refs'])]
        assert session.record_deliveries(ledger, deliveries=rows) == rows
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
        write_json(out/'original-blocked-deliveries.json', rows)
    preparation, proofs = rebound_preparation(original, actual_files, out/'saved-plans', ctx.workspace)
    registered = {row['comparison_id'] for row in body['comparisons']}
    assert registered.intersection({row['comparison_id'] for row in original['cells']}) == blocked_ids
    assert not registered.intersection({row['comparison_id'] for row in preparation['cells']})
    with session.session_scope(ledger):
        session.prepare_session(ledger, run_id=body['run_id'], resume=True,
            provider_execution_ref=preparation['binding_ref'])
    after, _, after_revision = session.load_session(ledger, materialize_accounts=False)
    assert after['provider_execution_ref'] == preparation['binding_ref']
    assert after['deliveries'] == body['deliveries'] and after['comparisons'] == body['comparisons']
    assert ledger.status() == status
    write_json(out/'retained-preparation.json', preparation)
    proof = dict(schema='Root_saved_FIRE_pipeline_plan_rebinding_v1', author='/root',
        status='passed', original_preparation_ref=q['retained_preparation_ref'],
        incident_ref=q['incident_ref'], owner_exit_observation_ref=q['owner_exit_observation_ref'],
        plans=proofs, all_financial38_SHA_exact=True, financial_runtime=runtime_identity(),
        all_original_jobs_and_full_NI_exact=True, all_non_code_plan_fields_exact=True,
        source_Pure_repeated=False, financial_calls=0, successful_accounts_recomputed=0,
        formal_closed=0, before_revision=revision, after_revision=after_revision)
    write_json(out/'proof.json', proof)
    result = dict(status='passed_original_saved_pipeline_plan_binding',
        retained_preparation_ref=reference(out/'retained-preparation.json'),
        proof_ref=reference(out/'proof.json'), financial_calls=0, formal_closed=0,
        Source_version=status['state']['active_version'],
        wall_seconds=time.perf_counter()-started)
    write_json(out/'result.json', result)
    return result
