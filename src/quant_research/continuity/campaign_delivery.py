"""Bind native campaign books to the existing task delivery contract.

Campaign plans remain the preregistration. No duplicate economic trials or
alternative lane state are created here.
"""
from pathlib import Path

import pandas as pd

from .contracts import require, verify_ref, runtime_identity
from .execution import prepare, execution_sources, session_identity
from ..adapters.storage import read_json, file_hash
from ..core.experiment import canonical_hash


def contract_binding(ledger, adapter, *, frozen=None):
    state = ledger.status()['state']; version = state['versions'][state['active_version']]
    mandate = version['mandate']; base_role = mandate['target']
    require(mandate['lane'] == adapter.lane and mandate['execution']['initial_cash'] == adapter.initial_cash,
            'campaign lane or capital differs from its central contract')
    require(base_role in mandate['benchmarks'], 'campaign has no authoritative Base provider')
    sessions = pd.DatetimeIndex(adapter.evaluation_sessions)
    require(len(sessions) >= 2 and sessions.is_unique and sessions.is_monotonic_increasing,
            'campaign needs the native complete execution calendar')
    require(getattr(adapter, 'account_tables', None), 'campaign must declare its native account tables')
    binding = {'version': state['active_version'], 'mandate_sha256': version['sha256'],
            'base_role': base_role, 'base_provider': mandate['benchmarks'][base_role],
            'sessions': [str(day.date()) for day in sessions],
            'required_tables': list(adapter.account_tables)}
    if mandate['purpose'] == 'research':
        from .session import load_session
        task, _, _ = load_session(ledger, state=state, materialize_accounts=False)
        if task.get('completion_contract', {}).get('implementation_checks'):
            binding['implementation_checks'] = True
    if frozen is not None:
        verify_contract(state, frozen)
        previous = frozen['delivery_contract']
        if previous['version'] != binding['version']:
            require(previous['mandate_sha256'] == binding['mandate_sha256'] and
                    {k:v for k,v in previous.items() if k != 'version'} ==
                    {k:v for k,v in binding.items() if k != 'version'},
                    'campaign central contract changed beyond runtime version')
            ledger._preflight(state)
            # The original plan remains immutable. Runner still compares every
            # source, code file and other plan field before reusing any account.
            return previous
    return binding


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


def prepare_base(ledger, adapter, plan, experiment, native_accounts, *, current_native_accounts=None,
                 signed_execution_fields=None):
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
    # Over independent role providers the candidate's own adapter is the native execution engine.
    from ..runner import role_adapter
    engine = role_adapter(adapter, 'candidate')
    require(execution_sources(prepared['adapter']) == execution_sources(engine) and
            type(prepared['adapter']).__name__ == type(engine).__name__,
            'campaign Base source or execution engine differs from native accounts')
    require(session_identity(prepared) == session_identity({'adapter': engine}),
            'campaign Base execution session differs from native accounts')
    accounts = {}; work = {}; equivalences = {}
    for role, target, cost, delay, withdrawal in plan['account_jobs']:
        if target != 'candidate': continue
        name = 'base:'+role
        identity = account_identity(prepared['adapter'], prepared['targets'], prepared['details'],
            cost=cost, delay=delay, withdrawal=withdrawal,
            computation_files={**request['runtime'], 'provider': canonical_hash(provider)})
        if signed_execution_fields is not None:
            fields = signed_execution_fields[role]
            require(not identity.keys() & fields.keys(), 'signed Base identity fields overlap the provider identity')
            identity.update(fields)
        # Targets, receipts, decisions, stateful sessions, capital, fees and
        # timing must all match. A role label alone never proves equivalence.
        comparable = {k:v for k,v in identity.items() if k != 'computation_files'}
        alias = next((key for key,row in (current_native_accounts or native_accounts).items()
                      if {k:v for k,v in row['identity'].items() if k != 'computation_files'} == comparable), None)
        if alias is not None:
            accounts[name] = native_accounts[alias]
            equivalences[name] = {'native_role': alias, 'prepared_identity': identity}
        else:
            require(signed_execution_fields is None, 'signed Base execution must alias a registered accounting role')
            accounts[name] = {'identity': identity, 'account_id': canonical_hash(identity)}
            work[name] = {'prepared': prepared, 'cost': cost, 'delay': delay, 'withdrawal': withdrawal}
    return accounts, work, equivalences


