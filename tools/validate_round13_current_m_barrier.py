"""Exercise the unchanged original M reader up to its actual money barrier.

No money signature is supplied. All writer capabilities, including Gate
registration and the original utility's output root, are NAS fixture roots.
Frozen requests, source files, mandates and account cache references stay intact.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import time
from unittest.mock import patch

from validate_round13_aer_preparation import reference, read, save, load
from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader)


class MoneyBarrierReached(Exception):
    pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    q = read(json.loads(parser.parse_args().input.read_bytes()))
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    from quant_research import runner
    from quant_research.adapters import central, performance_gate
    from quant_research.continuity import central_ledger, session, provider_pool
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    original_gate_type, original_pool_type = performance_gate.PerformanceGate, provider_pool.ProviderPool
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir()
    fixture = fixture_output_root(q['fixture_root'])
    store = NASFixtureStore.resume(fixture/'central')
    binding = read(q['binding_result_ref'])
    cp = binding['checkpoint_after']
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    assert store.revision == cp['session_revision'] and store.body['provider_execution_ref'] == binding['binding_ref']
    status_before, body_before = ledger.status(), deepcopy(store.body)
    source_version = q.get('Source_version', 190)
    assert status_before['state']['active_version'] == source_version
    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                    environment_identity=environment_identity())
    profiles = (q['saved_stage_profile_refs'] if q.get('saved_stage_profile_refs')
                else read(q['profile_reader_proof_ref'])['profiles'])
    assert set(profiles) == {'saved_numeric', 'saved_economic_PUBLIC'}
    production_gate_refs, gate_map = [], {}
    for profile_ref in profiles.values():
        profile = read(profile_ref)
        original = original_gate_type(profile['gate_root'], require_nas=True)
        old_folder = original._folder(profile['lane'], profile['comparable_key'])
        target_root = root/'saved-stage-gates'
        copied = original_gate_type(target_root, require_nas=True)
        new_folder = copied._folder(profile['lane'], profile['comparable_key'])
        new_folder.mkdir(parents=True, exist_ok=False)
        for name in ('state.json', 'events.jsonl', 'completed.jsonl'):
            production_gate_refs.append(reference(old_folder/name))
            (new_folder/name).write_bytes((old_folder/name).read_bytes())
            assert reference(new_folder/name)['sha256'] == production_gate_refs[-1]['sha256']
        gate_map[str(Path(profile['gate_root']).resolve())] = target_root

    def isolated_gate(path, **kwargs):
        requested = Path(path).resolve()
        target = gate_map.get(str(requested), requested)
        fixture_output_root(target)
        return original_gate_type(target, **kwargs)

    class IsolatedPool(original_pool_type):
        def __init__(self, profile_ref, workspace, **kwargs):
            envelope = read(profile_ref)
            fixture_output_root(envelope['gate_root'])
            fixture_output_root(envelope['output_root'])
            super().__init__(profile_ref, workspace, **kwargs)

    bootstrap = deepcopy(read(q['bootstrap_template_ref']))
    identity_ref = save(root/'actual-identity.json', identity)
    actual_entry_ref = (read(q['src_prepared_spec_ref'])['cells'][0]['stages'][0]['module_ref']
                        if q.get('src_prepared_spec_ref') else q['legacy_m_ref'])
    bootstrap.update(actual_owner_PID=os.getpid(), helper_ref=actual_entry_ref,
        utility_ref=q['legacy_utility_ref'], guard_receipt_ref=q['guard_receipt_ref'],
        identity_ref=identity_ref, binding_result_ref=q['binding_result_ref'],
        Pure_ref=binding['Pure_ref'], Root_Pure_adoption_ref=binding['Root_Pure_adoption_ref'],
        item=q['item'], output_root=str(root/'working'/'original-M'),
        first_family_closure_ref=None, registered_zero_account_repair_ref=None,
        saved_stage_profile_refs=profiles)
    bootstrap_ref = save(root/'bootstrap.json', bootstrap)
    original_session_loader = session.load_session
    original_input = __import__('builtins').input
    signature_probe = q.get('Root_fixture_signature_prewrite_probe', False)
    callback_reached = []
    original_spec_loader = __import__('importlib.util', fromlist=['spec_from_file_location']).spec_from_file_location
    module = None

    def fixture_spec_loader(name, location, *args, **kwargs):
        description = original_spec_loader(name, location, *args, **kwargs)
        if Path(location).resolve() != Path(q['legacy_utility_ref']['path']).resolve():
            return description
        assert reference(location) == q['legacy_utility_ref']
        real_loader = description.loader

        class UtilityLoader:
            def create_module(self, spec):
                return real_loader.create_module(spec)
            def exec_module(self, utility):
                real_loader.exec_module(utility)
                utility.W = root/'working'
                utility.W.mkdir(exist_ok=True)
        description.loader = UtilityLoader()
        return description

    def ledger_factory(lane, **kwargs):
        assert lane == store.body['lane']
        assert kwargs.get('store', store) is store
        return ledger

    def money_barrier(prompt=''):
        context_ref = reference(root/'working'/'original-M'/'actual-context-before-Root-money-signature.json')
        current = read(context_ref)
        assert current['actual_owner_PID'] == os.getpid() and current['checkpoint'] == cp
        assert current['bootstrap_ref'] == bootstrap_ref and current['binding_ref'] == binding['binding_ref']
        assert current['item'] == q['item']
        selected = next(row for row in binding['cells'] if row['item'] == q['item'])
        assert current['comparison_id'] == selected['comparison_id']
        assert current['full_expected_NI'] == {**selected['native'], **selected['true_Base']}
        assert current['financial_calls'] == current['N_calls'] == current['PUBLIC_calls'] == 0
        if not signature_probe:
            raise MoneyBarrierReached()
        print(json.dumps(dict(STOP_FOR_Root_actual_src_M_signature=True,
            context_ref=context_ref, actual_entry_ref=actual_entry_ref,
            actual_owner_PID=os.getpid(), actual_account_calls=0)), flush=True)
        return original_input(prompt)

    def funds_barrier(*args, **kwargs):
        assert signature_probe and not callback_reached
        assert args[0].initial_cash == 50000 and len(args[0].account_tables) == 7
        assert Path(args[1]) == root/'working/original-M/campaign'
        callback_reached.append(True)
        save(root/'actual-funds-barrier.json', dict(
            status='passed_original_src_signature_before_campaign_body',
            actual_src_entry_ref=actual_entry_ref, actual_owner_PID=os.getpid(),
            original_signature_branch_completed=True, campaign_body_calls=0,
            account_calls=0, production_writes=0, automatic_retry=False))
        raise MoneyBarrierReached()

    tick = time.perf_counter()
    with ExitStack() as stack:
        from benchmark_round13_stages import bind_fixture_catalog_operation
        bind_fixture_catalog_operation(stack, session, store)
        stack.enter_context(patch.object(central, 'CentralStore', lambda **kwargs: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', ledger_factory))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_session_loader, store)))
        stack.enter_context(patch.object(performance_gate, 'PerformanceGate', isolated_gate))
        stack.enter_context(patch.object(provider_pool, 'PerformanceGate', isolated_gate))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', IsolatedPool))
        stack.enter_context(patch('importlib.util.spec_from_file_location', fixture_spec_loader))
        stack.enter_context(patch.object(runner, 'run_campaign', side_effect=(
            funds_barrier if signature_probe else AssertionError('No money signature supplied'))))
        stack.enter_context(patch.object(runner, 'execute_account', side_effect=AssertionError('No accounts in M reader probe')))
        stack.enter_context(patch('builtins.input', money_barrier))
        helper = Path(q['legacy_m_ref']['path']).parent
        provider_paths = []
        if q.get('src_prepared_spec_ref'):
            provider_ref = read(q['src_prepared_spec_ref'])['dependencies']['original_aer_provider']['module_ref']
            assert reference(provider_ref['path']) == provider_ref
            provider_paths.append(str(Path(provider_ref['path']).parent))
        stack.enter_context(patch.object(sys, 'path', [str(helper), *provider_paths, *sys.path]))
        # Load sibling dependencies only after installing their actual path.
        if q.get('src_prepared_spec_ref'):
            from quant_research.continuity.models import period_aer as module
            from validate_round13_dispatch_chain import context
            template = read(q['src_prepared_spec_ref'])
            assert not template['parameters'].get('saved_output_identity_refs')
            assert not template['parameters'].get('saved_output_identity_ref')
            ctx = context(template, module, 'run_m', bootstrap_ref, store, root/'actual-src-context.json')
            ctx.module('utility').W = root/'working'
        else:
            module = load('_r13_current_unchanged_M_barrier', q['legacy_m_ref']['path'])
        try:
            if q.get('src_prepared_spec_ref'):
                ctx.callable()(ctx, read(bootstrap_ref))
            else:
                module.main(bootstrap_ref)
        except MoneyBarrierReached:
            pass
        else:
            raise AssertionError('Original M did not stop at its actual money barrier')
    assert ledger.status() == status_before and store.body == body_before and store.revision == cp['session_revision']
    assert runner.code_identity() == identity['code_identity'] and runtime_identity() == identity['runtime_identity']
    for member in production_gate_refs:
        assert reference(member['path']) == member
    assert bool(callback_reached) is signature_probe
    save(root/'result.json', dict(status='passed_current_original_M_financial_prewrite_barrier',
        item=q['item'], Source_version=source_version, actual_M_entry_ref=actual_entry_ref,
        actual_src_entry=bool(q.get('src_prepared_spec_ref')),
        original_src_signature_branch_completed=bool(callback_reached),
        M_dispatch_callback_attempts=int(bool(callback_reached)), campaign_body_calls=0,
        binding_result_ref=q['binding_result_ref'], context_ref=reference(root/'working'/'original-M'/'actual-context-before-Root-money-signature.json'),
        runtime_identity=runtime_identity(), original_M_reader_executed=True,
        original_checkpoint_and_all_12_role_NI_exact=True,
        production_Gate_and_Central_writes=0, financial_calls=0, formal_PUBLIC_calls=0,
        new_closed_cells=0, new_normal_samples=0, original_M_financial_stage_executed=False,
        wall_seconds=time.perf_counter()-tick))


if __name__ == '__main__':
    main()
