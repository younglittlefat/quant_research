"""Evidence for one registered campaign comparison stopped before any account.

This module does not authorize a retry, recover a gate, register a comparison,
or alter progress.  It supplies the narrow proof needed by those existing
owners when a runtime-only provider repair replaces a failed comparison ID.
"""
from __future__ import annotations

from pathlib import Path

from ..adapters.performance_gate import PerformanceGate
from ..adapters.storage import RunStore, read_json
from ..core.experiment import canonical_hash
from ..core.nas_paths import resolved_nas_unc
from .contracts import require, verify_ref
from .provider_binding import reference


SCHEMA = 'registered_campaign_zero_account_successor_v1'
PROOF_SCHEMA = 'registered_campaign_zero_account_proof_v1'
FAILURE_REASON = ('EvidenceError: continuity: campaign job changed original '
                  'identity mode or cache rules; {}')
MAX_PROOF_FILE_BYTES = 8 * 1024 * 1024


def _strict(ref, workspace):
    require(isinstance(ref, dict) and set(ref) == {'path', 'sha256', 'bytes'},
            'zero-account repair requires a strict path/sha256/bytes reference')
    path = verify_ref(ref, workspace)
    require(path.stat().st_size == ref['bytes'], 'zero-account repair reference length changed')
    return path


def _read(ref, workspace):
    return read_json(_strict(ref, workspace))


def _one_spec(spec, workspace):
    """Expand only the selected workload, never the entire research session."""
    from .session import _workload_inventory
    accounts, digest, ids = _workload_inventory(spec, workspace)
    if 'accounts_digest' not in spec:
        require(isinstance(spec.get('accounts'), dict) and
                all(isinstance(row, dict) and 'identity' in row
                    for row in spec['accounts'].values()) and
                canonical_hash(spec['accounts']) == canonical_hash(accounts),
                'selected campaign differs from its frozen full account NI')
        return spec
    require(spec['accounts_digest'] == digest and spec['accounts'] == ids,
            'selected compact workload differs from its frozen full NI')
    return {**{k:v for k,v in spec.items() if k != 'accounts_digest'}, 'accounts': accounts}


def _same_ref(a, b, workspace):
    """Compare an original session two-key ref with a strict Root three-key ref."""
    require(isinstance(a, dict) and isinstance(b, dict) and
            all(a.get(key) == b.get(key) for key in ('path', 'sha256')),
            'original logical reference changed')
    for ref in (a, b):
        path = verify_ref(ref, workspace)
        if 'bytes' in ref:
            require(path.stat().st_size == ref['bytes'], 'logical reference length changed')


def _empty_local_account_root(path):
    path = Path(path)
    require(path.is_dir(), 'original local account root is absent')
    children = sorted(member.name for member in path.iterdir())
    require(children in ([], ['accounts']),
            'original local account root contains output beyond an empty accounts directory')
    if children:
        require((path/'accounts').is_dir() and not any((path/'accounts').iterdir()),
                'original local account root contains an account or manifest')
    return children


