"""Root-only exact remaining13: serial fresh new freezer -> money -> saved numeric.

Default STOP. No generated economic review, binding, retry, next batch or Source
revision. Every account runs behind the unchanged per-cell PUBLIC/CAS guards.
"""
from argparse import ArgumentParser, Namespace
from datetime import datetime, timezone
from pathlib import Path
import os
import time
import traceback
import native_after24101_money_context as ctx


def main(args):
    ctx.environment()
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from archive_c112_and_adopt_c113 import archive
    import freeze_native_AER_after24101_one_money as freezer
    import execute_native_AER_after24101_Source180 as money
    import read_native_AER_after24101_Source180_original_books as reader

    selection = ctx.read({'path': str(ctx.SELECTION), 'sha256': ctx.SELECTION_SHA})
    assert [(r['item_id'], r['cohort']) for r in selection['cases']] == ctx.CASES
    remaining = ctx.REMAINING13
    assert len(remaining) == 13 and ctx.FIRST not in remaining
    authorization_ref = {'path': args.root_authorization, 'sha256': args.root_authorization_sha256}
    authorization = ctx.validate_money_authorization(authorization_ref, *remaining[0], selection)
    assert authorization['actual_Root_remaining13_money_numeric_batch_read'] is True
    assert authorization['remaining13_batch_caller_ref'] == ctx.ref(__file__)
    operation = ctx.operation_gate(Namespace(**vars(args), item=remaining[0][0], cohort=remaining[0][1]), 'remaining13_batch')
    assert authorization['remaining13_actual_case_order'] == [list(x) for x in ctx.CASES[1:]]
    assert 'saved_books_read' in authorization['authorized_modes']
    assert authorization['actual_Root_first_agent_report_and_PUBLIC_binding_read'] is True
    assert authorization['first_original_books_actual_agent_read_and_Root_bound'] is True
    first = ctx.read(authorization['first_actual_economic_binding_ref'])
    assert first['status'] == 'passed' and first['actual_reviewed_comparisons'] == 1 and len(first['bindings']) == 1
    binding = first['bindings'][0]
    assert (binding['item'], binding['cohort']) == ctx.FIRST
    review = ctx.read(binding['review_ref'])  # exact real PUBLIC key, never a fallback
    assert review['report_ref'] == authorization['first_actual_agent_report_ref']
    report = ctx.verified_path(authorization['first_actual_agent_report_ref'])
    assert report.suffix.lower() == '.md' and report.read_text(encoding='utf-8').strip()
    agent_proof_ref = authorization['first_actual_agent_review_proof_ref']
    ctx.verified_path(agent_proof_ref)
    assert agent_proof_ref in review['evidence_refs']
    assert review['candidate_id'] == selection['cases'][0]['candidate_id']
    assert review['comparison_id'] == binding['comparison_id']
    # The new two modules must be the exact new pinned callers, not a same-name alias.
    for module in (freezer, money, reader):
        assert ctx.ref(module.__file__) in operation['request']['v3_tool_refs']
    store = CentralStore()
    name = 'native-AER-after24101-remaining13-money-numeric-v3-20261013'
    out = Path(store.archive_root) / 'quant_research/working' / ctx.B / name
    assert not out.exists(), 'Preserve interrupted batches; no automatic retry/resume'
    out.mkdir(parents=True)
    tick, cpu = time.perf_counter(), time.process_time()
    completed, evidence, stage = [], [ctx.ref(__file__), authorization_ref,
        authorization['first_actual_economic_binding_ref'], binding['review_ref'], review['report_ref'], agent_proof_ref,
        *authorization['tool_refs'], *authorization['existing_helper_dependency_refs'], *ctx.operation_evidence(operation)], None
    try:
        write_json(out/'started.json', {'UTC': datetime.now(timezone.utc).isoformat(), 'PID': os.getpid(),
            'caller_ref': ctx.ref(__file__), 'authorization_ref': authorization_ref, 'exact_order': remaining,
            'automatic_review_or_binding': False, 'automatic_retry_or_resume': False})
        for item, cohort in remaining:
            # Each freezer reloads complete current state/body, refuses prior
            # comparisons/pending/lease/trials, and freezes a NEW full checkpoint.
            # Each money caller independently repeats all current checks again.
            stage = {'item': item, 'cohort': cohort, 'phase': 'fresh_new_freezer'}
            write_json(out/'current-stage.json', stage)
            freezer.main(Namespace(item=item, cohort=cohort, root_authorization=args.root_authorization,
                root_authorization_sha256=args.root_authorization_sha256, operation_request=args.operation_request, operation_request_sha256=args.operation_request_sha256))
            input_path = ctx.WG/'reports'/ctx.B/'native-AER-after24101-machine-input-links-20261013'/f'{ctx.INPUT_NAME}-{item}-{cohort}-link.json'
            input_ref = ctx.ref(input_path)
            stage['phase'] = 'one_original_money'
            write_json(out/'current-stage.json', stage)
            common = {'item': item, 'cohort': cohort, 'parent_input_link': str(input_path),
                      'parent_input_link_sha256': input_ref['sha256'], 'operation_request': args.operation_request, 'operation_request_sha256': args.operation_request_sha256}
            money.main(Namespace(**common))
            machine_path = ctx.WG/'reports'/ctx.B/'native-AER-after24101-machine-links-20261013'/f'{ctx.MONEY_NAME}-{item}-{cohort}-link.json'
            machine_ref = ctx.ref(machine_path)
            machine_link = ctx.read(machine_ref)
            material, material_archive = ctx.read(machine_link['result_ref']), ctx.read(machine_link['archive_ref'])
            assert material['status'] == 'machine_material_complete_STOP_FOR_actual_agent_economic_review'
            assert material_archive['status'] == 'passed' and material_archive['proof_ref'] == machine_link['result_ref']
            assert (material['item'], material['cohort']) == (item, cohort)
            stage['phase'] = 'saved_original_numeric_no_funds'
            write_json(out/'current-stage.json', stage)
            reader.main(Namespace(**common, machine_link=str(machine_path), machine_link_sha256=machine_ref['sha256']))
            numeric_path = ctx.WG/'reports'/ctx.B/'native-AER-after24101-reviews-20261013'/f'{ctx.READ_NAME}-{item}-{cohort}-link.json'
            numeric_ref = ctx.ref(numeric_path)
            numeric_link = ctx.read(numeric_ref)
            numeric, numeric_archive = ctx.read(numeric_link['result_ref']), ctx.read(numeric_link['archive_ref'])
            assert numeric['status'] == 'passed_saved_original_books_numerical_material_PENDING_actual_agent_read'
            assert numeric_archive['status'] == 'passed' and numeric_archive['proof_ref'] == numeric_link['result_ref']
            assert (numeric['item'], numeric['cohort'], numeric['comparison_id']) == (item, cohort, material['comparison_id'])
            assert numeric['full_numeric_cash_NAV_orders_quantity_prices_fees_rights_ADV_bridges_passed'] is True
            assert numeric['financial_calls'] == numeric['actual_agent_reviews'] == 0
            assert numeric['unique_account_count'] == 9 and numeric['role_count'] == 12 and numeric['pair_count'] == 9
            completed.append({'item': item, 'cohort': cohort, 'comparison_id': material['comparison_id'],
                'input_link_ref': input_ref, 'machine_link_ref': machine_ref, 'numeric_link_ref': numeric_ref,
                'actual_agent_economic_review': False, 'official_period_binding': False})
            evidence.extend([input_ref, *ctx.read(input_ref).values(), machine_ref, *machine_link.values(), numeric_ref, *numeric_link.values()])
            write_json(out/'completed-money-numeric-prefix.json', completed)
            print({'completed_money_numeric': len(completed), 'item': item, 'cohort': cohort,
                'actual_review': False, 'official_binding': False}, flush=True)
        assert [(r['item'], r['cohort']) for r in completed] == remaining
        result = out/'result.json'
        write_json(result, {'status': 'all13_original_money_and_numeric_archived_STOP_FOR_actual_agent_reviews',
            'Source_version': 180, 'run_id': authorization['run_id'], 'started_at': authorization['started_at'],
            'cases': completed, 'money_campaign_calls': 13, 'saved_numeric_calls': 13,
            'actual_agent_reviews': 0, 'new_periods_officially_completed': 0, 'Source_changes': 0,
            'scientific_promotion': False, 'production_change': False, 'automatic_review_or_binding': False,
            'automatic_retry_or_resume': False, 'authorization_ref': authorization_ref, 'operation_request_ref': operation['request_ref']})
        clock = out/'clock.json'
        write_json(clock, {'UTC': datetime.now(timezone.utc).isoformat(), 'wall_seconds_before_archive': time.perf_counter()-tick,
            'CPU_seconds': time.process_time()-cpu, 'human_seconds': None})
        back = Path(store.archive_root)/'quant_research/period_readbacks'/ctx.B/name
        back.parent.mkdir(parents=True, exist_ok=True)
        archive(store, [ctx.ref(result), ctx.ref(clock), ctx.ref(out/'started.json'), ctx.ref(out/'current-stage.json'),
            ctx.ref(out/'completed-money-numeric-prefix.json'), *evidence], back, out/'archive.json',
            {'proof_ref': ctx.ref(result), 'actual_agent_reviews': 0, 'new_periods_officially_completed': 0})
        print({'status': 'remaining13_money_numeric_STOP_FOR_actual_agent_reviews', 'completed': 13}, flush=True)
    except BaseException:
        write_json(out/'failure.json', {'traceback': traceback.format_exc(), 'current_stage': stage,
            'completed_money_numeric_prefix': completed, 'actual_agent_reviews': 0, 'automatic_retry_or_resume': False,
            'money_calls_may_have_started': True, 'pending_lease_accounts_and_old_evidence_must_be_inspected': True})
        raise


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--Root-run-remaining13-money-numeric', dest='root_run', action='store_true')
    parser.add_argument('--root-authorization'); parser.add_argument('--root-authorization-sha256')
    parser.add_argument('--operation-request'); parser.add_argument('--operation-request-sha256')
    args = parser.parse_args()
    if not args.root_run:
        print('DEFAULT STOP: Root actual first Agent report/PUBLIC binding plus exact new finite batch authorization required; no calls')
    elif not all((args.root_authorization, args.root_authorization_sha256, args.operation_request, args.operation_request_sha256)):
        parser.error('Root immutable exact authorization path/fullSHA required; no calls')
    else:
        main(args)