def comparison_spec(state, plan_ref, workload_ref, account_root, workspace):
    from .delivery import candidate_identity
    plan = read_json(verify_ref(plan_ref, workspace))
    if plan.get('schema') == 'formed_service_campaign_v1':
        from .formed_service_delivery import comparison_spec as formed_spec
        return formed_spec(state, plan_ref, workload_ref, account_root, workspace)
    if 'trend54_original42_ref' in plan:
        from .trend54_original42_contract import comparison_spec as original42_spec
        return original42_spec(state, plan_ref, workload_ref, account_root, workspace)
    mandate = verify_contract(state, plan)
    workload = read_json(verify_ref(workload_ref, workspace))
    require(plan.get('comparison_protocol') == 'descriptive_comparison_v1', 'campaign lacks its frozen delivery protocol')
    item = next((e for e in plan['experiments'] if e['item_id'] == workload['item_id']), None)
    require(item is not None and workload['plan_id'] == canonical_hash(plan), 'campaign workload belongs to another plan')
    jobs = plan['account_jobs']; native = workload['native_accounts']; bases = workload['base_accounts']
    recovery_of = None
    if plan.get('execution_recovery_ref'):
        from .campaign_recovery import validate_inventory
        recovery_of = validate_inventory(plan['execution_recovery_ref'], plan, workload, workspace, state)
    current_native = workload['current_native_accounts'] if recovery_of else native
    require(set(native) == {row[0] for row in jobs}, 'campaign native roles differ from frozen account jobs')
    candidate_roles = [role for role,target,*_ in jobs if target == 'candidate']
    require(set(bases) == {'base:'+role for role in candidate_roles}, 'campaign lacks actual Base scenarios')
    # A native campaign's candidate account is 'candidate'; over role providers it is the first
    # candidate job, its normal execution ('candidate:normal').
    candidate_role = 'candidate' if 'candidate' in native else candidate_roles[0]
    for role,target,cost,delay,withdrawal in jobs:
        row = native[role]; identity = row['identity']
        require(canonical_hash(identity) == row['account_id'], 'campaign account address differs')
        sources = plan.get('role_source_identities', {}).get(target, plan['source_identities'])
        require(identity['sources'] == sources and identity['initial_cash'] == plan['initial_cash'] and
                (identity['cost'], identity['delay'], identity['withdrawal']) == (cost,delay,withdrawal),
                'campaign native execution differs from frozen job', role=role)
        current_identity = current_native[role]['identity']
        require(current_identity['computation_files'] == workload['computation_files'] and
                all(plan['code_files'].get(k) == v for k,v in current_identity['computation_files'].items()),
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
                    {k:v for k,v in current_native[alias['native_role']]['identity'].items() if k != 'computation_files'} ==
                    {k:v for k,v in prepared_identity.items() if k != 'computation_files'},
                    'campaign control equivalence to Base was not demonstrated')
        source_key = 'execution_sources' if 'execution_sources' in identity else 'sources'
        require(all(identity.get(k) == native[role]['identity'].get(k)
                    for k in (source_key,'engine','initial_cash','cost','delay','withdrawal','execution_session',
                              'execution_units','slot_limit','account_window','cost_policy','slippage_bps',
                              'minimum_rebalance_notional')),
                'campaign Base and candidate execution conditions differ')
        pairs[name] = [role, name]
    binding = plan['delivery_contract']; plan_id = canonical_hash(plan)
    return {'kind': 'campaign', 'comparison_id': 'campaign:'+plan_id+':'+item['item_id'],
            **({'recovery_of':recovery_of} if recovery_of else {}),
            'mandate_sha256': binding['mandate_sha256'],
            'campaign_id': plan_id, 'item_id': item['item_id'], 'plan_ref': plan_ref, 'workload_ref': workload_ref,
            'candidate_id': candidate_identity(item), 'formula_key': item['formula_key'], 'name': item['mechanism'],
            'provider_id': canonical_hash({'lane': plan['lane'], 'engine': native[candidate_role]['identity']['engine'],
                'strategy_key': plan['strategy_keys'][item['item_id']]}),
            'account_root': str(Path(account_root).resolve()), 'accounts': {**native, **bases},
            'candidate_role': candidate_role, 'candidate_accounts': candidate_roles,
            'base_role': binding['base_role'], 'pairs': pairs,
            'window': {'start': binding['sessions'][0], 'end': binding['sessions'][-1]},
            'sessions': binding['sessions'], 'required_tables': binding['required_tables'],
            'initial_cash': plan['initial_cash'], 'result_path': workload['result_path']}


