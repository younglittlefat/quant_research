"""Continue a failed FSTA execution without relabelling its successful books.

This admits one reviewed execution correction, not arbitrary financial-version
compatibility. Original plans, account identities and failures remain readable.
"""
from copy import deepcopy
from pathlib import Path

from .contracts import require, verify_ref
from ..adapters.storage import RunStore, read_json, file_hash, json_value
from ..core.experiment import canonical_hash


WEIGHT_FILE = 'markets/weight_account.py'
OLD_WEIGHT = 'd2ee09593d6868833c84538c8757dc70b080f81986ac6b59c898d680753fb4f3'
NEW_WEIGHT = 'a08a8558ac3c2634be8276aa313520073c923ed515018431aa39be70aa34817a'


def validate(ref, plan, workspace, *, state=None):
    plan = json_value(plan)
    proof = read_json(verify_ref(ref, workspace))
    require(proof.get('schema') == 'native_weight_sell_recovery_v1' and proof.get('reason'),
            'unsupported account execution recovery')
    old = read_json(verify_ref(proof['plan_ref'], workspace))
    workload = read_json(verify_ref(proof['workload_ref'], workspace))
    failure = read_json(verify_ref(proof['failure_ref'], workspace))
    parent = 'campaign:'+canonical_hash(old)+':'+workload['item_id']
    require(failure.get('delivery_comparison_id') == parent and failure.get('status') == 'blocked'
            and 'UNDECLARED_SHORT_POSITION' in failure.get('reason', '')
            and failure.get('workload_ref') == proof['workload_ref'], 'recovery lacks the original execution failure')
    require(old['code_files'].get(WEIGHT_FILE) == OLD_WEIGHT and
            plan['code_files'].get(WEIGHT_FILE) == NEW_WEIGHT,
            'execution correction is not the reviewed original-rejection-only patch')
    require(workload['plan_id'] == canonical_hash(old) and len(old['experiments']) == 1,
            'recovery must retain the original single-candidate workload')
    excluded = {'code_files', 'delivery_contract', 'execution_recovery_ref'}
    require({k:v for k,v in old.items() if k not in excluded} ==
            {k:v for k,v in plan.items() if k not in excluded},
            'execution recovery changes research definitions, inputs, roles or statistics')
    before, after = old['delivery_contract'], plan['delivery_contract']
    require({k:v for k,v in before.items() if k not in ('version','mandate_sha256','base_provider')} ==
            {k:v for k,v in after.items() if k not in ('version','mandate_sha256','base_provider')},
            'execution recovery changes cohort, capital or delivery checks')
    a, b = before['base_provider'], after['base_provider']
    require(a['function'] == b['function'] and a['entrypoint']['sha256'] == b['entrypoint']['sha256']
            and {k:v for k,v in a['config'].items() if k != 'packet_ref'} ==
                {k:v for k,v in b['config'].items() if k != 'packet_ref'},
            'execution recovery changes Base code or configuration')
    packets = [read_json(verify_ref(p['config']['packet_ref'], workspace)) for p in (a,b)]
    require({k:v for k,v in packets[0].items() if k != 'runtime'} ==
            {k:v for k,v in packets[1].items() if k != 'runtime'},
            'execution recovery changes frozen signals, source scope or budgets')
    require({k:v['sha256'] for k,v in a['dependency_modules'].items()} ==
            {k:v['sha256'] for k,v in b['dependency_modules'].items()},
            'execution recovery changes signal dependency bytes')
    if state is not None:
        from .campaign_delivery import verify_contract
        ma, mb = verify_contract(state, old), verify_contract(state, plan)
        for key in ('target','execution','constraints','criteria','statistics','valuation_policy_refs'):
            require(ma.get(key) == mb.get(key), 'recovery changes central financial terms', field=key)
    root = Path(proof['account_root']).resolve()
    require(root == Path(proof['plan_ref']['path']).resolve().parent.parent/'_accounts',
            'recovery account root differs from original campaign')
    saved = proof.get('saved_accounts', {})
    require(saved and set(saved) <= workload['native_accounts'].keys(), 'recovery has no original saved native books')
    for role, row in saved.items():
        require({k:row[k] for k in ('account_id','identity')} == workload['native_accounts'][role],
                'recovery changes an original account identity', role=role)
        manifest = root/'accounts'/row['account_id']/'manifest.json'
        require(file_hash(verify_ref({'path':str(manifest),'sha256':row['manifest_sha256']}, workspace)) ==
                row['manifest_sha256'], 'recovery original manifest changed')
        require(read_json(manifest)['audit']['status'] == 'passed', 'recovery original account failed audit')
    actual = {p.parent.name for p in (root/'accounts').glob('*/manifest.json')}
    require(actual == {v['account_id'] for v in saved.values()}, 'recovery omits an already saved account')
    require(proof.get('validation_refs'), 'recovery requires correction validation evidence')
    for item in proof['validation_refs']: verify_ref(item, workspace)
    return proof, parent


