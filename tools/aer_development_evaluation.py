"""Native development gate shared by data-ready, preregistered AER studies.

Does not select formulas, providers, sources, windows, criteria or directions.
"""
from pathlib import Path
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.continuity.contracts import runtime_identity
from quant_research.continuity.execution import prepare, variants, account_request
from quant_research.core.admission import allocation_feasibility
from quant_research.core.evaluation import metrics
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.runner import execute_account
from aer_a12_decomposition import effectiveness
from closeout import account_pnl


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def target_activity(a, b, criteria):
    active = a-b
    sampled = active.iloc[::20]
    changed = sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1) > criteria['minimum_weight_gap']
    changed &= sampled.abs().sum(axis=1) > criteria['minimum_weight_gap']
    return {'interventions': int(changed.sum()),
            'target_active_days': int(active.abs().sum(axis=1).gt(criteria['minimum_weight_gap']).sum()),
            'maximum_l1_weight_gap': float(active.abs().sum(axis=1).max()),
            'target_interventions_passed': int(changed.sum()) >= criteria['minimum_interventions'],
            'scope': 'Necessary target gate only; cannot certify different fills, realized active days or statistical power.'}


def financial_review(tables, control):
    roles = {}
    for key, table in tables.items():
        pnl = account_pnl(table)
        daily = table['daily_equity'].set_index('trade_date')
        expected = daily.nav_cny.diff(); expected.iloc[0] = daily.nav_cny.iloc[0]-50000.
        attributed = pnl.groupby('trade_date').pnl_contribution_cny.sum().reindex(daily.index, fill_value=0.)
        closure = float((attributed-expected).abs().max()); assert closure < 1e-6
        means = table['holding_ledger'].groupby('ts_code').weight.sum()/len(daily)
        roles[key] = {'asset_pnl_cny': pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(),
            'daily_closure_error_cny': closure,
            'annual_regimes': {str(year): float((1+group.daily_return).prod()-1)
                               for year, group in daily.groupby(daily.index.year)},
            'mean_asset_weights': means.to_dict(),
            'maximum_mean_asset_weight': float(means.max()) if len(means) else 0.,
            'fees_cny': float(daily.commission_cny.sum()),
            'filled_orders': int(table['order_ledger'].filled_shares.ne(0).sum())}
    bad = {}
    for variant in ['normal', 'cost']:
        a = tables['information:'+variant]['daily_equity'].set_index('trade_date')
        for other in ['deployed', control]:
            b = tables[other+':'+variant]['daily_equity'].set_index('trade_date')
            excess = a.daily_return-b.daily_return
            rolling = excess.rolling(20).sum().dropna(); end = rolling.idxmin()
            start = excess.index[excess.index.get_loc(end)-19]
            bad[other+':'+variant] = {'start': str(start.date()), 'end': str(end.date()),
                'sum_daily_active_returns': float(rolling.loc[end]),
                'scope': 'Development path attribution, not separate compound strategy performance.'}
    return {'roles': roles, 'bad_windows': bad}


def required_sleeve_feasibility(targets, marks, initial_cash, required):
    """Apply the existing capital rule at each required sleeve's first positive target."""
    rows = []
    for code in required:
        positive = targets.index[targets[code].gt(0)] if code in targets else []
        if not len(positive):
            rows.append({'instrument': code, 'passed': False, 'reason': 'required sleeve never targeted'})
            continue
        date = positive[0]; row = {'instrument': code, 'first_positive_formation': str(date)}
        if marks is None or code not in marks or date not in marks.index:
            row.update(passed=False, reason='first positive formation mark unavailable')
        else:
            try:
                check = allocation_feasibility(targets.loc[date, [code]], marks.loc[date, [code]],
                    initial_cash=initial_cash, required_instruments=[code])
                row.update(passed=True, capital_screen=check)
            except EvidenceError as exc:
                row.update(passed=False, reason=exc.reason, context=exc.context)
        rows.append(row)
    return {'passed': all(r['passed'] for r in rows), 'required_instruments': rows,
            'scope': 'First positive formation, observable close and declared initial capital with existing estimated fee buffer; necessary only. Actual future NAV, fills, stress costs and participation remain separate.'}


