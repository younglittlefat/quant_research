"""Run a frozen dynamic ETF specification on an already active trend research task."""
import argparse
from argparse import Namespace
from collections import defaultdict
from pathlib import Path
from time import perf_counter, time_ns
import inspect
from hashlib import sha256
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.contracts import verify_ref
from quant_research.continuity.delivery import ANALYSIS_FIELDS
from quant_research.core import lookahead_diagnostics as diag
from quant_research_backtest_service.admission import publish_once
from quant_research_backtest_service.protocol import canonical_bytes
from quant_research_signal_runtime.dynamic_etf_execution import frozen_market_batch
from quant_research_signal_runtime.dynamic_etf_market import trend_market
from quant_research_signal_runtime.dynamic_etf_round import (
    account_results, form_round, registered_signals, sample_calendar, supplemental_purposes,
)
from .admit_research_orders import immutable, prepare, reference, source_objects, store_for
from .dynamic_round_delivery import collect, accumulate_round_reviews
from .service_client import ServiceClient


def read(path):
    return json.loads(path.read_bytes())


def measured(root, phase, call, *args, **kwargs):
    """Append actual invocation intervals, including retries and failed attempts."""
    start, wall = perf_counter(), time_ns()
    success = False
    try:
        result = call(*args, **kwargs)
        success = True
        return result
    finally:
        entry = dict(phase=phase, started_ns=wall, seconds=perf_counter()-start, success=success)
        with (root/'round-stages.jsonl').open('a',encoding='utf8') as stream:
            stream.write(json.dumps(entry)+'\n')


def form_study(client, root, study, trial, *, store=None):
    root.mkdir(parents=True,exist_ok=True)
    spec = root/'formation/admitted-spec.json'
    if not spec.exists():
        prepare(Namespace(source_release=client.release,release=client.release,output=root,
                          order_trial=trial,formed_study_sha256=study['sha256'],trial_id=None,
                          definition_sha256=None,candidate=None,cohort=None), **({"store": store} if store is not None else {}))
    if read(root/'formation/formation.json')['formed_study_ref'] != study:
        raise ValueError('prepared formation differs from frozen study')
    return spec


def submit_study(client, root, spec):
    def once(label, call):
        path = root/(label+'.json')
        if not path.exists():
            immutable(path,call())
        return read(path)
    plan = once('prepared',lambda:client.prepare_orders(spec))
    job = once('submitted',lambda:client.submit(plan))
    return plan, job


def verify_study(client, root, study, trial, submitted):
    plan, job = submitted
    client.poll_until_done(job['run_id'])
    receipt = client.verify(job['run_id'],trial,plan['definition_sha256'],tables=True,include_plan=True)
    verified_plan = receipt.pop('verified_plan')
    if (not receipt['formation_authenticated'] or verified_plan['task_id'] != plan['task_id']
            or read(root/'formation/formation.json')['formed_study_ref'] != study):
        raise ValueError('service result differs from the selected study')
    immutable(root/'service-plan.json',verified_plan)
    immutable(root/'verified.json',receipt)
    return receipt


def funded(client, root, study, trial):
    spec = form_study(client, root, study, trial)
    submitted = submit_study(client, root, spec)
    return verify_study(client, root, study, trial, submitted)


class RoundInputs:
    """Freeze declarations at stable paths and read back their actual service CAS bytes."""
    def __init__(self, root, ledger, client):
        self.root = root
        self.root.mkdir(parents=True,exist_ok=True)
        self.central = ledger.store
        self.service = store_for(client.settings)

    def in_folder(self, root):
        from copy import copy
        inputs = copy(self)
        inputs.root = root
        root.mkdir(parents=True, exist_ok=True)
        return inputs

    def pin(self, path):
        ref = reference(path)
        for store in (self.central,self.service):
            obj = store.stage_object(path,ref['sha256'])
            store.register_objects([obj])
            store.resolve_many([ref['sha256']],expected_sizes={ref['sha256']:ref['bytes']})
        return ref

    def save(self, name, value):
        path = self.root/(name+'.json')
        immutable(path,value)
        return self.pin(path)

    def resolve(self, ref):
        return self.central.resolve_many([ref['sha256']],expected_sizes={ref['sha256']:ref['bytes']})[ref['sha256']]

    def study(self, spec, cohort, strategy, market, targets, roles, *, label=None, parent=None, passive_reference=None):
        name = (label+'-' if label else '')+cohort
        frozen = self.save(name+'-grid',targets)
        manifest = self.save(name+'-manifest',dict(files={cohort+'.json':dict(sha256=frozen['sha256'],byte_size=frozen['bytes'])}))
        formation = self.save(name+'-targets',dict(targets=frozen,target_manifest=manifest))
        candidates,bases,controls = roles
        matrix = [dict(role=r,cohort=cohort,scenario=s) for r in [*candidates,*([] if passive_reference else bases),*controls]
                  for s in (('normal',) if parent else ('normal','cost','delay'))]
        execution = dict(schema='trend_round_v1',cohort=cohort,candidate=label or spec['round_id'],
                         runtime_ref=market,definition_ref=strategy,initial_cash=100000,
                         cost_policy='trend_live_daily_20261204',opening_policy='trend_observed_open_v1')
        if passive_reference:
            execution["passive_reference"] = passive_reference
        if parent:
            execution.update(purpose=label,parent_run=parent)
        study = self.save(name+'-study',dict(schema='qr-formed-research-study-v1',task_id=spec['task_id'],
            lane='trend_following',formation_contract='trend_diagnostic' if parent else 'trend_round',
            matrix_ref=self.save(name+'-matrix',matrix),strategy_ref=strategy,market_ref=market,
            formation_ref=formation,accounts=matrix,candidate_roles=candidates,base_roles=bases,
            control_roles=controls,source_execution=execution))
        return study


