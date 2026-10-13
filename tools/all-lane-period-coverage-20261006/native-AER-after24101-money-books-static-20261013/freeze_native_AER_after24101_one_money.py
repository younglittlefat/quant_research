"""Root-approved one exact original scope freezer. Default STOP; no finance or automatic adoption."""
from argparse import ArgumentParser
from pathlib import Path
from datetime import datetime, timezone
import time
import traceback
import native_after24101_money_context as ctx

def main(args):
    ctx.environment()
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity
    from quant_research import runner
    from verify_native_AER_json_checkpoint_20261013 import checkpoint
    from archive_c112_and_adopt_c113 import archive
    operation = ctx.operation_gate(args, 'freeze_one')
    no_financial_process = operation['guard']
    RECEIPT = ctx.verified_path(operation['request']['operation_process_receipt_ref'])
    SHA = operation['request']['operation_process_receipt_ref']['sha256']
    no_financial_process()
    tick, cpu = time.perf_counter(), time.process_time()
    selection_ref = ctx.ref(ctx.SELECTION)
    assert selection_ref['sha256'] == ctx.SELECTION_SHA
    selection = ctx.read(selection_ref)
    chosen = next(c for c in selection['cases'] if (c['item_id'], c['cohort']) == (args.item, args.cohort))
    authorization_ref = {'path': args.root_authorization, 'sha256': args.root_authorization_sha256}
    authorized = ctx.validate_money_authorization(authorization_ref, args.item, args.cohort, selection)
    pure_link_ref = ctx.ref(ctx.PURE_LINK)
    pure_link = ctx.read(pure_link_ref)
    pure = ctx.validate_actual_pure(pure_link['result_ref'], pure_link['archive_ref'], selection, authorization_ref)
    assert pure['status'] == 'passed_actual_after24101_original14_PURE_Source180_STOP_before_money'
    fresh_pure = ctx.read(pure['source_fresh_input_ref'])
    assert fresh_pure['schema'] == 'Root_frozen_AER_after24101_exact14_PURE_v1'
    rep = ctx.read(fresh_pure['current_representative_result_ref'])
    rep_archive = ctx.read(fresh_pure['current_representative_archive_ref'])
    assert rep['status'] == 'passed_actual_Source180_current_representative_and_batch_gate'
    assert rep['Source_version'] == 180 and rep_archive['status'] == 'passed'
    assert rep_archive['proof_ref'] == fresh_pure['current_representative_result_ref']
    assert rep['representative_ref'] == fresh_pure['current_validation_ref'] == authorized['representative_ref']
    source_link_ref = authorized['Source180_runtime_link_ref']
    source_link = ctx.read(source_link_ref)
    source, sa = ctx.read(source_link['result_ref']), ctx.read(source_link['archive_ref'])
    assert source['Source_version'] == 180 and source['Source180_actual_full_preflight']['status'] == 'passed'
    assert source['new_funds'] == source['old_accounts_recomputed'] == 0
    assert source['original_scope_plan_accounts_deliveries_preserved'] is True
    assert sa['status'] == 'passed' and sa['proof_ref'] == source_link['result_ref']
    assert ctx.ref(RECEIPT)['sha256'] == SHA
    store = CentralStore()
    ledger = MySQLResearchLedger(ctx.LANE, workspace=ctx.P, store=store)
    no_financial_process()
    status = ledger.status()
    body, _, revision = session.load_session(ledger, state=status['state'])
    assert ledger._preflight(status['state'])['status'] == 'passed'
    assert status['state']['active_version'] == 180 and body['validation_ref'] == rep['representative_ref']
    assert body['run_id'] == source['run_id'] == authorized['run_id']
    assert body['started_at'] == source['started_at'] == authorized['started_at']
    assert body['status'] == 'active' and body['scope'] == 'historical_supplement'
    assert not status['state'].get('lease') and not status['state'].get('pending') and not body.get('pending')
    assert not any(t['status'] in ('planned', 'running', 'retryable') for t in status['state']['trials'].values())
    assert not any(c['candidate_id'] == chosen['candidate_id'] and c['window'] == chosen['window'] for c in body['comparisons'])
    assert runner.code_identity() == pure['current_code'] and runtime_identity() == pure['current_runtime']
    assert ledger.mandate(status['state']) == ctx.read(pure['current_mandate_ref'])
    session.require_session(ledger, status['state'], batch=True)
    session.validate_representative(rep['representative_ref'], ctx.P)
    cp = checkpoint(status, body, revision)
    first_ref = None
    if (args.item, args.cohort) != ctx.FIRST:
        first_ref = authorized['first_actual_economic_binding_ref']
        first = ctx.read(first_ref)
        assert first['status'] == 'passed' and first['actual_reviewed_comparisons'] == 1 and len(first['bindings']) == 1
        binding = first['bindings'][0]
        assert (binding['item'], binding['cohort']) == ctx.FIRST
        first_chosen = next(c for c in selection['cases'] if (c['item_id'], c['cohort']) == ctx.FIRST)
        spec = next(c for c in body['comparisons'] if c['comparison_id'] == binding['comparison_id'])
        assert spec['candidate_id'] == first_chosen['candidate_id'] and spec['window'] == first_chosen['window']
        assert any(d.get('comparison_id') == binding['comparison_id'] and d.get('economic_review_ref') == binding['review_ref']
            and d.get('status') == 'completed' for d in body['deliveries'])
        ctx.verified_path(binding['review_ref'])
    d = Path(store.archive_root) / 'quant_research/working' / ctx.B / ctx.INPUT_NAME / args.item / args.cohort
    assert not d.exists(), 'Preserve failed inputs; no overwrite or automatic refresh/retry'
    d.mkdir(parents=True)
    try:
        result = d / 'result.json'
        write_json(result, {'schema': 'Root_frozen_AER_after24101_one_money_Source180_v1',
            'status': 'authorized_one_exact_scope_STOP_after_material', 'author': '/root', 'Source_version': 180,
            'item_id': args.item, 'cohort': args.cohort, 'candidate_id': chosen['candidate_id'], 'window': chosen['window'],
            'source_values_adoption_ref': authorized['source_values_adoption_ref'],
            'selection_ref': selection_ref, 'run_id': body['run_id'], 'started_at': body['started_at'],
            'source_result_ref': source_link['result_ref'], 'source_archive_ref': source_link['archive_ref'],
            'pure_result_ref': pure_link['result_ref'], 'pure_archive_ref': pure_link['archive_ref'],
            'Parent_adoption_ref': authorization_ref, 'current_representative_ref': rep['representative_ref'],
            'operation_association_ref': operation['request_ref'],
            'process_guard_ref': operation['request']['operation_process_guard_ref'],
            'inspected_process_receipt_ref': ctx.ref(RECEIPT),
            'checkpoint_helper_ref': ctx.ref(Path(checkpoint.__code__.co_filename)), 'before': cp,
            'first_actual_economic_binding_ref': first_ref, 'financial_calls': 0, 'Source_changes': 0,
            'research_ledger_writes': 0, 'full_body_materialized_and_hashed': True, 'automatic_next_or_retry': False,
            'old_failures_preserved_not_referenced_as_new_attempts': True})
        clock = d / 'clock.json'
        write_json(clock, {'UTC': datetime.now(timezone.utc).isoformat(), 'wall_seconds_before_archive': time.perf_counter() - tick,
            'CPU_seconds': time.process_time() - cpu, 'human_seconds': None, 'financial_calls': 0})
        refs = [ctx.ref(result), ctx.ref(clock), ctx.ref(__file__), ctx.ref(Path(ctx.__file__)), selection_ref,
            authorization_ref, authorized['source_values_adoption_ref'], pure_link_ref, *pure_link.values(), source_link_ref, *source_link.values(),
            fresh_pure['current_representative_result_ref'], fresh_pure['current_representative_archive_ref'], rep['representative_ref'],
            *ctx.operation_evidence(operation), ctx.ref(RECEIPT), ctx.ref(Path(checkpoint.__code__.co_filename)),
            *authorized['tool_refs'], *authorized['existing_helper_dependency_refs']]
        if first_ref:
            refs.append(first_ref)
        back = Path(store.archive_root) / 'quant_research/period_readbacks' / ctx.B / ctx.INPUT_NAME / args.item / args.cohort
        back.parent.mkdir(parents=True, exist_ok=True)
        archive(store, refs, back, d / 'archive.json', {'proof_ref': ctx.ref(result), 'financial_calls': 0})
        no_financial_process()
        after = ledger.status()
        after_body, _, after_revision = session.load_session(ledger, state=after['state'])
        assert checkpoint(after, after_body, after_revision) == cp, 'Current checkpoint changed; frozen input is not finance permission'
        local = ctx.WG / 'reports' / ctx.B / 'native-AER-after24101-machine-input-links-20261013'
        write_json(local / f'{ctx.INPUT_NAME}-{args.item}-{args.cohort}-link.json',
            {'result_ref': ctx.ref(result), 'archive_ref': ctx.ref(d / 'archive.json'), 'clock_ref': ctx.ref(clock)})
        print({'status': 'one_fresh_Source180_full_checkpoint_frozen_no_funds', 'item': args.item, 'cohort': args.cohort}, flush=True)
    except BaseException:
        write_json(d / 'failure.json', {'traceback': traceback.format_exc(), 'financial_calls': 0, 'automatic_retry': False})
        raise


if __name__ == '__main__':
    p = ArgumentParser()
    p.add_argument('--parent-freeze-one', action='store_true')
    p.add_argument('--item'); p.add_argument('--cohort')
    p.add_argument('--root-authorization'); p.add_argument('--root-authorization-sha256')
    p.add_argument('--operation-request'); p.add_argument('--operation-request-sha256')
    args = p.parse_args()
    if not args.parent_freeze_one:
        print('DEFAULT STOP: Root written actual PURE/reader adoption, exact case and fresh full checkpoint required; no calls')
    elif not all((args.item, args.cohort, args.root_authorization, args.root_authorization_sha256, args.operation_request, args.operation_request_sha256)):
        p.error('Exact case and Root immutable authorization path/SHA required; no calls')
    else:
        main(args)