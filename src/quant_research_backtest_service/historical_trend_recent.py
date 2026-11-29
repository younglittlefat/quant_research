"""Fund the three fixed 54C risk budgets against their original stateful Base."""

import ast
from contextlib import ExitStack
from pathlib import Path
import socket
from unittest.mock import patch

import numpy as np
import pandas as pd

from quant_research.adapters.storage import RunStore, json_value, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research.core.evaluation import block_evidence, metrics, paired_metrics
from quant_research.core.experiment import canonical_hash
from quant_research_signal_runtime.trend_native_callback import native_decisions
from .aer_reconstruction import pinned
from .historical_trend_legacy import _deny_network, _module, _stage
from .trend_opening_policy import prepare_account_engine


ITEM = 'TREND-RISK-RECENT-54'
DEFINITION = '24018fa58e898d6446064e586831ff8a5d356dcb2f492ea700ae04e6f2ee59cf'
CONTRACT = '26f8d2974b2058229fa05cc1023e6ef02f5c1e5c1ee7843bf24f4717b9b9a625'
RUNTIME = '48c33d85c133f82660345b2f7859bde91ff1bbdcf54567152e1a034e7888b5fc'
BUNDLE = '13a425d94b1256b824cc2ecee080070698438a0c5315982bb9c5d5053862aad6'
SELECTED = ('I28-B01', 'I35-B02', 'I40-02')
MODES = ('raw', 'scaled', 'equal_raw', 'equal_scaled')
ROLES = ('base', 'cash', *(item+'__'+mode for item in SELECTED for mode in MODES))
SCENARIOS = {'normal': (1., 1), 'cost': (2., 1), 'delay': (1., 2)}


def _definitions(source, names, namespace):
    """Load only the named functions/class from the verified original module."""
    tree = ast.parse(source.read_bytes(), str(source))
    tree.body = [node for node in tree.body if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and node.name in names]
    require({node.name for node in tree.body} == set(names), 'missing historical function')
    exec(compile(tree, str(source), 'exec'), namespace)
    return [namespace[name] for name in names]


def _stage_runtime(runtime, scans, scan_identity, scratch, source):
    assets = {'new-scans.parquet': scans, 'new-scans-identity.json': scan_identity}
    for prefix, members in (('new-market/etf', runtime['new_market_identity']), ('support', runtime['support_identity'])):
        assets.update({prefix+'/'+name: digest for name, digest in members.items()})
    for key in ('engine', 'configuration', 'pool'):
        relative = Path(runtime[key]).name
        assets[relative] = runtime[key+'_sha256']
        runtime[key] = str(scratch/relative)
    for name, digest in assets.items():
        path = (scratch/name).resolve()
        require(path.is_relative_to(scratch.resolve()), 'native input escaped its staging root')
        _stage(source(digest), path, digest)
    runtime.update(root=str(scratch), support=str(scratch/'support'))
    return runtime