def required_sleeve_participation(targets, tables, required):
    """Necessary implementation check; a target or a sell alone is not a sleeve."""
    orders = tables['order_ledger']; holdings = tables['holding_ledger']; rows = []
    for code in required:
        intended = targets[code].gt(0) if code in targets else pd.Series(False, index=targets.index)
        buys = orders.loc[orders.ts_code.eq(code) & orders.filled_shares.gt(0)]
        held = holdings.loc[holdings.ts_code.eq(code) & holdings.shares.gt(0) & holdings.market_value_cny.gt(0)]
        rows.append({'instrument': code, 'target_days': int(intended.sum()),
            'buy_fills': len(buys), 'holding_days': int(held.trade_date.nunique()),
            'passed': bool(intended.any() and len(buys) and len(held))})
    return {'passed': all(r['passed'] for r in rows), 'required_instruments': rows,
            'scope': 'Necessary positive-target/buy-fill/positive-holding participation only; does not certify matched realized exposure or statistical power.'}


def evaluate(ledger, root, out, mandate, providers, plan, control):
    # New runs must declare which named exposures are necessary to their logic.
    # An empty role list is explicit; no instrument is inferred from a label.
    required = plan.get('required_instruments')
    if not isinstance(required, dict) or set(required) != set(providers) - {'deployed'}:
        raise ValueError('development plan must declare required_instruments for every candidate/control role before claim')
    if not all(isinstance(v, list) and all(isinstance(c, str) for c in v) and len(v) == len(set(v)) for v in required.values()):
        raise ValueError('required_instruments must contain unique instrument lists')
    token = ledger.claim(plan['trial_id'], owner='primary-agent-aer-development', lease_seconds=900)['token']
    started = time.perf_counter(); finished = False
    try:
        # The development power family changes fees only. Record the exact
        # requests so a cost-only result cannot be described as a delay test.
        scenarios = {name: {'cost_multiple': cost, 'delay_sessions': delay}
                     for name, (cost, delay) in variants(mandate['execution']).items()
                     if name in ['normal', 'cost']}
        scenario_receipt = {'planned': scenarios, 'completed_accounts': {},
            'configured_stress_delay_sessions': mandate['execution']['stress_delay_sessions'],
            'scope': 'Development normal and cost-only comparisons. Separate delay and combined cost/delay stress are not executed here; later qualification requirements remain necessary.'}
        request = {'lane': mandate['lane'], 'window': plan['window'], 'execution': mandate['execution'],
                   'constraints': mandate['constraints'], 'experiment': plan['experiment'],
                   'data_refs': plan['data_refs'], 'runtime': runtime_identity()}
        prepared = {role: prepare(p, request, root) for role, p in providers.items()}
        for role, p in prepared.items():
            assert p['adapter'].sources == prepared['deployed']['adapter'].sources
            p['targets'].rename_axis('trade_date').reset_index().to_parquet(out/('targets-'+role+'.parquet'), index=False)
            p['details']['receipt'].to_parquet(out/('receipt-'+role+'.parquet'), index=False)
        activity = {r: target_activity(prepared['information']['targets'], prepared[r]['targets'], mandate['criteria'])
                    for r in ['deployed', control]}
        write_json(out/'target-activity.json', activity)
        can_run = all(a['target_interventions_passed'] for a in activity.values())
        tables, refs, gates, development = {}, {}, {}, {}
        review = {'account_attribution': 'Not computed: necessary target activity gate failed.',
                  'target_concentration': {r: p['targets'].mean().to_dict() for r, p in prepared.items()}}
        audits = {}; implementation = {}; feasibility = {}
        if can_run:
            feasibility = {role: required_sleeve_feasibility(prepared[role]['targets'],
                getattr(prepared[role]['adapter'], 'quotes', {}).get('close'), mandate['execution']['initial_cash'], codes)
                for role, codes in required.items()}
        feasibility_failed = bool(feasibility) and not all(row['passed'] for row in feasibility.values())
        if feasibility_failed:
            review = {'account_attribution': 'Not computed: a declared required sleeve fails first-positive-formation capital feasibility.',
                      'required_sleeve_feasibility': feasibility}
        if can_run and not feasibility_failed:
            store = RunStore(out/'run')
            for role, p in prepared.items():
                for variant in ['normal', 'cost']:
                    scenario = scenarios[variant]
                    cost, delay = scenario['cost_multiple'], scenario['delay_sessions']
                    identity = account_request(request, providers[role], p, cost, delay)
                    account_id = canonical_hash(identity); key = role+':'+variant
                    _, refs[key] = execute_account(p['adapter'], store, store, account_id, identity,
                        p['targets'], p['details'], cost=cost, delay=delay, withdrawal=False)
                    tables[key], _ = store.load_account(account_id, identity, required=True)
                    audits[key] = prepared['deployed']['adapter'].audit(tables[key], p['targets'], cost)
                    scenario_receipt['completed_accounts'][key] = {**scenario, 'account_id': account_id}
            implementation = {role+':'+variant: required_sleeve_participation(prepared[role]['targets'], tables[role+':'+variant], codes)
                for role, codes in required.items() for variant in ['normal', 'cost']}
            if all(row['passed'] for row in implementation.values()):
                gates = {other+':'+variant: effectiveness(tables['information:'+variant], tables[other+':'+variant],
                    prepared['information']['targets'], prepared[other]['targets'], mandate['criteria'])
                    for other in ['deployed', control] for variant in ['normal', 'cost']}
                development = {key: metrics(t['daily_equity'].daily_return.to_numpy()) for key, t in tables.items()}
                review = financial_review(tables, control)
            else:
                review = {'account_attribution': 'Native accounts retained; candidate statistics not summarized because a required sleeve was not implemented.',
                          'required_sleeve_participation': implementation}
        implementation_failed = bool(implementation) and not all(row['passed'] for row in implementation.values())
        passed = bool(gates) and not feasibility_failed and not implementation_failed and all(g['passed'] for g in gates.values())
        status = 'blocked_qualification' if feasibility_failed or implementation_failed else ('development_admissible' if passed else 'insufficient_effective_sample')
        write_json(out/'accounts.json', refs); write_json(out/'native-audits.json', audits)
        write_json(out/'required-sleeve-feasibility.json', feasibility)
        write_json(out/'required-sleeve-participation.json', implementation)
        write_json(out/'development-metrics.json', development); write_json(out/'development-review.json', review)
        write_json(out/'execution-scenarios.json', scenario_receipt)
        result = {'status': status, 'target_activity': activity, 'gates': gates, 'development_accounts': len(refs),
            'execution_scenarios': scenario_receipt,
            'required_sleeve_participation': implementation,
            'required_sleeve_feasibility': feasibility,
            'stop_stage': None if passed else ('required_sleeve_feasibility' if feasibility_failed else 'required_sleeve_participation' if implementation_failed else 'native_development' if can_run else 'target_activity'),
            'full_candidate_replay_allowed': passed, 'candidate_full_return': None, 'deployment_qualified': False,
            'next_action': 'Fixed full evaluation only if all unchanged development gates pass; otherwise reflect on the exact mechanism and return to broad search without retuning.'}
        write_json(out/'result.json', result)
        bundle = CentralStore().freeze_tree(out)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in out.rglob('*') if p.is_file())},
            reflection={'observed': status,
                'explanation': 'Target activity and required first-positive-formation capital feasibility precede accounts; every required sleeve must have buy fills and positive holdings before power or candidate summaries. Four frozen contrasts then determine evaluability.',
                'memory_application': plan['memory_application'], 'next_action': result['next_action'],
                'asset_attribution': {'ref': ref(out/'development-review.json'), 'scope': 'Native PnL if accounts ran; otherwise explicitly unavailable.'},
                'regime_attribution': {'ref': ref(out/'development-review.json'), 'scope': 'Development annual paths only when computed.'},
                'bad_windows': {'ref': ref(out/'development-review.json'), 'scope': 'Unavailable when accounts were stopped before returns.'},
                'concentration': {'ref': ref(out/'development-review.json'), 'scope': 'Native average holdings or frozen target means.'},
                'information_clock': 'Formation-close causal information; T+1 first print. Historical source vintages and opening depth are not certified.',
                'control_findings': {'ref': ref(out/'result.json'), 'comparisons': ['deployed', control]},
                'failure_boundary': 'All history is exposed; stopped development is not a full-period negative return result and cannot qualify deployment.'})
        finished = True
        if not passed:
            ledger.converge({'direction_id': plan['direction_id'], 'verdict': 'inconclusive',
                'reason': status, 'failure_boundary': 'Exact frozen definition and matched controls; no sufficient original development evidence.',
                'reopen_condition': 'New independent source-qualified observations sufficient for the unchanged effect and power requirements; no adjacent threshold scan.',
                'next_action': 'Read financial or target attribution, preserve this result, and search a materially distinct data-ready proposition.'})
        return result, bundle, development, review
    except Exception as exc:
        if not finished:
            ledger.fail(token, kind='implementation', reason=type(exc).__name__+': '+str(exc))
        raise