def final_result(spec, workspace, *, result=None, result_ref=None, session=None, store=None):
    """Bind account references for the original campaign's frozen audit checks."""
    result = read_json(Path(spec['result_path'])) if result is None else result
    if 'formed_service_study' in spec:
        from .formed_service_delivery import verified_accounts
        accounts = verified_accounts(spec, workspace)
        require(result.get('status') == 'completed' and result.get('delivery_comparison_id') == spec['comparison_id']
                and result.get('run_id') == read_json(verify_ref(spec['workload_ref'],workspace))['run_id']
                and result.get('accounts') == accounts and result.get('deployment_allowed') is False,
                'formed campaign publication differs from its registered accounts')
        return accounts
    if 'service_supersession' in result:
        # The current result exposes new books. Only the frozen review uses old NI,
        # audit and gate fields, after verifying the active successor and its scope.
        from ..adapters.central import CentralStore
        from quant_research_backtest_service.historical_replacement import read_active_replacement

        cid = spec['comparison_id']
        layer = result['service_supersession']
        pointer = (session or {}).get('service_supersessions', {}).get(cid)
        require(pointer and result_ref and layer['original_comparison_sha256'] == canonical_hash(spec)
                and Path(layer['original_result_path']) == Path(spec['result_path']),
                'frozen campaign audit lacks its active historical replacement')
        review_sha = layer['original_economic_review_ref']['sha256']
        review_ref = next((row['economic_review_ref'] for row in session['deliveries']
                           if row.get('comparison_id') == cid and row['status'] == 'completed'
                           and row.get('economic_review_ref', {}).get('sha256') == review_sha), None)
        require(review_ref, 'frozen campaign audit lacks its original economic review')
        verified, binding = read_active_replacement(
            pointer, result_ref=result_ref, comparison_id=cid, lane=session['lane'], task_id=session['run_id'],
            original_plan_ref=spec['plan_ref'], original_review_ref=review_ref,
            store=store if store is not None else CentralStore())
        require(verified == result, 'frozen campaign audit active result differs from delivery')
        result = binding['original']
    require(result.get('status') == 'completed' and result.get('plan_id') == spec['campaign_id'] and
            result.get('item_id') == spec['item_id'] and result.get('delivery_comparison_id') == spec['comparison_id'],
            'campaign item has no matching completed result')
    if 'trend54_original42_ref' in spec:
        from .trend54_original42_contract import validate_final
        validate_final(spec, result, workspace)
    absence = spec['accounts'][spec['candidate_role']]['identity'].get('implementation_check', {}).get('historical_absence')
    if absence:
        qualification = result.get('qualification', {})
        require(result.get('deployment_allowed') is False and
                qualification.get('comparison_protocol') == 'descriptive_comparison_v1' and
                qualification.get('original_required_participation_passed') is False and
                qualification.get('historical_absent_required_instruments') == absence['required_instruments'],
                'historical result cannot erase unmet original participation')
    conditional = spec['accounts'][spec['candidate_role']]['identity'].get('implementation_check', {}).get('conditional_observation')
    if conditional:
        from .implementation import conditional_observation_matches
        qualification = result.get('qualification', {})
        require(result.get('deployment_allowed') is False and result.get('deployment_qualified') is False and
                result.get('full_candidate_replay_allowed') is False and
                result.get('descriptive_comparison_complete') is True and
                result.get('original_required_participation_passed') is False and
                qualification.get('original_required_participation_passed') is False and
                result.get('conditional_observations') == qualification.get('conditional_observations') and
                result.get('conditional_observations', {}).get('candidate') == conditional,
                'conditional result cannot erase original failure or grant qualification')
        for role in spec['candidate_accounts']:
            require(conditional_observation_matches(spec['accounts'][role]['identity']['implementation_check'],
                    result.get('required_sleeve_participation', {}).get(role, {})),
                    'conditional result lacks exact saved participation observation', role=role)
    return {**result['accounts'], **result['base_accounts']}


def _signed_service_old_jobs(descriptor, trial_id, definition_sha256):
    """Read the original engineering queue, including later corrected-plan jobs."""
    from ..adapters.central import CentralStore

    store = CentralStore(prefix=descriptor['store_prefix'], archive_root=descriptor['archive_root'])
    with store.connection() as connection, connection.cursor() as cursor:
        cursor.execute('SET TRANSACTION READ ONLY')
        cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT')
        cursor.execute(f'SELECT run_id,sha256,body FROM {store.prefix}backtest_job '
                       "WHERE environment=%s AND JSON_UNQUOTE(JSON_EXTRACT(body,'$.trial_id'))=%s "
                       "AND JSON_UNQUOTE(JSON_EXTRACT(body,'$.definition_sha256'))=%s",
                       (descriptor['environment'], trial_id, definition_sha256))
        jobs = cursor.fetchall()
    decoded = []
    for run_id, digest, raw in jobs:
        from quant_research_backtest_service.protocol import parse_json
        job = parse_json(raw)
        require(canonical_hash(job) == digest and job['run_id'] == run_id,
                'signed service queue integrity differs')
        decoded.append(job)
    return decoded