def verified_passives(client, inputs, parent, cohort, market, grids, roles, *, stock_roles=None):
    """Select a completed service result only for an identical passive target stream."""
    if not parent or 'passive_reference_builds' not in client.settings:
        return None
    from quant_research_backtest_service.protocol import ServiceError
    try:
        receipt = client.verify(parent['run_id'], parent['trial_id'], parent['definition_sha256'],
                                tables=True, include_plan=True)
        plan = receipt.pop('verified_plan')
        execution = plan['execution']
        source = execution['source_execution']
        accepted = [client.settings['build_sha256'], *client.settings['passive_reference_builds']]
        stock=stock_roles is not None
        contract='trend_stock_round_v1' if stock else 'trend_round'
        policy='trend_stock_round_v1' if stock else 'trend_observed_open_v1'
        cost_policy='trend_stock_round_v1' if stock else 'trend_live_daily_20261204'
        if (receipt['artifact'] != parent['artifact'] or not receipt['formation_authenticated']
                or receipt['build_sha256'] not in accepted or plan['build_sha256'] != receipt['build_sha256']
                or execution['formation_contract'] != contract or source['runtime_ref'] != market
                or source['cohort'] != cohort or source['initial_cash'] != 100000
                or source['cost_policy'] != cost_policy
                or source['opening_policy'] != policy):
            return None
        books = {n+'.parquet' for n in ('daily_account','daily_equity','positions','corporate_actions',
                                        'fills','targets','execution_contract','decisions')}
        if stock:
            from .dynamic_stock_orders import program_identity
            strategy=read(inputs.service.resolve(source['definition_ref']['sha256']))
            if strategy['program']!=program_identity() or any(stock_roles[r]!=strategy['roles'][r] for r in roles):
                return None
            books={n+'.parquet' for n in ('accounting','daily_equity','orders','positions','targets',
                                           'corporate_actions','tax_ledger','corporate_action_issues')}
        accounts = []
        for account in receipt['accounts']:
            if account['role'] in roles:
                tables = [t for t in account['tables'] if t['name'] in books]
                if len(tables) != len(books) or {t['name'] for t in tables} != books:
                    return None
                accounts.append(dict(account, tables=tables))
        bindings = [a for a in execution['accounts'] if a['role'] in roles]
        expected = {(r, s) for r in roles for s in ('normal', 'cost', 'delay')}
        if {(a['role'],a['scenario']) for a in accounts} != expected or len(accounts) != len(expected):
            return None
        ids = {(a['role'],a['scenario']):a['computation_id'] for a in accounts}
        if len(bindings) != len(expected) or any(a['cohort'] != cohort or
                ids[a['role'],a['scenario']] != a['account_identity']['account_id'] for a in bindings):
            return None
        target, = {a['account_identity']['identity']['targets'] for a in bindings}
        original = read(inputs.service.resolve(target))
        if any(original[r] != grids[r] for r in roles):
            return None
    except (KeyError, ValueError, ServiceError):
        return None
    plan_ref = inputs.save(cohort+'-passive-plan', plan)
    reference = {k:parent[k] for k in ('run_id','trial_id','definition_sha256','artifact')}
    reference.update(plan_ref=plan_ref, roles=list(roles), build_sha256=receipt['build_sha256'],
                     accounts_sha256=passive_book_digest(accounts))
    return reference, dict(reference=reference, accounts=accounts)


