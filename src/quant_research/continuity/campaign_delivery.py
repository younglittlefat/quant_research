"""Bind native campaign books to the existing task delivery contract.

Campaign plans remain the preregistration. No duplicate economic trials or
alternative lane state are created here.
"""
from pathlib import Path

import pandas as pd

from .contracts import require, verify_ref, runtime_identity
from .execution import prepare
from ..adapters.storage import read_json
from ..core.experiment import canonical_hash


def contract_binding(ledger, adapter):
    state = ledger.status()['state']; version = state['versions'][state['active_version']]
    mandate = version['mandate']; base_role = mandate['target']
    require(mandate['lane'] == adapter.lane and mandate['execution']['initial_cash'] == adapter.initial_cash,
            'campaign lane or capital differs from its central contract')
    require(base_role in mandate['benchmarks'], 'campaign has no authoritative Base provider')
    sessions = pd.DatetimeIndex(adapter.evaluation_sessions)
    require(len(sessions) >= 2 and sessions.is_unique and sessions.is_monotonic_increasing,
            'campaign needs the native complete execution calendar')
    require(getattr(adapter, 'account_tables', None), 'campaign must declare its native account tables')
    return {'version': state['active_version'], 'mandate_sha256': version['sha256'],
            'base_role': base_role, 'base_provider': mandate['benchmarks'][base_role],
            'sessions': [str(day.date()) for day in sessions],
            'required_tables': list(adapter.account_tables)}


def verify_contract(state, plan):
    binding = plan['delivery_contract']; number = binding['version']
    require(type(number) is int and 0 <= number < len(state['versions']), 'campaign contract version is absent')
    version = state['versions'][number]
    require(version['sha256'] == binding['mandate_sha256'], 'campaign central contract changed')
    mandate = version['mandate']
    require(mandate['lane'] == plan['lane'] and mandate['execution']['initial_cash'] == plan['initial_cash'] and
            mandate['target'] == binding['base_role'] and
            mandate['benchmarks'][binding['base_role']] == binding['base_provider'],
            'campaign Base or capital is not the frozen central contract')
    return mandate


def prepare_base(ledger, adapter, plan, experiment, native_accounts):
    """Prove an existing control equals Base, or prepare Base's own native books."""
    from ..runner import account_identity
    mandate = verify_contract(ledger.status()['state'], plan)
    binding = plan['delivery_contract']; provider = binding['base_provider']
    sessions = pd.DatetimeIndex(binding['sessions'])
    request = {'lane': plan['lane'], 'window': {'start': binding['sessions'][0], 'end': binding['sessions'][-1]},
               'execution': mandate['execution'], 'constraints': mandate['constraints'], 'mandate': mandate,
               'experiment': experiment.to_dict(), 'data_refs': provider.get('reference_refs', []),
               'runtime': runtime_identity()}
    for ref in request['data_refs']: verify_ref(ref, ledger.workspace)
    prepared = prepare(provider, request, ledger.workspace)
    require(prepared['sessions'].equals(sessions), 'campaign Base has a different complete cohort')
    require(prepared['adapter'].sources == adapter.sources and
            type(prepared['adapter']).__name__ == type(adapter).__name__,
            'campaign Base source or execution engine differs from native accounts')
    accounts = {}; work = {}; equivalences = {}
    for role, target, cost, delay, withdrawal in plan['account_jobs']:
        if target != 'candidate': continue
        name = 'base:'+role
        identity = account_identity(prepared['adapter'], prepared['targets'], prepared['details'],
            cost=cost, delay=delay, withdrawal=withdrawal,
            computation_files={**request['runtime'], 'provider': canonical_hash(provider)})
        # Targets, receipts, decisions, stateful sessions, capital, fees and
        # timing must all match. A role label alone never proves equivalence.
        comparable = {k:v for k,v in identity.items() if k != 'computation_files'}
        alias = next((key for key,row in native_accounts.items()
                      if {k:v for k,v in row['identity'].items() if k != 'computation_files'} == comparable), None)
        if alias is not None:
            accounts[name] = native_accounts[alias]
            equivalences[name] = {'native_role': alias, 'prepared_identity': identity}
        else:
            accounts[name] = {'identity': identity, 'account_id': canonical_hash(identity)}
            work[name] = {'prepared': prepared, 'cost': cost, 'delay': delay, 'withdrawal': withdrawal}
    return accounts, work, equivalences