def _inputs(execution, scratch):
    index = read_json(pinned(execution['source_ref']))
    require(index['schema'] == 'recent54_approved_source_v2' and execution['item'] == ITEM,
            'unknown historical trend source')
    blobs = index['objects']
    paths = {}
    def source(digest):
        if digest not in paths:
            ref = blobs[digest]
            require(ref['sha256'] == digest, 'historical source digest mismatch')
            paths[digest] = pinned(ref)
        return paths[digest]
    contract = read_json(source(CONTRACT))
    runtime = read_json(source(RUNTIME))
    require(contract['runtime_ref']['sha256'] == RUNTIME and contract['initial_cash'] == runtime['initial_cash'] == 100000.,
            'trend capital or runtime differs')
    bundle = read_json(source(BUNDLE))['files']
    identity = read_json(source(bundle['runtime/new-scans-identity.json']['sha256']))
    require(identity['runtime_sha256'] == RUNTIME and identity['sha256'] == bundle['runtime/new-scans.parquet']['sha256'],
            'native scans do not belong to the original runtime')
    calendar = pd.DatetimeIndex(runtime['dates'])
    c = execution['window']
    if execution['cohort'] == 'cash_start_2025':
        require((c['formation_start'], c['end_date']) == ('2025-01-02', '2025-12-31'), 'wrong standard year')
    else:
        require(c in contract['cohorts'] and execution['cohort'] == c['window_id'], 'unknown historical control window')
    days = calendar[(calendar >= c['formation_start']) & (calendar <= c['end_date'])]
    require(len(days) == c['expected_return_sessions']+1 and str(days[0].date()) >= contract['calibration_end'],
            'calibration or calendar overlaps this cash start')
    refs = {Path(r['path']).name: r['sha256'] for r in contract['implementation_refs']}
    engine = _module('_original_r54_account', source(refs['trend_account.py']))
    quotes = pd.read_parquet(source(runtime['sources']['quotes']['sha256']))
    quotes = quotes.loc[quotes.source_admitted].copy()
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    events = read_json(source(runtime['sources']['events']['sha256']))
    boundary = _module('_original_r54_boundary', source(runtime['scan_code_sha256']))
    policies = {v['definition_id']: v for v in read_json(source(contract['recent_policies_ref']['sha256']))['records']
                if v['role'] == 'candidate'}
    selected = read_json(source(contract['reused_screening_ref']['sha256']))['selected']
    require(tuple(v['definition_id'] for v in selected) == SELECTED, 'selection differs from the frozen screen')
    def evidence_path(ref, workspace):
        return source(ref['sha256'])
    cohort_targets, equal_gross, available = _definitions(source(refs['trend_history_targets.py']),
        ['cohort_targets', 'equal_gross_targets', 'formation_availability'],
        {'pd': pd, 'np': np, 'require': require, 'verify_ref': evidence_path})
    availability = available(quotes)
    roles = {}
    for choice in selected:
        item, scale = choice['definition_id'], choice['k']
        record = policies[item]
        weights, dates = cohort_targets(record, c, calendar, scratch)
        require(weights.index.equals(days) and 0 < scale <= 1, 'raw policy dates or risk budget differ')
        equal = equal_gross(weights, availability)
        for mode, frame in zip(MODES, (weights, weights*scale, equal, equal*scale)):
            roles[item+'__'+mode] = (record['execution_policy'], frame, dates)
    roles['cash'] = (record['execution_policy'], weights*0., pd.DatetimeIndex([days[0]]))
    classes, = _definitions(source(refs['trend_history_worker.py']), ['HistoricalWeightAccount'],
                            {'pd': pd, 'require': require, 'replay': engine.replay, 'audit': engine.audit})
    archived_base = {}
    if execution['cohort'] == 'cash_start_2025':
        annual = index['annual_base']
        protocol = read_json(source(annual['protocol']))
        require(protocol['cohorts']['cash_start_2025'] == days.strftime('%Y-%m-%d').tolist() and
                protocol['initial_cash'] == runtime['initial_cash'] and
                protocol['account_code_ref']['sha256'] == refs['trend_account.py'], 'annual period Base differs')
        base_runtime = read_json(source(protocol['runtime_ref']['sha256']))
        scans, scan_identity = (protocol[k]['sha256'] for k in ('scans_ref', 'scan_identity_ref'))
        scan_binding = read_json(source(scan_identity))
        require(scan_binding['sha256'] == scans and scan_binding['runtime_sha256'] == protocol['runtime_ref']['sha256']
                and base_runtime['scan_code_sha256'] == protocol['stateful_boundary_ref']['sha256'] == runtime['scan_code_sha256'],
                'annual Base scan differs')
        base_symbols = set(protocol['assets'])
        base_quotes = pd.read_parquet(source(base_runtime['sources']['quotes']['sha256']))
        base_quotes = base_quotes.loc[base_quotes.ts_code.isin(base_symbols)].copy()
        base_quotes.trade_date = pd.to_datetime(base_quotes.trade_date)
        base_events = [e for e in read_json(source(base_runtime['sources']['events']['sha256'])) if e['symbol'] in base_symbols]
        archived_base = {scenario: {k: source(h) for k,h in tables.items()} for scenario,tables in annual['tables'].items()}
        require(set(archived_base) == set(SCENARIOS), 'annual Base scenarios differ')
    else:
        base_runtime = dict(runtime)
        scans, scan_identity = identity['sha256'], bundle['runtime/new-scans-identity.json']['sha256']
        require(runtime['initial_cash'] == 100000., 'recent Base capital differs')
        base_symbols = set(pd.read_csv(source(runtime['pool_sha256'])).ts_code)
        base_quotes = quotes.loc[quotes.ts_code.isin(base_symbols)]
        base_events = [e for e in events if e['symbol'] in base_symbols]
    base_runtime = _stage_runtime(base_runtime, scans, scan_identity, scratch, source)
    base_inputs = base_runtime, boundary, base_quotes, base_events, archived_base
    return contract, runtime, base_inputs, days, quotes, events, engine, classes, roles