def passive_book_digest(accounts):
    rows = [{**account, 'tables':[{k:t[k] for k in ('name','bytes','sha256')} for t in account['tables']]}
            for account in accounts]
    return sha256(canonical_bytes(rows)).hexdigest()


def comparison_books(folder, receipt):
    source = folder/'passive-verified.json'
    plan_path = folder/'service-plan.json'
    if not source.exists() and not plan_path.exists():
        return receipt
    reference = read(plan_path)['execution']['source_execution'].get('passive_reference')
    if not reference:
        return receipt
    prior = read(source)
    if prior['reference'] != reference or passive_book_digest(prior['accounts']) != reference['accounts_sha256']:
        raise ValueError('referenced passive receipt differs from the funded plan')
    return dict(receipt, accounts=[*receipt['accounts'], *prior['accounts']], passive_reference=reference)


def target_states(grid, dates):
    rows = []
    current = {}
    for day in dates[:-1]:
        current = grid.get(str(day.date()),current)
        rows.append(current)
    return pd.DataFrame([{},*rows],index=dates).fillna(0.)


def event_variant(grid, peer, dates, a, b):
    ca,cb = target_states(grid,dates).align(target_states(peer,dates),axis=1,fill_value=0)
    census = diag.c1_trigger_census(a,b,candidate_weights=ca,baseline_weights=cb)
    if not census['events']:
        return None, census
    event = max(census['events'],key=lambda e:e['drop'])
    start = dates.get_loc(pd.Timestamp(event['start']))
    delta = ca-cb
    changed = delta.ne(delta.shift()).any(axis=1).to_numpy().nonzero()[0]
    stop = next((int(i) for i in changed if i>start),len(dates))
    result = dict(grid)
    for i in range(start,stop):
        day = str(dates[i-1].date())
        result.pop(day,None)
        if i==start or day in peer:
            result[day] = cb.iloc[i][cb.iloc[i]>0].to_dict()
    if stop < len(dates):
        result[str(dates[stop-1].date())] = ca.iloc[stop][ca.iloc[stop]>0].to_dict()
    return result, census


def source_symmetry(source, market, inputs):
    """Check actual role scopes, opening terms and split coverage of the verified market."""
    plan = read(source/'service-plan.json')
    bindings = plan['execution']['accounts']
    actual = [r['account_identity']['identity']['shared_market_ref'] for r in bindings]
    if any(ref != actual[0] for ref in actual) or plan['execution']['source_execution']['runtime_ref'] != market:
        raise ValueError('adjudication market differs across roles or scenarios')
    result = _scope_symmetry(plan, market, inputs, actual[0])
    origin = plan['execution']['source_execution'].get('passive_reference')
    if origin:
        parent = read(inputs.service.resolve(origin['plan_ref']['sha256']))
        bindings = parent['execution']['accounts']
        shared, = {r['account_identity']['identity']['shared_market_ref']['sha256'] for r in bindings}
        reference = bindings[0]['account_identity']['identity']['shared_market_ref']
        if parent['execution']['source_execution']['runtime_ref'] != market or shared != reference['sha256']:
            raise ValueError('passive adjudication market differs')
        result['referenced_passives'] = _scope_symmetry(parent, market, inputs, reference)
    return result


def _scope_symmetry(plan, market, inputs, shared):
    bindings = plan['execution']['accounts']
    metadata_path = inputs.service.resolve_many([shared['sha256']],
        expected_sizes={shared['sha256']:shared['bytes']})[shared['sha256']]
    def consumed(ref):
        return read(inputs.service.resolve_many([ref['sha256']],expected_sizes={ref['sha256']:ref['bytes']})[ref['sha256']])
    terms = consumed(market)
    halts = {(s,d):mode for s,d,mode in consumed(terms['opening'])}
    splits = consumed(terms['splits'])['events']
    with ZipFile(metadata_path) as packet:
        header = json.loads(packet.read('metadata.json'))
        sessions = header['sessions']
        if sessions != terms['sessions']:
            raise ValueError('adjudication session scope differs')
        count = 0
        for i,symbol in enumerate(header['symbols']):
            for index,q in json.loads(packet.read(str(i))):
                mode = halts.get((symbol,sessions[index]))
                if (q[10] != (mode in ('morning','full')) or q[11] != (mode=='full')
                        or q[10] and q[9] is not None):
                    raise ValueError('adjudicated opening status differs')
                count += int(q[10])
    roles = {r['role'] for r in bindings}
    if set(header['scopes']) != roles:
        raise ValueError('adjudicated role missing')
    for role,scope in header['scopes'].items():
        selected = set(scope.get('target_symbols',scope['carriers']))
        expected = {(s['symbol'],s['first_observed_post_record_open'],s['ratio'],s['rounding']) for s in splits
                    if s['symbol'] in selected and sessions[0]<=s['first_observed_post_record_open']<=sessions[-1]}
        observed = {(s['symbol'],s['ex_date'],s['basis']['ratio'],s['basis']['rounding'])
                    for s in header['corporate_actions'] if s['kind']=='split' and s['symbol'] in selected}
        if observed != expected:
            raise ValueError('split coverage differs for '+role)
    return dict(status='observed',runtime_ref=market,shared_market_ref=shared,roles=sorted(roles),
                checked_opening_halts=count,source_terms={k:terms[k] for k in ('opening','splits','cash','payments')})


