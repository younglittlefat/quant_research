"""Evidence-bound switch to a separately qualified execution family.

Ordinary append, runtime repair and cohort-only transitions keep their original
checks. This route retains the complete old binding and its gate histories.
"""
from pathlib import Path
import json

from .contracts import require, verify_ref
from ..core.experiment import canonical_hash


def transition_models(previous_ref, next_ref, body, state, workspace, proof_ref, *, store,
                      allow_pending_shared_recovery=False):
    from .provider_binding import load_binding
    from .contracts import runtime_identity, environment_identity
    from .batch_policy import current_policy_ref
    from ..adapters.storage import file_hash

    read = lambda ref: json.loads(verify_ref(ref, workspace).read_bytes())
    proof = read(proof_ref)
    require(proof['schema'] == 'native_FIRE_execution_family_transition_v1'
            and proof['author'] == '/root' and state['lane'] == 'bank_fire_cashflow'
            and proof['previous_binding_ref'] == previous_ref
            and proof['next_binding_ref'] == next_ref and previous_ref != next_ref,
            'execution family transition is not bound to this FIRE task')
    require(proof['policy_ref'] == current_policy_ref() is not None,
            'execution family transition requires the current batch authorization')
    require(not state.get('pending') and not state.get('lease') and not body.get('pending')
            and not any(x['status'] in ('planned', 'running', 'retryable')
                        for x in state['trials'].values()), 'execution family transition requires idle execution')
    require(proof['Source_version'] == state['active_version']
            and proof['run_id'] == body['run_id'] and proof['started_at'] == body['started_at']
            and proof['comparisons_sha256'] == canonical_hash(body['comparisons'])
            and proof['deliveries_sha256'] == canonical_hash(body['deliveries']),
            'execution family transition changed task history')
    old, old_pool, old_jobs = load_binding(previous_ref, workspace, lane=state['lane'])
    new, pool, jobs = load_binding(next_ref, workspace, lane=state['lane'])
    require(pool.core['runtime'] == runtime_identity() == state['versions'][state['active_version']]['runtime']
            and pool.core['environment'] == old_pool.core['environment'] == environment_identity()
            and pool.core['purpose'] == old_pool.core['purpose'] == 'research'
            and pool.core['max_workers'] == old_pool.core['max_workers'] <= 3,
            'execution family changed runtime, environment, purpose or worker bound')
    require(pool.envelope['gate_root'] == old_pool.envelope['gate_root']
            and pool.envelope['parent_writer_authority_ref'] == old_pool.envelope['parent_writer_authority_ref']
            and pool.envelope['output_root'] != old_pool.envelope['output_root']
            and new['closure_group']['output_root'] != old['closure_group']['output_root'],
            'execution family must preserve gate/Root authority and retain distinct attempts')
    terminal = {d['comparison_id'] for d in body['deliveries'] if d.get('comparison_id')
                and (d['status'] == 'blocked' or d.get('economic_review_ref'))}
    registered = {s['comparison_id'] for s in body['comparisons']}
    require(set(old_jobs['comparisons']).intersection(registered) <= terminal,
            'old execution family has unreviewed or unterminated comparisons')
    require(not set(jobs['comparisons']).intersection(registered),
            'new execution family cannot replay a registered comparison')
    financial = read(proof['financial_source_check_ref'])
    require(len(financial['files']) == len({r['path'] for r in financial['files']}) == 38,
            'financial source inventory changed')
    for row in financial['files']:
        require(file_hash(row['path']) == row['baseline_sha256'], 'financial source SHA changed')

    preparation = read(proof['preparation_ref'])
    require(preparation['schema'] == 'native_FIRE_execution_family_preparation_v1'
            and preparation['status'] == 'passed_readonly_preparation'
            and preparation['previous_binding_ref'] == previous_ref
            and preparation['binding_ref'] == next_ref
            and preparation['execution_contracts'] == pool.core['approved_models']
            and 0 < len(preparation['cells']) <= 10,
            'execution family lacks actual complete preparation')
    require(set(jobs['comparisons']) == {r['comparison_id'] for r in preparation['cells']},
            'execution family changed its finite comparison inventory')
    from .provider_pool import _json_ref, _validate_job, _typed_equal
    for cell in preparation['cells']:
        require(jobs['comparisons'][cell['comparison_id']] == cell['pool_inventory']
                and _typed_equal(cell['native'], cell['contract_row']['native_full_NI'])
                and _typed_equal(cell['true_Base'], cell['contract_row']['actual_Base_full_NI']),
                'execution family changed a full NI or original prepared job')
        expected = {r['account_id']:r['identity'] for r in
                    [*cell['native'].values(), *cell['true_Base'].values()]}
        actual = {}
        for job_ref in cell['pool_inventory']['jobs'].values():
            job = _json_ref(job_ref)
            _validate_job(job, pool.core, pool.envelope['authorizations'][job['model_key']], rehash_inputs=True)
            require(job['request']['window'] == cell['window'], 'execution family job changed its window')
            for scenario in job['scenarios']:
                identity = scenario['expected_identity']; aid = canonical_hash(identity)
                require(aid not in actual, 'execution family repeats a job account')
                actual[aid] = identity
        require(_typed_equal(actual, expected), 'execution family jobs changed the complete frozen NI inventory')

    # Every previous gate remains readable, with its counters and byte prefix.
    # A shared Base group may move only through the original finite recover API.
    for original in [*old_pool.envelope['groups'].values(), old['closure_group']]:
        verify_preserved_gate(old_pool.gate, original, proof['old_gate_snapshots'], read)
    if not allow_pending_shared_recovery:
        from ..adapters.storage import read_json
        for model in old_pool.envelope['groups'].keys() & pool.envelope['groups'].keys():
            target = pool.envelope['groups'][model]
            folder = pool.gate._folder(target['lane'], target['comparable_key'])
            current = read_json(folder/'state.json')['state']
            require(current['entry_version'] == pool.entry_version
                    and current['acceptance_ref'] == target['acceptance_ref'],
                    'shared execution group has not completed original recovery')

    if proof['purpose'] == 'engineering_fixture':
        private = Path(proof['fixture_root']).resolve(strict=True)
        actual_private = getattr(store, 'fixture_output_root', None)
        require(actual_private is not None and Path(actual_private).resolve().is_relative_to(private),
                'private model bootstrap requires a structurally isolated central store')
        for path in (pool.envelope['output_root'], pool.envelope['gate_root'],
                     new['closure_group']['output_root'], proof['output_root']):
            require(Path(path).resolve().is_relative_to(private), 'private model output leaves fixture')
    else:
        require(proof['purpose'] == 'production', 'unknown execution family purpose')
        qualification = read(proof['qualification_ref'])
        require(qualification['schema'] == 'Root_FIRE_execution_family_qualification_v1'
                and qualification['author'] == '/root' and qualification['status'] == 'passed'
                and qualification['financial_source_check_ref'] == proof['financial_source_check_ref'],
                'new execution family needs its full private runner qualification')
        prepared = read(qualification['preparation_ref'])
        qualified_core = read(prepared['execution_ref'])
        require(_typed_equal(qualified_core, pool.core),
                'production execution family differs from qualified actual models')
        full = read(qualification['full_chain_ref'])
        require(full['status'] == 'passed_isolated_original_FIRE_batch_PUBLIC_and_native'
                and full['fixture_closed_cells'] >= 2
                and full['formal_closed_cells'] == full['production_writes'] == 0,
                'execution family lacks two private complete runner cells')
        native = read(full['native_ref'])
        public = read(full['PUBLIC_ref'])
        require(native['newly_closed'] == full['fixture_closed_cells']
                and public['status'] == 'passed' and read(public['archive_ref'])['status'] == 'passed',
                'execution family private downstream or archive failed')
        require({c['comparison_id'] for c in native['cells']} <=
                {c['comparison_id'] for c in prepared['cells']},
                'execution family qualified different prepared cells')
    return dict(previous_binding_ref=previous_ref, next_binding_ref=next_ref,
                model_transition_ref=proof_ref, retained_inventory_ref=old['jobs_ref'],
                execution_contracts_sha256=canonical_hash(pool.core['approved_models']))


