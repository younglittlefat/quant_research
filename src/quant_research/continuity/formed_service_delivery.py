"""Read admitted, source-bound dynamic trend accounts into the existing campaign ledger."""
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from hashlib import sha256
from copy import deepcopy
import json
from collections import Counter
from pathlib import Path

from ..adapters.storage import read_json
from ..core.experiment import canonical_hash
from .contracts import require, verify_ref


_verified_manifests = ContextVar("formed_delivery_manifests", default=None)


@contextmanager
def formed_account_reads():
    token = _verified_manifests.set({})
    try:
        yield
    finally:
        _verified_manifests.reset(token)


def authenticated_manifest(job, store, settings, plan, *, task, lane, run, trial, definition, build):
    from quant_research_backtest_service.protocol import verify_attestation_manifest, receipt_authority

    authority = receipt_authority(settings, store, job=job)
    bindings = dict(environment=settings['environment'], trial_id=trial, task_id=task, lane=lane,
                    definition_sha256=definition, plan_revision=plan['plan_revision'],
                    expected_accounts=plan['accounts'], build_sha256=build, run_id=run,
                    plan_sha256=job['plan_sha256'])
    cache = _verified_manifests.get()
    # Re-read the registry and resolve authority even on hits. Only identical
    # attestation bytes, authority and expected economic axes share a check.
    if cache is None:
        return verify_attestation_manifest(job['attestation'], authority, **bindings)
    authority_key = [job['run_id'], job['state']] if callable(authority) else authority
    key = canonical_hash([job['attestation'], authority_key, bindings])
    if key not in cache:
        cache[key] = verify_attestation_manifest(job['attestation'], authority, **bindings)
    return cache[key]


def document(ref, workspace):
    return read_json(verify_ref(ref, workspace))


def account_document(ref, workspace):
    """Reuse decoded, byte-authenticated plan and account documents within this operation."""
    from ..adapters.central import _cas_file_stamp, _EVIDENCE_READ

    memo = _verified_manifests.get()
    local = (Path(workspace) / ref['path']).resolve()
    if memo is None or not local.is_file() or 'ordered_reads' in (_EVIDENCE_READ.get() or {}):
        return document(ref, workspace)
    stamp = _cas_file_stamp(local)
    require(all(ref[k] == stamp[3] for k in ('bytes', 'byte_size') if k in ref),
            'formed account evidence size differs')
    key = (stamp, ref['sha256'])
    if key not in memo:
        raw = local.read_bytes()
        require(sha256(raw).hexdigest() == ref['sha256'] and _cas_file_stamp(local) == stamp,
                'formed account evidence changed')
        memo[key] = json.loads(raw)
    return deepcopy(memo[key])


def _stock_pair_row(line, role, controls):
    cells = line.split('|')
    if len(cells) < 3 or cells[0].strip():
        return False
    label = cells[1].strip()
    if line.startswith(f'| **{role} / {role}C** '):
        return controls == [role+'-control']
    if '-' in role:
        pair = f'{role} / {role.rsplit("-", 1)[1]}C'
        if label in (f'**{pair}**', f'`{pair}`'):
            return controls == [role+'C']
    full_pair = f'{role} / {role}C'
    return label in (full_pair, f'`{full_pair}`') and controls == [role+'C']


def declared_cohorts(task, standard, workspace):
    """Retain the standard funded periods and require every additional frozen study window."""
    from ..adapters.central import CentralStore
    index=document(task['formed_service_delivery']['index_ref'],workspace)
    store=CentralStore()
    windows={}
    for cohort,ref in index.items():
        study=read_json(store.resolve(ref['sha256']))
        require(study['task_id']==task['run_id'] and study['source_execution']['cohort']==cohort,
                'formed period belongs to another study')
        days=read_json(store.resolve(study['market_ref']['sha256']))['sessions']
        require(len(days)>=2 and sorted(set(days))==days,'invalid formed session calendar')
        windows[cohort]=days
    require(all(sum(days==other for other in windows.values())==1 for days in standard.values()),
            'formed studies omit or duplicate a mandatory funded window')
    return windows