def search_scores(spec, accounts, grids, historical, history_scope=None):
    observations = {r:returns for (r,s),(_,returns) in accounts.items() if s=='normal'}
    dates = next(iter(observations.values())).index
    if not all(s.index.equals(dates) for s in observations.values()):
        raise ValueError('search family account calendars differ')
    clock = historical.index if historical is not None else dates
    if not len(clock) or not clock.equals(dates[:len(clock)]):
        raise ValueError('search history requires the common observed calendar')
    observations_at = clock[:-1:20]
    weights = {}
    for role in observations:
        active = {}
        rows = []
        for day in clock:
            active = grids[role].get(str(day.date()),active)
            if day in observations_at:
                rows.append(active)
        weights[role] = pd.DataFrame(rows,index=observations_at).fillna(0.)
    # A never-invested arm has zero weight on every carrier in the sampled family.
    if any(not len(frame.columns) for frame in weights.values()):
        carrier = next((code for frame in weights.values() for code in frame.columns), '__cash_only__')
        for role, frame in weights.items():
            if not len(frame.columns):
                weights[role] = frame.reindex(columns=[carrier], fill_value=0.)
    clusters = diag.deduplicate_behaviors(weights,promoted_controls=spec.get('promoted_controls',()))['clusters']
    reps = {r:k for k,group in clusters.items() for r in group}
    full = pd.DataFrame({r:observations[r] for r in clusters})
    common = full.loc[clock] if historical is None else historical.join(full.loc[clock],validate='one_to_one')
    if spec.get('c5_count_rule') == 'prior_effective_n_plus_current_clusters':
        count = history_scope['effective_n'] + len(clusters)
    else:
        count = spec['effective_search_count']
    if common.isna().any().any() or count < common.shape[1]:
        raise ValueError('declared C5 family omits observed search trials')
    bounds = {}
    if historical is not None:
        if not history_scope or count != history_scope['effective_n']+len(clusters):
            raise ValueError('historical search count differs from frozen representative scope')
        previous = set(history_scope['historical_instruments'])
        symbols = sorted(previous.union(*(frame.columns for frame in weights.values())))
        for role,frame in weights.items():
            values = frame.reindex(columns=symbols,fill_value=0.)
            outside = values.drop(columns=sorted(previous)).to_numpy().ravel()
            array = values.to_numpy()
            total = np.square(array-array.mean()).sum()
            residual = np.square(outside-outside.mean()).sum() if outside.size else 0.
            bounds[role] = float(np.sqrt(max(0.,1-residual/total))) if total else 1.
    targets = list(dict.fromkeys(reps[r] for r in spec['candidate_ids']))
    def family(frame):
        return diag._c5_family(frame,targets,count,None,None,8,20,1000,1964053)
    common_scores = family(common)
    current_scores = common_scores if historical is None else family(full)
    scores = {}
    for role in spec['candidate_ids']:
        rep = reps[role]
        row = dict(common_scores[rep],common_end=str(clock[-1].date()),common_sessions=len(clock),
                   current_representative=rep,current_clusters=clusters,full_current=current_scores[rep],
                   correlation_upper_bounds=bounds)
        if bounds and max(bounds.values())>.98:
            row.update(status='unverified',reason='cross-round behavior needs direct representative comparison')
        scores[role] = row
    return scores


