"""DRAFT: original batch PUBLIC plus verified saved-row/archival compatibility.
Not admitted. Dependencies come from the executable runtime spec; an older
publication spec is frozen data only, never asserted as the current producer.
"""
from copy import deepcopy
import json
import time
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch

from quant_research.continuity.process_guard import wait_for_original_guard

STAGE_VERSION = 1


def _fixture_output_boundary(runtime_ctx, request):
    if runtime_ctx.spec['purpose'] == 'engineering_fixture':
        root = Path(runtime_ctx.parameters['fixture_root'])
        assert Path(request['output_root']).is_relative_to(root)


def publish_batch(ctx, request):
    _fixture_output_boundary(ctx, request)
    return _publish_batch(ctx, ctx, request)


def _frozen_producer_context(ctx, request):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.cell_spec import pinned
    from quant_research.continuity.stage_context import StageContext
    assert request == read_json(pinned(ctx.stage['request_ref'])) and request['author'] == '/root'
    config = read_json(pinned(request['original_PUBLIC_spec_ref']))
    stage = config['cells'][0]['stages'][0]
    core = ctx.module('batch_core')
    assert stage['module_ref'] == ctx.ref('batch_core')
    assert stage['function_ref'] == dict(module=core.__name__, function='publish_batch', stage_version=core.STAGE_VERSION)
    original = read_json(pinned(stage['request_ref']))
    assert request['output_root'] == original['output_root']
    _fixture_output_boundary(ctx, original)
    return StageContext(config, config['cells'][0], stage), original


def publish_frozen(ctx, request):
    """Preserve original producer evidence identities; runtime entry is separate."""
    original_ctx, original = _frozen_producer_context(ctx, request)
    return _publish_batch(ctx, original_ctx, original)


def resume_saved(ctx, request):
    from quant_research.adapters.storage import read_json
    from quant_research.continuity.cell_spec import pinned
    from quant_research.continuity.stage_context import StageContext
    from quant_research.continuity import delivery, session
    assert request == read_json(pinned(ctx.stage['request_ref']))
    assert request['author'] == '/root'
    finite = read_json(pinned(request['same_input_validation_ref']))
    assert finite['status'] == 'passed' and finite['all_fields_exact'] and finite['same_frozen_input']
    assert finite['B_entry_ref'] == ctx.stage['module_ref']
    data_ctx, original = _frozen_producer_context(ctx, request)
    assert Path(original['output_root'], 'accepted-deliveries.json').is_file()
    def forbidden(*args, **kwargs):
        raise AssertionError('saved PUBLIC recovery cannot register another business row')
    with patch.object(session, 'record_deliveries', forbidden), patch.object(delivery, 'write_json', ctx.function('frozen_review_writer')):
        return _publish_batch(ctx, data_ctx, original)

def _publish_batch(runtime_ctx, ctx, q):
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
    core = runtime_ctx.module('batch_core')
    read_json_compat = core.read_json_compat
    _AER_engine_continuity_delivery = core._AER_engine_continuity_delivery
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
    existing_engine_rows = {}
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
                else:
                    existing_engine_rows[continuity['item_id']] = continuity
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
        accepted_by_id = {row['item_id']: row for row in accepted}
        expected = [{key:value for key,value in row.items() if value is not None} for row in pending]
        assert len(accepted_by_id) == len(accepted), 'duplicate accepted row'
        expected_by_id = {row['item_id']: row for row in expected}
        assert len(expected_by_id) == len(expected), 'duplicate expected row'
        assert set(expected_by_id) <= set(accepted_by_id), 'accepted batch lacks an expected row'
        for item_id, row in expected_by_id.items():
            assert canonical_hash(row) == canonical_hash(accepted_by_id[item_id]), 'accepted row differs'
        extra = set(accepted_by_id) - set(expected_by_id)
        assert extra <= set(existing_engine_rows), 'unverified extra accepted row'
        for item_id in extra:
            assert canonical_hash(accepted_by_id[item_id]) == canonical_hash(existing_engine_rows[item_id]), 'accepted continuity differs'
    references.append(ref(accepted_path))
    check_guard()
    archive_path = root/'archive.json'
    unique = {(row['path'],row['sha256']):row for row in references}
    runtime_ctx.function('archive')(ledger.store, list(unique.values()), root/'readback', archive_path,
        dict(proof_ref=ref(accepted_path), batch_tag=q['batch_tag'], formal_reviews=len(bindings),
             financial_calls=0, scientific_promotion=False), workspace=ctx.workspace,
        resume_readback=True)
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
