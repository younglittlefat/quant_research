"""Read the first saved-M Base mismatch; stop before any binding or account write."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
import sys
import time
from unittest.mock import patch

from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import read, reference, save
from validate_round13_dispatch_chain import context


def run(input_ref):
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central, performance_gate, storage
    from quant_research.continuity import central_ledger, session, provider_pool, campaign_delivery
    from quant_research.continuity.models import period_aer_source as model

    q = read(input_ref)
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir(parents=True)
    save(root/'input-reference.json', input_ref)
    technical = read(q['technical_result_ref'])
    cp = (read(q['checkpoint_binding_result_ref'])['checkpoint_after']
          if q.get('checkpoint_binding_result_ref') else technical['after_checkpoint'])
    store = NASFixtureStore.resume(Path(q['fixture_root'])/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['context_template_ref'])
    ctx = context(template, model, 'prepare_runtime_binding', input_ref, store, root/'context.json')
    before = ledger.status(), deepcopy(store.body), store.revision
    old = read(q['old_binding_result_ref'])
    pure = read(old['Pure_ref'])
    oracle = next(row for row in pure['rows'] if row['item'] == q['item'])
    expected = {row['role']: row['actual_execution_Base'] for row in oracle['true_Base']}
    original = campaign_delivery.prepare_base
    captured = []
    preparation_timings = []
    original_preparation_finished = []
    class BaseCaptured(Exception):
        pass
    def observe(*a, **k):
        actual, work, aliases = original(*a, **k)
        actual = storage.json_value(actual)
        contract_ref = None
        if q.get('derive_distinct_Base_contract_only', False):
            from quant_research.core.experiment import canonical_hash
            from quant_research.continuity.contracts import runtime_identity
            from quant_research.runner import frame_identity
            actual_ledger, native_adapter, plan, experiment, native = a
            assert len(work) == 3 and not aliases
            prepared = next(iter(work.values()))['prepared']
            assert all(value['prepared'] is prepared for value in work.values())
            binding = plan['delivery_contract']
            provider = binding['base_provider']
            mandate = actual_ledger.mandate(actual_ledger.status()['state'])
            request = dict(lane=plan['lane'],
                window=dict(start=binding['sessions'][0], end=binding['sessions'][-1]),
                execution=mandate['execution'], constraints=mandate['constraints'], mandate=mandate,
                experiment=experiment.to_dict(), data_refs=provider.get('reference_refs', []),
                runtime=runtime_identity(), account_cache=mandate['account_cache'])
            job = dict(schema='provider_pool_job_v1', job_id=q['item']+'_true_Base',
                cell_id=oracle['candidate_id']+':2024:true_Base', model_key='pending',
                lane=plan['lane'], provider=provider, provider_sha256=canonical_hash(provider),
                request=request, selection=None, computation_mode='continuity',
                scenarios=[dict(name=role, cost=value['cost'], delay=value['delay'],
                    withdrawal=value['withdrawal'], expected_identity=actual[role]['identity'])
                    for role, value in work.items()])
            job['financial_contract_sha256'] = canonical_hash(provider_pool._contract(job))
            contract = storage.json_value(provider_pool.derive_execution_contract(
                prepared, job, ['execution_rules']))
            if q.get('compare_with_src_preparation', False):
                original_preparation_finished.append(time.perf_counter())
            previous_binding = read(old['binding_ref'])
            profile = read(previous_binding['profile_ref'])
            core = read(profile['execution_ref'])
            contract_ref = save(root/'actual-distinct-Base-contract.json', dict(
                status='diagnostic_only_not_admitted', execution_contract=contract,
                proposed_job=job, current_core_ref=profile['execution_ref'],
                matching_existing_models=[key for key, value in core['approved_models'].items()
                    if value['execution_contract'] == contract],
                original_native_NI=storage.json_value(native), actual_Base_NI=actual,
                actual_Base_targets=frame_identity(prepared['targets']),
                actual_Base_receipt=frame_identity(prepared['details']['receipt']),
                account_cache_field_is_execution_storage_only=True,
                provider_code_and_original_Base_unchanged=True,
                production_writes=0, financial_calls=0, gate_changes=0))
        diffs = []
        def compare(left, right, path):
            if type(left) is not type(right):
                diffs.append(dict(path=path, expected=left, actual=right))
            elif isinstance(left, dict):
                for key in sorted(set(left)|set(right)):
                    if key not in left or key not in right:
                        diffs.append(dict(path=path+'.'+key, missing=True))
                    else:
                        compare(left[key], right[key], path+'.'+key)
            elif isinstance(left, list):
                if len(left) != len(right):
                    diffs.append(dict(path=path, expected_length=len(left), actual_length=len(right)))
                else:
                    for i, (x,y) in enumerate(zip(left,right)):
                        compare(x,y,path+'['+str(i)+']')
            elif left != right:
                diffs.append(dict(path=path, expected=left, actual=right))
        compare(expected, actual, '$')
        captured.append(save(root/'Base-full-NI-diff.json', dict(status='diagnosed_not_adopted',
            item=q['item'], expected=expected, actual=actual, diffs=diffs,
            new_work_roles=list(work), alias_roles=list(aliases),
            distinct_Base_contract_ref=contract_ref,
            prepared_Base_source=storage.json_value(next(iter(work.values()))['prepared']['adapter'].sources)
                if work else None, production_writes=0, financial_calls=0)))
        raise BaseCaptured()
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    with ExitStack() as stack:
        provider_ref = q['original_aer_provider_ref']
        assert reference(provider_ref['path']) == provider_ref
        stack.enter_context(patch.object(sys, 'path',
            [str(helper), str(Path(provider_ref['path']).parent), *sys.path]))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, performance_gate.PerformanceGate, root/'readonly-pool')))
        stack.enter_context(patch.object(campaign_delivery, 'prepare_base', observe))
        with store.batch_connections():
            a_started = time.perf_counter()
            try:
                arguments = (ledger, before[0], before[1], pure, q['item'], ctx.ref('selector'))
                if q.get('preparation_call_style') == 'src_context':
                    arguments = (ctx, *arguments)
                ctx.function('prepare_current_cell')(*arguments, runtime_bridge_ref=q['runtime_bridge_ref'])
            except BaseCaptured:
                pass
            a_finished = original_preparation_finished[0] if original_preparation_finished else time.perf_counter()
            preparation_timings.append(dict(arm='A', seconds=a_finished-a_started,
                scope='Original prepare_cell through complete original prepare_base; no account execution'))
        if q.get('compare_with_src_preparation', False):
            from benchmark_round13_stages import exact
            assert q.get('derive_distinct_Base_contract_only') is True
            assert q.get('preparation_call_style', 'legacy') == 'legacy'
            original_projection = read(captured[0])
            contract = read(original_projection['distinct_Base_contract_ref'])
            # The original observer remains installed only in A. B must really
            # finish the source entry, including its unbound-account safeguards.
            stack.enter_context(patch.object(campaign_delivery, 'prepare_base', original))
            with store.batch_connections(), storage.Snapshot.reuse_scope():
                b_started = time.perf_counter()
                prepared = ctx.function('m_preparation')(ctx, ledger, before[0], before[1],
                    pure, q['item'], ctx.ref('selector'), runtime_bridge_ref=q['runtime_bridge_ref'],
                    reprepare_unbound_Base=True)
                job, actual_contract = ctx.module('m_preparation').distinct_base_job(prepared, q['item'])
                preparation_timings.append(dict(arm='B', seconds=time.perf_counter()-b_started,
                    scope='Actual src unbound Base preparation and original-contract job derivation'))
            counts = dict(nodes=0, leaves=0)
            exact(contract['original_native_NI'], storage.json_value(prepared['native']), 'native', counts)
            exact(contract['actual_Base_NI'], storage.json_value(prepared['base']), 'Base', counts)
            exact(contract['execution_contract'], storage.json_value(actual_contract), 'execution_contract', counts)
            assert job['model_key'] == 'AER2024_true_Base3_054ad8556b'
            ratio = preparation_timings[1]['seconds']/preparation_timings[0]['seconds']
            save(root/'original-and-src-Base-preparation-AB.json', dict(
                status='passed' if ratio <= 1.10 else 'timing_regression_requires_AB_BA_AB',
                records=preparation_timings, B_over_A=ratio, comparison_counts=counts,
                all_native_and_Base_NI_and_contract_fields_typed_exact=True,
                original_contract_ref=original_projection['distinct_Base_contract_ref'],
                actual_src_job_ref=save(root/'actual-src-Base-job.json', storage.json_value(job)),
                actual_src_ref=ctx.ref('m_preparation'), financial_calls=0, production_writes=0,
                limits='Preparation/NI/contract only. No account replay, financial table comparison, model admission or full M speed claim.'))
    assert len(captured) == 1 and (ledger.status(), store.body, store.revision) == before
    guard.no_financial_process()
    save(root/'result.json', dict(status='passed_readonly_mismatch_diagnosis_only',
        full_diff_ref=captured[0], original_checkpoint_unchanged=True,
        production_writes=0, financial_calls=0, retry_attempts=0))
    print(captured[0], flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    args = p.parse_args()
    run(reference(args.input))
