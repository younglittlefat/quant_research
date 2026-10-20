"""One exact Original42/2025 signed-jobs-v2 transport; no generic exception."""
from pathlib import Path

from .contracts import require
from .session import require_session, register_campaign, register_campaign_comparison
from .provider_binding import require_binding, require_native_pool_account_storage, reference
from .provider_pool import _comparison_models
from ..adapters.storage import RunStore, file_hash, write_json, read_json
from ..core.experiment import canonical_hash
from ..runner import account_identity


def _dispatch_groups(job_map, directions, expected, models, variants):
    """Only already-signed same-ref, same-model, whole-three-NI aliases."""
    groups = {}
    for direction in directions:
        key = canonical_hash(job_map[direction])
        rows = [expected[direction + ':' + variant] for variant in variants]
        require(all(row['account_id'] == canonical_hash(row['identity']) for row in rows),
                'original42 alias inventory full NI address differs', direction=direction)
        vector = tuple(row['account_id'] for row in rows)
        if key in groups:
            group = groups[key]
            require(job_map[direction] == job_map[group['representative']] and
                    models[direction] == group['model'] and vector == group['NI_vector'],
                    'original42 same-ref alias changed model or complete three-scenario NI',
                    direction=direction)
            group['directions'].append(direction)
        else:
            groups[key] = {'representative': direction, 'model': models[direction],
                           'NI_vector': vector, 'directions': [direction]}
    seen = {}
    for group in groups.values():
        for aid in group['NI_vector']:
            require(aid not in seen,
                    'original42 duplicate NI across distinct signed job refs or partial scenarios',
                    direction=group['representative'], first_direction=seen.get(aid), account_id=aid)
            seen[aid] = group['representative']
    representatives = [group['representative'] for group in groups.values()]
    return {'representatives': representatives,
            'aliases': {group['representative']: group['directions'] for group in groups.values()},
            'job_refs': [job_map[direction] for direction in representatives]}

def _signed_jobs(ledger, spec, prepared_by_direction, cache, shared_cache, body, state):
    from .trend54_original42_contract import (
        WINDOW, VARIANTS, TABLES, roles, validate_inventory, _read)
    validate_inventory(spec, body, state, ledger.workspace)
    binding, pool, inventory = require_binding(
        body, ledger.mandate(state), ledger.workspace, dispatch=True)
    require(inventory['schema'] == 'native_provider_execution_jobs_v2' and
            spec['comparison_id'] in inventory['comparisons'],
            'original42 requires its signed v2 comparison')
    group = inventory['comparisons'][spec['comparison_id']]
    directions = list(dict.fromkeys(role.rsplit(':', 1)[0] for role in roles()))
    require(set(group['jobs']) == set(directions) and
            set(prepared_by_direction) == set(directions),
            'all fourteen original directions need actual prepare and signed jobs')
    models = _comparison_models(group, inventory['schema'])
    primary = group['model_key']
    historical_models = {models[d] for d in directions if d != 'base'}
    require(primary == binding['closure_group']['model_key'] and
            primary in historical_models and models['base'] not in historical_models,
            'original Historical model set and true deployed Base require distinct approved compute models')
    require_native_pool_account_storage(
        Path(spec['result_path']).parent, cache.root, shared_cache)
    expected = {}
    for direction in directions:
        prepared = prepared_by_direction[direction]
        require(set(('adapter', 'targets', 'details')) <= set(prepared),
                'original direction lacks actual prepared data', direction=direction)
        adapter = prepared['adapter']
        require(type(adapter).__name__ ==
                ('PeriodTrend' if direction == 'base' else 'HistoricalPublicAccount'),
                'original42 adapter engine differs', direction=direction)
        if direction != 'base':
            require(type(adapter.inner).__name__ == 'HistoricalWeightAccount',
                    'original historical execution-open inner engine differs',
                    direction=direction)
        job = _read(group['jobs'][direction], ledger.workspace)
        require(job['schema'] == 'provider_pool_job_v1' and
                job['model_key'] == models[direction] and
                job['lane'] == 'trend_following' and
                job['request']['lane'] == 'trend_following' and
                job['request']['window'] == WINDOW and
                job['request']['execution']['initial_cash'] == 100000. and
                job['request']['mandate']['purpose'] == 'research' and
                job['computation_mode'] == 'continuity' and
                job['selection'] is None,
                'original provider job changed engine, scope or identity mode',
                direction=direction)
        require(len(job['scenarios']) == 3 and
                [s['name'] for s in job['scenarios']] == [v[0] for v in VARIANTS],
                'original three scenario order changed', direction=direction)
        for scenario, (variant, cost, delay) in zip(job['scenarios'], VARIANTS):
            role = direction + ':' + variant
            row = spec['accounts'][role]; identity = row['identity']
            require((scenario['cost'], scenario['delay'], scenario['withdrawal']) ==
                    (cost, delay, False) and
                    scenario['expected_identity'] == identity and
                    row['account_id'] == canonical_hash(identity) and
                    identity['computation_files'] ==
                    {**job['request']['runtime'], 'provider': canonical_hash(job['provider'])},
                    'signed scenario differs from original full NI', role=role)
            actual = account_identity(adapter, prepared['targets'], prepared['details'],
                cost=cost, delay=delay, withdrawal=False,
                computation_files=identity['computation_files'])
            require(actual == identity and canonical_hash(actual) == canonical_hash(identity),
                    'actual prepared original role differs from frozen NI',
                    role=role)
            expected[role] = row
        adapter.preflight(prepared['targets'], prepared['details'])
    require(set(expected) == set(roles()) and spec['required_tables'] == TABLES,
            'original forty-two complete accounts/tables changed')
    dispatch = _dispatch_groups(group['jobs'], directions, expected, models,
                                [v[0] for v in VARIANTS])
    return binding, pool, group['jobs'], directions, expected, dispatch