def diagnostics(spec, accounts, grids, panels, functions, symmetry, historical=None, history_scope=None):
    """Pair measured books with direct controls. Unknown source or history evidence stays visible."""
    output, variants, peers = {},defaultdict(dict),defaultdict(dict)
    scores = search_scores(spec,accounts,grids,historical,history_scope)
    for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
        main,a = accounts[role,'normal']
        control,b = accounts[peer,'normal']
        rule = spec['signals'][role]
        stresses = {key:dict(candidate=accounts[role,s][0],control=accounts[peer,s][0])
                    for s,key in (('cost','cost_2x'),('delay','delay_1d'))}
        controls = [peer,*[f'{base}-{rule["step"]}' for base in spec['passives']]]
        flags = dict(C2=main['C2'],C3=diag.c3_margin_and_stress(a,b,**stresses),
                     C4=diag.c4_placebo_comparison(main,{r:accounts[r,'normal'][0] for r in controls}),
                     C5=scores[role],
                     C6=diag.c6_patch_depth(rule['lineage']),
                     C7=diag.c7_prospective_shrinkage(spec['prospective_records']),C9=main['C9'],C10=symmetry)
        if control['exposure']>0:
            flags['C8']=diag.c8_equal_exposure_derisk(b,a,main['exposure'],control['exposure'])
        purposes = supplemental_purposes(main['calendar_cagr'],flags)
        if (spec.get('independent_concentration_probe') and (main['C2']['top_asset_share'] or 0) > .50
                and 'single_asset_exclusion' not in purposes):
            purposes = (*purposes,'single_asset_exclusion')
        loo,census = event_variant(grids[role],grids[peer],a.index,a,b)
        flags['C1'] = dict(census,service_reruns=list(purposes))
        if 'parameter_neighborhood' in purposes:
            if len(rule['neighbors'])<2:
                raise ValueError('eligible candidate lacks the frozen parameter neighborhood')
            for name,params in rule['neighbors'].items():
                variant = role+'-'+name
                variants['parameter_neighborhood'][variant] = variant_grid(panels,a.index,rule,functions[role],params)
                peers['parameter_neighborhood'][variant] = [role,peer]
            if loo is not None:
                variants['event_exclusion'][role+'-LOO'] = loo
                peers['event_exclusion'][role+'-LOO'] = [role,peer]
        if 'single_asset_exclusion' in purposes:
            symbol = max(main['asset_pnl'],key=main['asset_pnl'].get)
            variants['single_asset_exclusion'][role+'-omit'] = variant_grid(
                panels,a.index,rule,functions[role],{},excluded_symbol=symbol)
            peers['single_asset_exclusion'][role+'-omit'] = [role,peer]
        output[role] = diag.summarize_c1_to_c10(flags,start=str(a.index[0].date()),
                                                end=str(a.index[-1].date()),sessions=len(a))
    return output,variants,peers


def variant_grid(panels, dates, rule, function, params, *, excluded_symbol=None):
    from quant_research_signal_runtime.dynamic_etf_round import _formation, market_input
    if excluded_symbol is not None:
        panels = {name: panel.drop(columns=excluded_symbol) for name,panel in panels.items()}
    factor = market_input(panels, [rule])
    rule = dict(rule,parameters={**rule.get('parameters',{}),**params})
    prior = frozenset()
    result = {}
    for i in panels['price'].index.get_indexer(dates[:-1:rule['step']]):
        chosen = _formation(panels,i,rule,function,prior,False,factor=factor)
        if chosen!=prior or not rule.get('changes_only',False):
            result[str(panels['price'].index[i].date())] = dict.fromkeys(sorted(chosen),1/len(chosen)) if chosen else {}
        prior = chosen
    return result


def deliver_review_batch(ledger, requests, deliveries):
    if accumulate_round_reviews(ledger, requests, deliveries):
        return
    for delivery,ref in zip(deliveries,session.economic_reviews(ledger,reviews=requests),strict=True):
        review = read(Path(ref['path']))
        if not review['complete'] or review['errors']:
            raise ValueError(review['errors'])
        delivery['economic_review_ref'] = ref
    if deliveries:
        session.record_deliveries(ledger,deliveries=deliveries)


