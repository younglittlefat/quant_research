"""A registered, pre-worker failure is evidence, not an unexecuted campaign."""
from copy import deepcopy
from pathlib import Path

import pytest

from quant_research.adapters.performance_gate import PerformanceGate
from quant_research.adapters.storage import write_json, read_json
from quant_research.continuity import campaign_zero_account_repair as zero
from quant_research.continuity.provider_binding import reference
from quant_research.core.experiment import canonical_hash, EvidenceError


def saved(root, name, payload):
    path = root/name
    path.parent.mkdir(parents=True, exist_ok=True)
    write_json(path, payload)
    return reference(path)


def logical(ref):
    return {key: ref[key] for key in ('path', 'sha256')}


def fixture(tmp_path):
    lane, item = 'adaptive_etf_rotation', 'AER243-01'
    old_plan = {'lane': lane, 'experiments': [{'item_id': item, 'formula_key': 'same'}],
                'source_identities': {'market': 'original'}, 'code_files': {'transport': 'old'},
                'delivery_contract': {'version': 183, 'mandate_sha256': 'economic-same'},
                'feasibility': {item: {'history_refs': ['original']}},
                'account_jobs': [['candidate', 'candidate', 1., 1, False]],
                'statistical_plan': {'holm_family': 1}}
    new_plan = {**old_plan, 'code_files': {'transport': 'new'},
                'delivery_contract': {**old_plan['delivery_contract'], 'version': 184}}
    run = tmp_path/'old-run'
    old_plan_ref = saved(run, 'adaptive_etf_rotation/plan.json', old_plan)
    new_plan_ref = saved(tmp_path, 'new-plan.json', new_plan)
    old_cid = 'campaign:'+canonical_hash(old_plan)+':'+item
    new_cid = 'campaign:'+canonical_hash(new_plan)+':'+item
    item_dir = run/lane/'items'/item
    native = {role: {'identity': {'role': role}, 'account_id': canonical_hash({'role': role})}
              for role in ('candidate', 'candidate_cost', 'candidate_delay',
                           'control', 'control_cost', 'control_delay',
                           'reverse', 'reverse_cost', 'reverse_delay')}
    bases = {'base:'+role: deepcopy(native[role]) for role in
             ('candidate', 'candidate_cost', 'candidate_delay')}
    old_workload = saved(item_dir, 'workload.json', {'plan_id': canonical_hash(old_plan),
        'item_id': item, 'native_accounts': native, 'base_accounts': bases})
    saved(item_dir, 'admission.json', {'status': 'passed'})
    old_failure = saved(item_dir, 'failure-'+canonical_hash(old_cid)+'.json', {
        'delivery_comparison_id': old_cid, 'status': 'blocked',
        'reason': zero.FAILURE_REASON, 'workload_ref': logical(old_workload)})
    saved(run/lane, 'delivery-summary.json', {'planned': 1, 'completed': 0,
        'items': [{'item_id': item, 'status': 'not_delivered',
                   'reason': zero.FAILURE_REASON, 'result_path': None}]})
    account_root = run/'_accounts'
    account_root.mkdir()
    old_spec = {'kind': 'campaign', 'comparison_id': old_cid, 'campaign_id': canonical_hash(old_plan),
        'item_id': item, 'plan_ref': logical(old_plan_ref), 'workload_ref': logical(old_workload),
        'account_root': str(account_root), 'accounts': {**native, **bases},
        'candidate_id': 'candidate-original', 'formula_key': 'same', 'provider_id': 'provider-original',
        'window': {'start': '2024-01-02', 'end': '2024-12-31'},
        'sessions': ['2024-01-02', '2024-12-31'], 'required_tables': ['daily_equity'],
        'initial_cash': 1000000, 'pairs': {f'pair-{i}': ['candidate', 'control'] for i in range(9)},
        'candidate_role': 'candidate', 'base_role': 'daily_base',
        'candidate_accounts': ['candidate', 'candidate_cost', 'candidate_delay']}
    old_delivery = {'item_id': old_cid+':failure', 'comparison_id': old_cid,
                    'status': 'blocked', 'result_ref': logical(old_failure)}
    core = saved(tmp_path, 'core.json', {'schema': 'provider_pool_execution_v2'})
    gate_root = tmp_path/'gates'
    gate = PerformanceGate(gate_root, require_nas=False)
    groups, old_refs, new_refs = {}, {}, {}
    for model, roles in (('candidate', ('candidate', 'candidate_cost', 'candidate_delay')),
                         ('control', ('control', 'control_cost', 'control_delay')),
                         ('reverse', ('reverse', 'reverse_cost', 'reverse_delay'))):
        comparable_key = model+'-same-group'
        accepted = saved(tmp_path, model+'-acceptance.json', {
            'schema': 'performance_gate_acceptance_v1', 'lane': lane,
            'comparable_key': comparable_key, 'stage': 'compute',
            'entry_version': core['sha256'], 'max_inflight': 3,
            'parallel_pilot': False, 'status': 'passed', 'correctness_passed': True})
        gate.register(lane, comparable_key, core['sha256'], accepted,
                      stage='compute', max_inflight=3)
        groups[model] = {'lane': lane, 'comparable_key': comparable_key,
                         'stage': 'compute', 'acceptance_ref': accepted, 'baseline_ref': None}
        old_refs[model] = saved(tmp_path, 'old-'+model+'.json', {
            'schema': 'provider_pool_job_v2', 'job_id': 'old-'+item+'-'+model,
            'cell_id': item+'-'+model, 'lane': lane, 'computation_mode': 'native',
            'scenarios': [{'name': role, 'expected_identity': native[role]['identity']} for role in roles]})
        new_refs[model] = saved(tmp_path, 'new-'+model+'.json', {
            'schema': 'provider_pool_job_v2', 'job_id': 'new-'+item+'-'+model,
            'cell_id': item+'-'+model, 'lane': lane, 'computation_mode': 'native',
            'scenarios': [{'name': role, 'expected_identity': native[role]['identity']} for role in roles]})
    pool_root = tmp_path/'pool-output'
    pool_root.mkdir()
    old_jobs = saved(tmp_path, 'old-jobs.json', {'schema': 'native_provider_execution_jobs_v2',
        'comparisons': {old_cid: {'jobs': old_refs}}})
    new_jobs = saved(tmp_path, 'new-jobs.json', {'schema': 'native_provider_execution_jobs_v2',
        'comparisons': {new_cid: {'jobs': new_refs}}})
    profile = saved(tmp_path, 'old-profile.json', {'schema': 'provider_pool_profile_v2',
        'execution_ref': core, 'gate_root': str(gate_root), 'output_root': str(pool_root),
        'groups': groups})
    delivery_root = tmp_path/'delivery'
    old_binding = saved(tmp_path, 'old-binding.json', {'schema': 'native_provider_execution_binding_v1',
        'profile_ref': profile, 'jobs_ref': old_jobs, 'closure_group': {'output_root': str(delivery_root)}})
    new_binding = saved(tmp_path, 'new-binding.json', {'schema': 'native_provider_execution_binding_v1',
        'profile_ref': profile, 'jobs_ref': new_jobs})
    delivery = delivery_root/canonical_hash(old_cid)
    saved(delivery, 'started.json', {'binding_ref': old_binding, 'comparison_id': old_cid})
    saved(delivery, 'observation.json', {'task_id': old_cid, 'status': 'unknown',
        'correctness_passed': None, 'failure_code': 'delivery_incomplete'})
    saved(delivery, 'gate-receipt.json', {'allowed': False, 'pending_count': 0,
        'failed_attempts': 1, 'unknown_attempts': 1})
    proof = zero.capture_zero_account_proof(old_spec, old_delivery, old_binding,
        old_failure, tmp_path, tmp_path/'proof', require_nas=False)
    row = {'schema': zero.SCHEMA, 'old_comparison_id': old_cid, 'new_comparison_id': new_cid,
        'old_binding_ref': old_binding, 'new_binding_ref': new_binding,
        'old_plan_ref': old_plan_ref, 'new_plan_ref': new_plan_ref,
        'old_failure_ref': old_failure, 'zero_account_proof_ref': proof}
    body = {'comparisons': [old_spec], 'deliveries': [old_delivery]}
    new_workload = saved(tmp_path, 'new-run/workload.json', {
        'plan_id': canonical_hash(new_plan), 'item_id': item,
        'native_accounts': native, 'base_accounts': bases})
    new_spec = {**deepcopy(old_spec), 'comparison_id': new_cid,
                'campaign_id': canonical_hash(new_plan), 'plan_ref': logical(new_plan_ref),
                'workload_ref': logical(new_workload),
                'account_root': str(tmp_path/'new-run'/'_accounts'),
                'result_path': str(tmp_path/'new-run'/'result.json')}
    return row, body, new_spec, native, pool_root, account_root