def _period_link(ref, workspace, period, protocol, *, period_ref, protocol_ref, index_ref, event_ref):
    link = document(ref, workspace)
    proposal = {k: protocol['proposal_ref'][k] for k in ('path', 'sha256')}
    admitted = any(all(r.get(k) == v for k, v in proposal.items()) for r in period['data_admission_refs'])
    if not admitted and link.get('original_protocol_ref'):
        original_ref = link['original_protocol_ref']
        require(original_ref in period['data_admission_refs']
                and protocol.get('revision', {}).get('original_protocol') == original_ref,
                'publication link differs from admitted original protocol')
        original = document(original_ref, workspace)
        verify_ref(proposal, workspace)
        admitted = (original['proposal_ref'] == protocol['proposal_ref']
                    and all(original[k] == protocol[k] for k in
                            ('task_id', 'round_number', 'boards', 'periods', 'candidate_roles', 'controls',
                             'base_roles', 'packet', 'build_sha256', 'program', 'freeze_ts', 'prior_results_visible',
                             'require_passive_reuse', 'passive_references', 'action_adjudications_ref',
                             'halt_adjudications_ref', 'face_values_ref', 'full_physical_prefixes',
                             'neighbor_cagr_floor', 'independent_concentration_probe', 'incumbents'))
                    and original['roles'].keys() == protocol['roles'].keys()
                    and all({k:v for k,v in rule.items() if k != 'source_sha256'} ==
                            {k:v for k,v in protocol['roles'][role].items() if k != 'source_sha256'}
                            for role, rule in original['roles'].items())
                    and all(original['signals'][role]['neighbors'] == protocol['signals'][role]['neighbors']
                            for role in protocol['candidate_roles'])
                    and all(original['period_plan'][k] == period[k] for k in
                            ('cutoff', 'as_of', 'calendar_ref', 'regimes', 'strategy_ids')))
    require(link.get('schema') == 'formed_period_evidence_link_v1'
            and link.get('period_plan_ref') == period_ref and link.get('protocol_ref') == protocol_ref
            and link.get('study_index_ref') == index_ref and link.get('target_event_ref') == event_ref
            and link.get('task_id') == protocol['task_id'] and link.get('authorization')
            and protocol.get('period_plan') == period and period['strategy_ids'] == protocol['candidate_roles']
            and admitted,
            'formed publication link differs from the original period, proposal or evidence')


def bind_delivery(ledger, index_ref, protocol_ref, target_event_ref, *, period_link_ref=None):
    """Append an operator-selected formed study scope to the existing task at the current time."""
    from .session import load_session, _save
    task,path,revision = load_session(ledger,materialize_accounts=False)
    period = document(task['period_plan_ref'],ledger.workspace)
    event = document(target_event_ref,ledger.workspace)
    protocol = document(protocol_ref,ledger.workspace)
    require(task['status']=='active' and task['scope']=='research' and task['lane']=='trend_following'
            and task['run_id']==event['root_run_id']==event['run_id']==protocol['task_id']
            and task['round_number']==protocol['round_number']
            and event['event']=='evidence_available' and event['evidence_kind']=='targets'
            and index_ref in event['evidence_refs'], 'formed delivery scope lacks the original central target evidence')
    scope=dict(index_ref=index_ref,protocol_ref=protocol_ref,target_event_ref=target_event_ref,
               period_plan_ref=task['period_plan_ref'])
    existing=task.get('formed_service_delivery')
    period_link_ref = period_link_ref or (existing or {}).get('period_link_ref')
    if period_link_ref:
        _period_link(period_link_ref, ledger.workspace, period, protocol, period_ref=task['period_plan_ref'],
                     protocol_ref=protocol_ref,index_ref=index_ref,event_ref=target_event_ref)
        index = document(index_ref,ledger.workspace)
        require(set(index) == set(protocol['periods']) and
                datetime.fromisoformat(protocol['freeze_ts']) <= datetime.fromisoformat(event['at']),
                'formed study inventory or original freeze time differs')
        for cohort, study_ref in index.items():
            study = read_json(ledger.store.resolve(study_ref['sha256']))
            strategy = read_json(ledger.store.resolve(study['strategy_ref']['sha256']))
            market = read_json(ledger.store.resolve(study['market_ref']['sha256']))
            require(study['task_id'] == task['run_id'] and study['source_execution']['cohort'] == cohort
                    and strategy['protocol_ref']['sha256'] == protocol_ref['sha256']
                    and [market['sessions'][0],market['sessions'][-1]] == protocol['periods'][cohort],
                    'target-clock study does not bind the original protocol and cohort')
        scope['period_link_ref'] = period_link_ref
    else:
        require(index_ref in period['data_admission_refs'] and protocol_ref in period['data_admission_refs'],
                'formed delivery scope lacks the original central target evidence')
    if existing:
        require(all(existing[k]==v for k,v in scope.items()), 'formed delivery scope is already bound')
        return existing
    with Path(task['timing_path']).open('rb') as log:
        require(any(json.loads(line)==event for line in log if line.strip()), 'original target clock entry is absent')
    scope['registered_at']=datetime.now(timezone.utc).isoformat()
    refs = [index_ref,protocol_ref,target_event_ref]
    if period_link_ref:
        refs.append(period_link_ref)
    ledger.store.archive_evidence(refs,ledger.workspace)
    task['formed_service_delivery']=scope
    _save(ledger,task,path,expected=revision)
    return scope


