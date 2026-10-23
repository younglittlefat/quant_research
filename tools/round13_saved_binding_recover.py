"""Resume saved-M binding with authenticated historical Gate inputs.

Historical Gate state is accepted only when removing the final archived drift
block reproduces the preceding journal's exact state digest. All original
bytes stay intact. This is test state, never a production rollback or reset.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

from round13_fixture_storage import (NASFixtureStore, NASFixtureLedger,
    fixture_output_root, fixture_session_loader, readonly_pool_factory)
from validate_round13_aer_preparation import read, reference, save
from validate_round13_current_binding_chain import invoke


def historical_gates(q, root, old):
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.core.experiment import canonical_hash
    binding = read(old['binding_ref'])
    profile = read(binding['profile_ref'])
    expected_entry = profile['execution_ref']['sha256']
    archived = Path(q['historical_before_drift_root'])
    gate_root = fixture_output_root(root/'gates')
    gate = PerformanceGate(gate_root, require_nas=True)
    groups = [*profile['groups'].items(), ('delivery', binding['closure_group'])]
    proofs = []
    for name, group in groups:
        source_state = reference(archived/(name+'-before-state.json'))
        source_events = reference(archived/(name+'-before-events.jsonl'))
        source_index = reference(archived/(name+'-before-completed.jsonl'))
        snapshot = read(source_state)
        raw = Path(source_events['path']).read_bytes()
        index = Path(source_index['path']).read_bytes()
        lines = raw.splitlines(keepends=True)
        last, previous = json.loads(lines[-1]), json.loads(lines[-2])
        assert last['operation'] == 'blocked' and last['previous'] == previous['sha256']
        assert snapshot['sequence'] == last['sequence'] and snapshot['head'] == last['sha256']
        assert hashlib.sha256(raw).hexdigest() == snapshot['journal_sha256']
        assert hashlib.sha256(index).hexdigest() == snapshot['index_sha256']
        assert canonical_hash(snapshot['state']) == last['state_sha256']
        state = deepcopy(snapshot['state'])
        assert state['block']['reason'] == 'entry_version_drift' and not state['pending']
        state['block'] = None
        assert canonical_hash(state) == previous['state_sha256'], 'Historical pre-block state not exact'
        assert state['entry_version'] == expected_entry
        assert state['acceptance_ref'] == group['acceptance_ref']
        assert state['lane'] == group['lane'] and state['comparable_key'] == group['comparable_key']
        prefix = b''.join(lines[:-1])
        historical_index = index
        saved_item = q.get('before_saved_item')
        if saved_item is not None:
            selected = next(cell for cell in old['cells'] if cell['item'] == saved_item)
            candidate_id = selected['candidate_id']
            records = [json.loads(line) for line in lines]
            starts = [i for i, event in enumerate(records) if event['operation'] == 'reserved'
                      and event['payload']['cell_id'].startswith(candidate_id+':')]
            assert len(starts) == 1 and starts[0] > 0
            cutoff = starts[0]
            previous = records[cutoff-1]
            prefix = b''.join(lines[:cutoff])
            # The index cutoff is authenticated by that exact journal entry;
            # no cell ID, baseline or counter is fabricated or renamed.
            digest = hashlib.sha256()
            parts, matched = [], False
            for line in index.splitlines(keepends=True):
                if digest.hexdigest() == previous['index_sha256']:
                    matched = True
                    break
                digest.update(line)
                parts.append(line)
            if digest.hexdigest() == previous['index_sha256']:
                matched = True
            assert matched, 'Original historical completed-index prefix not found'
            historical_index = b''.join(parts)
            removed = [json.loads(line) for line in index[len(historical_index):].splitlines() if line]
            assert removed and all(row['kind'] == 'attempt' and row['accepted'] and
                row['failure_code'] is None for row in removed)
            removed_ids = {row['cell_id'] for row in removed}
            assert len(removed_ids) == len(removed)
            state['successful_cells'] -= len(removed)
            state['window_pending'] = [row for row in state['window_pending'] if row['cell_id'] not in removed_ids]
            assert not state['pending']
            assert canonical_hash(state) == previous['state_sha256'], 'Pre-M historical state is not exact'
        assert raw.startswith(prefix) and previous['index_sha256'] == hashlib.sha256(historical_index).hexdigest()
        historical = dict(state=state, sequence=previous['sequence'], head=previous['sha256'],
            journal_sha256=hashlib.sha256(prefix).hexdigest(), index_sha256=hashlib.sha256(historical_index).hexdigest())
        folder = gate._folder(group['lane'], group['comparable_key'])
        folder.mkdir(parents=True, exist_ok=False)
        save(folder/'state.json', historical)
        (folder/'events.jsonl').write_bytes(prefix)
        (folder/'completed.jsonl').write_bytes(historical_index)
        loaded = gate._load(folder)
        assert loaded['state'] == state
        if q.get('item') is not None:
            target = next(cell for cell in old['cells'] if cell['item'] == q['item'])
            assert not any(cell_id.startswith(target['candidate_id']+':')
                for cell_id in loaded['_accepted']), (
                    'Saved M target already successful in fixture Gate input; restore its exact pre-M prefix')
        proofs.append(dict(group=name, original_state_ref=source_state,
            original_events_ref=source_events, original_index_ref=source_index,
            preceding_journal_state_digest=previous['state_sha256'],
            fixture_state_ref=reference(folder/'state.json'),
            state_and_baseline_all_fields_authenticated=True,
            historical_cutoff_before_item=saved_item,
            successful_cells=state['successful_cells'], failed_attempts=state['failed_attempts'],
            unknown_attempts=state['unknown_attempts'], recovery_count=state['recovery_count']))
    proof_ref = save(root/'authenticated-historical-gate-inputs.json', dict(
        status='passed_archived_pre_drift_state_digest_and_original_loader',
        scope='Historical Source190 fixture inputs only; production Source191 is untouched',
        groups=proofs, production_resets=0, production_writes=0))
    return gate_root, proof_ref


def run(input_ref):
    from quant_research.lanes import aer_actual
    from quant_research.adapters import central
    from quant_research.adapters.performance_gate import PerformanceGate
    from quant_research.continuity import central_ledger, provider_pool, session
    from quant_research.continuity.contracts import runtime_identity
    from quant_research.continuity.models import period_aer as model
    q = read(input_ref)
    assert q['author'] == '/root' and q['automatic_retry'] is False
    assert q['financial_calls_authorized'] is q['production_writes_authorized'] is False
    fixture = fixture_output_root(q['fixture_root'])
    root = fixture_output_root(q['output_root'])
    assert root.is_relative_to(fixture) and not root.exists()
    root.mkdir()
    save(root/'input-reference.json', input_ref)
    (root/'executed-historical-Gate-recovery-driver.py').write_bytes(Path(__file__).read_bytes())
    technical = read(q['technical_result_ref'])
    assert technical['current_runtime'] == runtime_identity()
    cp = technical['after_checkpoint']
    store = NASFixtureStore.resume(fixture/'central')
    ledger = NASFixtureLedger.resume(workspace=Path.cwd(), store=store,
        expected_head=cp['ledger_sha256'], expected_sequence=cp['ledger_sequence'])
    assert store.revision == cp['session_revision']
    old = read(q['old_binding_result_ref'])
    assert store.body['provider_execution_ref'] == old['binding_ref']
    finite = read(q['saved_worker_validation_ref'])
    assert finite['current_runtime'] == runtime_identity() and finite['financial_replays'] == 0
    assert read(q['saved_delivery_validation_ref'])['full_NI_audit_and_financial_review_exact'] is True
    gate_root, proof_ref = historical_gates(q, root, old)
    template = read(q['binding_context_template_ref'])
    original_load = session.load_session
    helper = Path(template['dependencies']['utility']['module_ref']['path']).parent
    tick = time.perf_counter()
    with ExitStack() as stack:
        stack.enter_context(patch.object(sys, 'path', [str(helper), *sys.path]))
        stack.enter_context(patch.object(central, 'CentralStore', lambda *a, **k: store))
        stack.enter_context(patch.object(central_ledger, 'MySQLResearchLedger', lambda *a, **k: ledger))
        stack.enter_context(patch.object(session, 'load_session', fixture_session_loader(original_load, store)))
        # The pool reader is structurally limited to this authenticated root.
        stack.enter_context(patch.object(provider_pool, 'ProviderPool', readonly_pool_factory(
            provider_pool, PerformanceGate, root, output_namespace=fixture)))
        with store.batch_connections():
            installed, _ = invoke(template, model, 'install_runtime_binding', dict(
                author='/root', funding_authorized=False, PUBLIC_authorized=False, automatic_retry=False,
                guard_receipt_ref=q['guard_receipt_ref'], preparation_ref=q['preparation_ref'],
                saved_worker_validation_ref=q['saved_worker_validation_ref'],
                saved_delivery_validation_ref=q['saved_delivery_validation_ref'],
                Root_Pure_adoption_ref=q['Root_Pure_adoption_ref'], output_root=str(root/'binding-install')),
                store, root, 'binding-install')
    assert read(installed['profile_ref'])['gate_root'] == str(gate_root)
    result = dict(status='passed_saved_M_current_runtime_binding_fixture_only', item=q['item'],
        technical_result_ref=q['technical_result_ref'], binding_result_ref=reference(root/'binding-install/result.json'),
        gates_exact_copy_ref=proof_ref, after_checkpoint=installed['checkpoint_after'],
        wall_seconds=time.perf_counter()-tick, production_writes=0, financial_replays=0,
        M_migration_admitted=False, new_closed_cells=0,
        reused_successful_preparation_and_worker_and_delivery=True,
        source_versions_repeated=0, original_failure_refs=q['original_failure_refs'])
    save(fixture/'result.json', result)
    save(root/'result.json', result)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', type=Path, required=True)
    args = p.parse_args()
    run(reference(args.input))