def _signed_service_repair_scope(signed_ref, old_ref, new_ref, body, workspace):
    """Verify a frozen service plan and the actual absence of its old job/books."""
    from ..core.nas_paths import resolved_nas_unc

    evidence = read_json(verify_ref(signed_ref, workspace))
    names = {'schema', 'task_id', 'old_plan_ref', 'new_plan_ref', 'old_service_plan_ref',
             'new_service_plan_ref', 'old_service_admission_ref', 'new_service_admission_ref',
             'old_service_descriptor_ref', 'new_service_descriptor_ref', 'failure_log_ref',
             'account_root'}
    require(set(evidence) == names and evidence['schema'] == 'signed_service_preaccount_absence_v1'
            and evidence['task_id'] == body['run_id'] and evidence['old_plan_ref'] == old_ref
            and evidence['new_plan_ref'] == new_ref, 'signed service repair evidence differs')
    old = read_json(verify_ref(old_ref, workspace))
    new = read_json(verify_ref(new_ref, workspace))
    suites = []
    refs = [signed_ref, evidence['failure_log_ref']]
    verify_ref(evidence['failure_log_ref'], workspace)
    descriptors = []
    for side, native in (('old', old), ('new', new)):
        plan_ref = evidence[side+'_service_plan_ref']
        admission_ref = evidence[side+'_service_admission_ref']
        descriptor_ref = evidence[side+'_service_descriptor_ref']
        service = read_json(verify_ref(plan_ref, workspace))
        admission = read_json(verify_ref(admission_ref, workspace))
        descriptor = read_json(verify_ref(descriptor_ref, workspace))
        refs.extend((plan_ref, admission_ref, descriptor_ref))
        suite = native.get('signed_suite', {})
        require(service.get('runner') == 'trend_round' and service.get('lane') == native['lane'] == body['lane']
                and service.get('task_id') == body['run_id'] and 'research' in service.get('principals', [])
                and suite == {'trial_id': service['trial_id'],
                              'candidate_role': suite.get('candidate_role'),
                              'definition_sha256': service['definition_sha256'],
                              'plan_sha256': canonical_hash(service),
                              'build_sha256': service['build_sha256']}
                and native['initial_cash'] == service['execution']['initial_cash']
                and service['execution']['cohort'] in ('continuous', *(f'cash_start_{year}' for year in range(2020, 2027)))
                and any(account['role'] == suite['candidate_role'] and
                        account['cohort'] == service['execution']['cohort']
                        for account in service['accounts']),
                'signed service repair plan differs from the native campaign')
        config = native['delivery_contract']['base_provider']['config']
        runtime_ref, definition_ref = config['runtime_ref'], config['definition_ref']
        require(all(service['execution'][key] ==
                    {name: ref[name] for name in ('sha256', 'bytes')}
                    for key, ref in (('runtime_ref', runtime_ref), ('definition_ref', definition_ref)))
                and config['role'] == 'family_mix',
                'signed service repair changed the frozen runtime or definition')
        runtime = read_json(verify_ref(runtime_ref, workspace))
        verify_ref(definition_ref, workspace)
        cohort = service['execution']['cohort']
        days = (runtime['dates'] if cohort == 'continuous' else
                [day for day in runtime['dates'] if day.startswith(cohort[-4:])])
        require(days == native['delivery_contract']['sessions'],
                'signed service cohort differs from the native execution calendar')
        approved = [entry for entry in admission.get('plans', [])
                    if all(entry.get(key) == service.get(key) for key in
                           ('trial_id', 'task_id', 'lane', 'definition_sha256', 'plan_revision'))]
        require(len(approved) == 1 and admission.get('release_evidence', {}).get('build_sha256') == service['build_sha256']
                and Path(plan_ref['path']).parent.parent == Path(admission['release']),
                'signed service repair lacks exact operator-approved plan')
        from quant_research_backtest_service.protocol import receipt_identity
        authority = receipt_identity(descriptor)
        descriptor_fields = {'schema', 'environment', 'store_prefix', 'archive_root', 'work_root',
                             'build_sha256', *authority, 'port'}
        require(set(descriptor) == descriptor_fields and descriptor['schema'] == 'signed_service_public_descriptor_v1'
                and descriptor['environment'] == 'engineering' and
                descriptor['build_sha256'] == service['build_sha256'] and
                resolved_nas_unc(descriptor['archive_root']) is not None and
                resolved_nas_unc(descriptor['work_root']) is not None and
                all(isinstance(value, str) and value for value in authority.values()),
                'signed service descriptor is not the public engineering scope')
        # The public projection must identify the installed release's real queue.
        # Never archive or return installation.json, which names private key material.
        installation = read_json(Path(admission['release'])/'installation.json')
        require(all(descriptor[key] == installation[key] for key in
                    ('environment', 'store_prefix', 'archive_root', 'work_root',
                     'build_sha256', 'port')),
                'signed service descriptor points to another engineering installation')
        suites.append(service); descriptors.append(descriptor)
    require(all(suites[0][key] == suites[1][key] for key in
                ('trial_id', 'task_id', 'lane', 'definition_sha256', 'execution', 'accounts')) and
            all(descriptors[0][key] == descriptors[1][key] for key in
                ('environment', 'store_prefix', 'archive_root', 'work_root')),
            'signed service repair changed trial, financial plan or queue namespace')
    root = Path(old_ref['path']).resolve().parent
    item = old['experiments'][0]['item_id']
    workload_path = root/'items'/item/'workload.json'
    require(root.name == item and workload_path.is_file() and
            Path(evidence['account_root']).resolve() == (root.parent/'_accounts').resolve() and
            resolved_nas_unc(evidence['account_root']) is not None,
            'signed service repair does not name the actual original account root')
    workload = read_json(workload_path)
    require(workload.get('item_id') == item and workload.get('plan_id') == canonical_hash(old) and
            Path(workload.get('result_path', '')).resolve() == (root/'items'/item/'result.json').resolve() and
            workload.get('native_accounts') and workload.get('base_accounts') and
            workload.get('base_equivalences'), 'signed service old workload differs from its frozen plan')
    accounts = {**workload['native_accounts'], **workload['base_accounts']}
    require(all(row['account_id'] == canonical_hash(row['identity']) for row in accounts.values()) and
            all(alias['native_role'] in workload['native_accounts'] and
                accounts[role] == workload['native_accounts'][alias['native_role']]
                for role, alias in workload['base_equivalences'].items()),
            'signed service old workload account identities or aliases differ')
    account_root = Path(evidence['account_root'])
    require(not any((account_root/'accounts'/row['account_id']).exists() for row in accounts.values()) and
            not (root/'items'/item/'result.json').exists(),
            'signed service repair cannot discard an original account or result')
    jobs = _signed_service_old_jobs(descriptors[0], suites[0]['trial_id'], suites[0]['definition_sha256'])
    for job in jobs:
        require(job.get('plan_sha256') != canonical_hash(suites[0]),
                'signed service old plan has a queued or completed job')
    return {'root': root, 'planned': workload_path, 'refs': refs,
            'old_service_plan_sha256': canonical_hash(suites[0])}


