"""The batched admission rejects stale timing, fields, sources and write scope."""
from copy import deepcopy
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
from run_round13_runtime_transition import validate_read_reuse_adoption


def scenario():
    names = ['continuity/delivery.py', 'continuity/models/period_aer.py',
             'continuity/models/period_aer_binder.py', 'continuity/session.py']
    sources = {name: dict(path=name, sha256='new-'+name, bytes=1) for name in names}
    runtime = {name: ref['sha256'] for name, ref in sources.items()}
    old = {name: 'old-'+name for name in names}
    model = sources[names[1]]
    documents = {}
    perf_refs, compat_refs = [], []
    for item in ('AER244-01', 'AER244-02'):
        for performance, collection in ((True, perf_refs), (False, compat_refs)):
            selected = set(names)-({names[0]} if performance else set())
            pair = dict(all_fields_exact=True, B_materializations=3, B_model_ref=model,
                B_faster=True, B_over_A=.6, executed_implementation_refs=[
                    {name: old[name] for name in selected},
                    {name: runtime[name] for name in selected}])
            key = item+str(performance)
            documents[key] = dict(item=item, passed=True, all_fields_exact=True,
                formal_PUBLIC_calls=0, new_financial_replays=0,
                pair_count=3 if performance else 1, paired_median_A_over_B=1.7,
                pairs=[deepcopy(pair) for _ in range(3 if performance else 1)])
            collection.append(key)
    documents.update(
        historical=dict(production_business_writes=0, financial_replays=0,
            actual_runtime=runtime, delivery_source_ref=sources[names[0]],
            restoration=dict(current_caller=dict(eligible=True, no_prepared_file_writes=True,
                automatic_recovery_allowed=False, retained_origin_exists=True,
                existing_original_logical_root_unchanged=True,
                all_current_fields_exact=dict(nodes=8888)))),
        gates=dict(automatic_recovery_predicate_unchanged=True,
            existing_original_corruption_not_hidden=True, financial_source38_unchanged=True,
            section7_implemented=False),
        chain=dict(status='passed_current_technical_binding_chain_only',
            final_checkpoint=dict(Source_version=191),
            original_comparison_and_delivery_counts_unchanged=True,
            original_logical_reference_corrections_unchanged=True,
            production_Central_writes=0, production_Gate_mutations=0, technical_result_ref='technical'),
        technical=dict(current_runtime=runtime, financial_replays=0,
            changed_mandate_fields=[], all_seven_original_tables_exact=True))
    admission = dict(schema='round13_read_reuse_and_account_mirror_technical_admission',
        scope='technical_transition_and_binding_only', whole_cell_admitted=False,
        formal_PUBLIC_admitted=False, model_ref=model, candidate_source_refs=sources,
        saved_PUBLIC_performance_refs=perf_refs, saved_PUBLIC_compatibility_refs=compat_refs,
        historical_original_consumer_ref='historical', compatibility_gate_proof_ref='gates',
        current_binding_chain_proof_ref='chain')
    return admission, documents, runtime, old, model, sources


@pytest.mark.parametrize('failure', (None, 'fields', 'timing', 'current_runtime', 'gate', 'scope', 'source'))
def test_read_reuse_admission(failure):
    admission, docs, runtime, old, model, sources = scenario()
    if failure == 'fields': docs['AER244-01True']['pairs'][0]['all_fields_exact'] = False
    if failure == 'timing': docs['AER244-02False']['pairs'][0]['B_over_A'] = 1.11
    if failure == 'current_runtime': docs['historical']['actual_runtime'] = old
    if failure == 'gate': docs['gates']['automatic_recovery_predicate_unchanged'] = False
    if failure == 'scope': admission['formal_PUBLIC_admitted'] = True
    if failure == 'source': docs['AER244-01True']['pairs'][0]['B_model_ref'] = sources['continuity/session.py']
    def invoke():
        return validate_read_reuse_adoption(admission, read=docs.__getitem__,
            reference=lambda path: sources[path], runtime=runtime,
            old_runtime=old, stage_ref=model)
    if failure is None:
        assert invoke() is admission
    else:
        with pytest.raises(AssertionError): invoke()