def _perform(execution, output, scratch, receipt=None):
    contract, runtime, base_inputs, days, quotes, events, engine, account_type, roles = _inputs(execution, scratch)
    base_runtime, boundary, base_quotes, base_events, archived_base = base_inputs
    store = RunStore(output)
    calendar = days.strftime('%Y-%m-%d').tolist()
    prefix = canonical_hash(execution)
    if receipt is not None:
        require(receipt['execution_sha256'] == prefix, 'trend replay belongs to a different plan')
    source_hashes = {k: v['sha256'] for k,v in runtime['sources'].items()}
    outputs, verified, curves, costs = {}, [], {}, {}
    for role in ROLES:
        base = role == 'base'
        policy, target, decisions = (None, None, None) if base else roles[role]
        if base:
            q, ev = base_quotes, base_events
        else:
            symbols = set(policy['symbol_order'])
            q = quotes.loc[quotes.ts_code.isin(symbols)]
            ev = [row for row in events if row['symbol'] in symbols]
        account = None if base else account_type(q, ev, days, policy, source_hashes)
        fast = prepare_account_engine(engine, q)
        for scenario, (cost, delay) in SCENARIOS.items():
            identity = {'source_plan': prefix, 'cohort': execution['cohort'], 'role': role, 'scenario': scenario,
                        'initial_cash': 100000., 'cost': cost, 'delay': delay, 'source_end': calendar[-1]}
            aid = canonical_hash(identity)
            outputs[role+'/'+scenario] = {'account_id': aid}
            if receipt is None:
                if base:
                    folder = scratch/('base-'+scenario)
                    folder.mkdir()
                    with ExitStack() as guard:
                        for owner, name in ((socket.socket,'connect'), (socket.socket,'connect_ex'), (socket,'create_connection')):
                            guard.enter_context(patch.object(owner, name, _deny_network))
                        decide = guard.enter_context(native_decisions(base_runtime, boundary, folder, 'new',
                                                                     sort_snapshot_keys=bool(archived_base)))
                        tables, audit = fast.replay(q, ev, calendar, decide, cost=cost, delay=delay, initial_cash=100000.)
                else:
                    # Use the same original callback and decision timing, with the qualified in-memory market reader.
                    with patch.dict(account.replay.__globals__, replay=fast.replay, audit=fast.audit):
                        tables, audit = account.replay(target, {'decisions': decisions}, cost=cost, delay=delay,
                                                       withdrawal=False, account_id=aid)
                store.save_account(aid, tables, identity, audit)
                continue
            require(receipt['accounts'][role+'/'+scenario] == {'account_id': aid}, 'trend account identity changed')
            tables, manifest = store.load_account(aid, identity, required=True)
            audit = fast.audit(tables, q, ev, cost=cost, initial_cash=100000.)
            first = tables['daily_account'].iloc[0]
            require(first.cash_before == first.cash_after == first.reported_nav == 100000. and first.position_count == 0
                    and tables['execution_contract'].iloc[0].delay == delay, 'cash start or execution delay differs')
            if base and archived_base:
                original = archived_base[scenario]
                require(set(tables) == set(original), 'annual Base book inventory differs')
                for name, frame in tables.items():
                    pd.testing.assert_frame_equal(frame, pd.read_parquet(original[name]), check_exact=True)
            if not base:
                account.targets_match(tables, target)
            require(json_value(audit) == manifest['audit'] and
                    pd.DatetimeIndex(pd.to_datetime(tables['daily_equity'].trade_date)).equals(days),
                    'persisted trend audit or cash-start calendar differs')
            path = 'accounts/'+aid+'/'
            verified.append(dict(role=role, scenario=scenario, cohort=execution['cohort'], computation_id=aid,
                            evidence=[path+'manifest.json', 'inputs.json', *(path+v['file'] for v in manifest['tables'].values())]))
            curve = tables['daily_equity'].set_index('trade_date').daily_return.iloc[1:]
            curves[role,scenario] = curve
            costs[role+'/'+scenario] = {'fees_cny': float(tables['fills'].cost.sum()),
                                        'slippage_cny': float(tables['fills'].slippage_cost.sum())}
    if receipt is None:
        write_json(output/'inputs.json', {'source_ref': execution['source_ref'], 'window': execution['window'],
                                         'budget_selection_contract': CONTRACT})
        return {'execution_sha256': prefix, 'accounts': outputs, 'new_accounts': len(outputs),
                'reused_verified_accounts': 0, 'replay_input': 'frozen_inner_policies_regenerated_scaled_and_equal_gross_targets'}
    require(outputs == receipt['accounts'], 'incomplete trend replay')
    pairs = {}
    for item in SELECTED:
        for mode in ('raw','scaled'):
            for scenario in SCENARIOS:
                candidate = curves[item+'__'+mode, scenario]
                control = curves[item+'__equal_'+mode, scenario]
                bm = curves['base', scenario]
                result = {'base': paired_metrics(candidate,bm), 'equal': paired_metrics(candidate,control),
                          'own': metrics(candidate), 'cash': paired_metrics(candidate, curves['cash',scenario])}
                pair = result['base']
                own, benchmark = pair['candidate'], pair['control']
                criteria = contract['criteria']
                candidate_es = float(-candidate[candidate <= candidate.quantile(.05)].mean())
                base_es = float(-bm[bm <= bm.quantile(.05)].mean())
                gates = {
                    'return_gap': pair['annual_return_gap'] >= criteria[
                        'min_annual_return_gap' if scenario == 'normal' else 'min_stress_return_gap'],
                    'volatility': pair['volatility_increment'] <= criteria['max_volatility_increment'],
                    'drawdown': pair['drawdown_increment'] <= criteria['max_drawdown_increment'],
                    'sharpe': scenario != 'normal' or (
                        own['sharpe'] is not None and benchmark['sharpe'] is not None and
                        own['sharpe'] - benchmark['sharpe'] >= criteria['min_sharpe_gap']),
                    'cash': own['total_return'] > 0,
                    'equal_gross': result['equal']['annual_return_gap'] > 0,
                    'es95': candidate_es <= 1.05 * base_es,
                }
                result.update(gates=gates, all_tested_gates_pass=all(gates.values()), candidate_es95=candidate_es,
                              base_es95=base_es, formal_eligible=False)
                if scenario == 'normal':
                    result['paired_block_evidence'] = block_evidence((candidate-bm).to_numpy(), block=contract['statistics']['block_sessions'],
                            draws=contract['statistics']['bootstrap_draws'], seed=731)
                pairs[item+'/'+mode+'/'+scenario] = result
    return {'audit_version': 'recent54_original_policy_v1', 'accounts': verified,
            'evaluation': {'item': ITEM, 'cohort': execution['cohort'], 'initial_cash': 100000., 'comparisons': pairs,
                           'costs': costs, 'criteria': contract['criteria'],
                           'base': 'Source88 independent annual account, 24 original tables exact' if archived_base else
                                   'Admission37 independently funded original recent window',
                           'qualification': 'Historical exposed periods; original three frozen inner policies; full production Base; original opening and source limits retained.'}}


def replay(execution, output, *, source_scratch):
    return _perform(execution, output, source_scratch)


def verify(execution, output, receipt, *, source_scratch):
    return _perform(execution, output, source_scratch, receipt)