def comparison_spec(state, plan_ref, workload_ref, account_root, workspace):
    from .delivery import candidate_identity
    p = document(plan_ref,workspace)
    work = document(workload_ref,workspace)
    period = document(p['period_plan_ref'],workspace)
    bindings = period['data_admission_refs']
    protocol = document(p['protocol_ref'],workspace)
    if p.get('period_link_ref'):
        _period_link(p['period_link_ref'],workspace,period,protocol,period_ref=p['period_plan_ref'],
                     protocol_ref=p['protocol_ref'],index_ref=p['study_index_ref'],event_ref=p['target_event_ref'])
    else:
        require(p['study_index_ref'] in bindings and p['protocol_ref'] in bindings,
                'formed campaign is absent from the central period plan')
    index = document(p['study_index_ref'],workspace)
    cohort = p['cohort']
    require(index[cohort]['sha256']==p['study_ref']['sha256'],'formed cohort differs from the registered index')
    study = document(p['study_ref'],workspace)
    strategy = document(p['strategy_ref'],workspace)
    market = document(p['market_ref'],workspace)
    formation = document(p['formation_ref'],workspace)
    service = document(work['service_plan_ref'],workspace)
    execution = service['execution']
    stock = study['formation_contract']=='trend_stock_round_v1'
    contract, schema, policy = (('trend_stock_round_v1','dynamic_stock_formed_trend_v1','trend_stock_round_v1') if stock
                                else ('trend_round','dynamic_etf_formed_trend_v1','trend_observed_open_v1'))
    require(study['schema']=='qr-formed-research-study-v1' and strategy['schema']==schema
            and study['task_id']==protocol['task_id']==service['task_id']==p['task_id']
            and study['lane']==service['lane']==p['lane']=='trend_following'
            and service['runner']=='historical' and study['source_execution']==execution['source_execution']
            and study['accounts']==service['accounts'] and study['source_execution']['cohort']==cohort
            and study['source_execution']['initial_cash']==100000
            and study['source_execution']['opening_policy']==policy
            and study['formation_contract']==execution['formation_contract']==contract,
            'formed service plan or funding differs from frozen study')
    for key in ('market_ref','strategy_ref','formation_ref'):
        require(p[key]['sha256']==study[key]['sha256'],'formed campaign source differs',source=key)
    declared_candidates = protocol['candidate_roles'] if stock else protocol['candidate_ids']
    declared_controls = protocol['control_roles'] if stock else protocol['direct_controls']
    require(strategy['protocol_ref']['sha256']==p['protocol_ref']['sha256']
            and market['packet']['sha256']==protocol['source_sha256']
            and set(study['candidate_roles'])==set(declared_candidates)==set(period['strategy_ids'])
            and study['control_roles']==declared_controls
            and set(study['base_roles'])==(set(protocol['base_roles']) if stock else
                                          {f'{b}-{g}' for b in protocol['passives'] for g in protocol['grids']}),
            'formed economic roles differ from the original declarations')
    plan_id = canonical_hash(p)
    row, = [x for x in p['experiments'] if x['item_id']==work['item_id']]
    role = row['item_id']
    require(work['plan_id']==plan_id and role in study['candidate_roles']
            and row['lane']==p['lane'] and row['round_number']==p['round_number']==protocol['round_number']
            and row['sources']==protocol['source_sha256'],'formed campaign item differs')
    proposal = verify_ref(p['proposal_ref'],workspace).read_text(encoding='utf8')
    lines = proposal.splitlines()
    section = None
    formulas = set()
    for line in lines:
        if line.startswith('#'):
            section = line.split('｜', 1)[0].split()[1:2] if line.startswith('### ') else None
        if section == [role] and line.startswith('**公式**'):
            formulas.add(line)
    if stock and role in protocol.get('signals', {}):
        declared = protocol['signals'][role]['formula']
        paired = _stock_pair_row(declared, role, strategy['controls'][role])
        if declared.startswith('| **' + role + '**，') or paired:
            formulas.add(declared)
    require(any(ref['sha256']==p['proposal_ref']['sha256'] for ref in protocol['contracts'])
            and row['formula'] in lines
            and (row['formula'].startswith('|'+role.split('-')[-1]+' ') or row['formula'] in formulas),
            'formed formula does not identify the frozen proposal row')
    version = state['versions'][p['mandate_version']]
    require(version['sha256']==p['mandate_sha256'] and version['mandate']['lane']==p['lane']
            and version['mandate']['execution']['initial_cash']==100000,'formed campaign mandate differs')
    controls = strategy['controls'][role]
    aliases = {'candidate':role, **{x:x for x in [*controls,*study['base_roles']]}}
    mapping = {(r['role'],r['scenario']):r for r in execution['accounts']}
    reference = execution['source_execution'].get('passive_reference')
    if reference:
        from ..adapters.central import CentralStore
        store = CentralStore()
        require(set(reference['roles']) == set(study['base_roles']), 'formed passive scope differs')
        ancestor = read_json(store.resolve(reference['plan_ref']['sha256']))
        previous = ancestor['execution']['source_execution']
        require(all(previous[k] == study['source_execution'][k] for k in
                    ('cohort','runtime_ref','initial_cash','cost_policy','opening_policy')),
                'formed passive execution terms differ')
        for binding in ancestor['execution']['accounts']:
            if binding['role'] in reference['roles']:
                key = binding['role'], binding['scenario']
                require(key not in mapping, 'duplicate funded passive account')
                mapping[key] = binding
    sessions = market['sessions']
    accounts, pairs = {}, {}
    for alias,name in aliases.items():
        for scenario,cost,delay,bps in [('normal',1,1,25),('cost',2,1,50),('delay',1,2,25)]:
            binding = mapping[name,scenario]
            ref = binding['account_identity']
            expected = dict(role=name,cohort=cohort,scenario=scenario,initial_cash=100000,
                            runtime=study['market_ref']['sha256'],definition=study['strategy_ref']['sha256'],
                            targets=formation['targets']['sha256'],input=binding['input_ref']['sha256'],
                            cost_policy=study['source_execution']['cost_policy'],cost=cost,delay=delay,
                            slippage_bps=bps,withdrawal=False)
            # The worker binds the consumed pack to both the admitted input and the sealed evidence.
            if reference and name in reference['roles']:
                expected['definition'] = previous['definition_ref']['sha256']
                expected['targets'] = ref['identity']['targets']
            if 'shared_market_ref' in ref['identity']:
                from quant_research_backtest_service.protocol import digest
                shared = ref['identity']['shared_market_ref']
                require(isinstance(shared, dict) and set(shared) == {'sha256', 'bytes'} and digest(shared['sha256'])
                        and type(shared['bytes']) is int and shared['bytes'] > 0, 'invalid shared trend market reference')
                expected['shared_market_ref'] = shared
            require(ref['identity']==expected and ref['account_id']==canonical_hash(expected)
                    and binding['account_rule']==study['source_execution']['opening_policy'],
                    'formed financial identity or scenario differs')
            key = alias+':'+scenario
            accounts[key] = ref
            if alias!='candidate':
                pairs[key] = ['candidate:'+scenario,key]
    return dict(kind='campaign',formed_service_study=p['study_ref']['sha256'],
                comparison_id='campaign:'+plan_id+':'+role,campaign_id=plan_id,item_id=role,
                candidate_id=candidate_identity(row),name=row['mechanism'],formula_key=canonical_hash(row['formula']),
                provider_id=canonical_hash([study['strategy_ref']['sha256'],role]),mandate_sha256=version['sha256'],
                plan_ref=plan_ref,workload_ref=workload_ref,account_root=str(Path(account_root).resolve()),
                accounts=accounts,pairs=pairs,candidate_role='candidate:normal',
                candidate_accounts=['candidate:'+s for s in ('normal','cost','delay')],
                base_role=study['base_roles'],sessions=sessions,window=dict(start=sessions[0],end=sessions[-1]),
                initial_cash=100000,required_tables=['daily_equity','accounting','orders','positions','targets',
                                                     'corporate_actions','corporate_action_issues','tax_ledger'] if stock else ['daily_account','daily_equity','fills','positions','targets',
                                                     'corporate_actions','decisions','execution_contract'],
                result_path=work['result_path'])