def review_and_deliver(root, ledger, spec, results, diagnostics):
    from quant_research.adapters.storage import file_hash
    from quant_research.continuity.session import reference as local_ref
    report = Path('reports')/spec['task_id']
    task,_,_ = session.load_session(ledger,materialize_accounts=False)
    reviewed = {d['comparison_id'] for d in task['deliveries'] if d.get('economic_review_ref')}
    representative = None
    summaries = []
    requests,deliveries = [],[]
    for cohort, accounts in results.items():
        source = root/'service'/cohort
        receipt = read(source/'verified.json')
        for role,peer in zip(spec['candidate_ids'],spec['direct_controls'],strict=True):
            main = accounts[role,'normal'][0]
            body = diagnostics[role]['flags']
            labels = ', '.join(f'{k}={v["status"]}' for k,v in body.items())
            folder = root/'central'/cohort/role
            result = read(folder/'result.json')
            path = report/'candidates'/role/(cohort+'.md')
            path.parent.mkdir(parents=True,exist_ok=True)
            analysis = dict(zip(ANALYSIS_FIELDS,[
                spec['signals'][role]['hypothesis'],
                f"Net return {main['total_return']:.4%}. Instrument PnL in CNY {main['asset_pnl']}.",
                f"Maximum drawdown {main['max_drawdown']:.4%}. Calendar-year PnL in CNY {main['year_pnl']}.",
                f"Mean exposure {main['exposure']:.4%}, filled orders {main['fills']}, fees {main['fees']:.2f} CNY, "
                f"slippage {main['slippage']:.2f} CNY.",
                f"Direct control {peer} net return {accounts[peer,'normal'][0]['total_return']:.4%}. "
                f"Double-cost return {accounts[role,'cost'][0]['total_return']:.4%}. "
                f"Delayed return {accounts[role,'delay'][0]['total_return']:.4%}.",
                f"Continuous-account diagnostics {labels}. {spec['signals'][role]['reopen_condition']}",
            ],strict=True))
            text = [f'# {role} · {cohort}',f"Service run `{receipt['run_id']}`, archive `{receipt['artifact']['sha256']}`.",
                    *analysis.values()]
            publish_once(path,('\n\n'.join(text)+'\n').encode('utf8'))
            summaries.append(local_ref(path))
            comparison = result['delivery_comparison_id']
            if comparison not in reviewed:
                requests.append(dict(comparison_id=comparison,report_ref=local_ref(path),analysis=analysis,
                    evidence_refs=[local_ref(root/'diagnostics.json'),local_ref(source/'verified.json')],
                    output=str(folder/'economic-review.json')))
                deliveries.append(dict(item_id=role+'-'+cohort,classification=spec['signals'][role]['classification'],
                    status='completed',comparison_id=comparison,result_ref=local_ref(folder/'result.json')))
            if representative is None:
                representative = (folder,source,path,result)
    deliver_review_batch(ledger, requests, deliveries)
    folder,source,path,result = representative
    books = folder.parent/'books'
    account = result['accounts']['candidate:normal']
    audit = folder/'economic-review.json'
    steps = dict(prepare=source/'prepared.json',replay=source/'verified.json',audit=audit,
                 comparison=folder/'result.json',report=path,archive=books/'artifact_bundle.json',readback=audit)
    validation = root/'representative.json'
    immutable(validation,dict(flow_identity=session.flow_identity(),adapter_engine='rust_order_service',initial_cash=100000,
        steps={k:dict(status='passed',evidence_refs=[local_ref(v)]) for k,v in steps.items()},
        account_refs=[dict(**{k:v for k,v in account.items() if k!='manifest_sha256'},root=str(books),
                           manifest_sha256=file_hash(books/'accounts'/account['account_id']/'manifest.json'))]))
    session.record_validation(ledger,local_ref(validation))
    return session.close_session(ledger,evidence_refs=[local_ref(root/'protocol-freeze.json'),local_ref(validation),
        local_ref(root/'diagnostics.json'),local_ref(root/'prefixes.json'),*summaries],
        conclusion=f"{len(spec['candidate_ids'])} candidates, {len(results)} cohort comparisons each. "
                   "Economic reviews and continuous-account diagnostics are archived.",
        report_dirs=[str(report.resolve())])


