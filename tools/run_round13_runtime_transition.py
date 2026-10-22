"""Freeze one actual-owner request, then call the existing src technical stage.

No implicit dispatch, financial replay, retries or gate repair. The four saved
src validations must already exist. Stage logic remains in period_aer.py.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import sys


def validate_unchanged_N_proof(proof, *, reference, stage_ref, previous_stage_ref):
    import ast
    assert proof['status'] == 'passed' and proof['N_entry_function_AST_exact']
    assert proof['candidate_ref'] == stage_ref
    assert proof['baseline_ref']['sha256'] == previous_stage_ref['sha256']
    trees = []
    for ref in (proof['baseline_ref'], proof['candidate_ref']):
        assert reference(ref['path']) == ref
        trees.append({node.name: ast.dump(node, include_attributes=False)
            for node in ast.parse(Path(ref['path']).read_bytes()).body
            if isinstance(node, ast.FunctionDef)})
    required = {'run_n', 'prepare_saved_M_context', 'read_saved_books',
                'prepare_saved_spec', 'preflight_saved_stage', '_require_migration_admission'}
    assert required <= set(proof['unchanged_functions'])
    assert all(trees[0][name] == trees[1][name] for name in required)


def validate_read_reuse_adoption(admission, *, read, reference, runtime, old_runtime, stage_ref):
    """Authenticate the measured three-file change plus its separate compatibility repair."""
    assert admission['schema'] == 'round13_read_reuse_and_account_mirror_technical_admission'
    assert admission['scope'] == 'technical_transition_and_binding_only'
    assert admission['whole_cell_admitted'] is admission['formal_PUBLIC_admitted'] is False
    assert admission['model_ref'] == stage_ref
    changed = ('continuity/delivery.py', 'continuity/models/period_aer.py',
               'continuity/models/period_aer_binder.py', 'continuity/session.py')
    sources = admission['candidate_source_refs']
    assert set(sources) == set(changed)
    for name, ref in sources.items():
        assert reference(ref['path']) == ref and runtime[name] == ref['sha256']
    perf = [read(ref) for ref in admission['saved_PUBLIC_performance_refs']]
    compat = [read(ref) for ref in admission['saved_PUBLIC_compatibility_refs']]
    assert {p['item'] for p in perf} == {p['item'] for p in compat} == {'AER244-01', 'AER244-02'}
    assert len(perf) == len(compat) == 2
    compat_names = set(changed)
    perf_names = compat_names-{'continuity/delivery.py'}
    for proof in perf+compat:
        assert proof['passed'] is proof['all_fields_exact'] is True
        assert proof['formal_PUBLIC_calls'] == proof['new_financial_replays'] == 0
        performance = proof in perf
        assert proof['pair_count'] == (3 if performance else 1)
        if performance:
            assert proof['paired_median_A_over_B'] >= 1.10
        for pair in proof['pairs']:
            assert pair['all_fields_exact'] is True and pair['B_materializations'] <= 3
            assert pair['B_model_ref'] == stage_ref
            a, b = pair['executed_implementation_refs']
            expected = perf_names if performance else compat_names
            assert set(b) == expected
            assert all(b[name] == runtime[name] for name in b)
            assert all(a[name] == old_runtime[name] for name in a)
            assert pair['B_faster'] if performance else pair['B_over_A'] <= 1.10
    historical = read(admission['historical_original_consumer_ref'])
    assert historical['production_business_writes'] == historical['financial_replays'] == 0
    assert historical['actual_runtime'] == runtime
    assert historical['delivery_source_ref'] == sources['continuity/delivery.py']
    consumer = historical['restoration']['current_caller']
    assert consumer['eligible'] and consumer['no_prepared_file_writes']
    assert consumer['automatic_recovery_allowed'] is False and consumer['retained_origin_exists']
    assert consumer['existing_original_logical_root_unchanged']
    assert consumer['all_current_fields_exact']['nodes'] > 0
    gates = read(admission['compatibility_gate_proof_ref'])
    assert gates['automatic_recovery_predicate_unchanged'] is True
    assert gates['existing_original_corruption_not_hidden'] is True
    assert gates['financial_source38_unchanged'] is True
    assert gates['section7_implemented'] is False
    chain = read(admission['current_binding_chain_proof_ref'])
    assert chain['status'] == 'passed_current_technical_binding_chain_only'
    assert chain['final_checkpoint']['Source_version'] == 191
    assert chain['original_comparison_and_delivery_counts_unchanged']
    assert chain['original_logical_reference_corrections_unchanged']
    assert chain['production_Central_writes'] == chain['production_Gate_mutations'] == 0
    technical = read(chain['technical_result_ref'])
    assert technical['current_runtime'] == runtime
    assert technical['financial_replays'] == 0 and technical['changed_mandate_fields'] == []
    assert technical['all_seven_original_tables_exact']
    return admission


def validate_source_preparation_adoption(admission, *, read, reference, runtime, stage_ref):
    """Admit only this technical write chain, never a future financial cell.

    This is the deployment dispatcher's Source189 case. The original src
    technical stage, financial checks, counters and version API stay intact.
    """
    from validate_round13_saved_append import RECEIPT_EXCEPTION_FIELDS
    assert admission['schema'] == 'round13_current_AER_source_preparation_admission'
    assert admission['status'] == 'passed_current_technical_write_chain_not_whole_cell'
    assert admission['scope'] == 'technical_transition_and_source_preparation_only'
    assert admission['whole_cell_admitted'] is False
    assert admission['formal_PUBLIC_admitted'] is False
    model_ref = admission['model_ref']
    assert reference(model_ref['path']) == model_ref
    assert set(admission['saved_proof_refs']) == {'Source_Pure', 'binding', 'append'}
    for name, proof_ref in admission['saved_proof_refs'].items():
        proof = read(proof_ref)
        assert proof['status'] == 'passed' and proof['B_over_A'] <= 1.10
        assert len(proof['records']) == 2
        a, b = (record['wall_seconds'] for record in proof['records'])
        assert a > 0 and b > 0 and proof['B_over_A'] == b/a
        if name == 'append':
            assert proof['model_ref'] == model_ref
            assert proof['all_non_exception_fields_exact'] is True
            assert proof['complete_post_state_exact'] is True
            assert set(proof['allowed_receipt_fields']) == RECEIPT_EXCEPTION_FIELDS
            assert proof['exception_authorization_ref'] == admission['exception_authorization_ref']
        else:
            assert proof['records'][1]['module_ref'] == model_ref
            assert proof['all_fields_including_nonfinancial_exact'] is True
    authority = read(admission['exception_authorization_ref'])
    assert authority['user_answer'] == '好，授权你例外，继续你的目标'
    assert set(authority['allowed_receipt_fields']) == RECEIPT_EXCEPTION_FIELDS
    assert authority['all_other_fields_including_NI_books_financial_and_business_exact'] is True
    chain = read(admission['current_binding_chain_proof_ref'])
    assert chain['status'] == 'passed_current_technical_binding_chain_only'
    assert chain['final_checkpoint']['Source_version'] == 190
    assert chain['original_comparison_and_delivery_counts_unchanged'] is True
    assert chain['original_logical_reference_corrections_unchanged'] is True
    assert chain['production_Central_writes'] == chain['production_Gate_mutations'] == 0
    technical = read(chain['technical_result_ref'])
    assert technical['current_runtime'] == runtime
    assert technical['financial_replays'] == 0 and technical['changed_mandate_fields'] == []
    assert technical['all_seven_original_tables_exact'] is True
    frontier = read(admission['current_frontier_proof_ref'])
    assert frontier['status'] == 'passed_current_AER245_Source_Pure_finite_append_only'
    assert frontier['actual_src_ref'] == model_ref
    assert frontier['original_current_binding_chain_ref'] == admission['current_binding_chain_proof_ref']
    assert frontier['production_writes'] == frontier['financial_calls'] == 0
    readers = read(admission['current_profile_reader_proof_ref'])
    assert readers['status'] == 'passed_current_profiles_and_downstream_readers'
    assert readers['stage_model_ref'] == stage_ref and readers['source_model_ref'] == model_ref
    assert readers['current_runtime'] == runtime and readers['Source_version'] == 190
    assert readers['all_original_gate_keys_baselines_and_counters_exact'] is True
    assert readers['M_N_PUBLIC_and_closure_readers_passed'] is True
    assert readers['production_writes'] == readers['financial_replays'] == readers['formal_PUBLIC_calls'] == 0
    m = read(admission['current_M_prewrite_proof_ref'])
    assert m['status'] == 'passed_current_original_M_financial_prewrite_barrier'
    assert m['runtime_identity'] == runtime and m['Source_version'] == 190
    assert m['original_M_reader_executed'] is True
    assert m['original_checkpoint_and_all_12_role_NI_exact'] is True
    assert m['original_M_financial_stage_executed'] is False
    assert m['production_Gate_and_Central_writes'] == m['financial_calls'] == m['formal_PUBLIC_calls'] == 0
    assert m['binding_result_ref'] == frontier['appended_binding_result_ref']
    assert reference(m['actual_M_entry_ref']['path']) == m['actual_M_entry_ref']
    # The complete current technical/binding write chain above is the operation
    # dispatched here. The real M reader consumes its new preparation through
    # the money barrier. This admits no M, N, PUBLIC or closure: PUBLIC still
    # requires its own complete fixture using the eventual actual M/N inputs.
    return model_ref


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, help='Strict reference to Root dispatch JSON')
    args = parser.parse_args()
    if args.input is None:
        print('DEFAULT STOP: no Source revision, accounts, gate repair or PUBLIC')
        return
    from quant_research import runner
    from quant_research.adapters.central import CentralStore
    from quant_research.adapters.storage import write_json
    from quant_research.continuity.cell_pipeline import reference, run_cells
    from quant_research.continuity.cell_spec import nas_output, pinned
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.central_ledger import MySQLResearchLedger
    from quant_research.continuity.models import period_aer as model
    from quant_research.continuity.stage_context import StageContext

    def read(ref):
        return json.loads(pinned(ref).read_bytes())

    def read_original_nested(ref):
        # Frozen pre-Round13 preparation receipts used two-field references.
        # Verify their original SHA, then use a strict reference for this read;
        # never add fields to or rewrite the historical receipt.
        assert type(ref) is dict and set(ref) in ({'path', 'sha256'}, {'path', 'sha256', 'bytes'})
        actual = reference(ref['path'])
        assert all(actual[key] == value for key, value in ref.items())
        return read(actual)
    authority_ref = json.loads(args.input.read_bytes())
    authority = read(authority_ref)
    assert authority['schema'] == 'Root_Round13_runtime_transition_dispatch_v1'
    assert authority['author'] == '/root' and authority['expected_Source_before'] in (186, 187, 188, 189, 190)
    assert authority['financial_replay_authorized'] is authority['automatic_retry'] is False
    assert authority['Root_same_mandate_technical_revision_authorized'] is True
    source_ref = reference(model.__file__)
    assert __debug__ and sys.flags.dont_write_bytecode and not sys.flags.optimize
    assert Path.cwd().resolve() == Path(model.__file__).resolve().parents[4]
    assert Path(os.environ['PYTHONPATH']).resolve() == Path.cwd()/'src'
    assert os.environ['PYTHONHASHSEED'] == '20261020'
    assert all(os.environ[key] == '1' for key in
        ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'))
    spec = deepcopy(read(authority['original_context_spec_ref']))
    stage = spec['cells'][0]['stages'][0]
    stage.update(module_ref=source_ref)
    stage['function_ref'].update(stage_version=model.STAGE_VERSION)
    preliminary = StageContext(spec, spec['cells'][0], stage)
    guard = preliminary.module('guard')
    guard.configure_inspected_receipt(authority['guard_receipt_ref'])
    guard.no_financial_process()
    financial = read(authority['financial_source_check_ref'])
    assert len(financial['files']) == 38
    for row in financial['files']:
        assert reference(row['path'])['sha256'] == row['baseline_sha256']
    admission = read(authority['migration_admission_ref'])
    assert admission['status'] == 'passed' and admission['model_ref'] == source_ref
    assert admission['all_fields_including_nonfinancial_exact'] is True
    assert admission['all_downstream_prewrite_barriers_passed'] is True
    assert admission['financial_replays'] == admission['formal_PUBLIC_calls'] == 0
    validations = authority['actual_src_validation_refs']
    assert set(validations) == {'AER244-01/N', 'AER244-01/PUBLIC', 'AER244-02/N', 'AER244-02/PUBLIC'}
    for name, ref in validations.items():
        value = read(ref)
        assert value['item'] == name.split('/')[0] and value['arm'] == 'B'
        if (authority['expected_Source_before'] == 190 and name.endswith('/N') and
                value['model_ref'] != source_ref):
            # N was already migrated and used in production. This release
            # changes PUBLIC only. Reuse its real src8 entry/preparation proof
            # only when every N-stage function remains exactly the same AST.
            unchanged = read(authority['unchanged_N_source_proof_ref'])
            validate_unchanged_N_proof(unchanged, reference=reference, stage_ref=source_ref,
                                       previous_stage_ref=value['model_ref'])
        else:
            assert value['model_ref'] == source_ref
        assert value['actual_src_entry_identity'] is True
        assert value['historical_output_identity_override'] is False
        assert value['saved_spec_preparation_exercised'] is True
        assert value['financial_replays'] == value['formal_PUBLIC_calls'] == 0
        assert any(row['branch'] == 'same_owner_prepare_saved_spec' for row in value['signed_branch_events'])
        if name.endswith('/PUBLIC'):
            assert value['status'] == 'passed_complete_saved_PUBLIC_and_isolated_write_barrier'
            assert value['all_downstream_reached_formal_prewrite_barrier'] is True
            assert any(row['branch'] == 'same_owner_src_sign' for row in value['signed_branch_events'])
            closed = read(value['closure_validation']['result_ref'])
            assert closed['status'] == 'passed' and closed['financial_differences'] == []
        else:
            assert value['status'] == 'passed_complete_saved_N_entry'
    assert read(validations['AER244-02/PUBLIC'])['production_SQL_read_only'] is True
    assert read(validations['AER244-02/PUBLIC'])['production_write_methods_delegated'] is False

    utility = preliminary.module('utility')
    ledger = MySQLResearchLedger(utility.LANE, workspace=preliminary.workspace, store=CentralStore())
    status, body, checkpoint = utility.point(ledger)
    assert checkpoint['Source_version'] == authority['expected_Source_before']
    assert not status['state'].get('pending') and not status['state'].get('lease') and not body.get('pending')
    code, runtime, environment = runner.code_identity(), runtime_identity(), environment_identity()
    old_runtime = status['state']['versions'][checkpoint['Source_version']]['runtime']
    delta = sorted(key for key in set(old_runtime) | set(runtime) if old_runtime.get(key) != runtime.get(key))
    transport_ref = None
    cli_proof_ref = None
    correction_refs = authority.get('logical_reference_correction_refs', [])
    correction_proof_ref = authority.get('logical_reference_compatibility_proof_ref')
    correction_only = authority['expected_Source_before'] in (187, 188)
    source_preparation_only = authority['expected_Source_before'] == 189
    read_reuse_only = authority['expected_Source_before'] == 190
    source_preparation_ref = None
    read_reuse_ref = None
    if correction_only:
        from quant_research.continuity import campaign_zero_account_repair as correction_module
        assert delta == ['continuity/campaign_zero_account_repair.py'] and len(correction_refs) == 1
        assert correction_refs[0]['sha256'] == correction_module.AUTHORIZED_PLAN_CORRECTION_SHA
        proof = read(correction_proof_ref)
        assert proof['status'] == 'passed' and proof['all_fields_exact'] is True
        assert proof['timing_passed'] is True and proof['B_over_A'] <= 1.10
        assert proof['candidate_ref'] == reference(correction_module.__file__)
        assert proof['baseline_ref']['sha256'] == old_runtime['continuity/campaign_zero_account_repair.py']
        assert proof['correction_storage_field'] == 'logical_reference_corrections'
        assert proof['provider_binding_repair_consumers_unchanged'] is True
        assert proof['financial_source38_unchanged'] is True
        assert proof['production_state_writes'] == proof['financial_replays'] == proof['formal_PUBLIC_calls'] == 0
        read(correction_refs[0])
    else:
        assert not correction_refs and correction_proof_ref is None
    if 'cli.py' in delta:
        cli_proof_ref = authority['CLI_signature_dispatch_proof_ref']
        cli_proof = read(cli_proof_ref)
        assert cli_proof['status'] == 'passed_Root_read_existing_per_cell_src_signature_dispatch'
        assert cli_proof['baseline_ref']['sha256'] == old_runtime['cli.py']
        assert cli_proof['candidate_ref']['sha256'] == runtime['cli.py']
        pinned(cli_proof['baseline_ref'])
        pinned(cli_proof['candidate_ref'])
        assert cli_proof['only_existing_src_per_cell_signature_dispatch'] is True
        assert cli_proof['guard_scope_or_environment_changed'] is False
        assert cli_proof['batch_signature_or_PUBLIC_added'] is False
        assert cli_proof['financial_or_economic_rule_changed'] is False
    if source_preparation_only:
        assert delta == ['continuity/models/period_aer_source.py'], delta
        source_preparation_ref = authority['source_preparation_admission_ref']
        validate_source_preparation_adoption(read(source_preparation_ref), read=read,
            reference=reference, runtime=runtime, stage_ref=source_ref)
    if read_reuse_only:
        assert delta == ['continuity/delivery.py', 'continuity/models/period_aer.py',
                         'continuity/models/period_aer_binder.py', 'continuity/session.py'], delta
        read_reuse_ref = authority['read_reuse_admission_ref']
        validate_read_reuse_adoption(read(read_reuse_ref), read=read, reference=reference,
            runtime=runtime, old_runtime=old_runtime, stage_ref=source_ref)
    if not correction_only and not source_preparation_only and not read_reuse_only and delta != ['continuity/models/period_aer.py']:
        permitted = ['adapters/central.py', 'continuity/models/period_aer.py',
                     'continuity/session.py']
        if cli_proof_ref is not None:
            permitted.append('cli.py')
        assert delta == sorted(permitted), delta
        transport_ref = authority['read_transport_AB_ref']
        transport = read(transport_ref)
        assert transport['schema'] == 'round13_production_read_transport_AB_v1'
        assert transport['status'] == 'passed' and transport['pair_count_per_case'] == 3
        assert transport['all_returned_path_bytes_SHA_exact'] is True
        assert transport['full_financial_source38_unchanged'] is True
        assert transport['data_or_session_cache_added'] is False
        assert {case['item'] for case in transport['cases']} == {'AER244-01', 'AER244-02'}
        for case in transport['cases']:
            assert case['passed'] is True and case['every_B_faster'] is True
            assert case['paired_median_A_over_B'] >= 1.10 and len(case['pairs']) == 3
        for ref in transport['source_refs']:
            pinned(ref)
        proof = read(transport['source_identity_proof_ref'])
        assert proof['status'] == 'passed' and proof['financial38_unchanged'] is True
        for value in proof['files'].values():
            pinned(value['candidate_ref'])
    old_request = read(authority['old_runtime_request_ref'])
    assert old_request['runtime'] == old_runtime and old_request['mandate'] == ledger.mandate(status['state'])
    preparation = read(authority['preparation_ref'])
    economic = read_original_nested(preparation['identity_ref'])['computation_files']
    assert all(code[key] == sha for key, sha in economic.items())
    output = nas_output(authority['output_root'])
    assert not output.exists()
    output.mkdir()
    def save(name, value):
        path = output/name
        assert not path.exists()
        write_json(path, value)
        return reference(path)
    saved_body = save('before-compact-body.json', body)
    snapshot_ref = save('before-snapshot.json', dict(checkpoint=checkpoint,
        expected_active_Source=checkpoint['Source_version'], compact_body_ref=saved_body,
        old_failure_ref=authority['old_failure_ref']))
    identity_ref = save('identity.json', dict(code_identity=code, runtime_identity=runtime,
                                             environment_identity=environment))
    closeout_ref = save('before-Source-closeout-manifest.json', dict(
        status='passed_frozen_original_failure_clocks_Git_and_QA',
        references=[authority_ref, authority['old_failure_ref'], authority['migration_admission_ref'],
            authority['financial_source_check_ref'], *validations.values(),
            *authority['preserved_before_Source_refs'], *([transport_ref] if transport_ref else []),
            *([cli_proof_ref] if cli_proof_ref else []), *correction_refs,
            *([correction_proof_ref] if correction_proof_ref else []),
            *([source_preparation_ref] if source_preparation_ref else []),
            *([read_reuse_ref] if read_reuse_ref else [])]))
    qa_ref = save('QA.json', dict(status='passed', code_identity=code, runtime_identity=runtime,
        changed_runtime_files=delta, economic_code_identity=economic, all_38_financial_sources_exact=True,
        new_financial_calls=0, before_Source_closeout_manifest_ref=closeout_ref,
        migration_admission_ref=authority['migration_admission_ref'], actual_src_validation_refs=validations,
        production_read_transport_AB_ref=transport_ref,
        CLI_signature_dispatch_proof_ref=cli_proof_ref,
        logical_reference_correction_refs=correction_refs,
        logical_reference_compatibility_proof_ref=correction_proof_ref,
        source_preparation_admission_ref=source_preparation_ref,
        read_reuse_admission_ref=read_reuse_ref,
        timing_policy='Round13 section10; existing evidence sufficient; no additional pairs'))
    request = deepcopy(read(authority['original_request_ref']))
    request.update(actual_owner_PID=os.getpid(), helper_ref=source_ref,
        guard_receipt_ref=authority['guard_receipt_ref'], before_snapshot_ref=snapshot_ref,
        preparation_ref=authority['preparation_ref'],
        old_runtime_request_ref=authority['old_runtime_request_ref'], identity_ref=identity_ref,
        QA_ref=qa_ref, output_root=authority['stage_output_root'], reason=authority['reason'])
    request_ref = save('request.json', request)
    source_before = authority['expected_Source_before']
    spec['cells'][0]['cell_id'] = f'Root_AER_Round13_technical_Source{source_before}_to_{source_before+1}'
    stage.update(request_ref=request_ref, result_path=str(Path(request['output_root'])/'result.json'))
    spec_ref = save('spec.json', spec)
    guard.no_financial_process()
    result = run_cells(spec_ref, output/'pipeline')
    save('result.json', result)
    if correction_only:
        guard.no_financial_process()
        technical_result_ref = reference(Path(request['output_root'])/'result.json')
        link = correction_module.record_authorized_plan_correction(
            ledger, correction_refs[0], technical_result_ref)
        save('reference-correction-registration.json', dict(status='passed_append_only', link=link,
            financial_replays=0, formal_PUBLIC_calls=0, comparisons_or_deliveries_changed=False))
    print(json.dumps(reference(output/'result.json')), flush=True)


if __name__ == '__main__':
    main()
