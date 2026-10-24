"""Prepare real AER245 Source/Pure/finite append in the current NAS fixture.

This continues the accepted current-binding fixture without a new technical
revision. It cannot fund accounts or reach a production Central write API.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from validate_round13_dispatch_chain import context
from validate_round13_aer_preparation import reference, read, save, load
from validate_round13_saved_append import parse_utc_deadline
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)


def compare_reprepared_bases(current, previous, old_runtime, new_runtime, *, counts):
    """Authenticate the existing full-runtime NI rule for unfunded Bases.

    An old Source189 preparation is not a saved account. A new technical
    runtime must be reflected in a full-runtime Base NI, then hashed by the
    original rule. Financial-only aliases remain literally exact. No account
    ID is substituted and no old preparation or book is rewritten.
    """
    from benchmark_round13_stages import exact
    from quant_research.core.experiment import canonical_hash
    assert current.keys() == previous.keys()
    changes = []
    for role in previous:
        old, actual = previous[role], current[role]
        if old == actual:
            exact(actual, old, counts=counts)
            continue
        files = old['identity']['computation_files']
        assert set(old_runtime) <= files.keys()
        assert all(files[key] == sha for key, sha in old_runtime.items())
        assert len(set(files)-set(old_runtime)) == 1, 'Only the original provider accompanies runtime files'
        delta = sorted(key for key in set(old_runtime)|set(new_runtime)
                       if old_runtime.get(key) != new_runtime.get(key))
        assert delta == ['continuity/models/period_aer_source.py'], delta
        assert canonical_hash(old['identity']) == old['account_id']
        expected = deepcopy(old)
        expected['identity']['computation_files'] = {
            **{key:sha for key,sha in files.items() if key not in old_runtime}, **new_runtime}
        expected['account_id'] = canonical_hash(expected['identity'])
        exact(actual, expected, counts=counts)
        changes.append(dict(role=role, old_prepared_unfunded_NI=old['account_id'],
            current_original_rule_NI=actual['account_id'], runtime_delta=delta,
            all_other_identity_fields_exact=True, old_account_reused_under_new_id=False))
    return changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    args = parser.parse_args()
    q = read(json.loads(args.input.read_bytes()))
    assert q['author'] == '/root' and q['mode'] == 'current_AER245_frontier_fixture'
    assert q['financial_calls_authorized'] is q['production_writes_authorized'] is False
    from quant_research.lanes import aer_actual
    from quant_research import runner
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool, provider_binding
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer_source as candidate
    from quant_research.continuity.models import period_aer as saved_model
    from quant_research.core.experiment import canonical_hash
    from benchmark_round13_stages import exact

    root = fixture_output_root(q['fixture_root'])
    out = fixture_output_root(q['output_root'])
    resume = q.get('resume_prepared_frontier', False)
    assert out.is_relative_to(root) and out.exists() is resume
    accepted = read(q['current_binding_chain_proof_ref'])
    assert accepted['status'] in ('passed_current_technical_binding_chain_only',
                                  'passed_private_original_technical_and_binding_tail')
    source_version = q.get('Source_version', 190)
    assert read(accepted['technical_result_ref'])['after_checkpoint']['Source_version'] == source_version
    append_proof = read(q['saved_append_migration_proof_ref'])
    assert append_proof['status'] == 'passed' and append_proof['B_over_A'] <= 1.10
    if append_proof['all_fields_including_nonfinancial_exact'] is not True:
        from validate_round13_saved_append import RECEIPT_EXCEPTION_FIELDS
        assert append_proof['all_non_exception_fields_exact'] is True
        assert append_proof['complete_post_state_exact'] is True
        assert set(append_proof['allowed_receipt_fields']) == RECEIPT_EXCEPTION_FIELDS
        assert append_proof['exception_authorization_ref'] == q['exception_authorization_ref']
        authority = read(q['exception_authorization_ref'])
        assert authority['user_answer'] == '好，授权你例外，继续你的目标'
        assert set(authority['allowed_receipt_fields']) == RECEIPT_EXCEPTION_FIELDS
        assert authority['all_other_fields_including_NI_books_financial_and_business_exact'] is True
    assert append_proof['model_ref'] == reference(candidate.__file__)
    template = read(q['context_template_ref'])
    template['dependencies']['legacy_append'] = dict(module_ref=q['legacy_append_ref'], function='main')
    template['dependencies']['archive'] = dict(module_ref=q['archive_ref'], function='archive')
    template['dependencies']['saved_stage_model'] = dict(module_ref=reference(saved_model.__file__), function='run_n')
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = load('_r13_current_frontier_guard', guard_ref['path'])
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    technical = read(accepted['technical_result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=technical['after_head'], expected_sequence=technical['after_sequence'])
    if not resume:
        out.mkdir()
    old_load = session.load_session
    legacy_path = Path(q['legacy_readonly_ref']['path']).parent

    def invoke(name, function, request):
        deadline = parse_utc_deadline(q['deadline_UTC'])
        assert datetime.now(timezone.utc) < deadline, 'Frozen engineering timebox expired; preserve stage and diagnose'
        request.update(actual_owner_PID=os.getpid())
        suffix = q.get('request_suffix', '')
        leaf = name+('-'+suffix if suffix else '')
        request_ref = save(out/(leaf+'-request.json'), request)
        ctx = context(template, candidate, function, request_ref, store, out/(leaf+'-context.json'))
        tick = time.perf_counter()
        result = ctx.callable()(ctx, read(request_ref))
        save(out/(leaf+'-clock.json'), dict(wall_seconds=time.perf_counter()-tick,
            request_ref=request_ref, actual_src_ref=reference(candidate.__file__),
            production_writes=0, financial_calls=0))
        return result

    with ExitStack() as stack:
        old_path = list(sys.path)
        sys.path.insert(0, str(legacy_path))
        stack.callback(lambda: sys.path.__setitem__(slice(None), old_path))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool',
            readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-readonly-pool', output_namespace=root)))
        stack.enter_context(patch.object(runner, 'execute_account',
            side_effect=AssertionError('frontier fixture is preparation only; no financial accounts')))
        with store.batch_connections():
            identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                            environment_identity=environment_identity())
            identity_ref = reference(out/'actual-current-identity.json') if resume else save(out/'actual-current-identity.json', identity)
            assert read(identity_ref) == identity
            before = ledger.status(), deepcopy(store.body), store.revision
            assert before[0]['state']['active_version'] == source_version
            binding_result_ref = accepted['installed_binding_result_ref']
            assert store.body['provider_execution_ref'] == read(binding_result_ref)['binding_ref']
            readonly = deepcopy(read(q['readonly_template_ref']))
            readonly.update(actual_owner_PID=os.getpid(), Source_version=source_version,
                expected_body_revision=store.revision, identity_ref=identity_ref,
                guard_receipt_ref=q['guard_receipt_ref'], items=q['items'],
                output_root=str(out/'readonly-contract'))
            probe_ref = reference(out/'readonly-contract/result.json') if resume else None
            if resume:
                completed = read(probe_ref)
                original = read(completed['request_ref'])
                assert original['Source_version'] == source_version and original['items'] == q['items']
                assert original['expected_body_revision'] == store.revision
                assert read(original['identity_ref']) == identity
            else:
                readonly_ref = save(out/'readonly-request.json', readonly)
                legacy = load('_r13_current_frontier_original_readonly', q['legacy_readonly_ref']['path'])
                tick = time.perf_counter()
                legacy.main(readonly_ref)
                probe_ref = reference(out/'readonly-contract/result.json')
                save(out/'readonly-clock.json', dict(wall_seconds=time.perf_counter()-tick,
                    financial_calls=0, production_writes=0))
            probe, previous = read(probe_ref), read(q['previous_readonly_probe_ref'])
            previous_identity = read(read(previous['request_ref'])['identity_ref'])
            utility = load('_r13_frontier_original_alias_validator', template['dependencies']['utility']['module_ref']['path'])
            benchmark = ledger.mandate(ledger.status()['state'])['benchmarks'][ledger.mandate(ledger.status()['state'])['target']]
            assert [r['item'] for r in probe['rows']] == [r['item'] for r in previous['rows']]
            counts = dict(nodes=0, leaves=0)
            base_repreparation = []
            for row, old in zip(probe['rows'], previous['rows']):
                for field in ('candidate_id', 'sources', 'sessions', 'native_full_NI',
                              'Base_compute_work_required'):
                    exact(row[field], old[field], counts=counts)
                base_repreparation.extend(dict(item=row['item'], **change) for change in compare_reprepared_bases(
                    row['actual_Base_full_NI'], old['actual_Base_full_NI'],
                    previous_identity['runtime_identity'], runtime_identity(), counts=counts))
                utility.check_base_alias_metadata(row['actual_Base_alias_metadata'], old['actual_Base_alias_metadata'],
                    old_runtime=previous_identity['runtime_identity'], new_runtime=runtime_identity(),
                    provider_sha=canonical_hash(benchmark))
                for value, original in zip(row['directions'], old['directions']):
                    for field in ('targets_identity', 'receipt_identity', 'implementation_check', 'preflight'):
                        exact(value[field], original[field], counts=counts)
            comparison = dict(status='passed',
                old_ref=q['previous_readonly_probe_ref'], new_ref=probe_ref, comparison_counts=counts,
                all_native_NI_and_frames_exact=True, runtime_metadata_changed_only=True,
                unfunded_Base_NI_reprepared_by_original_rule=base_repreparation,
                new_money_or_old_account_relabeling=False)
            comparison_path = out/'previous-actual-NI-and-frame-comparison.json'
            if resume:
                assert read(reference(comparison_path)) == comparison
            else:
                save(comparison_path, comparison)
            old_adoption = read(q['old_inheritance_adoption_ref'])
            qualification_catalog = q.get('source_qualification_catalog_ref', readonly['ordinary_catalog_ref'])
            if qualification_catalog != readonly['ordinary_catalog_ref']:
                alignment = read(q['source_input_preflight_ref'])
                assert alignment['status'] == 'passed_original_producer_input_alignment_only'
                assert alignment['original_catalog_ref'] == readonly['ordinary_catalog_ref']
                assert alignment['auxiliary_catalog_ref'] == qualification_catalog
                assert alignment['original_code_rule'] == '.reindex(columns=codes,fill_value=0.)'
                assert alignment['all_original_values_index_and_dtypes_exact'] is True
                assert alignment['all_added_values_exact_zero'] is True
                assert alignment['real_financial_catalog_unchanged'] is True
                assert alignment['old_files_rewritten'] is False
                assert alignment['financial_calls'] == alignment['source_code_changes'] == alignment['NI_changes_from_alignment'] == 0
            source_request = dict(author='/root', source_only_authorized=True,
                financial_calls_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'], Source_version=source_version,
                readonly_contract_ref=probe_ref, catalog_ref=qualification_catalog,
                original_Source_values_ref=old_adoption['original_Source_values_ref'],
                cohort=readonly['cohort'], output_root=str(out/'source-qualification'))
            retained = q.get('retained_source_qualification_refs')
            if retained is None:
                invoke('source-qualification', 'qualify_sources', source_request)
                qualification_refs = [reference(out/'source-qualification/result.json')]
            else:
                assert retained and readonly['ordinary_catalog_ref'] == q['unchanged_retained_catalog_ref']
                qualification_refs = retained
                for retained_ref in retained:
                    retained_proof = read(retained_ref)
                    assert retained_proof['schema'] == 'Root_original_AER_additional_source_qualification_v1'
                    assert retained_proof['status'] == 'passed'
                save(out/'retained-source-qualification-references.json', dict(
                    refs=retained, catalog_ref=readonly['ordinary_catalog_ref'],
                    source_adoption_checks='Unchanged source_and_pure rechecks every qualification receipt and required instrument',
                    new_source_qualification_claim=False))
            pure_request = dict(schema='Root_original_AER_same_inputs_source_and_Pure_request_v1',
                author='/root', Root_source_inheritance_and_Pure_only_authorized=True,
                funds_authorized=False, PUBLIC_authorized=False, automatic_retry=False,
                identity_ref=identity_ref, readonly_contract_ref=probe_ref,
                original_Source_values_ref=old_adoption['original_Source_values_ref'],
                original_Source_adoption_ref=old_adoption['original_Source_adoption_ref'],
                source_qualification_refs=qualification_refs, Source_version=source_version,
                expected_body_revision=store.revision, output_root=str(out/'Source-Pure'),
                window=readonly['window'], ordinary_catalog_ref=readonly['ordinary_catalog_ref'],
                guard_receipt_ref=q['guard_receipt_ref'],
                execution_models={row['item']: ('original_9_native_with_3_Base_aliases'
                    if not row['Base_compute_work_required'] else 'original_9_native_plus_3_distinct_Base') for row in probe['rows']},
                Root_literal_source_judgment=q['Root_literal_source_judgment'])
            invoke('Source-Pure', 'source_and_pure', pure_request)
            pure_ref = reference(out/'Source-Pure/result.json')
            assert (ledger.status(), store.body, store.revision) == before
            append_request = dict(schema='Root_original_AER_append_prepared_cells_v1',
                author='/root', append_preparation_only_authorized=True, funds_authorized=False,
                PUBLIC_authorized=False, automatic_retry=False, guard_receipt_ref=q['guard_receipt_ref'],
                identity_ref=identity_ref, Pure_ref=pure_ref, Source_version=source_version,
                selector_ref=template['dependencies']['selector']['module_ref'],
                expected_body_revision=store.revision, previous_binding_result_ref=binding_result_ref,
                completed_M_ref=q['completed_Base_M_ref'], items=q['append_items'],
                output_root=str(out/'append'), Root_literal_judgment=q['Root_literal_append_judgment'])
            invoke('append', 'append_cells', append_request)
            appended_ref = reference(out/'append/result.json')
            provider_binding.require_binding(store.body, ledger.mandate(ledger.status()['state']), Path.cwd(), dispatch=True)
            guard.no_financial_process()
            final = dict(status='passed_current_AER245_Source_Pure_finite_append_only',
                original_current_binding_chain_ref=q['current_binding_chain_proof_ref'],
                same_original_NI_probe_ref=probe_ref, source_qualification_refs=qualification_refs,
                Pure_ref=pure_ref, appended_binding_result_ref=appended_ref,
                finite_items=q['append_items'], deferred_distinct_Base_items=[
                    row['item'] for row in probe['rows'] if row['Base_compute_work_required']],
                actual_src_ref=reference(candidate.__file__), production_writes=0,
                financial_calls=0, formal_PUBLIC_calls=0, new_closed_cells=0, new_normal_samples=0,
                original_N_PUBLIC_entry_changed=False, M_N_review_PUBLIC_case_chain_exercised=False)
            save(out/'result.json', final)
            print(json.dumps(final), flush=True)


if __name__ == '__main__':
    main()