def comparison_spec(state, plan_ref, workload_ref, account_root, workspace):
    from .delivery import candidate_identity
    plan = read_json(verify_ref(plan_ref, workspace)); mandate = verify_contract(state, plan)
    workload = read_json(verify_ref(workload_ref, workspace))
    require(plan.get('comparison_protocol') == 'descriptive_comparison_v1', 'campaign lacks its frozen delivery protocol')
    item = next((e for e in plan['experiments'] if e['item_id'] == workload['item_id']), None)
    require(item is not None and workload['plan_id'] == canonical_hash(plan), 'campaign workload belongs to another plan')
    jobs = plan['account_jobs']; native = workload['native_accounts']; bases = workload['base_accounts']
    require(set(native) == {row[0] for row in jobs}, 'campaign native roles differ from frozen account jobs')
    candidate_roles = [role for role,target,*_ in jobs if target == 'candidate']
    require(set(bases) == {'base:'+role for role in candidate_roles}, 'campaign lacks actual Base scenarios')
    for role,target,cost,delay,withdrawal in jobs:
        row = native[role]; identity = row['identity']
        require(canonical_hash(identity) == row['account_id'], 'campaign account address differs')
        require(identity['sources'] == plan['source_identities'] and identity['initial_cash'] == plan['initial_cash'] and
                (identity['cost'], identity['delay'], identity['withdrawal']) == (cost,delay,withdrawal),
                'campaign native execution differs from frozen job', role=role)
        require(identity['computation_files'] == workload['computation_files'] and
                all(plan['code_files'].get(k) == v for k,v in identity['computation_files'].items()),
                'campaign native computation differs from frozen source')
    pairs = {}
    for role,target,cost,delay,withdrawal in jobs:
        if target != 'candidate':
            match = next((name for name,key,c,d,w in jobs
                          if key == 'candidate' and (c,d,w) == (cost,delay,withdrawal)), None)
            require(match is not None, 'campaign control has no matching candidate scenario', role=role)
            pairs[role] = [match, role]
    for role in candidate_roles:
        name = 'base:'+role; row = bases[name]; identity = row['identity']
        require(canonical_hash(identity) == row['account_id'], 'campaign Base address differs')
        alias = workload['base_equivalences'].get(name)
        prepared_identity = alias['prepared_identity'] if alias else identity
        require(prepared_identity['computation_files'].get('provider') == canonical_hash(mandate['benchmarks'][mandate['target']]),
                'campaign Base provider differs from central contract')
        if alias:
            require(row == native.get(alias['native_role']) and
                    {k:v for k,v in identity.items() if k != 'computation_files'} ==
                    {k:v for k,v in prepared_identity.items() if k != 'computation_files'},
                    'campaign control equivalence to Base was not demonstrated')
        require(all(identity.get(k) == native[role]['identity'].get(k)
                    for k in ('sources','engine','initial_cash','cost','delay','withdrawal','execution_session',
                              'execution_units','slot_limit','account_window')),
                'campaign Base and candidate execution conditions differ')
        pairs[name] = [role, name]
    binding = plan['delivery_contract']; plan_id = canonical_hash(plan)
    return {'kind': 'campaign', 'comparison_id': 'campaign:'+plan_id+':'+item['item_id'],
            'campaign_id': plan_id, 'item_id': item['item_id'], 'plan_ref': plan_ref, 'workload_ref': workload_ref,
            'candidate_id': candidate_identity(item), 'formula_key': item['formula_key'], 'name': item['mechanism'],
            'provider_id': canonical_hash({'lane': plan['lane'], 'engine': native['candidate']['identity']['engine'],
                'strategy_key': plan['strategy_keys'][item['item_id']]}),
            'account_root': str(Path(account_root).resolve()), 'accounts': {**native, **bases},
            'candidate_role': 'candidate', 'candidate_accounts': candidate_roles,
            'base_role': binding['base_role'], 'pairs': pairs,
            'window': {'start': binding['sessions'][0], 'end': binding['sessions'][-1]},
            'sessions': binding['sessions'], 'required_tables': binding['required_tables'],
            'initial_cash': plan['initial_cash'], 'result_path': workload['result_path']}


def final_result(spec, workspace, *, result=None):
    result = read_json(Path(spec['result_path'])) if result is None else result
    require(result.get('status') == 'completed' and result.get('plan_id') == spec['campaign_id'] and
            result.get('item_id') == spec['item_id'] and result.get('delivery_comparison_id') == spec['comparison_id'],
            'campaign item has no matching completed result')
    return {**result['accounts'], **result['base_accounts']}
