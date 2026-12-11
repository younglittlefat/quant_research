"""Native development gate shared by data-ready, preregistered AER studies.

Does not select formulas, providers, sources, windows, criteria or directions.
"""
from pathlib import Path
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import RunStore, file_hash, write_json
from quant_research.continuity.contracts import runtime_identity, require
from quant_research.continuity.execution import prepare, variants, account_request, request_for, session_identity
from quant_research.core.admission import allocation_feasibility
from quant_research.core.evaluation import metrics, paired_metrics
from quant_research.core.experiment import canonical_hash, EvidenceError
from quant_research.runner import execute_account
from aer_a12_decomposition import effectiveness, target_events
from closeout import account_pnl


def ref(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path)}


def target_activity(a, b, criteria):
    active = a-b
    if criteria.get('activity_definition', 'checkpoints_v1') == 'event_blocks_v2':
        events = target_events(a, b, criteria)
        count = len(set(events.values()))
        return {'interventions':count, 'target_active_days':int(active.abs().sum(axis=1).gt(criteria['minimum_weight_gap']).sum()),
                'maximum_l1_weight_gap':float(active.abs().sum(axis=1).max()),
                'target_interventions_passed':count >= criteria['minimum_interventions'],
                'activity_definition':'event_blocks_v2', 'event_dates':[str(day.date()) for day in events],
                'scope':'At most one substantive target change per fixed 20-session block; fills and power remain separate.'}
    require(criteria.get('activity_definition', 'checkpoints_v1') == 'checkpoints_v1', 'unknown activity definition')
    sampled = active.iloc[::20]
    changed = sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1) > criteria['minimum_weight_gap']
    changed &= sampled.abs().sum(axis=1) > criteria['minimum_weight_gap']
    return {'interventions': int(changed.sum()),
            'target_active_days': int(active.abs().sum(axis=1).gt(criteria['minimum_weight_gap']).sum()),
            'maximum_l1_weight_gap': float(active.abs().sum(axis=1).max()),
            'target_interventions_passed': int(changed.sum()) >= criteria['minimum_interventions'],
            'scope': 'Necessary target gate only; cannot certify different fills, realized active days or statistical power.'}


def financial_review(tables, control, *, initial_cash=50000., scenarios=('normal', 'cost'), identities=None):
    roles = {}
    for key, table in tables.items():
        pnl = account_pnl(table, initial_cash=initial_cash)
        daily = table['daily_equity'].set_index('trade_date')
        expected = daily.nav_cny.diff(); expected.iloc[0] = daily.nav_cny.iloc[0]-initial_cash
        attributed = pnl.groupby('trade_date').pnl_contribution_cny.sum().reindex(daily.index, fill_value=0.)
        closure = float((attributed-expected).abs().max()); assert closure < 1e-6
        holdings = table['holding_ledger']; orders = table['order_ledger']
        means = holdings.groupby('ts_code').weight.sum()/len(daily) if len(holdings) else pd.Series(dtype=float)
        roles[key] = {'asset_pnl_cny': pnl.groupby('ts_code').pnl_contribution_cny.sum().to_dict(),
            'daily_closure_error_cny': closure,
            'annual_regimes': {str(year): float((1+group.daily_return).prod()-1)
                               for year, group in daily.groupby(daily.index.year)},
            'mean_asset_weights': means.to_dict(),
            'maximum_mean_asset_weight': float(means.max()) if len(means) else 0.,
            'fees_cny': float(daily.commission_cny.sum()),
            'filled_orders': int(orders.filled_shares.ne(0).sum()) if len(orders) else 0}
    bad = {}
    for variant in scenarios:
        a = tables['information:'+variant]['daily_equity'].set_index('trade_date')
        for other in sorted({k.rsplit(':',1)[0] for k in tables}-{'information'}):
            b = tables[other+':'+variant]['daily_equity'].set_index('trade_date')
            excess = a.daily_return-b.daily_return
            rolling = excess.rolling(20).sum().dropna()
            if rolling.empty:
                bad[other+':'+variant] = {'status': 'unavailable', 'reason': 'Fewer than 20 matched sessions.'}
                continue
            end = rolling.idxmin()
            start = excess.index[excess.index.get_loc(end)-19]
            bad[other+':'+variant] = {'start': str(start.date()), 'end': str(end.date()),
                'sum_daily_active_returns': float(rolling.loc[end]),
                'scope': 'Development path attribution, not separate compound strategy performance.'}
    result = {'roles': roles, 'bad_windows': bad}
    if identities is not None:
        from quant_research.continuity.account_summary import summarize_account, compare_summaries
        start = identities['information:normal'].get('implementation_check', {}).get('declaration', {}).get('signal_start')
        summaries = {key:summarize_account(table, identities[key], signal_start=start) for key,table in tables.items()}
        result['account_summary'] = {'version':2, 'roles':summaries,
            'differences':{other+':'+variant:compare_summaries(summaries['information:'+variant], summaries[other+':'+variant])
                for other in sorted({k.rsplit(':',1)[0] for k in tables}-{'information'}) for variant in scenarios}}
    return result