def verify_preserved_gate(gate, original, snapshots, read):
    """Keep counters, baselines and immutable file prefixes across a switch."""
    from ..adapters.storage import read_json
    key = original['comparable_key']
    before = read(snapshots[key]['state_ref'])['state']
    folder = gate._folder(original['lane'], key)
    after = read_json(folder/'state.json')['state']
    for name in ('lane', 'comparable_key', 'stage', 'max_inflight', 'parallel_pilot',
                 'baseline_source_ref', 'baseline', 'baseline_pending', 'successful_cells',
                 'failed_attempts', 'unknown_attempts', 'window_count'):
        require(canonical_hash(before[name]) == canonical_hash(after[name]),
                'execution family reset original gate history', field=name)
    require(not before['pending'] and not after['pending'],
            'original gate has pending work')
    # A batch authorization makes only the existing speed STOP record-only.
    # Preserve the complete old block verbatim; it is not a recovery or reset.
    require(canonical_hash(before['block']) == canonical_hash(after['block']),
            'original gate STOP changed during execution-family transition')
    if before['block'] is not None:
        from .batch_policy import record_flow, speed_only
        require(isinstance(before['block'], dict) and speed_only(before['block'].get('reason')),
                'original gate has an unresolved correctness STOP')
        require(record_flow('two_slow_windows', lane=original['lane'],
                            comparable_key=key, stage=before['stage'],
                            retained_block=before['block'],
                            boundary='Existing speed STOP retained during family transition.'),
                'speed STOP requires an authorized recording scope')
    for filename, ref_key in (('events.jsonl', 'events_ref'), ('completed.jsonl', 'completed_ref')):
        old = read_bytes_ref(snapshots[key][ref_key])
        require((folder/filename).read_bytes().startswith(old), 'original gate prefix changed')
    require(after['recovery_count'] == before['recovery_count'] + int(before['entry_version'] != after['entry_version']),
            'shared gate changed without exactly one original recover')


def read_bytes_ref(ref):
    from .cell_spec import pinned
    return pinned(ref).read_bytes()