def execute_registered42_pool(ledger, spec, prepared_by_direction, cache, events, *,
                              shared_cache=None, Root_money_authorized=False):
    """Registered original M segment; save N and publication remain separate."""
    from .trend54_original42_contract import roles, VARIANTS, TABLES, validate_inventory, _read
    require(Root_money_authorized is True,
            'default STOP: actual Root financial request is required')
    state = ledger.status()['state']; ledger._preflight(state)
    body = require_session(ledger, state, batch=True)
    validate_inventory(spec, body, state, ledger.workspace)
    registered = [s for s in body['comparisons']
                  if s.get('comparison_id') == spec['comparison_id']]
    require(registered == [spec] and
            Path(spec['account_root']).resolve() == cache.root.resolve(),
            'register exact complete original42 inventory before account work')
    binding, pool, job_map, directions, expected, dispatch = _signed_jobs(
        ledger, spec, prepared_by_direction, cache, shared_cache, body, state)
    representatives, aliases = dispatch['representatives'], dispatch['aliases']
    saved = {}

    def validate(outcome):
        result = _read(outcome['result_ref'], ledger.workspace)
        require(result['schema'] == 'provider_pool_job_result_v1' and
                result['status'] == 'completed_compute_only',
                'original42 worker did not close its compute job')
        matching = [d for d in representatives if job_map[d] == result['job_ref']]
        require(len(matching) == 1, 'worker returned another original42 representative job')
        representative = matching[0]
        require(set(result['accounts']) == {v[0] for v in VARIANTS},
                'worker omitted an original scenario', direction=representative)
        source = RunStore(Path(outcome['result_ref']['path']).parent)
        checked = {}
        for variant, _, _ in VARIANTS:
            representative_role = representative + ':' + variant
            row = expected[representative_role]; account = result['accounts'][variant]
            require(account['account_id'] == row['account_id'] and
                    account['identity'] == row['identity'] and
                    canonical_hash(account['identity']) == row['account_id'],
                    'worker changed original full account identity', role=representative_role)
            tables, manifest = source.load_account(
                row['account_id'], row['identity'], required=True)
            manifest_path = source.root/'accounts'/row['account_id']/'manifest.json'
            require(file_hash(manifest_path) == account['manifest_sha256'] and
                    set(tables) == set(TABLES) and manifest['identity'] == row['identity'],
                    'worker account table or manifest differs', role=representative_role)
            for direction in aliases[representative]:
                role = direction + ':' + variant
                alias_row = expected[role]
                require(alias_row['account_id'] == row['account_id'] and
                        canonical_hash(alias_row['identity']) == canonical_hash(row['identity']),
                        'logical alias full NI changed after pre-dispatch checks', role=role)
                prepared = prepared_by_direction[direction]
                audit = prepared['adapter'].audit(
                    tables, prepared['targets'], alias_row['identity']['cost'])
                require(audit == manifest['audit'] == account['audit'] and
                        audit['status'] == 'passed',
                        'original per-account native audit differs', role=role)
                checked[role] = {'identity': alias_row['identity'], 'audit': audit,
                                 'tables': manifest['tables']}
            cache.copy_account_from(source, row['account_id'], row['identity'])
            for direction in aliases[representative]:
                role = direction + ':' + variant
                saved[role] = (account if direction == representative else
                               {**account, 'reused': True, 'cache_origin': 'run'})
        proof = (Path(pool.envelope['output_root']) / result['job_id'] /
                 'original42-parent-validation.json')
        write_json(proof, {'schema': 'original42_pool_parent_validation_v1',
            'status': 'passed', 'comparison_id': spec['comparison_id'],
            'representative_direction': representative,
            'logical_directions': aliases[representative],
            'roles': checked, 'research_closure': False})
        return {'correctness_passed': True, 'observation_complete': True,
                'validation_ref': reference(proof)}

    result = pool.run(dispatch['job_refs'], validate=validate, pilot=binding['pilot'])
    require(result['requested'] == result['submitted'] == len(representatives) and
            len(result['results']) == len(representatives) and
            not result.get('dispatch_stopped_reason') and
            all(row['status'] == 'completed' and row['gate_decision']['allowed']
                for row in result['results']) and set(saved) == set(roles()),
            'original42 pool stopped; preserve every partial output')
    daily = {}; references = {}; computed = set(); appeared = set()
    for role in roles():
        row = expected[role]; aid = row['account_id']
        tables, _ = cache.load_account(aid, row['identity'], required=True)
        account = saved[role]
        daily[role] = tables['daily_equity']; references[role] = account
        appeared.add(aid)
        if account['reused'] is False:
            computed.add(aid)
        events.event('account_result', account_id=aid,
            new_accounts=int(account['reused'] is False),
            reused_accounts=int(account['reused'] is True))
    return daily, references, {'computed_ids': sorted(computed),
        'reused_only_ids': sorted(appeared - computed),
        'unique_ids': sorted(appeared),
        'logical_direction_slots': len(directions), 'logical_role_slots': len(roles()),
        'unique_job_ref_count': len(representatives),
        'dispatched_job_count': result['submitted'],
        'logical_directions_by_representative': aliases}

def register_and_execute42_pool(ledger, *, plan_ref, workload_ref, account_root,
                                prepared_by_direction, cache, events,
                                shared_cache=None, Root_money_authorized=False):
    """Callable finite M entry; caller freezes original plan/workload first."""
    from .trend54_original42_contract import comparison_spec, validate_inventory
    require(Root_money_authorized is True,
            'default STOP: actual Root financial request is required')
    state = ledger.status()['state']; ledger._preflight(state)
    body = require_session(ledger, state, batch=True)
    spec = comparison_spec(state, plan_ref, workload_ref, account_root, ledger.workspace)
    validate_inventory(spec, body, state, ledger.workspace)
    _signed_jobs(ledger, spec, prepared_by_direction, cache, shared_cache, body, state)
    register_campaign(ledger, plan_ref=plan_ref)
    registered = register_campaign_comparison(
        ledger, plan_ref=plan_ref, workload_ref=workload_ref, account_root=account_root)
    require(registered == spec, 'registered Original42 comparison changed')
    return registered, execute_registered42_pool(
        ledger, registered, prepared_by_direction, cache, events,
        shared_cache=shared_cache, Root_money_authorized=Root_money_authorized)
