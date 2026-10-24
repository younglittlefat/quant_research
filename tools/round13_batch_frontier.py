"""Resume the private actual cohort through binding and the M write barrier."""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import time
from types import SimpleNamespace
from unittest.mock import patch

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.cell_pipeline import reference
from quant_research.continuity.cell_spec import pinned
from quant_research.continuity.stage_context import StageContext
from quant_research.continuity.batch_policy import authorized_batch
from quant_research.continuity.process_guard import wait_for_original_guard
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import load


def read(ref):
    return read_json(pinned(ref))


def main(path):
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import session, central_ledger, provider_pool
    from quant_research.continuity.models import period_aer_batch
    from quant_research.core.experiment import canonical_hash
    q = read_json(path)
    root = fixture_output_root(q['fixture_root'])
    output = fixture_output_root(q['output_root'])
    assert output.is_relative_to(root) and not output.exists()
    output.mkdir(parents=True)
    (output/'executed-frontier-driver.py').write_bytes(Path(__file__).read_bytes())
    qualified = read(q['preparation_AB_ref'])
    assert qualified['status'] == 'passed' and qualified['all_fields_exact'] is True
    assert qualified['actual_entry_B_ref'] == reference(period_aer_batch.__file__)
    contract_ref = q.get('contract_ref', qualified['source_results'][1])
    technical = read(read_json(root/'technical-complete.json')['result_ref'])
    assert technical['current_runtime'] == __import__('quant_research.continuity.contracts', fromlist=['runtime_identity']).runtime_identity()
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(root/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    template = read(q['technical_context_template_ref'])
    guard_ref = template['dependencies']['guard']['module_ref']
    guard = load('_batch_frontier_original_guard', guard_ref['path'])
    assert reference(guard.__file__) == guard_ref
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    wait_for_original_guard(guard, output/'external-guard-STOPs')
    old_load = session.load_session
    old_module = StageContext.module
    old_pool = provider_pool.ProviderPool
    reader = readonly_pool_factory(provider_pool, PerformanceGate, root/'binding-reader', output_namespace=root)
    def guarded_module(context, name):
        module = old_module(context, name)
        if name == 'guard':
            return SimpleNamespace(configure_inspected_receipt=module.configure_inspected_receipt,
                no_financial_process=lambda:wait_for_original_guard(module, output/'external-guard-STOPs'),
                UnexpectedPythonProcessError=module.UnexpectedPythonProcessError)
        return module
    def choose_pool(profile_ref, workspace, **kwargs):
        if Path(profile_ref['path']).resolve().is_relative_to(root):
            return old_pool(profile_ref, workspace, **kwargs)
        return reader(profile_ref, workspace, **kwargs)
    def context(function, request):
        request_ref = output/(function+'-request.json')
        write_json(request_ref, request)
        config = deepcopy(template)
        config['purpose'] = 'engineering_fixture'
        config['parameters'].update(fixture_root=str(root),
            account_cache=ledger.mandate(ledger.status()['state'])['account_cache'],
            numeric_function_bounds=[20,114], account_tables=q['account_tables'])
        config['dependencies']['selector'] = dict(module_ref=q['selector_ref'], function='prepare')
        config['dependencies']['numeric'] = dict(module_ref=q['numeric_ref'], function='numeric')
        stage = config['cells'][0]['stages'][0]
        stage.update(module_ref=reference(period_aer_batch.__file__), request_ref=reference(request_ref),
            function_ref=dict(module=period_aer_batch.__name__, function=function,
                              stage_version=period_aer_batch.STAGE_VERSION))
        write_json(output/(function+'-spec.json'), config)
        return StageContext(config, config['cells'][0], stage)
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a,**k:store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a,**k:ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(old_load, store)))
        stack.enter_context(patch.object(StageContext, 'module', guarded_module))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', choose_pool))
        stack.enter_context(authorized_batch(q['policy_ref'], output/'flow',
            defer_M_deliveries=True, lane='adaptive_etf_rotation'))
        body, _, _ = session.load_session(ledger, materialize_accounts=False)
        binding = read(body['provider_execution_ref'])
        profile = read(binding['profile_ref'])
        if not q.get('resume_prepared_ref'):
            copied = []
            for group in [*profile['groups'].values(), binding['closure_group']]:
                key = canonical_hash([group['lane'],group['comparable_key']])
                source, target = Path(profile['gate_root'])/key, root/'binding-reader/gates'/key
                assert not (source/'dispatch.lock').exists()
                target.mkdir(parents=True, exist_ok=False)
                for member in ('state.json','events.jsonl','completed.jsonl'):
                    original_ref = reference(source/member)
                    shutil.copyfile(source/member, target/member)
                    assert reference(target/member)['sha256'] == original_ref['sha256']
                    copied.append(original_ref)
            write_json(output/'original-gate-prefixes.json', copied)
        prep_q = dict(author='/root', financial_calls_authorized=False, policy_ref=q['policy_ref'],
            Root_source_and_NI_checks_reviewed=True, Root_source_judgment=q['Root_source_judgment'],
            contract_ref=contract_ref, identity_ref=reference(root/'batch-current-identity.json'),
            guard_receipt_ref=q['guard_receipt_ref'], financial_source_check_ref=q['financial_source_check_ref'],
            output_root=str(output/'preparation'), gate_root=str(root/'binding-reader/gates'),
            worker_output_root=str(output/'workers'), delivery_output_root=str(output/'delivery'),
            fixture_account_cache=str(output/'account-cache'))
        if q.get('selection_migration_ref'):
            prep_q['selection_migration_ref'] = q['selection_migration_ref']
        prep_ctx = None
        if q.get('resume_prepared_ref'):
            prepared = read(q['resume_prepared_ref'])
            expected_binding = prepared['binding_ref'] if q.get('resume_installed_ref') else prepared['previous_binding_ref']
            assert prepared['status'] == 'passed' and expected_binding == body['provider_execution_ref']
            assert prepared['runtime'] == technical['current_runtime']
            preparation_ref = q['resume_prepared_ref']
        else:
            prep_ctx = context('prepare_pool', prep_q)
            prepared = prep_ctx.callable()(prep_ctx, prep_q)
            preparation_ref = reference(output/'preparation/result.json')
        before = ledger.status()
        options = {}
        if prepared['binding_mode'] == 'cohort_transition' and not q.get('resume_installed_ref'):
            original_proof_ref = reference(Path(preparation_ref['path']).with_name('cohort-transition.json'))
            proof = read(original_proof_ref)
            # Root's new input is derived from the authenticated frozen full
            # view, as required by the unchanged original consumer. Preserve
            # the producer's compact-view request and every original field.
            frozen_ref = technical['after_body_ref']
            frozen = read(frozen_ref)
            assert canonical_hash(frozen) == store.revision and frozen == store.body
            assert proof['comparisons_sha256'] == canonical_hash(frozen['comparisons'])
            with session.readonly_session_reads():
                complete = session.materialize_session_body(frozen, Path.cwd())
            proof.update(comparisons_sha256=canonical_hash(complete['comparisons']),
                original_compact_view_request_ref=original_proof_ref,
                frozen_before_binding_body_ref=frozen_ref,
                Root_input_judgment='Use the actual complete account view required by the original validator; no historical field/reference or validation rule changed.')
            write_json(output/'Root-complete-view-cohort-request.json', proof)
            options['provider_execution_cohort_ref'] = reference(output/'Root-complete-view-cohort-request.json')
        if q.get('resume_installed_ref'):
            installed = read(q['resume_installed_ref'])
            assert installed['status'] == 'passed' and installed['binding_ref'] == prepared['binding_ref']
            assert installed['session_revision'] == store.revision
        else:
            session.prepare_session(ledger, run_id=store.body['run_id'], resume=True,
                provider_execution_ref=prepared['binding_ref'], **options)
        assert ledger.status() == before
        write_json(output/'cohort-installed.json', dict(status='passed', binding_ref=prepared['binding_ref'],
            session_revision=store.revision, research_ledger_writes=0, fixture_session_writes=1))
        money_ref = output/'fixture-only-Root-batch-financial-authority.json'
        write_json(money_ref, dict(author='/root', policy_ref=q['policy_ref'],
            preparation_ref=preparation_ref, financial_calls_authorized=True,
            production_funds_authorized=False, prewrite_only=True, scientific_promotion=False))
        first_job_ref = next(iter(prepared['cells'][0]['pool_inventory']['jobs'].values()))
        cache = read(first_job_ref)['request']['account_cache']
        compute_q = dict(author='/root', policy_ref=q['policy_ref'],
            preparation_ref=preparation_ref,
            Root_batch_financial_authority_ref=reference(money_ref), guard_receipt_ref=q['guard_receipt_ref'],
            prewrite_only=True, output_root=str(output/'M-prewrite'),
            fixture_account_cache=cache)
        ctx = context('compute_batch', compute_q)
        if prep_ctx is not None:
            ctx._prepared_batch = prep_ctx._prepared_batch
        barrier = ctx.callable()(ctx, compute_q)
        assert len(barrier['records']) == len(prepared['cells']) and not barrier['failures']
        assert all(row['financial_calls'] == 0 for row in barrier['records'])
        result = dict(status='passed_actual_cohort_binding_and_M_prewrite',
            Source=cp['Source_version'], cohort=prepared['cohort'], cases=len(prepared['cells']),
            preparation_ref=preparation_ref,
            barrier_ref=reference(output/'M-prewrite/result.json'), production_writes=0, financial_calls=0,
            saved_N_PUBLIC_chain_passed=False, production_admitted=False)
        write_json(output/'result.json', result)
        print(json.dumps(result), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    main(parser.parse_args().input)