def unexecuted_campaign_files(root, *, original_batch_ref=None, workspace=None, signed_service_scope=None):
    """Inspect an existing native run before freezing its zero-execution proof."""
    root = Path(root).resolve()
    require(root.is_dir(), 'campaign repair needs the original run directory or its frozen proof')
    planned = signed_service_scope['planned'] if signed_service_scope is not None else None
    if signed_service_scope is not None:
        require(original_batch_ref is None and root == signed_service_scope['root'],
                'signed service repair cannot use the public role batch')
    if original_batch_ref is not None:
        batch = read_json(verify_ref(original_batch_ref, workspace))
        require(batch.get('schema') == 'signal_role_batch_v1', 'planned workload repair needs its public batch')
        declaration = read_json(verify_ref(batch['input_ref'], workspace))
        require(all(batch[key] == declaration[key] for key in ('output_root', 'account_cache')),
                'planned workload repair changed its declared output or cache')
        manifest = read_json(verify_ref(batch['manifest_ref'], workspace))
        plan = read_json(root/manifest['lane']/'plan.json')
        require(len(plan['experiments']) == 1, 'planned workload repair needs one campaign item')
        item = plan['experiments'][0]['item_id']
        window = {'start': plan['delivery_contract']['sessions'][0],
                  'end': plan['delivery_contract']['sessions'][-1]}
        cohorts = [name for name, value in manifest['windows'].items() if value == window]
        require(item in manifest['items'] and len(cohorts) == 1 and
                root == (Path(batch['output_root'])/item/cohorts[0]).resolve() and
                plan['delivery_contract']['base_provider'] ==
                    read_json(verify_ref(batch['provider_ref'], workspace)),
                'planned workload repair differs from its frozen batch route')
        planned = root/plan['lane']/'items'/item/'workload.json'
        workload = read_json(planned)
        require(workload['plan_id'] == canonical_hash(plan) and workload['item_id'] == item,
                'planned workload belongs to another campaign')
        inventory = {**workload['native_accounts'], **workload['base_accounts']}
        require(inventory and all(row['account_id'] == canonical_hash(row['identity'])
                                  for row in inventory.values()), 'planned account identity changed')
        # The batch, frozen before this attempt, binds the real shared cache.
        # A caller cannot prove zero execution by pointing at an unrelated empty directory.
        for account_root in (root/'_accounts', Path(batch['account_cache'])):
            require(all(not (account_root/'accounts'/row['account_id']).exists()
                        for row in inventory.values()), 'campaign repair cannot discard a planned account')
    files = {}
    for path in sorted(root.rglob('*')):
        require(path.resolve().is_relative_to(root), 'campaign repair evidence escapes original run')
        if path.is_dir():
            require(not (path.parent.name == 'accounts' and path.parent.parent.name == '_accounts'),
                    'campaign repair cannot discard an account directory')
            continue
        if path == root/'artifact_bundle.json': continue
        name = path.relative_to(root).as_posix()
        require((path.name not in ('workload.json', 'result.json', 'results.json') or path == planned) and
                '_accounts' not in path.relative_to(root).parts,
                'campaign repair cannot discard workloads or accounts', path=name)
        files[name] = {'path': str(path.resolve()), 'sha256': file_hash(path)}
    return files


def _same_planned_accounts(old_ref, new_ref, old, new, proof, workspace):
    """A runtime repair after planning must retain every physical account identity."""
    require(len(old['experiments']) == len(new['experiments']) == 1,
            'planned workload repair needs one unchanged item')
    item = old['experiments'][0]['item_id']
    paths = [Path(ref['path']).parent/'items'/item/'workload.json' for ref in (old_ref, new_ref)]
    old_name = old['lane']+'/items/'+item+'/workload.json'
    old_workload_ref = proof['files'].get(old_name)
    require(old_workload_ref is not None and verify_ref(old_workload_ref, workspace).resolve() == paths[0].resolve(),
            'planned workload repair lacks its original frozen inventory')
    workloads = [read_json(path) for path in paths]
    for plan, workload in zip((old, new), workloads):
        require(workload['plan_id'] == canonical_hash(plan) and workload['item_id'] == item,
                'planned workload belongs to another campaign')
    for key in ('native_accounts', 'base_accounts', 'computation_files', 'comparisons',
                'economic_mechanisms', 'role_count', 'unique_accounts'):
        require(workloads[0].get(key) == workloads[1].get(key),
                'planned workload repair changes physical accounts', field=key)
    aliases = [workload['base_equivalences'] for workload in workloads]
    require(aliases[0].keys() == aliases[1].keys(), 'planned workload repair changes Base aliases')
    for key, before in aliases[0].items():
        after = aliases[1][key]
        require(before['native_role'] == after['native_role'] and
                {k:v for k,v in before['prepared_identity'].items() if k != 'computation_files'} ==
                {k:v for k,v in after['prepared_identity'].items() if k != 'computation_files'},
                'planned workload repair changes Base conditions')
    for key in ('evaluation_spec', 'source_identities', 'historical_supplement', 'admission'):
        require(old.get(key) == new.get(key), 'planned workload repair changes financial terms', field=key)
    require({k:v for k,v in old.get('evaluation_inputs', {}).items() if k not in ('providers', 'mandate_sha256')} ==
            {k:v for k,v in new.get('evaluation_inputs', {}).items() if k not in ('providers', 'mandate_sha256')},
            'planned workload repair changes evaluation conditions')
    return [old_workload_ref, {'path': str(paths[1].resolve()), 'sha256': file_hash(paths[1])}]


