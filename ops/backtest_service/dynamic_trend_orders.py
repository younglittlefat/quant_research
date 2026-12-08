"""Bind frozen dynamic ETF targets to each funded Rust account's close decisions."""
from hashlib import sha256

import pandas as pd

from quant_research.adapters.order_timing import stage
from quant_research_backtest_service.protocol import canonical_bytes, parse_json, require
from quant_research_backtest_service.admission import publish_once
from quant_research_signal_runtime.dynamic_etf_execution import pack_market
from quant_research_signal_runtime.trend_provider import declared_close_orders
from quant_research_signal_runtime.trend_deployed import FrozenFamilyMix

from .admit_research_orders import immutable, reference, source_objects
from .form_trend_orders import standard_orders, stress_orders, trend_batch
from .formed_research_orders import study_matrix


class FrozenCloses:
    def __init__(self, sessions, quotes, delay, native=None, *, close=None):
        self.sessions = pd.DatetimeIndex(sessions)
        self.close = close or (lambda day, symbol: quotes[day][symbol]['close'])
        self.cutoff = sessions[-delay]
        self.native = native

    def _decision(self, targets):
        def decide(day, portfolio):
            if self.native is not None and day < self.cutoff:
                return self.native.decision(day,portfolio)
            rebalance = day < self.cutoff and day in targets
            weights = targets[day] if rebalance else {}
            orders = declared_close_orders(weights, portfolio['holdings'], portfolio['total_value'],
                                         lambda s: self.close(day, s)) if rebalance else []
            return dict(decision_date=day, decision_model='frozen_dynamic_etf_targets',
                        rebalance=rebalance, orders=orders, target_portfolio={
                            'target_positions': {s: {'target_weight': w} for s, w in weights.items()}})
        return decide


def account_binding(shared_ref, carriers, delay, bps):
    return dict(schema='qr-trend-orders-v2', market_ref=shared_ref, carriers=carriers,
                account=dict(schema='qr-trend-v2-close-targets-v1', initial_cash=100000.,
                             opening_policy='trend_observed_open_v1', targets={},
                             opening_buy_allocation='proportional_lots_after_sales_v1',
                             delay=delay, slippage_bps=bps))


def diagnostic_references(study, protocol, strategy, peer_roles, release):
    """Read parent books through the same verified service interface as a primary comparison."""
    from .service_client import ServiceClient

    parent = study['source_execution']['parent_run']
    with ServiceClient(release) as client:
        receipt = client.verify(parent['run_id'], parent['trial_id'], parent['definition_sha256'], tables=True, include_plan=True)
    plan = receipt['verified_plan']
    execution = plan['execution']
    require(receipt['formation_authenticated'] and receipt['artifact'] == parent['artifact']
            and plan['task_id'] == study['task_id'] and execution['formation_contract'] == 'trend_round'
            and execution['source_execution']['definition_ref'] == strategy['parent_strategy_ref']
            and execution['source_execution']['runtime_ref'] == study['market_ref'], 'dynamic_diagnostic_parent_differs')
    cohort = study['source_execution']['cohort']
    books = {}
    expected = {name + '.parquet' for name in ('daily_account', 'daily_equity', 'positions', 'fills',
                                               'targets', 'decisions', 'corporate_actions', 'execution_contract')}
    sources = [(receipt, execution, peer_roles, True)]
    inherited = execution['source_execution'].get('passive_reference')
    if inherited:
        needed = peer_roles.intersection(inherited['roles'])
        if needed:
            with ServiceClient(release) as client:
                previous = client.verify(inherited['run_id'], inherited['trial_id'], inherited['definition_sha256'],
                                         tables=True, include_plan=True)
            old_plan = previous['verified_plan']
            require(previous['artifact'] == inherited['artifact'] and previous['formation_authenticated']
                    and sha256(canonical_bytes(old_plan)).hexdigest() == inherited['plan_ref']['sha256'],
                    'dynamic_diagnostic_passive_reference_differs')
            sources.append((previous, old_plan['execution'], needed, False))
    for source, source_plan, required, current in sources:
        bindings = {(r['role'], r['scenario']):r for r in source_plan['accounts']}
        for row in source['accounts']:
            if row['role'] not in required or row['scenario'] != 'normal':
                continue
            identity = bindings[row['role'],row['scenario']]['account_identity']
            require(identity['account_id'] == row['computation_id'] and row['cohort'] == cohort
                    and (not current or identity['identity']['targets'] == protocol['parent_targets_ref']['sha256']),
                    'dynamic_diagnostic_reference_identity_differs')
            refs = {t['name']: {k:t[k] for k in ('sha256','bytes')} for t in row['tables'] if t['name'] in expected}
            require(refs.keys() == expected and row['role'] not in books, 'dynamic_diagnostic_reference_books_missing')
            books[row['role']] = dict(account_id=row['computation_id'], tables=refs)
    require(books.keys() == peer_roles, 'dynamic_diagnostic_parent_roles_missing')
    return dict(parent_run=parent, accounts=books)