def descriptive_request(ledger, root, mandate, providers, plan, control):
    """The ledger, not a call-time flag, authorizes a descriptive comparison."""
    state = ledger.status()['state']
    frozen = state['trials'].get(plan['trial_id'])
    require(frozen is not None, 'development trial is not registered')
    protocol = frozen.get('comparison_protocol')
    require(plan.get('comparison_protocol') == protocol, 'comparison protocol differs from registered trial')
    require(protocol in (None, 'descriptive_comparison_v1'), 'unknown comparison protocol')
    if protocol is None:
        return None
    require(all(frozen.get(key) == value for key, value in plan.items()), 'development plan differs from registered trial')
    require(frozen['kind'] == 'diagnostic' and frozen['stage'] == 'development',
            'descriptive AER comparison requires a registered development diagnostic')
    request = request_for(state, frozen['trial_id'], root)
    evaluator_sources = [Path(__file__), Path(effectiveness.__code__.co_filename), Path(account_pnl.__code__.co_filename)]
    frozen_hashes = {reference['sha256'] for reference in request['data_refs']}
    require(all(file_hash(path) in frozen_hashes for path in evaluator_sources),
            'descriptive plan must freeze development evaluator, effectiveness and attribution sources')
    require(mandate == request['mandate'], 'development mandate differs from frozen trial')
    expected = {'deployed': mandate['benchmarks'].get('deployed'), 'information': frozen['candidate'],
                **frozen.get('controls', {})}
    require(control not in ('deployed', 'information') and {'deployed','information',control}.issubset(expected),
            'AER development requires the frozen deployed Base, candidate and one necessary control')
    require(providers == expected, 'development providers differ from frozen Base, candidate or control')
    return request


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


