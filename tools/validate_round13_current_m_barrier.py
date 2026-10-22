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
    assert status_before['state']['active_version'] == 190
    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                    environment_identity=environment_identity())
    profiles = read(q['profile_reader_proof_ref'])['profiles']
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
    bootstrap.update(actual_owner_PID=os.getpid(), helper_ref=q['legacy_m_ref'],
        utility_ref=q['legacy_utility_ref'], guard_receipt_ref=q['guard_receipt_ref'],
        identity_ref=identity_ref, binding_result_ref=q['binding_result_ref'],
        Pure_ref=binding['Pure_ref'], Root_Pure_adoption_ref=binding['Root_Pure_adoption_ref'],
        item=q['item'], output_root=str(root/'working'/'original-M'),
        first_family_closure_ref=None, registered_zero_account_repair_ref=None,
        saved_stage_profile_refs=profiles)
    bootstrap_ref = save(root/'bootstrap.json', bootstrap)
    original_session_loader = session.load_session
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
        raise MoneyBarrierReached()

    tick = time.perf_counter()
    with ExitStack() as stack:
        stack.enter_context(patch.object(central, 'CentralStore', lambda **kwargs: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', ledger_factory))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_session_loader, store)))
        stack.enter_context(patch.object(performance_gate, 'PerformanceGate', isolated_gate))
        stack.enter_context(patch.object(provider_pool, 'PerformanceGate', isolated_gate))
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', IsolatedPool))
        stack.enter_context(patch('importlib.util.spec_from_file_location', fixture_spec_loader))
        stack.enter_context(patch.object(runner, 'run_campaign', side_effect=AssertionError('No money signature supplied')))
        stack.enter_context(patch.object(runner, 'execute_account', side_effect=AssertionError('No accounts in M reader probe')))
        stack.enter_context(patch('builtins.input', money_barrier))
        helper = Path(q['legacy_m_ref']['path']).parent
        stack.enter_context(patch.object(sys, 'path', [str(helper), *sys.path]))
        # Load sibling dependencies only after installing their actual path.
        module = load('_r13_current_unchanged_M_barrier', q['legacy_m_ref']['path'])
        try:
            module.main(bootstrap_ref)
        except MoneyBarrierReached:
            pass
        else:
            raise AssertionError('Original M did not stop at its actual money barrier')
    assert ledger.status() == status_before and store.body == body_before and store.revision == cp['session_revision']
    assert runner.code_identity() == identity['code_identity'] and runtime_identity() == identity['runtime_identity']
    for member in production_gate_refs:
        assert reference(member['path']) == member
    save(root/'result.json', dict(status='passed_current_original_M_financial_prewrite_barrier',
        item=q['item'], Source_version=190, actual_M_entry_ref=q['legacy_m_ref'],
        binding_result_ref=q['binding_result_ref'], context_ref=reference(root/'working'/'original-M'/'actual-context-before-Root-money-signature.json'),
        runtime_identity=runtime_identity(), original_M_reader_executed=True,
        original_checkpoint_and_all_12_role_NI_exact=True,
        production_Gate_and_Central_writes=0, financial_calls=0, formal_PUBLIC_calls=0,
        new_closed_cells=0, new_normal_samples=0, original_M_financial_stage_executed=False,
        wall_seconds=time.perf_counter()-tick))


if __name__ == '__main__':
    main()