def _old_files(old_spec, old_delivery, failure_ref, binding_ref, workspace, *, require_nas):
    require(old_spec.get('kind') == 'campaign' and old_spec.get('item_id') and
            old_spec['comparison_id'] == 'campaign:' + old_spec['campaign_id'] + ':' + old_spec['item_id'],
            'zero-account proof needs one registered native campaign item')
    plan_path = verify_ref(old_spec['plan_ref'], workspace)
    workload_path = verify_ref(old_spec['workload_ref'], workspace)
    plan = read_json(plan_path)
    require(len(plan['experiments']) == 1 and plan['experiments'][0]['item_id'] == old_spec['item_id'] and
            canonical_hash(plan) == old_spec['campaign_id'],
            'zero-account repair cannot replace a different campaign item')
    item = plan_path.parent/'items'/old_spec['item_id']
    require(workload_path.resolve() == (item/'workload.json').resolve() and
            Path(old_spec['account_root']).resolve() == (plan_path.parent.parent/'_accounts').resolve(),
            'old workload or account root moved from its frozen run')
    failure_path = verify_ref(failure_ref, workspace)
    failure = read_json(failure_path)
    _same_ref(failure_ref, old_delivery.get('result_ref'), workspace)
    require(failure.get('status') == 'blocked' and failure.get('reason') == FAILURE_REASON and
            failure.get('delivery_comparison_id') == old_spec['comparison_id'] and
            failure.get('workload_ref') == old_spec['workload_ref'] and
            old_delivery.get('comparison_id') == old_spec['comparison_id'] and
            old_delivery.get('status') == 'blocked',
            'old failure is not the one closed pre-worker Path/string rejection')
    require({p.name for p in item.iterdir()} ==
            {'admission.json', 'workload.json', failure_path.name},
            'old item has additional output or a completed result')
    account_root = Path(old_spec['account_root'])
    account_layout = _empty_local_account_root(account_root)
    summary_path = plan_path.parent/'delivery-summary.json'
    summary = read_json(summary_path)
    require(summary == {'planned': 1, 'completed': 0, 'items': [
        {'item_id': old_spec['item_id'], 'status': 'not_delivered',
         'reason': FAILURE_REASON, 'result_path': None}]},
        'original runner recorded another completed or missing item')
    binding = _read(binding_ref, workspace)
    profile = _read(binding['profile_ref'], workspace)
    jobs = _read(binding['jobs_ref'], workspace)
    cid = old_spec['comparison_id']
    require(profile['schema'] == 'provider_pool_profile_v2' and
            cid in jobs['comparisons'] and
            set(jobs['comparisons'][cid]['jobs']) == {'candidate', 'control', 'reverse'},
            'original Pool inventory differs from the registered comparison')
    selected = jobs['comparisons'][cid]['jobs']
    job_ids = []
    for ref in selected.values():
        job = _read(ref, workspace)
        job_ids.append(job['job_id'])
        require(job['cell_id'] and job['lane'] == plan['lane'],
                'original Pool job belongs to another lane or cell')
    require(len(set(job_ids)) == 3, 'old Pool jobs repeat an ID')
    pool_root = Path(profile['output_root']).resolve()
    require(all((pool_root/job_id).resolve().parent == pool_root and
                not (pool_root/job_id).exists() for job_id in job_ids),
            'an original Pool worker output exists; saved/partial work is not zero-account')
    group = binding['closure_group']
    folder = Path(group['output_root'])/canonical_hash(cid)
    require(folder.is_dir() and {p.name for p in folder.iterdir()} ==
            {'started.json', 'observation.json', 'gate-receipt.json'},
            'old delivery attempt is missing or has additional observations')
    started = read_json(folder/'started.json')
    observation = read_json(folder/'observation.json')
    decision = read_json(folder/'gate-receipt.json')
    require(started['binding_ref'] == binding_ref and started['comparison_id'] == cid and
            observation['task_id'] == cid and observation['status'] == 'unknown' and
            observation['correctness_passed'] is None and
            observation['failure_code'] == 'delivery_incomplete' and
            decision['allowed'] is False and decision['pending_count'] == 0 and
            decision['failed_attempts'] >= 1 and decision['unknown_attempts'] >= 1,
            'old delivery did not close its original unknown observation')
    gate = PerformanceGate(profile['gate_root'], require_nas=require_nas)
    gate_files = {}
    for model, group in profile['groups'].items():
        check = gate.check(group['lane'], group['comparable_key'], profile['execution_ref']['sha256'])
        require(check['successful_cells'] == check['failed_attempts'] ==
                check['unknown_attempts'] == check['pending_count'] == 0,
                'original compute group has a submitted or unsettled attempt')
        gate_folder = gate._folder(group['lane'], group['comparable_key'])
        gate_files[model] = [gate_folder/name for name in
                             ('state.json', 'events.jsonl', 'completed.jsonl')]
    files = {'plan': plan_path, 'workload': workload_path, 'failure': failure_path,
             'admission': item/'admission.json', 'delivery_summary': summary_path,
             'started': folder/'started.json', 'observation': folder/'observation.json',
             'gate_receipt': folder/'gate-receipt.json'}
    for model, paths in gate_files.items():
        for path in paths:
            files['compute_'+model+'_'+path.name] = path
    return files, job_ids, str(pool_root), str(account_root), account_layout


