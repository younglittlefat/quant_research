"""Final deployment must authenticate every prerequisite, not a summary flag."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from run_round13_runtime_transition import validate_source_preparation_adoption
from validate_round13_saved_append import RECEIPT_EXCEPTION_FIELDS


def scenario():
    model = dict(path='actual-source-model', sha256='a'*64, bytes=123)
    stage = dict(path='unchanged-stage-model', sha256='b'*64, bytes=456)
    runtime = dict(original_financial='same', source_model='a'*64)
    common = dict(status='passed', B_over_A=1., records=[
        dict(wall_seconds=1.), dict(wall_seconds=1., module_ref=model)],
        all_fields_including_nonfinancial_exact=True)
    documents = {
        'pure':deepcopy(common), 'binding':deepcopy(common),
        'append':dict(deepcopy(common), model_ref=model, all_non_exception_fields_exact=True,
            complete_post_state_exact=True, allowed_receipt_fields=sorted(RECEIPT_EXCEPTION_FIELDS),
            exception_authorization_ref='authorization'),
        'authorization':dict(user_answer='好，授权你例外，继续你的目标',
            allowed_receipt_fields=sorted(RECEIPT_EXCEPTION_FIELDS),
            all_other_fields_including_NI_books_financial_and_business_exact=True),
        'technical':dict(current_runtime=runtime, financial_replays=0,
            changed_mandate_fields=[], all_seven_original_tables_exact=True),
        'chain':dict(status='passed_current_technical_binding_chain_only',
            final_checkpoint=dict(Source_version=190),
            original_comparison_and_delivery_counts_unchanged=True,
            original_logical_reference_corrections_unchanged=True,
            production_Central_writes=0, production_Gate_mutations=0,
            technical_result_ref='technical'),
        'frontier':dict(status='passed_current_AER245_Source_Pure_finite_append_only',
            actual_src_ref=model, original_current_binding_chain_ref='chain',
            appended_binding_result_ref='appended',
            production_writes=0, financial_calls=0),
        'm':dict(status='passed_current_original_M_financial_prewrite_barrier',
            runtime_identity=runtime, Source_version=190, original_M_reader_executed=True,
            original_checkpoint_and_all_12_role_NI_exact=True,
            original_M_financial_stage_executed=False, production_Gate_and_Central_writes=0,
            financial_calls=0, formal_PUBLIC_calls=0, binding_result_ref='appended',
            actual_M_entry_ref=model),
        'readers':dict(status='passed_current_profiles_and_downstream_readers',
            stage_model_ref=stage, source_model_ref=model, current_runtime=runtime,
            Source_version=190, all_original_gate_keys_baselines_and_counters_exact=True,
            M_N_PUBLIC_and_closure_readers_passed=True,
            full_current_M_N_PUBLIC_case_executed=False, production_writes=0,
            financial_replays=0, formal_PUBLIC_calls=0)}
    admission = dict(schema='round13_current_AER_source_preparation_admission',
        status='passed_current_technical_write_chain_not_whole_cell', model_ref=model,
        scope='technical_transition_and_source_preparation_only',
        whole_cell_admitted=False, formal_PUBLIC_admitted=False,
        saved_proof_refs=dict(Source_Pure='pure', binding='binding', append='append'),
        exception_authorization_ref='authorization', current_binding_chain_proof_ref='chain',
        current_frontier_proof_ref='frontier', current_profile_reader_proof_ref='readers',
        current_M_prewrite_proof_ref='m')
    return admission, documents, model, stage, runtime


def validate(admission, documents, model, stage, runtime):
    return validate_source_preparation_adoption(admission, read=documents.__getitem__,
        reference=lambda path: model if path == model['path'] else None,
        runtime=runtime, stage_ref=stage)


def test_complete_technical_chain_does_not_admit_future_financial_or_PUBLIC_calls():
    admission, documents, model, stage, runtime = scenario()
    assert validate(admission, documents, model, stage, runtime) == model


@pytest.mark.parametrize('failure', ('business_exact', 'scope', 'stale_runtime',
                                    'missing_reader', 'preflights_only', 'wrong_M_binding',
                                    'overbroad_scope',
                                    'production_write', 'faked_timing'))
def test_deployment_rejects_incomplete_or_changed_evidence(failure):
    admission, documents, model, stage, runtime = scenario()
    if failure == 'business_exact':
        documents['pure']['all_fields_including_nonfinancial_exact'] = False
    elif failure == 'scope':
        documents['append']['allowed_receipt_fields'].append('NI')
    elif failure == 'stale_runtime':
        documents['technical']['current_runtime'] = dict(original_financial='same', source_model='old')
    elif failure == 'missing_reader':
        documents['readers']['M_N_PUBLIC_and_closure_readers_passed'] = False
    elif failure == 'preflights_only':
        documents['m']['original_M_reader_executed'] = False
    elif failure == 'wrong_M_binding':
        documents['m']['binding_result_ref'] = 'another'
    elif failure == 'overbroad_scope':
        admission['formal_PUBLIC_admitted'] = True
    elif failure == 'production_write':
        documents['chain']['production_Central_writes'] = 1
    else:
        documents['binding']['records'][1]['wall_seconds'] = 2.
    with pytest.raises(AssertionError):
        validate(admission, documents, model, stage, runtime)