def inventory(spec, task, state, workspace):
    p = document(spec['plan_ref'],workspace)
    scope = task.get('formed_service_delivery',{})
    require(task['scope']=='research' and task['run_id']==p['task_id'] and task['round_number']==p['round_number']
            and task['period_plan_ref']==p['period_plan_ref'] and task['mandate_sha256']==p['mandate_sha256']
            and scope.get('index_ref')==p['study_index_ref'] and scope.get('protocol_ref')==p['protocol_ref']
            and scope.get('period_link_ref')==p.get('period_link_ref')
            and scope.get('target_event_ref')==p['target_event_ref'],
            'formed campaign belongs to another central task or period plan')
    event = document(p['target_event_ref'],workspace)
    require(event['root_run_id']==task['run_id'] and event['lane']==task['lane']
            and event['event']=='evidence_available' and event['evidence_kind']=='targets'
            and p['study_index_ref'] in event['evidence_refs'],
            'formed preregistration does not identify the target evidence')


def verified_accounts(spec, workspace):
    from ..adapters.central import CentralStore
    from quant_research_backtest_service.daily import daily_release
    from quant_research_backtest_service.jobs import MySQLJobs
    p = account_document(spec['plan_ref'],workspace)
    w = account_document(spec['workload_ref'],workspace)
    plan = account_document(w['service_plan_ref'],workspace)
    settings = read_json(daily_release()/'installation.json')
    store = CentralStore(prefix=settings['store_prefix'],archive_root=settings['archive_root'])
    job = MySQLJobs(store,settings['environment']).get(w['run_id'])
    require(job and job['state']=='succeeded' and job['plan_sha256']==canonical_hash(plan)
            and datetime.fromisoformat(account_document(p['target_event_ref'],workspace)['at'])<datetime.fromisoformat(job['created_at']),
            'formed account lacks a completed job after the original freeze')
    manifest = authenticated_manifest(job, store, settings, plan, task=p['task_id'], lane=p['lane'],
        run=w['run_id'], trial=plan['trial_id'], definition=plan['definition_sha256'], build=plan['build_sha256'])
    require(manifest['evaluation']['qualification']['formation_authenticated'] is True
            and manifest['artifact_ref']==w['artifact_ref'],'formed service receipt differs')
    by_id = {a['computation_id']:a for a in manifest['accounts']}
    reference = plan['execution']['source_execution'].get('passive_reference')
    if reference:
        require(manifest['evaluation']['passive_reference'] == reference, 'passive evaluation binding differs')
        origin = MySQLJobs(store,settings['environment']).get(reference['run_id'])
        parent = read_json(store.resolve(reference['plan_ref']['sha256']))
        require(origin['state']=='succeeded' and origin['plan_sha256']==canonical_hash(parent),
                'passive plan differs from its completed service job')
        prior = authenticated_manifest(origin, store, settings, parent, task=parent['task_id'], lane=p['lane'],
            run=reference['run_id'], trial=reference['trial_id'], definition=reference['definition_sha256'],
            build=reference['build_sha256'])
        require(prior['artifact_ref']==reference['artifact'], 'passive archive differs')
        by_id.update({a['computation_id']:a for a in prior['accounts'] if a['role'] in reference['roles']})
    result = {}
    for role,row in spec['accounts'].items():
        aid = row['account_id']
        account = by_id[aid]
        require(all(account[k]==row['identity'][k] for k in ('role','cohort','scenario')),
                'formed service account role differs')
        member, = [r for r in account['evidence'] if r['path']=='accounts/'+aid+'/manifest.json']
        local = Path(spec['account_root'])/member['path']
        native = account_document(dict(path=str(local),sha256=member['sha256']),workspace)
        require(native['identity']==row['identity'] and native['audit']['status']=='passed'
                and native['audit']['sessions']==len(spec['sessions']),'formed account audit differs')
        result[role] = dict(**row,manifest_sha256=member['sha256'],audit=native['audit'])
    return result