def capture_zero_account_proof(old_spec, old_delivery, old_binding_ref, failure_ref,
                               workspace, proof_root, *, require_nas=True):
    """Copy the original small evidence and freeze an absence proof before repair.

    The caller must supply the actual registered spec and sole blocked delivery.
    A later link rechecks the old output roots rather than trusting absence text.
    """
    proof_root = Path(proof_root)
    require(not require_nas or resolved_nas_unc(proof_root) is not None,
            'zero-account proof must be written directly to NAS')
    old_spec = _one_spec(old_spec, workspace)
    _strict(old_binding_ref, workspace)
    _strict(failure_ref, workspace)
    files, job_ids, pool_root, account_root, account_layout = _old_files(
        old_spec, old_delivery, failure_ref, old_binding_ref, workspace,
        require_nas=require_nas)
    proof_root.mkdir(parents=True, exist_ok=False)
    archived = {}
    for name, source in files.items():
        require(source.is_file() and source.stat().st_size <= MAX_PROOF_FILE_BYTES,
                'zero-account proof source is absent or unexpectedly large', name=name)
        original = reference(source)
        raw = source.read_bytes()
        require(reference(source) == original, 'source changed while capturing zero-account proof')
        frozen = proof_root/('frozen-'+name)
        archive = proof_root/('archive-'+name)
        with frozen.open('xb') as stream:
            stream.write(raw)
        with archive.open('xb') as stream:
            stream.write(raw)
        archived[name] = {'live_path': str(source), 'original_sha256': original['sha256'],
                          'original_bytes': original['bytes'],
                          'frozen_ref': reference(frozen), 'archive_ref': reference(archive)}
        require(archived[name]['frozen_ref']['sha256'] == archived[name]['archive_ref']['sha256'] == original['sha256'] and
                archived[name]['frozen_ref']['bytes'] == archived[name]['archive_ref']['bytes'] == original['bytes'],
                'zero-account archive copy differs from original')
    proof = {'schema': PROOF_SCHEMA, 'old_comparison_id': old_spec['comparison_id'],
             'old_binding_ref': old_binding_ref, 'old_plan_ref': old_spec['plan_ref'],
             'old_workload_ref': old_spec['workload_ref'], 'old_failure_ref': failure_ref,
             'old_delivery': old_delivery, 'old_spec_sha256': canonical_hash(old_spec),
             'old_local_account_root': account_root, 'old_local_account_layout': account_layout,
             'old_pool_output_root': pool_root,
             'old_job_ids': sorted(job_ids), 'archived': archived,
             'financial_replays': 0, 'automatic_retry': False}
    RunStore(proof_root).freeze('zero-account-proof.json', proof)
    return reference(proof_root/'zero-account-proof.json')