def unexecuted_item_files(plan_ref, body, item_ids):
    """Seal the original run while proving only the named items have no workload."""
    path = Path(plan_ref['path']).resolve(); root = path.parent.parent
    require(root.is_dir() and path.is_file(), 'item replacement needs the original run directory')
    plan = read_json(path); plan_id = canonical_hash(plan)
    selected = set(item_ids)
    specs = {s['item_id']: s for s in body.get('comparisons', []) if s.get('campaign_id') == plan_id}
    require(not selected.intersection(specs), 'item replacement cannot discard a registered workload')
    accounts = {a['account_id'] for spec in specs.values() for a in spec['accounts'].values()}
    files = {}
    for member in sorted(root.rglob('*')):
        require(member.resolve().is_relative_to(root), 'item replacement evidence escapes original run')
        parts = member.relative_to(root).parts
        require(not (len(parts) >= 3 and parts[:2] == (plan['lane'], 'items') and parts[2] in selected),
                'item replacement cannot discard an original item directory')
        if len(parts) >= 3 and parts[:2] == ('_accounts', 'accounts'):
            require(parts[2] in accounts, 'item replacement cannot discard an unregistered account')
        if member.is_dir() or member == root/'artifact_bundle.json': continue
        if member.name == 'workload.json':
            require(len(parts) == 4 and parts[:2] == (plan['lane'], 'items') and
                    parts[2] in specs and specs[parts[2]]['workload_ref'] ==
                    {'path': str(member.resolve()), 'sha256': file_hash(member)},
                    'item replacement cannot discard an unregistered workload')
        files[member.relative_to(root).as_posix()] = {'path': str(member.resolve()), 'sha256': file_hash(member)}
    return files


def validate_item_replacement(row, body, state, workspace):
    """A zero-workload item may be replaced; this never certifies its old definition."""
    registered = {r['plan_ref']['sha256']: r for r in body.get('campaigns', [])}
    old_ref, new_ref, ids = row['old_plan_ref'], row['new_plan_ref'], row['item_ids']
    require(isinstance(ids, list) and ids and all(isinstance(item, str) for item in ids) and
            ids == sorted(set(ids)), 'item replacement needs distinct named items')
    require(old_ref['sha256'] != new_ref['sha256'] and
            registered.get(old_ref['sha256'], {}).get('plan_ref') == old_ref and
            registered.get(new_ref['sha256'], {}).get('plan_ref') == new_ref,
            'item replacement needs two distinct registered plans')
    old = read_json(verify_ref(old_ref, workspace)); new = read_json(verify_ref(new_ref, workspace))
    old_id, new_id = canonical_hash(old), canonical_hash(new)
    old_items = {item['item_id']: item for item in old['experiments']}
    new_items = {item['item_id']: item for item in new['experiments']}
    require(set(ids) <= old_items.keys() and set(ids) <= new_items.keys(),
            'replacement items must occur in both frozen plans')
    require(not set(ids).intersection(registered[old_ref['sha256']].get('trial_ids', {})) and
            not any(s.get('campaign_id') == old_id and s.get('item_id') in ids for s in body.get('comparisons', [])),
            'item replacement cannot discard a registered workload or trial')
    # A registered successor workload precludes cycles: it can never itself be
    # the unexecuted side of this operation. Its completeness is checked by progress.
    require(all(sum(s.get('campaign_id') == new_id and s.get('item_id') == item
                    for s in body.get('comparisons', [])) == 1 for item in ids),
            'item replacement needs each registered successor workload')
    for key in ('lane', 'round_number', 'initial_cash', 'roles', 'account_jobs',
                'target_directions', 'comparison_protocol', 'delivery_contract'):
        require(old.get(key) == new.get(key), 'item replacement changes cohort, Base or execution terms', field=key)
    require(old.get('comparison_protocol') == 'descriptive_comparison_v1', 'item replacement needs native delivery protocol')
    verify_contract(state, old); verify_contract(state, new)
    require(all(old['strategy_keys'][item] == new['strategy_keys'][item] for item in ids),
            'item replacement changes candidate lineage')
    # Native plans declare the local experiment count. A subset has a smaller
    # count, but the original family and central statistical budget stay recorded.
    require(all(plan['statistical_plan']['holm_family'] == len(plan['experiments']) for plan in (old, new)) and
            {k:v for k,v in old['statistical_plan'].items() if k != 'holm_family'} ==
            {k:v for k,v in new['statistical_plan'].items() if k != 'holm_family'},
            'item replacement changes statistical rules')
    proof = read_json(verify_ref(row['unexecuted_ref'], workspace)); root = Path(proof['root'])
    require(proof.get('schema') == 1 and proof.get('item_ids') == ids and
            root == Path(old_ref['path']).resolve().parent.parent,
            'item replacement proof belongs to another run or items')
    require(proof['files'].get(old['lane']+'/plan.json') == old_ref,
            'item replacement lacks original plan evidence')
    summary_ref = proof['files'].get(old['lane']+'/delivery-summary.json')
    require(summary_ref, 'item replacement lacks original delivery summary')
    refs = [old_ref, new_ref, row['reason_ref'], row['unexecuted_ref']]
    accounts = {a['account_id'] for s in body.get('comparisons', []) if s.get('campaign_id') == old_id
                for a in s['accounts'].values()}
    for name, ref in proof['files'].items():
        member = (root/name).resolve(); parts = Path(name).parts
        require(member.is_relative_to(root) and str(member) == ref['path'],
                'item replacement proof escapes original run')
        require(not (len(parts) >= 3 and parts[:2] == (old['lane'], 'items') and parts[2] in ids),
                'item replacement proof contains a replaced workload')
        require(not (len(parts) >= 3 and parts[:2] == ('_accounts', 'accounts') and parts[2] not in accounts),
                'item replacement proof contains an unregistered account')
        refs.append(ref)
    summary = read_json(verify_ref(summary_ref, workspace))
    statuses = {item['item_id']: item for item in summary.get('items', [])}
    require(summary.get('planned') == len(old_items) and statuses.keys() == old_items.keys() and
            all(statuses[item].get('status') == 'not_delivered' and not statuses[item].get('result_path') for item in ids),
            'item replacement lacks original not-delivered status')
    # Economic definitions may be corrected before their accounts, so preserve
    # every explicitly referenced old/new policy source rather than claiming equivalence.
    def policy_refs(value):
        if isinstance(value, dict):
            if 'path' in value and 'sha256' in value:
                refs.append(value)
            else:
                for child in value.values(): policy_refs(child)
        elif isinstance(value, list):
            for child in value: policy_refs(child)
    for plan in (old, new): policy_refs(plan.get('research_policy'))
    refs = list({(ref['path'], ref['sha256']): ref for ref in refs}.values())
    for ref in refs: verify_ref(ref, workspace)
    if root.exists():
        require(unexecuted_item_files(old_ref, body, ids) == proof['files'],
                'original campaign changed after item replacement evidence was frozen')
    return old_id, new_id, ids, refs