def test_registered_preworker_failure_has_one_exact_frozen_successor(tmp_path):
    row, body, new_spec, _, _, _ = fixture(tmp_path)
    expected = (row['old_comparison_id'], row['new_comparison_id'], row['zero_account_proof_ref'])
    assert zero.validate_zero_account_successor(row, body, tmp_path) == expected
    assert zero.validate_zero_account_successor(row, body, tmp_path, new_spec=new_spec) == expected
    assert body['deliveries'][0]['status'] == 'blocked'


def test_old_gate_append_retains_frozen_zero_compute_prefix(tmp_path):
    row, body, _, _, _, _ = fixture(tmp_path)
    proof = read_json(row['zero_account_proof_ref']['path'])
    event = next(value for key,value in proof['archived'].items()
                 if key.startswith('compute_') and key.endswith('events.jsonl'))
    with Path(event['live_path']).open('ab') as stream:
        stream.write(b'{"later":"entry-upgrade"}\n')
    assert zero.validate_zero_account_successor(row, body, tmp_path)[0] == row['old_comparison_id']
    original = Path(event['live_path']).read_bytes()
    Path(event['live_path']).write_bytes(b'X'+original[1:])
    with pytest.raises(EvidenceError):
        zero.validate_zero_account_successor(row, body, tmp_path)