def form_dynamic_study(study, strategy, matrix, source_file, resolve, files, target, output, binary, timer):
    def load(ref):
        return parse_json(resolve(ref).read_bytes())

    protocol = load(strategy['protocol_ref'])
    extended = protocol.get('purpose') in ('incumbent_extension','parameter_neighborhood','event_exclusion','single_asset_exclusion')
    bases = (set(protocol['base_roles']) if extended else
             {f'{p}-{g}' for p in protocol['passives'] for g in protocol['grids']})
    candidates = protocol['candidate_ids']
    control_map = (protocol['controls'] if extended else
                   {r:[q] for r,q in zip(candidates,protocol['direct_controls'],strict=True)})
    roles = [set(candidates), bases, {q for peers in control_map.values() for q in peers}]
    if extended:
        parent=load(protocol['parent_protocol_ref'])
        require(parent['task_id']==protocol['task_id'] and parent['source_sha256']==protocol['source_sha256']
                and set(control_map)==set(candidates), 'dynamic_etf_supplement_parent_differs')
        for ref in source_objects(protocol):
            resolve(ref)
    references = {}
    if study['formation_contract'] == 'trend_diagnostic':
        require(protocol.get('purpose') in {'parameter_neighborhood','event_exclusion','single_asset_exclusion'}
                and study['source_execution']['purpose'] == protocol['purpose']
                and not roles[0].intersection(roles[1] | roles[2]), 'invalid_dynamic_diagnostic_variant')
        references = diagnostic_references(study, protocol, strategy, roles[1] | roles[2], binary.parent)
        roles = [set(candidates), set(), set()]
    study_matrix(study, matrix, dynamic_inventory=roles)
    registered = {}
    for row in study['accounts']:
        require(set(row) <= {'role','cohort','scenario','input_ref','orders_ref'},
                'dynamic_etf_unrecognized_account_binding')
        registered[row['role'],row['cohort'],row['scenario']] = row
    market = load(study['market_ref'])
    formation = load(study['formation_ref'])
    execution = study['source_execution']
    cohort = execution['cohort']
    require(protocol['task_id'] == study['task_id'] and protocol['source_sha256'] == market['packet']['sha256']
            and execution['definition_ref'] == study['strategy_ref'] and execution['runtime_ref'] == study['market_ref']
            and all(row['cohort'] == cohort for row in matrix), 'dynamic_etf_execution_binding_differs')
    for ref in source_objects([market, strategy, formation]):
        resolve(ref)
    inventory = load(formation['target_manifest'])['files'][cohort+'.json']
    require(formation['targets'] == {'sha256': inventory['sha256'], 'bytes': inventory['byte_size']},
            'dynamic_etf_frozen_target_digest_differs')
    targets = load(formation['targets'])
    require(set(targets) == set.union(*roles) == set(strategy['roles'])
            and strategy['candidates'] == {r:r for r in candidates}
            and strategy['controls'] == control_map,
            'dynamic_etf_frozen_roles_differ')
    sessions = market['sessions']
    halts = {(s, d): v for s, d, v in load(market['opening'])}
    events = load(market['splits'])['events']
    decisions = {(x['symbol'], x['ex_date']): (x['record_date'], x['pay_date'], x['div_cash'])
                 for x in load(market['cash'])}
    payments = {(x['symbol'], x['pay_date']): x for x in load(market['payments'])}
    basis = {(r['symbol'], r['ex_date']): r['basis'] for r in market['post_split_cash']}
    output.mkdir(parents=True, exist_ok=True)
    members, tables, assets, samples, traces = {}, {}, {}, {}, {}
    bindings, rows = [], []
    frozen_grids = {}
    carrier_sets = {role: sorted({symbol for weights in grid.values() for symbol in weights})
                    for role, grid in targets.items()}
    if protocol.get('purpose') == 'incumbent_extension':
        carrier_sets['family_mix'] = load(protocol['native_config_ref'])['symbols']
    scopes = {role: set(names or [market['empty_account_quote_symbol']]) for role, names in carrier_sets.items()}
    # An empty 100k account cannot initiate a position below the declared 500 CNY order floor.
    cash_scopes = {role for role, grid in targets.items() if grid and all(
        w > 0 and w * 100000. < 500. for weights in grid.values() for w in weights.values())}
    reference_run = execution.get('passive_reference')
    if reference_run:
        require(set(reference_run['roles']) == bases, 'dynamic_etf_passive_inventory_differs')
        for role in bases:
            assets[role] = carrier_sets[role]
            del scopes[role]
        cash_scopes -= bases
    universe = set.union(*scopes.values())
    raw, closes = pack_market(resolve(market['packet']), market['packet'], sessions, universe,
                              halts, events, decisions, payments, basis, scopes=scopes, cash_scopes=cash_scopes)
    shared_ref = dict(sha256=sha256(raw).hexdigest(), bytes=len(raw))
    packed = output / shared_ref['sha256']
    publish_once(packed, raw)
    files.add(packed)
    del raw
    with trend_batch(binary, output) as run:
        for role in dict.fromkeys(row['role'] for row in matrix):
            grid = targets[role]
            require(set(grid) <= set(sessions[:-1]) and all(all(w > 0 for w in weights.values())
                    and sum(weights.values()) <= 1.000000001 for weights in grid.values()), 'dynamic_etf_invalid_grid')
            symbols = carrier_sets[role]
            native = None
            stateful = protocol.get('purpose')=='incumbent_extension' and role=='family_mix'
            if stateful:
                config=load(protocol['native_config_ref'])
                symbols=config['symbols']
                require(not grid and set(protocol['candidate_ids'])=={'t43'} and bases=={'family_mix'},
                        'incumbent_stateful_policy_differs')
                native=FrozenFamilyMix(pd.read_parquet(resolve(protocol['native_market_ref'])),symbols,config['config'])
            if not stateful:
                frozen_grids[role] = {day:list(weights.items()) for day,weights in grid.items()}
                raw_grid = canonical_bytes(frozen_grids[role])
                grid_sha = sha256(raw_grid).hexdigest()
                publish_once(output/grid_sha, raw_grid)
                del raw_grid
            assets[role] = symbols
            signal = pd.DataFrame(((d,s,w) for d,weights in grid.items() for s,w in weights.items()),
                                  columns=['formation_date','ts_code','target_weight'])
            receipt = pd.DataFrame([(d,len(w)) for d,w in grid.items()],columns=['formation_date','target_count'])
            if stateful:
                receipt=pd.DataFrame(dict(formation_date=sessions[:-1],decision_mode='stateful_native',
                                          native_config_sha256=protocol['native_config_ref']['sha256']))
            tables[role] = {'files': {}}
            for name, frame in (('targets',signal),('receipt',receipt)):
                path = output / f'{role}-{name}.parquet'
                frame.to_parquet(path,index=False)
                files.add(path)
                members[path.name] = reference(path)
                tables[role]['files'][name] = dict(path='formations/'+path.name, sha256=members[path.name]['sha256'])
            for row in (r for r in matrix if r['role'] == role):
                scenario = row['scenario']
                delay, bps = (2 if scenario == 'delay' else 1), (50 if scenario == 'cost' else 25)
                path = output / f'{role}-{scenario}-input.json'
                immutable(path, account_binding(shared_ref, role, delay, bps))
                input_ref = reference(path)
                files.add(path)
                trace = {}
                policy = FrozenCloses(sessions, None, delay, native, close=lambda d, s: closes[d][s])
                with stage(timer, 'order_stateful_decisions', role=role):
                    if stateful:
                        book = run(path, input_ref['sha256'], policy._decision(grid), trace)
                        orders = standard_orders(trace,sessions,delay)
                    else:
                        book, formed = run.form_grid(path,input_ref['sha256'],grid_sha)
                        trace = dict(grid_role=role,orders=formed)
                        orders = [dict(trade_date=sessions[i+delay],ts_code=o['symbol'],side=o['action'],
                                       quantity=o['shares'],price={'rule':'market_open'})
                                  for i,d in enumerate(sessions[:-delay]) for o in formed.get(d,())]
                if cohort == 'cash_start_2026' and scenario == 'normal':
                    samples[role] = stress_orders(book, binary, path, input_ref['sha256'], policy, grid, run=run)
                del book
                order_file = output / f'{role}-{scenario}-orders.json'
                immutable(order_file, orders)
                files.add(order_file)
                order_ref = reference(order_file)
                expected = registered[role,cohort,scenario]
                require(expected.get('input_ref',input_ref)==input_ref and expected.get('orders_ref',order_ref)==order_ref,
                        'dynamic_etf_recomputed_account_differs')
                traces['/'.join((role,cohort,scenario))] = trace
                identity = dict(**row, runtime=study['market_ref']['sha256'], definition=study['strategy_ref']['sha256'],
                                targets=formation['targets']['sha256'], input=input_ref['sha256'], shared_market_ref=shared_ref, initial_cash=100000,
                                cost_policy=execution['cost_policy'], cost=2 if scenario=='cost' else 1,
                                slippage_bps=bps, delay=delay, withdrawal=False)
                bindings.append(dict(**row,input_ref=input_ref,orders_ref=order_ref,account_rule='trend_observed_open_v1',
                                     account_identity=dict(identity=identity,account_id=sha256(canonical_bytes(identity)).hexdigest())))
                rows.append(dict(**row,input_sha256=input_ref['sha256'],orders_ref=order_ref))
                print(cohort,role,scenario,order_ref['sha256'],flush=True)
    proof = output/'formation.json'
    immutable(proof, dict(schema='qr-order-formation-v1',accounts=traces,frozen_grids=frozen_grids,members=members,signal_tables=tables,
                          **({'diagnostic_references': references} if references else {}),
                          formed_study_ref=reference(source_file),required_matrix_ref=study['matrix_ref'],
                          order_formation_build=reference(binary)['sha256'], evaluation_inputs=dict(
                              assets=assets,opening_policy=execution['opening_policy'],execution_samples=samples,
                              attribution_unavailable='Dynamic ETF universe has no frozen regime label history.')))
    files.add(proof)
    with stage(timer, 'order_input_archive'):
        objects=[target.stage_object(path,reference(path)['sha256']) for path in files]
        target.register_objects(objects)
        sizes={r['sha256']:r['byte_size'] for r in objects}
        target.resolve_many(sizes,expected_sizes=sizes)
    return {**study,'accounts':bindings}, reference(proof), sessions[-1], rows
