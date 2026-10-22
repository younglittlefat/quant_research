"""Read unchanged M/N/PUBLIC/closure consumers against current fixture inputs.

All Gate writer capabilities point to copied NAS test state. Production Gate
paths occur only as frozen input provenance, never as a writer's root.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import os
from pathlib import Path
from unittest.mock import patch

from validate_round13_aer_preparation import reference, read, save
from validate_round13_dispatch_chain import context
from round13_fixture_storage import fixture_output_root, NASFixtureStore


def original_profile_consumer(module_ref):
    """Compile the original self-contained reader, without unrelated M imports.

    Its AST is used unchanged. M's top-level imports otherwise load financial
    preparation dependencies that this read-only consumer does not call.
    """
    assert reference(module_ref['path']) == module_ref
    path = Path(module_ref['path'])
    tree = ast.parse(path.read_bytes(), filename=str(path))
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef)
             and node.name == 'check_saved_stage_gates']
    assert len(nodes) == 1 and not nodes[0].decorator_list
    namespace = {'Path': Path}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace['check_saved_stage_gates']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    q = read(json.loads(parser.parse_args().input.read_bytes()))
    assert q['author'] == '/root' and q['financial_calls_authorized'] is False
    from quant_research import runner
    from quant_research.adapters import performance_gate
    from quant_research.continuity.contracts import runtime_identity, environment_identity
    from quant_research.continuity.models import period_aer as stages, period_aer_source as source
    from quant_research.continuity.stage_context import StageContext

    chain, frontier = read(q['binding_proof_ref']), read(q['frontier_proof_ref'])
    assert chain['status'] == 'passed_current_technical_binding_chain_only'
    assert frontier['status'] == 'passed_current_AER245_Source_Pure_finite_append_only'
    assert frontier['actual_src_ref'] == reference(source.__file__)
    m_profile_consumer = original_profile_consumer(q['legacy_m_ref'])
    technical = read(chain['technical_result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    root = fixture_output_root(q['output_root'])
    assert not root.exists()
    root.mkdir()
    store = NASFixtureStore.resume(Path(q['fixture_root'])/'central')
    template = read(q['preparation_context_ref'])
    template['dependencies']['saved_stage_model'] = dict(module_ref=reference(stages.__file__), function='run_n')
    request = dict(author='/root', actual_owner_PID=os.getpid(), financial_calls_authorized=False,
        automatic_retry=False, guard_receipt_ref=q['guard_receipt_ref'],
        technical_result_ref=chain['technical_result_ref'], old_profile_refs=q['old_profile_refs'],
        output_root=str(root/'profiles'))
    request_ref = save(root/'profiles-request.json', request)
    ctx = context(template, source, 'current_saved_stage_profiles', request_ref, store, root/'profiles-context.json')
    guard = ctx.module('guard')
    guard.configure_inspected_receipt(q['guard_receipt_ref'])
    guard.no_financial_process()
    prepared = ctx.callable()(ctx, read(request_ref))
    assert prepared['original_acceptances_and_gate_fields_exact'] is True
    refs = prepared['profile_refs']
    original_gate_type = performance_gate.PerformanceGate
    isolated_gate = original_gate_type(root/'stage-gates', require_nas=True)
    original_members = []
    logical_roots = set()
    for stage, profile_ref in refs.items():
        profile = read(profile_ref)
        logical_roots.add(str(Path(profile['gate_root']).resolve()))
        original = original_gate_type(profile['gate_root'], require_nas=True)
        old_folder = original._folder(profile['lane'], profile['comparable_key'])
        registered = original._load(old_folder)['state']
        assert all(profile[key] == registered[key] for key in
                   ('entry_version', 'stage', 'max_inflight', 'acceptance_ref')), (
                       'Input must use the current immutable registered profile', stage)
        new_folder = isolated_gate._folder(profile['lane'], profile['comparable_key'])
        new_folder.mkdir(parents=True, exist_ok=False)
        for name in ('state.json', 'events.jsonl', 'completed.jsonl'):
            before = reference(old_folder/name)
            (new_folder/name).write_bytes((old_folder/name).read_bytes())
            assert reference(new_folder/name)['sha256'] == before['sha256']
            original_members.append(before)
        assert profile['Source_version'] == 190 and profile['runtime_identity'] == runtime_identity()
        if 'code_identity' in profile:
            assert profile['code_identity'] == runner.code_identity()

    class IsolatedGateCapability:
        def __init__(self, logical_root, **kwargs):
            assert str(Path(logical_root).resolve()) in logical_roots
            self.root = isolated_gate.root
            assert self.root.is_relative_to(root)
        def register(self, *args, **kwargs):
            return isolated_gate.register(*args, **kwargs)

    identity = dict(code_identity=runner.code_identity(), runtime_identity=runtime_identity(),
                    environment_identity=environment_identity())
    with patch.object(performance_gate, 'PerformanceGate', IsolatedGateCapability):
        m_decisions = m_profile_consumer(refs, identity, 190, read=read, ref=reference)
    bridge_ref = read(frontier['appended_binding_result_ref'])['runtime_bridge_ref']
    saved_config = read(q['saved_context_ref'])
    checked = []
    for name, stage in (('N', 'saved_numeric'), ('PUBLIC', 'saved_economic_PUBLIC')):
        config = deepcopy(saved_config)
        config['purpose'] = 'engineering_fixture'
        for key in ('saved_output_identity_ref', 'saved_output_identity_refs'):
            config['parameters'].pop(key, None)
        config['parameters']['technical_continuation_ref'] = chain['technical_result_ref']
        cell = config['cells'][0]
        entry = cell['stages'][0]
        entry.update(name=name, module_ref=reference(stages.__file__))
        stage_ctx = StageContext(config, cell, entry)
        stage_ctx.isolated_backend = store
        request = dict(performance_profile_ref=refs[stage])
        if name == 'N':
            request.update(runtime_bridge_ref=bridge_ref, reader_ref=reference(stages.__file__),
                           original_numeric_ref=stage_ctx.ref('numeric'))
        else:
            request.update(technical_result_ref=bridge_ref, helper_ref=reference(stages.__file__))
        bridge = stages.preflight_saved_stage(stage_ctx, request)
        assert bridge['Source_version'] == 190 and bridge['current_runtime'] == runtime_identity()
        checked.append(dict(stage=name, actual_src_preflight_passed=True, profile_ref=refs[stage]))
    measurement = read(q['unchanged_stage_execution_ref'])
    assert measurement['model_ref'] == reference(stages.__file__)
    assert measurement['all_downstream_reached_formal_prewrite_barrier'] is True
    assert measurement['actual_src_entry_identity'] is True
    closed = read(measurement['closure_validation']['result_ref'])
    assert closed['status'] == 'passed' and closed['financial_differences'] == []
    archives = read(closed['physical_readback_ref'])['archives']
    seen, closure_members = {}, 0
    with ThreadPoolExecutor(max_workers=3) as executor:
        for archive in archives:
            members = archive['members']
            object_root = Path(members[0]['CAS_ref']['path']).parents[2]
            checked_members = stages._closure_members(reference,
                [Path(member['numbered_ref']['path']) for member in members], seen, object_root, executor)
            assert checked_members == members
            closure_members += len(checked_members)
    for member in original_members:
        assert reference(member['path']) == member
    guard.no_financial_process()
    save(root/'result.json', dict(status='passed_current_profiles_and_downstream_readers',
        stage_model_ref=reference(stages.__file__), source_model_ref=reference(source.__file__),
        current_runtime=runtime_identity(), Source_version=190, profile_result_ref=reference(root/'profiles/result.json'),
        profiles=refs, original_M_profile_consumer_decisions=m_decisions, current_stage_preflights=checked,
        closure_original_members_reverified=closure_members, unchanged_stage_execution_ref=q['unchanged_stage_execution_ref'],
        full_current_M_N_PUBLIC_case_executed=False,
        scope='Current profile consumers and existing closure readers; unchanged src stage execution/prewrite proofs reused explicitly.',
        all_original_gate_keys_baselines_and_counters_exact=True, M_N_PUBLIC_and_closure_readers_passed=True,
        production_writes=0, financial_replays=0, formal_PUBLIC_calls=0, new_closed_cells=0))
    print('Current original profile/preflight/closure readers passed; no production writes.', flush=True)


if __name__ == '__main__':
    main()