def required_sleeve_participation(targets, tables, required, *, check=None, delay=1):
    """Necessary implementation check; a target or a sell alone is not a sleeve."""
    if check and check['declaration'].get('version') == 2:
        from quant_research.continuity.implementation import inspect_participation
        require(set(required) == set(check['declaration']['required_instruments']), 'required sleeve differs from frozen participation declaration')
        observed = inspect_participation(tables, check, delay)
        return {**observed, 'passed':observed['status'] == 'passed'}
    orders = tables['order_ledger']; holdings = tables['holding_ledger']; rows = []
    for code in required:
        intended = targets[code].gt(0) if code in targets else pd.Series(False, index=targets.index)
        buys = orders.loc[orders.ts_code.eq(code) & orders.filled_shares.gt(0)] if len(orders) else orders
        held = holdings.loc[holdings.ts_code.eq(code) & holdings.shares.gt(0) & holdings.market_value_cny.gt(0)] if len(holdings) else holdings
        rows.append({'instrument': code, 'target_days': int(intended.sum()),
            'buy_fills': len(buys), 'holding_days': int(held.trade_date.nunique()) if len(held) else 0,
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
    frozen_request = descriptive_request(ledger, root, mandate, providers, plan, control)
    descriptive = frozen_request is not None
    token = ledger.claim(plan['trial_id'], owner='primary-agent-aer-development', lease_seconds=900)['token']
    started = time.perf_counter(); finished = False
    try:
        # New descriptive plans also deliver delay accounts. The original
        # four normal/cost power contrasts remain the qualification family.
        scenarios = {name: {'cost_multiple': cost, 'delay_sessions': delay}
                     for name, (cost, delay) in variants(mandate['execution']).items()
                     if descriptive or name in ['normal', 'cost']}
        scenario_receipt = {'planned': scenarios, 'completed_accounts': {},
            'configured_stress_delay_sessions': mandate['execution']['stress_delay_sessions'],
            'scope': ('Descriptive normal, cost-only and delay-only comparisons; the unchanged four normal/cost contrasts determine development qualification. No combined cost/delay stress.'
                      if descriptive else 'Development normal and cost-only comparisons. Separate delay and combined cost/delay stress are not executed here; later qualification requirements remain necessary.')}
        request = frozen_request or {'lane': mandate['lane'], 'window': plan['window'], 'execution': mandate['execution'],
                   'constraints': mandate['constraints'], 'experiment': plan['experiment'],
                   'data_refs': plan['data_refs'], 'runtime': runtime_identity()}
        prepared = {role: prepare(p, request, root, role=role) for role, p in providers.items()}
        for role, p in prepared.items():
            declaration = p['details'].get('implementation', {})
            if role != 'deployed' and declaration.get('version') == 2:
                from quant_research.continuity.implementation import prepare_check
                require(set(required[role]) == set(declaration['required_instruments']), 'plan/provider participation differs')
                p['details']['_implementation_check'] = prepare_check(p['adapter'], p['targets'], p['details'], p['sessions'], request['constraints'])
            assert p['adapter'].sources == prepared['deployed']['adapter'].sources
            if descriptive:
                base = prepared['deployed']
                require(p['sessions'].equals(base['sessions']), 'development account calendars differ')
                require(p['targets'].index.equals(base['targets'].index), 'development target calendars differ')
                require(type(p['adapter']).__name__ == type(base['adapter']).__name__, 'development account engines differ')
                require(session_identity(p) == session_identity(base), 'development execution sessions differ')
            p['targets'].rename_axis('trade_date').reset_index().to_parquet(out/('targets-'+role+'.parquet'), index=False)
            p['details']['receipt'].to_parquet(out/('receipt-'+role+'.parquet'), index=False)
        activity = {r: target_activity(prepared['information']['targets'], prepared[r]['targets'], mandate['criteria'])
                    for r in ['deployed', control]}
        write_json(out/'target-activity.json', activity)
        target_passed = all(a['target_interventions_passed'] for a in activity.values())
        can_run = descriptive or target_passed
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
            identities = {role+':'+variant: account_request(request, providers[role], p,
                scenario['cost_multiple'], scenario['delay_sessions'])
                for role, p in prepared.items() for variant, scenario in scenarios.items()}
            if descriptive:
                from quant_research.continuity.session import register_comparison
                register_comparison(ledger, trial_id=plan['trial_id'], account_root=out/'run',
                    accounts={key: {'account_id': canonical_hash(identity), 'identity': identity}
                              for key, identity in identities.items()}, candidate_role='information')
            for role, p in prepared.items():
                for variant in scenarios:
                    scenario = scenarios[variant]
                    cost, delay = scenario['cost_multiple'], scenario['delay_sessions']
                    key = role+':'+variant; identity = identities[key]
                    account_id = canonical_hash(identity)
                    _, refs[key] = execute_account(p['adapter'], store, store, account_id, identity,
                        p['targets'], p['details'], cost=cost, delay=delay, withdrawal=False)
                    tables[key], _ = store.load_account(account_id, identity, required=True)
                    audits[key] = prepared['deployed']['adapter'].audit(tables[key], p['targets'], cost)
                    if descriptive:
                        require(audits[key].get('status') == 'passed', 'development native account audit failed', role=key)
                        require(pd.DatetimeIndex(tables[key]['daily_equity'].trade_date).equals(p['sessions']),
                                'development account left the registered cohort', role=key)
                    scenario_receipt['completed_accounts'][key] = {**scenario, 'account_id': account_id}
                    if descriptive:
                        # A later role may fail; retain the identities already
                        # completed so continuation cannot lose their review debt.
                        write_json(out/'accounts.json', refs)
                        write_json(out/'execution-scenarios.json', scenario_receipt)
            implementation = {role+':'+variant: required_sleeve_participation(prepared[role]['targets'], tables[role+':'+variant], codes,
                check=prepared[role]['details'].get('_implementation_check'), delay=scenarios[variant]['delay_sessions'])
                for role, codes in required.items() for variant in scenarios}
            from group_check06 import candidate_group_check
            for variant in scenarios:
                key='information:'+variant
                group=candidate_group_check(prepared['information'],tables[key],providers['information']['config']['kind'],scenarios[variant]['delay_sessions'])
                implementation[key]['private_candidate_group']=group
                implementation[key]['passed']=implementation[key]['passed'] and group['passed']
            implemented = all(row['passed'] for row in implementation.values())
            if implemented:
                gates = {other+':'+variant: effectiveness(tables['information:'+variant], tables[other+':'+variant],
                    prepared['information']['targets'], prepared[other]['targets'], mandate['criteria'])
                    for other in ['deployed', control] for variant in ['normal', 'cost']}
            if implemented or descriptive:
                development = {key: metrics(t['daily_equity'].daily_return.to_numpy()) for key, t in tables.items()}
                review = financial_review(tables, control, initial_cash=mandate['execution']['initial_cash'], scenarios=scenarios, identities=identities)
            else:
                review = {'account_attribution': 'Native accounts retained; candidate statistics not summarized because a required sleeve was not implemented.',
                          'required_sleeve_participation': implementation}
        implementation_failed = bool(implementation) and not all(row['passed'] for row in implementation.values())
        passed = bool(gates) and target_passed and not feasibility_failed and not implementation_failed and all(g['passed'] for g in gates.values())
        status = 'blocked_qualification' if feasibility_failed or implementation_failed else ('development_admissible' if passed else 'insufficient_effective_sample')
        comparison = {}
        if descriptive and tables:
            comparison = {other+':'+variant: paired_metrics(tables['information:'+variant]['daily_equity'],
                tables[other+':'+variant]['daily_equity']) for other in [r for r in providers if r!='information'] for variant in scenarios}
            for key, table in tables.items():
                daily = table['daily_equity']
                review['roles'][key].update(metrics=development[key],
                    mean_cash_weight=float(daily.cash_weight.mean()),
                    gross_turnover=float(daily.turnover.sum()))
            review.update(comparisons=comparison, required_sleeve_participation=implementation,
                cohort={'window': plan['window'], 'sessions': len(prepared['information']['sessions']),
                        'initial_cash': mandate['execution']['initial_cash'], 'empty_start': True},
                qualification={'status': status, 'target_activity': activity, 'gates': gates,
                    'deployment_qualified': False, 'power_family': 'Four original normal/cost contrasts only; delay is descriptive.'},
                decision='Proceed to fixed full evaluation only if the unchanged development gates pass; otherwise preserve this descriptive result and search a materially different proposition.',
                limitations=['Historically exposed development window, not prospective confirmation.',
                    'Historical source vintages and opening depth are not certified.',
                    *(['Necessary sleeve was not implemented; these returns do not form a valid candidate comparison.'] if implementation_failed else [])])
        write_json(out/'accounts.json', refs); write_json(out/'native-audits.json', audits)
        write_json(out/'required-sleeve-feasibility.json', feasibility)
        write_json(out/'required-sleeve-participation.json', implementation)
        write_json(out/'development-metrics.json', development); write_json(out/'development-review.json', review)
        write_json(out/'execution-scenarios.json', scenario_receipt)
        if descriptive:
            write_json(out/'comparisons.json', comparison)
            write_json(out/'registered-plan.json', request['trial'])
        result = {'status': status, 'target_activity': activity, 'gates': gates, 'development_accounts': len(refs),
            'execution_scenarios': scenario_receipt,
            'required_sleeve_participation': implementation,
            'required_sleeve_feasibility': feasibility,
            'stop_stage': None if passed else ('required_sleeve_feasibility' if feasibility_failed else 'required_sleeve_participation' if implementation_failed else 'target_activity' if not target_passed else 'native_development'),
            'full_candidate_replay_allowed': passed, 'candidate_full_return': None, 'deployment_qualified': False,
            'next_action': 'Fixed full evaluation only if all unchanged development gates pass; otherwise reflect on the exact mechanism and return to broad search without retuning.'}
        if descriptive:
            result.update(comparison_protocol='descriptive_comparison_v1', trial_id=plan['trial_id'],
                plan_hash=request['trial']['plan_hash'], plan_ref=ref(out/'registered-plan.json'),
                candidate_role='information', base_role='deployed', control_roles=[r for r in providers if r not in ('deployed','information')],
                required_account_roles=[role+':'+variant for role in providers for variant in scenarios],
                account_root=str((out/'run').resolve()), account_refs=refs,
                comparison_ref=ref(out/'comparisons.json'), economic_review_ref=ref(out/'development-review.json'),
                metrics_ref=ref(out/'development-metrics.json'),
                descriptive_comparison_complete=bool(comparison) and not feasibility_failed and not implementation_failed,
                economic_review_complete=bool(tables))
        write_json(out/'result.json', result)
        if descriptive and result['descriptive_comparison_complete']:
            from quant_research.continuity.session import record_evidence
            record_evidence(ledger, evidence_kind='returns', evidence_refs=[ref(out/name) for name in
                ('result.json', 'accounts.json', 'native-audits.json', 'execution-scenarios.json', 'comparisons.json')])
        bundle = CentralStore().freeze_tree(out)
        ledger.finish(token, outcome={'finding': result, 'evidence_refs': [bundle]},
            usage={'seconds': time.perf_counter()-started, 'data_calls': 0,
                   'storage_bytes': sum(p.stat().st_size for p in out.rglob('*') if p.is_file())},
            reflection={'observed': status,
                'explanation': ('Registered descriptive comparisons retain the unchanged target and four-contrast qualification gates. Valid native accounts always receive economic analysis; necessary sleeve failures cannot count as valid comparisons.' if descriptive else 'Target activity and required first-positive-formation capital feasibility precede accounts; every required sleeve must have buy fills and positive holdings before power or candidate summaries. Four frozen contrasts then determine evaluability.'),
                'memory_application': plan['memory_application'], 'next_action': result['next_action'],
                'asset_attribution': {'ref': ref(out/'development-review.json'), 'scope': 'Native PnL if accounts ran; otherwise explicitly unavailable.'},
                'regime_attribution': {'ref': ref(out/'development-review.json'), 'scope': 'Development annual paths only when computed.'},
                'bad_windows': {'ref': ref(out/'development-review.json'), 'scope': 'Unavailable when accounts were stopped before returns.'},
                'concentration': {'ref': ref(out/'development-review.json'), 'scope': 'Native average holdings or frozen target means.'},
                'information_clock': 'Formation-close causal information; T+1 first print. Historical source vintages and opening depth are not certified.',
                'control_findings': {'ref': ref(out/'result.json'), 'comparisons': ['deployed', control]},
                'failure_boundary': 'All history is exposed; development returns and qualification are separate. No full-period or prospective deployment qualification is claimed.' if descriptive else 'All history is exposed; stopped development is not a full-period negative return result and cannot qualify deployment.'})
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

