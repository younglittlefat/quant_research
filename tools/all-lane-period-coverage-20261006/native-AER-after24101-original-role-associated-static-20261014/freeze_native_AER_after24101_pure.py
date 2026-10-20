"""Root-only exact14 fresh request freezer. Default STOP, no PURE or money."""
from argparse import ArgumentParser
from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
import time
import traceback
import native_after24101_context as context


def main(args):
    context.environment()
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity import session
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.contracts import runtime_identity, verify_provider
    from quant_research.continuity.period_coverage import supplement_admission, implementation_constraints, load_plan, load_scope
    from quant_research import runner
    from archive_c112_and_adopt_c113 import archive
    selection, definitions, cases = context.load_selection()
    provenance = context.origin_signal_inputs()
    authorization_ref = {'path': args.root_authorization, 'sha256': args.root_authorization_sha256}
    authorized = context.approval(authorization_ref, 'freeze_requests', selection)
    q = context.read(context.BASELINE_Q)
    assert q['parent_author'] == '/root' and q['Source_version'] == 180
    q = {**q, 'process_guard_ref': authorized['process_guard_ref'],
         'inspected_process_receipt_ref': authorized['inspected_process_receipt_ref']}
    no_financial_process = context.guard(q)
    sole = no_financial_process()
    baseline_mandate = context.read(q['current_mandate_ref'])
    baseline_provider = context.read(q['current_provider_ref'])
    rep = context.read(q['current_representative_result_ref'])
    rep_archive = context.read(q['current_representative_archive_ref'])
    assert rep['status'] == 'passed_actual_Source180_current_representative_and_batch_gate'
    assert rep['Source_version'] == 180 and rep_archive['status'] == 'passed'
    assert rep_archive['proof_ref'] == q['current_representative_result_ref']
    assert rep['representative_ref'] == q['current_validation_ref']
    pins = context.read(q['Public_pin_proof_ref'])
    assembly = context.read(pins['assembly_ref'])
    base_proofs = []
    for cohort in ('cash_start_2025', 'cash_start_2026'):
        scopes = [s for s in assembly['scopes'] if s['cohort'] == cohort]
        assert len(scopes) == 1
        proof = context.read(scopes[0]['proof_ref'])
        assert proof['initial_cash'] == 50000 and proof['initial_positions'] == {}
        assert len(proof['original_math_execution_codes']) == 44
        assert proof['exact_full_original_input_reconstruction_and_annual_crop'] is True
        assert proof['full_original_suffix_targets_and_receipt_exact'] is True
        assert proof['remaining_prefix_time_and_504_training_guards_preserved'] is True
        for key in ('original_full_input_proof_ref', 'original_full_input_archive_ref', 'annual_source_scope_ref', 'annual_source_scope_archive_ref', 'policy_ref', 'base_targets_ref', 'base_receipt_ref'):
            context.verified_path(proof[key])
        base_proofs.append(scopes[0]['proof_ref'])
    store = CentralStore()
    ledger = MySQLResearchLedger('adaptive_etf_rotation', workspace=context.P, store=store)
    tick, cpu = time.perf_counter(), time.process_time()
    status = ledger.status()
    body, _, revision = session.load_session(ledger, state=status['state'], materialize_accounts=False)
    before = context.checkpoint(status, body, revision)
    assert before == authorized['current_checkpoint'], 'Root exact current checkpoint differs; no auto refresh'
    assert body['run_id'] == context.RUN_ID and body['started_at'] == context.STARTED_AT
    assert body['status'] == 'active' and body['scope'] == 'historical_supplement'
    assert status['state']['active_version'] == 180
    assert not status['state'].get('lease') and not status['state'].get('pending') and not body.get('pending')
    assert not any(t['status'] in ('planned', 'running', 'retryable') for t in status['state']['trials'].values())
    mandate = ledger.mandate(status['state'])
    code, runtime = runner.code_identity(), runtime_identity()
    assert mandate == baseline_mandate and code == q['current_code'] and runtime == q['current_runtime']
    assert body['validation_ref'] == q['current_validation_ref']
    assert ledger._preflight(status['state'])['status'] == 'passed'
    session.validate_representative(body['validation_ref'], context.P)
    provider = mandate['benchmarks'][mandate['target']]
    assert provider == baseline_provider
    verify_provider(provider, context.P)
    actual_catalog_ref = provider['config']['previous_provider']['config']['previous_config']['original']['catalog_ref']
    assert actual_catalog_ref['sha256'] == selection['catalog_ref']['sha256']
    assert context.read(actual_catalog_ref) == context.read(selection['catalog_ref'])
    plan = load_plan(body['period_plan_ref'], context.P, lane=body['lane'], started_at=body['started_at'])
    native_ids, scope_refs = load_scope(body, plan[0], context.P)
    for cell in cases:
        assert cell['candidate_id'] in native_ids
        assert not any(s['candidate_id'] == cell['candidate_id'] and s['window'] == cell['window'] for s in body['comparisons'])
    D = Path(store.archive_root) / 'quant_research/working' / context.B / context.FREEZE_NAME
    assert not D.exists(), 'Preserve all earlier result/failure bytes; no repeat overwrite'
    D.mkdir(parents=True)
    try:
        write_json(D / 'current-mandate.json', mandate)
        write_json(D / 'current-provider.json', provider)
        write_json(D / 'before-full-state.json', status['state'])
        write_json(D / 'before-stored-body-metadata.json', body)
        requests = []
        for cell in cases:
            exp = deepcopy(definitions[cell['item_id']]['full_experiment'])
            request = {'lane': body['lane'], 'experiment': exp, 'window': deepcopy(cell['window']),
                'execution': deepcopy(mandate['execution']), 'mandate': deepcopy(mandate), 'runtime': runtime,
                'require_dependency_modules': True,
                'historical_admission': supplement_admission([exp], body, context.P),
                'constraints': implementation_constraints(mandate, body, cell['candidate_id'], context.P, experiment=exp)}
            path = D / 'requests' / cell['item_id'] / (cell['cohort'] + '.json')
            write_json(path, request)
            requests.append({'item_id': cell['item_id'], 'cohort': cell['cohort'], 'candidate_id': cell['candidate_id'],
                'window': cell['window'], 'request_ref': context.ref(path)})
        result = D / 'result.json'
        write_json(result, {'schema': 'Root_frozen_AER_after24101_exact14_PURE_v1',
            'status': 'frozen_fresh_requests_only_no_pure_or_funds', 'parent_author': '/root',
            'Source_version': 180, 'run_id': context.RUN_ID, 'started_at': context.STARTED_AT,
            'selection_ref': context.ref(context.SELECTION), 'Root_authorization_ref': authorization_ref,
            'origin_signal_provenance_ref': context.ref(context.PROVENANCE), 'selection_checks_ref': context.ref(context.CHECKS), 'baseline_old_q_ref': context.BASELINE_Q,
            'output_name': context.PURE_NAME, 'before': before, 'requests': requests,
            'current_mandate_ref': context.ref(D / 'current-mandate.json'),
            'current_provider_ref': context.ref(D / 'current-provider.json'), 'current_code': code, 'current_runtime': runtime,
            'current_validation_ref': body['validation_ref'],
            'current_representative_result_ref': q['current_representative_result_ref'],
            'current_representative_archive_ref': q['current_representative_archive_ref'],
            'Public_pin_proof_ref': q['Public_pin_proof_ref'], 'process_guard_ref': q['process_guard_ref'],
            'inspected_process_receipt_ref': q['inspected_process_receipt_ref'], 'sole_process_proof': sole,
            'before_full_state_ref': context.ref(D / 'before-full-state.json'),
            'before_stored_body_metadata_ref': context.ref(D / 'before-stored-body-metadata.json'),
            'period_plan_ref': body['period_plan_ref'], 'period_scope_ref': body['period_scope_ref'],
            'original_Base_model_proof_refs': base_proofs,
            'financial_calls': 0, 'new_pure_calls': 0, 'Source_changes': 0, 'research_ledger_writes': 0,
            'research_session_writes': 0, 'task_workloads_materialized': False, 'accounts_certified': False,
            'existing_representative_accounts_fullSHA_verified': True,
            'definition_or_formula_changes': False, 'period_count_credit': 0,
            'archive_catalog_writes': 'Separate NAS/CAS/object catalog receipt, not research state writes',
            'UTC': datetime.now(timezone.utc).isoformat()})
        after_status = ledger.status()
        after_body, _, after_revision = session.load_session(ledger, state=after_status['state'], materialize_accounts=False)
        assert context.checkpoint(after_status, after_body, after_revision) == before
        no_financial_process()
        clock = D / 'clock.json'
        write_json(clock, {'wall_seconds_before_archive': time.perf_counter() - tick,
                          'CPU_seconds': time.process_time() - cpu, 'human_seconds': None, 'funds': 0})
        refs = [context.ref(result), context.ref(clock), context.ref(__file__), context.ref(Path(context.__file__)),
            context.ref(context.SELECTION), context.ref(context.PROVENANCE), context.ref(context.CHECKS), authorization_ref, context.BASELINE_Q,
            *[q[k] for k in ('current_mandate_ref', 'current_provider_ref', 'current_validation_ref', 'current_representative_result_ref', 'current_representative_archive_ref', 'Public_pin_proof_ref', 'process_guard_ref', 'inspected_process_receipt_ref')],
            pins['assembly_ref'], *base_proofs, *scope_refs,
            *[context.ref(D / n) for n in ('current-mandate.json', 'current-provider.json', 'before-full-state.json', 'before-stored-body-metadata.json')],
            *[r['request_ref'] for r in requests]]
        archive(store, refs, Path(store.archive_root) / 'quant_research/period_readbacks' / context.B / context.FREEZE_NAME,
                D / 'archive.json', {'proof_ref': context.ref(result), 'new_PURE_or_funds': 0})
        write_json(context.WG / 'reports' / context.B / 'native-AER-after24101-pure-20261013/fresh-input-link.json',
            {'result_ref': context.ref(result), 'archive_ref': context.ref(D / 'archive.json'), 'clock_ref': context.ref(clock)})
        print({'status': 'frozen_exact_after24101_14_requests_only', 'PURE_or_funds': 0}, flush=True)
    except BaseException:
        write_json(D / 'failure.json', {'traceback': traceback.format_exc(), 'automatic_retry': False,
            'financial_calls': 0, 'Source_changes': 0, 'research_ledger_writes': 0, 'research_session_writes': 0})
        raise


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--root-freeze-pure-requests', action='store_true')
    parser.add_argument('--root-authorization')
    parser.add_argument('--root-authorization-sha256')
    args = parser.parse_args()
    if not args.root_freeze_pure_requests:
        print('DEFAULT STOP: Root exact14 PURE authorization and current full checkpoint required; no calls')
    elif not args.root_authorization or not args.root_authorization_sha256:
        parser.error('Root immutable authorization full ref/SHA required; no calls')
    else:
        main(args)