def run(spec_file):
    spec = read(spec_file)
    ledger = MySQLResearchLedger('trend_following',workspace=Path.cwd())
    task,task_path,_ = session.load_session(ledger,materialize_accounts=False)
    if (task['run_id']!=spec['task_id'] or task['scope']!='research' or task['status']!='active'
            or task['round_number']!=spec['round_number']):
        raise ValueError('frozen specification requires its matching active task')
    root = Path(task_path).parent
    functions = registered_signals(spec)
    for ref in spec['contracts']:
        verify_ref(ref,ledger.workspace)
    if spec['proposal_ref'] not in spec['contracts']:
        raise ValueError('proposal absent from frozen contracts')
    immutable(root/'protocol-freeze.json',spec)
    with ServiceClient() as client, frozen_market_batch():
        inputs = RoundInputs(root/'studies',ledger,client)
        protocol = inputs.pin(root/'protocol-freeze.json')
        market = spec['market']
        if market['packet']['sha256']!=spec['source_sha256']:
            raise ValueError('signal packet differs from admitted execution market')
        for ref in source_objects(market):
            inputs.pin(inputs.resolve(ref))
        cash = {(x['symbol'],x['ex_date']):(x['record_date'],x['pay_date'],x['div_cash'])
                for x in read(inputs.resolve(market['cash']))}
        pay = {(x['symbol'],x['pay_date']):x for x in read(inputs.resolve(market['payments']))}
        panels = measured(root,'prepare_market',trend_market,inputs.resolve(market['packet']),market['packet'],
            read(inputs.resolve(market['splits']))['events'],cash,
            {(x['symbol'],x['ex_date']) for x in market['post_split_cash']},payment_terms=pay,
            prefix_dates=lambda calendar:sorted(set.union(*sample_calendar(spec,calendar).values())))
        timings = {}
        grids,samples = measured(root,'form_round',form_round,spec,panels,functions,timings)
        with (root/'round-stages.jsonl').open('a',encoding='utf8') as stream:
            stream.write(json.dumps(dict(formation_seconds=timings))+'\n')
        immutable(root/'prefixes.json',samples)
        candidates,controls = spec['candidate_ids'],spec['direct_controls']
        bases = [f'{base}-{step}' for base in spec['passives'] for step in spec['grids']]
        role_map = {r:[p] for r,p in zip(candidates,controls,strict=True)}
        code = {r:inputs.pin(Path(inspect.getsourcefile(fn))) for r,fn in functions.items()}
        strategy = inputs.save('strategy',dict(schema='dynamic_etf_formed_trend_v1',candidate_id=spec['round_id'],
            candidates={r:r for r in candidates},controls=role_map,roles={r:r for r in candidates+controls+bases},
            protocol_ref=protocol,python_sources=code))
        studies, markets, session_counts = {}, {}, {}
        for cohort,(first,last) in spec['periods'].items():
            dates = panels['price'].loc[first:last].index.strftime('%Y-%m-%d').tolist()
            session_counts[cohort] = len(dates)
            markets[cohort] = inputs.save(cohort+'-market',dict(market,sessions=dates))
            parent = spec.get('passive_references', {}).get(cohort)
            frozen = inputs.root/(cohort+'-study.json')
            if frozen.exists():
                parent = read(frozen)['source_execution'].get('passive_reference')
            reused = verified_passives(client, inputs, parent, cohort, markets[cohort], grids[cohort], bases)
            if frozen.exists() and parent and (not reused or reused[0] != parent):
                raise ValueError('cannot verify the passive reference of the already frozen study')
            if reused:
                folder = root/'service'/cohort
                folder.mkdir(parents=True, exist_ok=True)
                immutable(folder/'passive-verified.json', reused[1])
            studies[cohort] = inputs.study(spec,cohort,strategy,markets[cohort],grids[cohort],
                (candidates,bases,controls), passive_reference=reused[0] if reused else None)
        inputs.save('studies',studies)
        if spec.get('full_prefix_count'):
            from .dynamic_round_report import audit_secular_prefixes
            counts = measured(root,'full_physical_prefixes',audit_secular_prefixes,spec,root,panels,grids)
            if sum(sum(arms.values()) for arms in counts.values()) != spec['full_prefix_count']:
                raise ValueError('physical prefix count differs from frozen scope')
            immutable(root/'all-prefixes.json',counts)
        index = session.reference(inputs.root/'studies.json')
        period = dict(spec['period_plan'], strategy_ids=candidates,
                      data_admission_refs=[session.reference(root/'protocol-freeze.json'),index])
        immutable(root/'period-plan.json',period)
        session.record_period_plan(ledger,plan_ref=session.reference(root/'period-plan.json'))
        events = [json.loads(line) for line in Path(task['timing_path']).read_bytes().splitlines()]
        if not any(e.get('evidence_kind')=='targets' and index in e['evidence_refs'] for e in events):
            session.record_evidence(ledger,evidence_kind='targets',evidence_refs=[index])
        measurements = {}
        from quant_research_signal_runtime.dynamic_etf_round import funded_pipeline
        def prepare_main(cohort):
            return measured(root,'prepare/'+cohort,form_study,client,root/'service'/cohort,studies[cohort],spec['round_id']+'-'+cohort)
        def submit_main(cohort, formed):
            return measured(root,'submit/'+cohort,submit_study,client,root/'service'/cohort,formed)
        def verify_main(cohort, submitted):
            with ServiceClient(client.release) as reader:
                return measured(root,'wait_verify/'+cohort,verify_study,reader,root/'service'/cohort,studies[cohort],spec['round_id']+'-'+cohort,submitted)
        first_path = root/'first-comparison.json'
        first_cohort = read(first_path)['cohort'] if first_path.exists() else max(studies, key=session_counts.__getitem__)
        for cohort,receipt in funded_pipeline(studies,prepare_main,submit_main,verify_main,
                                              session_counts=session_counts, prepare_workers=2):
            if cohort == first_cohort and spec.get('full_prefix_count'):
                from .dynamic_round_report import first_comparison
                first_comparison(root,spec,cohort,grids[cohort],receipt)
            receipt = comparison_books(root/'service'/cohort, receipt)
            measurements[cohort] = measured(root,'read_books/'+cohort,account_results,receipt)
        measurements = {cohort:measurements[cohort] for cohort in studies}
        cohort = 'continuous_2020'
        source = root/'service'/cohort
        symmetry = source_symmetry(source,markets[cohort],inputs)
        historical = pd.read_parquet(inputs.resolve(spec['historical_returns_ref'])) if spec.get('historical_returns_ref') else None
        history_scope = read(inputs.resolve(spec['historical_search_ref'])) if historical is not None else None
        grades,variants,peers = diagnostics(spec,measurements[cohort],grids[cohort],panels,functions,symmetry,historical,history_scope)
        normal = read(source/'verified.json')
        parent = {k:normal[k] for k in ('run_id','trial_id','artifact')}
        parent['definition_sha256'] = read(source/'prepared.json')['definition_sha256']
        parent_targets = read(inputs.root/(cohort+'-targets.json'))['targets']
        for purpose,variant_grids in variants.items():
            variants_list = list(variant_grids)
            declaration = inputs.save(purpose+'-protocol',dict(task_id=spec['task_id'],purpose=purpose,
                source_sha256=spec['source_sha256'],parent_protocol_ref=protocol,parent_targets_ref=parent_targets,
                candidate_ids=variants_list,base_roles=bases,controls=peers[purpose]))
            variant_strategy = inputs.save(purpose+'-strategy',dict(schema='dynamic_etf_formed_trend_v1',
                candidate_id=purpose,roles={r:r for r in variants_list},candidates={r:r for r in variants_list},
                controls=peers[purpose],protocol_ref=declaration,parent_strategy_ref=strategy))
            study = inputs.study(spec,cohort,variant_strategy,markets[cohort],variant_grids,
                (variants_list,[],[]),label=purpose,parent=parent)
            receipt = measured(root,'supplement/'+purpose,funded,client,root/'supplements'/purpose,study,spec['round_id']+'-'+purpose)
            summary = account_results(receipt)
            for variant in variants_list:
                role,peer = peers[purpose][variant]
                target = grades[role]['flags']['C2' if purpose=='single_asset_exclusion' else 'C1']
                actual = summary[variant,'normal'][0]
                target.setdefault('service_results',{})[variant] = dict(artifact=receipt['artifact'],run_id=receipt['run_id'],
                    calendar_cagr=actual['calendar_cagr'],net_excess=actual['total_return']-measurements[cohort][peer,'normal'][0]['total_return'])
        for role,grade in grades.items():
            c1 = grade['flags']['C1']
            if 'parameter_neighborhood' in c1['service_reruns']:
                values = [c1['service_results'][role+'-'+name]['calendar_cagr'] for name in spec['signals'][role]['neighbors']]
                c1['neighbor_mean'] = sum(values)/len(values)
                loo = c1['service_results'].get(role+'-LOO')
                margin = grade['flags']['C3']['unrounded_return_margin']
                c1['service_loo_excess'] = loo['net_excess'] if loo else None
                if (c1['neighbor_mean'] < spec['neighbor_cagr_floor']
                        or loo and margin>0 and loo['net_excess']<margin/2):
                    c1['status'] = 'flagged'
        immutable(root/'diagnostics.json',grades)
        if spec.get('full_prefix_count'):
            from .dynamic_round_report import write_report
            measured(root,'write_report',write_report,root,spec,panels)
        measured(root,'central_collect',collect,root,studies)
        return review_and_deliver(root,ledger,spec,measurements,grades)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frozen_spec',type=Path)
    parser.add_argument('--report',action='store_true',help='read verified service books and write the round report')
    args = parser.parse_args()
    if args.report:
        from .dynamic_round_report import write_report
        spec = read(args.frozen_spec)
        root = args.frozen_spec.parent
        if read(root/'protocol-freeze.json') != spec or root.name != spec['task_id']:
            raise ValueError('report requires the original task and frozen specification')
        write_report(root,spec)
    else:
        print(run(args.frozen_spec))