def validate_repair(row, body, state, workspace):
    """Revalidate a narrow pre-account repair using frozen originals, including CAS."""
    registered = {r['plan_ref']['sha256']: r for r in body.get('campaigns', [])}
    old_ref, new_ref = row['old_plan_ref'], row['new_plan_ref']
    require(old_ref['sha256'] != new_ref['sha256'] and
            registered.get(old_ref['sha256'], {}).get('plan_ref') == old_ref and
            registered.get(new_ref['sha256'], {}).get('plan_ref') == new_ref,
            'campaign repair needs two distinct registered plans')
    old = read_json(verify_ref(old_ref, workspace)); new = read_json(verify_ref(new_ref, workspace))
    old_id, new_id = canonical_hash(old), canonical_hash(new)
    require(not registered[old_ref['sha256']].get('trial_ids') and not any(
        s.get('campaign_id') == old_id for s in body.get('comparisons', [])),
        'campaign repair cannot discard a registered workload or trial')
    for key in ('lane', 'experiments', 'strategy_keys', 'initial_cash', 'roles', 'account_jobs',
                'target_directions', 'statistical_plan', 'comparison_protocol'):
        require(old.get(key) == new.get(key), 'campaign repair changes frozen economic definition', field=key)
    # Economic policy stays frozen. These two fields are source-code references,
    # already permitted to change through code_files in a pre-account repair.
    # Preserve and verify both source versions instead of comparing their hashes
    # as though a hash were an economic rule. Unknown policy fields remain strict.
    implementation_refs = []
    old_policy, new_policy = old.get('research_policy'), new.get('research_policy')
    if old_policy != new_policy:
        require(isinstance(old_policy, dict) and isinstance(new_policy, dict),
                'campaign repair changes frozen economic definition', field='research_policy')
        code_keys = {'provider_ref', 'private_dependencies'}
        require({k:v for k,v in old_policy.items() if k not in code_keys} ==
                {k:v for k,v in new_policy.items() if k not in code_keys},
                'campaign repair changes frozen economic definition', field='research_policy')
        require({k for k in code_keys if k in old_policy} == {k for k in code_keys if k in new_policy},
                'campaign repair changes code reference declarations')
        for policy in (old_policy, new_policy):
            dependencies = policy.get('private_dependencies', [])
            require(isinstance(dependencies, list), 'campaign repair needs explicit code references')
            source_refs = ([policy['provider_ref']] if 'provider_ref' in policy else []) + dependencies
            for ref in source_refs:
                require(isinstance(ref, dict) and set(ref) == {'path', 'sha256'} and
                        isinstance(ref['path'], str) and Path(ref['path']).suffix == '.py',
                        'campaign repair needs explicit Python source references')
                verify_ref(ref, workspace)
                if ref not in implementation_refs: implementation_refs.append(ref)
    require(old.get('comparison_protocol') == 'descriptive_comparison_v1', 'campaign repair needs native delivery protocol')
    old_m = verify_contract(state, old); new_m = verify_contract(state, new)
    for key in ('sessions', 'required_tables', 'base_role'):
        require(old['delivery_contract'][key] == new['delivery_contract'][key],
                'campaign repair changes cohort or Base role', field=key)
    for key in ('target', 'execution', 'constraints', 'criteria', 'statistics'):
        require(old_m.get(key) == new_m.get(key), 'campaign repair changes central economic terms', field=key)
    # Corrected input snapshots and frozen code paths may differ. The Base
    # function and economic configuration must retain their original meaning.
    proof = read_json(verify_ref(row['unexecuted_ref'], workspace))
    root = Path(proof['root'])
    signed_service_ref = proof.get('signed_service_ref')
    expected_root = Path(old_ref['path']).resolve().parent if signed_service_ref else Path(old_ref['path']).resolve().parent.parent
    require(proof.get('schema') == 1 and root == expected_root and
            not (signed_service_ref and proof.get('original_batch_ref')),
            'campaign repair proof belongs to another run')
    original_batch_ref = proof.get('original_batch_ref')
    a = old['delivery_contract']['base_provider']; b = new['delivery_contract']['base_provider']
    signed_scope = None
    if signed_service_ref is not None:
        signed_scope = _signed_service_repair_scope(signed_service_ref, old_ref, new_ref, body, workspace)
        require(old_m.get('qualification') == new_m.get('qualification') and
                old_m.get('period_coverage_policy') == new_m.get('period_coverage_policy') and
                a['function'] == b['function'] == 'prepare_provider' and
                a.get('config') == b.get('config') and
                a.get('config', {}).get('role') == 'family_mix' and
                old.get('signed_suite') and new.get('signed_suite') and
                all(old['signed_suite'][key] == new['signed_suite'][key] for key in
                    ('trial_id', 'candidate_role', 'definition_sha256')) and
                {key: value for key, value in old.items() if key not in
                    ('code_files', 'delivery_contract', 'signed_suite')} ==
                {key: value for key, value in new.items() if key not in
                    ('code_files', 'delivery_contract', 'signed_suite')} and
                {key: value for key, value in old['delivery_contract'].items() if key not in
                    ('version', 'mandate_sha256', 'base_provider')} ==
                {key: value for key, value in new['delivery_contract'].items() if key not in
                    ('version', 'mandate_sha256', 'base_provider')},
                'signed service repair changed frozen economic terms')
        for provider in (a, b):
            implementation_refs.extend([provider['entrypoint'], *provider['dependencies']])
            implementation_refs.extend(value for value in provider['config'].values()
                                       if isinstance(value, dict) and 'path' in value and 'sha256' in value)
        implementation_refs.extend(signed_scope['refs'])
    elif original_batch_ref is not None:
        require(old_m.get('qualification') == new_m.get('qualification'),
                'planned workload repair changes qualification provider')
        batch = read_json(verify_ref(original_batch_ref, workspace))
        require(batch['run_id'] == body['run_id'] and root.is_dir() and
                a['function'] == b['function'] == 'prepare_base',
                'planned workload repair needs the same task and original public run')
        implementation_refs.extend([original_batch_ref, *_same_planned_accounts(
            old_ref, new_ref, old, new, proof, workspace)])
    else:
        source_keys = {'snapshot_root', 'source_identity', 'source_identities'}
        require(a['function'] == b['function'] and
                {k:v for k,v in a['config'].items() if k not in source_keys} ==
                {k:v for k,v in b['config'].items() if k not in source_keys},
                'campaign repair changes Base economic configuration')
    expected_plan = 'plan.json' if signed_scope is not None else old['lane']+'/plan.json'
    expected_failure = 'delivery-summary.json' if signed_scope is not None else old['lane']+'/delivery-summary.json'
    require(proof['files'].get(expected_plan) == old_ref and
            proof['files'].get(expected_failure) == row['failure_ref'],
            'campaign repair lacks original plan and failure evidence')
    refs = [old_ref, new_ref, row['failure_ref'], row['unexecuted_ref']] + implementation_refs
    for name, ref in proof['files'].items():
        member = (root/name).resolve()
        planned_workload = ((original_batch_ref is not None and
                             name == old['lane']+'/items/'+old['experiments'][0]['item_id']+'/workload.json') or
                            (signed_scope is not None and
                             name == 'items/'+old['experiments'][0]['item_id']+'/workload.json'))
        require(member.is_relative_to(root) and str(member) == ref['path'] and
                (Path(name).name not in ('workload.json', 'result.json', 'results.json') or planned_workload) and
                '_accounts' not in Path(name).parts,
                'campaign repair proof contains workload or account evidence')
        resolved = verify_ref(ref, workspace); refs.append(ref)
        if Path(name).suffix == '.jsonl':
            import json
            for line in resolved.read_text(encoding='utf-8').splitlines():
                event = json.loads(line)
                require(not event.get('account_id') and event.get('stage') not in
                        ('account', 'account_replay_and_audit', 'account_write', 'account_readback', 'account_cache_publish')
                        and event.get('phase') != 'account_result',
                        'campaign repair cannot discard account execution evidence')
    if root.exists():
        require(unexecuted_campaign_files(root, original_batch_ref=original_batch_ref, workspace=workspace,
                                          signed_service_scope=signed_scope) ==
                proof['files'], 'original campaign changed after repair evidence was frozen')
    failure = read_json(verify_ref(row['failure_ref'], workspace))
    if signed_scope is not None:
        signed = read_json(verify_ref(signed_service_ref, workspace))
        require(failure.get('failure_log_ref') == signed['failure_log_ref'],
                'signed service failure summary omits the original error log')
    items = {item['item_id'] for item in old['experiments']}
    failed = failure.get('items', [])
    require(failure.get('planned') == len(items) and failure.get('completed') == 0 and
            len(failed) == len(items) and {item.get('item_id') for item in failed} == items and
            all(item.get('status') == 'not_delivered' and not item.get('result_path') and
                item.get('reason') and item['reason'] != 'limit_or_incomplete' for item in failed),
            'campaign repair needs a preserved pre-account failure for every item')
    return old_id, new_id, refs
