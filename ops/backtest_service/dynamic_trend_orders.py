"""Bind frozen dynamic ETF targets to each funded Rust account's close decisions."""
from hashlib import sha256

import pandas as pd

from quant_research.adapters.order_timing import stage
from quant_research_backtest_service.protocol import canonical_bytes, parse_json, require
from quant_research_signal_runtime.dynamic_etf_execution import projected_market
from quant_research_signal_runtime.trend_provider import declared_close_orders
from quant_research_signal_runtime.trend_deployed import FrozenFamilyMix

from .admit_research_orders import immutable, reference, source_objects
from .form_trend_orders import run_live, standard_orders, stress_orders
from .formed_research_orders import study_matrix


class FrozenCloses:
    def __init__(self, sessions, quotes, delay, native=None):
        self.sessions = pd.DatetimeIndex(sessions)
        self.quotes = quotes
        self.cutoff = sessions[-delay]
        self.native = native

    def _decision(self, targets):
        def decide(day, portfolio):
            if self.native is not None and day < self.cutoff:
                return self.native.decision(day,portfolio)
            rebalance = day < self.cutoff and day in targets
            weights = targets[day] if rebalance else {}
            orders = declared_close_orders(weights, portfolio['holdings'], portfolio['total_value'],
                                         lambda s: self.quotes[day][s]['close']) if rebalance else []
            return dict(decision_date=day, decision_model='frozen_dynamic_etf_targets',
                        rebalance=rebalance, orders=orders, target_portfolio={
                            'target_positions': {s: {'target_weight': w} for s, w in weights.items()}})
        return decide


def form_dynamic_study(study, strategy, matrix, source_file, resolve, files, target, output, binary, timer):
    def load(ref):
        return parse_json(resolve(ref).read_bytes())

    protocol = load(strategy['protocol_ref'])
    extended = protocol.get('purpose') in ('incumbent_extension','parameter_neighborhood','event_exclusion')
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
    for role in dict.fromkeys(row['role'] for row in matrix):
        grid = targets[role]
        require(set(grid) <= set(sessions[:-1]) and all(all(w > 0 for w in weights.values())
                and sum(weights.values()) <= 1.000000001 for weights in grid.values()), 'dynamic_etf_invalid_grid')
        symbols = sorted({s for weights in grid.values() for s in weights})
        native = None
        stateful = protocol.get('purpose')=='incumbent_extension' and role=='family_mix'
        if stateful:
            config=load(protocol['native_config_ref'])
            symbols=config['symbols']
            require(not grid and set(protocol['candidate_ids'])=={'t43'} and bases=={'family_mix'},
                    'incumbent_stateful_policy_differs')
            native=FrozenFamilyMix(pd.read_parquet(resolve(protocol['native_market_ref'])),symbols,config['config'])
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
        carriers=symbols or [market['empty_account_quote_symbol']]
        account = projected_market(resolve(market['packet']), market['packet'], sessions, carriers,
                                   halts, events, decisions, payments, basis)
        for row in (r for r in matrix if r['role'] == role):
            scenario = row['scenario']
            delay, bps = (2 if scenario == 'delay' else 1), (50 if scenario == 'cost' else 25)
            path = output / f'{role}-{scenario}-input.json'
            immutable(path, dict(schema='qr-trend-orders-v1',account=dict(account,delay=delay,slippage_bps=bps)))
            input_ref = reference(path)
            files.add(path)
            trace = {}
            policy = FrozenCloses(sessions, account['quotes'], delay,native)
            with stage(timer, 'order_stateful_decisions', role=role):
                book = run_live(binary, path, input_ref['sha256'], policy._decision(grid), trace)
            if cohort == 'cash_start_2026' and scenario == 'normal':
                samples[role] = stress_orders(book, binary, path, input_ref['sha256'], policy, grid)
            del book
            order_file = output / f'{role}-{scenario}-orders.json'
            immutable(order_file, standard_orders(trace,sessions,delay))
            files.add(order_file)
            order_ref = reference(order_file)
            expected = registered[role,cohort,scenario]
            require(expected.get('input_ref',input_ref)==input_ref and expected.get('orders_ref',order_ref)==order_ref,
                    'dynamic_etf_recomputed_account_differs')
            traces['/'.join((role,cohort,scenario))] = trace
            identity = dict(**row, runtime=study['market_ref']['sha256'], definition=study['strategy_ref']['sha256'],
                            targets=formation['targets']['sha256'], input=input_ref['sha256'], initial_cash=100000,
                            cost_policy=execution['cost_policy'], cost=2 if scenario=='cost' else 1,
                            slippage_bps=bps, delay=delay, withdrawal=False)
            bindings.append(dict(**row,input_ref=input_ref,orders_ref=order_ref,account_rule='trend_observed_open_v1',
                                 account_identity=dict(identity=identity,account_id=sha256(canonical_bytes(identity)).hexdigest())))
            rows.append(dict(**row,input_sha256=input_ref['sha256'],orders_ref=order_ref))
            print(cohort,role,scenario,order_ref['sha256'],flush=True)
    proof = output/'formation.json'
    immutable(proof, dict(schema='qr-order-formation-v1',accounts=traces,members=members,signal_tables=tables,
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