def validate_zero_account_successor(row, body, workspace, *, new_spec=None):
    """Validate one exact old registered failure against a new frozen batch.

    Without ``new_spec`` this is the pre-dispatch plan/job/NI check. With it,
    the same check also binds the actually registered successor workload.
    Completion/review remain separate checks in delivery.progress.
    """
    require(isinstance(row, dict) and set(row) == {'schema', 'old_comparison_id',
            'new_comparison_id', 'old_binding_ref', 'new_binding_ref', 'old_plan_ref',
            'new_plan_ref', 'old_failure_ref', 'zero_account_proof_ref'} and
            row['schema'] == SCHEMA and row['old_comparison_id'] != row['new_comparison_id'],
            'unknown registered zero-account successor')
    matches = [s for s in body.get('comparisons', []) if s['comparison_id'] == row['old_comparison_id']]
    require(len(matches) == 1, 'old registered comparison is missing or repeated')
    old = _one_spec(matches[0], workspace)
    deliveries = [d for d in body.get('deliveries', [])
                  if d.get('comparison_id') == row['old_comparison_id']]
    require(len(deliveries) == 1,
            'old comparison/delivery does not match the frozen failure')
    _same_ref(old['plan_ref'], row['old_plan_ref'], workspace)
    _same_ref(deliveries[0]['result_ref'], row['old_failure_ref'], workspace)
    proof = _read(row['zero_account_proof_ref'], workspace)
    require(proof['schema'] == PROOF_SCHEMA and
            proof['old_comparison_id'] == row['old_comparison_id'] and
            proof['old_binding_ref'] == row['old_binding_ref'] and
            proof['old_plan_ref'] == old['plan_ref'] and
            proof['old_failure_ref'] == row['old_failure_ref'] and
            proof['old_workload_ref'] == old['workload_ref'] and
            proof['old_delivery'] == deliveries[0] and
            proof['old_spec_sha256'] == canonical_hash(old) and
            proof['financial_replays'] == 0 and proof['automatic_retry'] is False,
            'zero-account proof changed its registered failure or history')
    for name, pair in proof['archived'].items():
        frozen, archive = _strict(pair['frozen_ref'], workspace), _strict(pair['archive_ref'], workspace)
        require(frozen.stat().st_size == archive.stat().st_size == pair['original_bytes'] and
                pair['frozen_ref']['sha256'] == pair['archive_ref']['sha256'] == pair['original_sha256'],
                'archived original zero-account bytes changed')
        live = Path(pair['live_path'])
        require(live.is_file(), 'original zero-account evidence path disappeared')
        if name.startswith('compute_') and name.endswith(('events.jsonl', 'completed.jsonl')):
            require(live.read_bytes().startswith(frozen.read_bytes()),
                    'original compute Gate journal/index prefix changed')
        elif not name.startswith('compute_'):
            require(reference(live)['sha256'] == pair['original_sha256'] and
                    live.stat().st_size == pair['original_bytes'],
                    'original zero-account evidence bytes changed')
        # Gate state.json legitimately changes during entry upgrade; its
        # frozen state and immutable journal prefix are checked by repair_binding.
    require(_empty_local_account_root(proof['old_local_account_root']) == proof['old_local_account_layout'] and
            all(not (Path(proof['old_pool_output_root'])/job_id).exists()
                for job_id in proof['old_job_ids']),
            'original zero-account absence no longer holds')
    old_plan, new_plan = _read(row['old_plan_ref'], workspace), _read(row['new_plan_ref'], workspace)
    require(len(old_plan['experiments']) == len(new_plan['experiments']) == 1 and
            row['old_comparison_id'] == 'campaign:'+canonical_hash(old_plan)+':'+old['item_id'] and
            row['new_comparison_id'] == 'campaign:'+canonical_hash(new_plan)+':'+old['item_id'],
            'successor IDs do not name the same original campaign item')
    excluded = {'code_files', 'delivery_contract'}
    require(canonical_hash({k:v for k,v in old_plan.items() if k not in excluded}) ==
            canonical_hash({k:v for k,v in new_plan.items() if k not in excluded}) and
            canonical_hash({k:v for k,v in old_plan['delivery_contract'].items() if k != 'version'}) ==
            canonical_hash({k:v for k,v in new_plan['delivery_contract'].items() if k != 'version'}),
            'successor changed source, cohort, economic plan, controls or scientific budget')
    binding = _read(row['new_binding_ref'], workspace)
    jobs = _read(binding['jobs_ref'], workspace)['comparisons']
    require(row['new_comparison_id'] in jobs and
            set(jobs[row['new_comparison_id']]['jobs']) == {'candidate', 'control', 'reverse'},
            'successor is absent from the repaired complete Pool batch')
    native = {role: account for role, account in old['accounts'].items() if not role.startswith('base:')}
    bases = {role: account for role, account in old['accounts'].items() if role.startswith('base:')}
    require(len(native) == 9 and len(bases) == 3 and len(old['pairs']) == 9 and
            all(any(canonical_hash(value['identity']) == canonical_hash(base['identity'])
                    for value in native.values()) for base in bases.values()),
            'old AER Base is not three exact native aliases')
    proposed = {}
    for ref in jobs[row['new_comparison_id']]['jobs'].values():
        job = _read(ref, workspace)
        require(job['computation_mode'] == 'native', 'successor introduces another compute mode')
        for scenario in job['scenarios']:
            name = scenario['name']
            require(name not in proposed, 'successor repeats a native role')
            proposed[name] = scenario['expected_identity']
    require(set(proposed) == set(native) and
            all(canonical_hash(proposed[role]) == canonical_hash(native[role]['identity'])
                for role in native), 'successor changed an original full native NI')
    if new_spec is not None:
        new_spec = _one_spec(new_spec, workspace)
        require(new_spec['comparison_id'] == row['new_comparison_id'] and
                all(canonical_hash(new_spec[k]) == canonical_hash(old[k]) for k in
                    ('candidate_id', 'item_id', 'formula_key', 'provider_id', 'window',
                     'sessions', 'required_tables', 'initial_cash', 'pairs', 'accounts',
                     'candidate_role', 'base_role', 'candidate_accounts')),
                'registered successor changed original candidate/window/12 full NIs or nine pairs')
        _same_ref(new_spec['plan_ref'], row['new_plan_ref'], workspace)
    return row['old_comparison_id'], row['new_comparison_id'], row['zero_account_proof_ref']