def implementation_readback(tables, identity, sessions, grid):
    """Verify the sparse close clock, published weights and dated requests against the funded ledger."""
    delay=identity['delay']
    dates=sessions[:-delay]
    available=set(dates)
    active={d:w for d,w in grid.items() if d in available}
    if identity.get('cost_policy')=='trend_stock_round_v1':
        targets=tables['targets']
        orders=tables['orders']
        expected={(day,s):w for day,weights in active.items() for s,w in weights.items() if w>0}
        actual={}
        next_open=dict(zip(dates,sessions[delay:],strict=True))
        for row in targets.itertuples(index=False):
            formed=str(row.formation.date())
            trade=str(row.trade_date.date())
            require(formed in active and next_open[formed]==trade,
                    'stock target outside the frozen decision clock')
            if row.target_weight>0:
                actual[formed,row.ts_code]=row.target_weight
            else:
                require(not active[formed].get(row.ts_code), 'stock liquidation contradicts frozen target')
        require(actual==expected and orders.target_id.tolist()==targets.target_id.tolist()
                and orders.requested_quantity.equals(targets.requested_quantity),'stock order clock or target weights differ')
        return dict(status='observed',formations=len(active),positive_targets=len(actual),requests=len(orders),
                    filled_requests=int(orders.fill_quantity.ne(0).sum()),frozen_targets=identity['targets'])
    decisions=tables['decisions']
    require(decisions.formation_date.astype(str).tolist()==sessions[:-1], 'formed close calendar differs')
    intents=Counter()
    for i,row in enumerate(decisions.itertuples(index=False)):
        day=sessions[i]
        decision=json.loads(row.result_json)
        weights={s:x['target_weight'] for s,x in decision['target_portfolio']['target_positions'].items()}
        require(decision['decision_date']==day and bool(row.execution_in_window)==(i<len(dates))
                and decision['rebalance']==(day in active) and weights==active.get(day,{}),
                'formed account did not execute its frozen close policy', day=day)
        for order in decision['orders']:
            require(day in active, 'formed order outside the rebalance calendar')
            intents[day,sessions[i+delay],order['symbol'],order['action'],order['shares']]+=1
    fills=tables['fills']
    actual=Counter((str(f.formation_date),str(f.trade_date),f.ts_code,f.side,abs(f.requested_quantity))
                   for f in fills.itertuples(index=False))
    require(actual==intents,'formed account requests differ from the admitted decision clock')
    expected_weights={(d,s):w for d,weights in active.items() for s,w in weights.items()}
    targets=tables['targets']
    require(len(targets)==len(expected_weights) and
            {(str(t.formation_date),t.ts_code):t.target_weight for t in targets.itertuples(index=False)}==expected_weights,
            'formed account target table differs')
    return dict(status='observed',formations=len(active),positive_targets=len(targets),requests=len(fills),
                filled_requests=int(fills.fill_quantity.ne(0).sum()),frozen_targets=identity['targets'])