def equivalent(old, current):
    """Signals and economics are exact; the old computation label stays old."""
    require(old['engine'] == current['engine'] == 'SignalFSTA', 'unsupported recovery account engine')
    skip = {'computation_files','execution_session'}
    require({k:v for k,v in old.items() if k not in skip} ==
            {k:v for k,v in current.items() if k not in skip}, 'recovery account inputs or output identities differ')
    require(old['computation_files'].get(WEIGHT_FILE) == OLD_WEIGHT and
            current['computation_files'].get(WEIGHT_FILE) == NEW_WEIGHT and
            {k:v for k,v in old['computation_files'].items() if k != WEIGHT_FILE} ==
            {k:v for k,v in current['computation_files'].items() if k != WEIGHT_FILE},
            'recovery changes another account computation dependency')
    a,b = old['execution_session'],current['execution_session']
    require(set(a) == set(b) == {'signal_packet_sha256','signal_provider_sha256'} and
            a['signal_provider_sha256'] == b['signal_provider_sha256'], 'unsupported recovery execution session change')


def reuse(ref, plan, proposed, cache, workspace):
    proof, _ = validate(ref, plan, workspace)
    result = deepcopy(proposed)
    old_cache = RunStore(proof['account_root'])
    for role,row in proof['saved_accounts'].items():
        equivalent(row['identity'], proposed[role]['identity'])
        old_cache.load_account(row['account_id'], row['identity'], required=True)
        cache.copy_account_from(old_cache, row['account_id'], row['identity'])
        result[role] = {k:row[k] for k in ('account_id','identity')}
    return result


def validate_inventory(ref, plan, workload, workspace, state):
    proof, parent = validate(ref, plan, workspace, state=state)
    original = read_json(verify_ref(proof['workload_ref'], workspace))
    current = workload['current_native_accounts']
    require(set(current) == set(workload['native_accounts']) == set(original['native_accounts']),
            'recovery changes the native role inventory')
    for role,row in workload['native_accounts'].items():
        proposed = current[role]
        require(canonical_hash(proposed['identity']) == proposed['account_id'] and
                proposed['identity']['computation_files'] == workload['computation_files'],
                'recovery current identity is invalid')
        if role in proof['saved_accounts']:
            require(row == original['native_accounts'][role], 'recovery relabelled a saved account')
            equivalent(row['identity'], proposed['identity'])
        else:
            require(row == proposed, 'missing accounts must use the actual new computation identity')
    return parent


def comparison_identities(spec, workspace):
    """Compare economic conditions after proof, while books retain their real IDs."""
    plan = read_json(verify_ref(spec['plan_ref'], workspace))
    workload = read_json(verify_ref(spec['workload_ref'], workspace))
    parent = validate_inventory(plan['execution_recovery_ref'], plan, workload, workspace, None)
    require(parent == spec['recovery_of'] and
            spec['accounts'] == {**workload['native_accounts'], **workload['base_accounts']},
            'recovery comparison differs from its verified workload')
    result = {role:row['identity'] for role,row in workload['current_native_accounts'].items()}
    for role,row in workload['base_accounts'].items():
        alias = workload['base_equivalences'].get(role)
        result[role] = result[alias['native_role']] if alias else row['identity']
    return result