@pytest.mark.parametrize('change', ['source', 'ni', 'pairs', 'old_accounts',
                                    'pool_output', 'wrong_failure', 'archive', 'duplicate_delivery'])
def test_zero_account_successor_rejects_financial_or_history_changes(tmp_path, change):
    row, body, new_spec, _, pool_root, account_root = fixture(tmp_path)
    if change == 'source':
        plan = read_json(row['new_plan_ref']['path'])
        plan['source_identities'] = {'market': 'different'}
        row['new_plan_ref'] = saved(tmp_path, 'changed-plan.json', plan)
        row['new_comparison_id'] = 'campaign:'+canonical_hash(plan)+':AER243-01'
    elif change == 'ni':
        binding = read_json(row['new_binding_ref']['path'])
        jobs = read_json(binding['jobs_ref']['path'])
        job_ref = jobs['comparisons'][row['new_comparison_id']]['jobs']['candidate']
        job = read_json(job_ref['path'])
        job['scenarios'][0]['expected_identity']['role'] = 'replaced'
        jobs['comparisons'][row['new_comparison_id']]['jobs']['candidate'] = saved(tmp_path,'changed-job.json',job)
        binding['jobs_ref'] = saved(tmp_path,'changed-jobs.json',jobs)
        row['new_binding_ref'] = saved(tmp_path,'changed-binding.json',binding)
    elif change == 'pairs':
        new_spec['pairs']['pair-0'] = ['candidate', 'reverse']
    elif change == 'old_accounts':
        (account_root/'accounts').mkdir()
        (account_root/'accounts'/'actual-manifest.json').write_text('{}', encoding='utf-8')
    elif change == 'pool_output':
        (pool_root/'old-AER243-01-candidate').mkdir()
    elif change == 'wrong_failure':
        row['old_failure_ref'] = saved(tmp_path,'wrong-failure.json',{'status':'blocked'})
    elif change == 'archive':
        proof = read_json(row['zero_account_proof_ref']['path'])
        Path(proof['archived']['workload']['archive_ref']['path']).write_text('tampered', encoding='utf-8')
    else:
        body['deliveries'].append(deepcopy(body['deliveries'][0]))
    with pytest.raises((EvidenceError, KeyError, ValueError)):
        zero.validate_zero_account_successor(row, body, tmp_path,
                                             new_spec=new_spec if change == 'pairs' else None)
