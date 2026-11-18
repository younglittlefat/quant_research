"""AER development activity, implementation and descriptive evidence from verified accounts.

The event-block and four-contrast power formulas retain the original development
protocol. Delay accounts remain descriptive. No source or deployment qualification is
created by these pure functions.
"""
import numpy as np
import pandas as pd
from scipy.stats import norm

from quant_research.continuity.contracts import require
from quant_research.continuity.account_summary import account_pnl
from quant_research.core.admission import allocation_feasibility
from quant_research.core.experiment import EvidenceError


CAMPAIGN_GATE = 'aer_event_activity_v1'
ACCOUNT_TABLES = ('corporate_action_ledger', 'daily_equity', 'dividend_entitlements', 'formation_receipt',
                  'frozen_targets', 'holding_ledger', 'order_ledger')


def campaign_gate_parameters(rule):
    require(set(rule) == {'rule', 'base', 'control', 'criteria', 'group_contract'},
            'AER gate needs its Base, necessary control, original criteria and explicit group contract')
    require(rule['rule'] == CAMPAIGN_GATE and isinstance(rule['base'], str) and rule['base']
            and isinstance(rule['control'], str) and rule['control'].startswith('control:'),
            'AER gate needs a declared Base and necessary control')
    criteria = rule['criteria']
    require(isinstance(criteria, dict) and criteria.get('activity_definition') in ('checkpoints_v1', 'event_blocks_v2'),
            'AER gate needs its original activity definition')
    require(type(criteria.get('minimum_interventions')) is int and criteria['minimum_interventions'] >= 0 and
            type(criteria.get('minimum_weight_gap')) in (int, float) and
            np.isfinite(criteria['minimum_weight_gap']) and criteria['minimum_weight_gap'] > 0,
            'AER event criteria need the original count and finite positive weight gap')
    group = rule['group_contract']
    if group is not None:
        required = {'label', 'scope', 'focus', 'minimum_positive_assets'}
        optional = {'require_dominant_switch', 'require_raw_switch', 'require_presence_switch', 'require_variable_raw_map'}
        require(isinstance(group, dict) and required <= set(group) <= required | optional,
                'AER group participation declaration differs')
        require(isinstance(group['focus'], list) and group['focus'] and len(group['focus']) == len(set(group['focus']))
                and all(isinstance(code, str) and code for code in group['focus']) and
                type(group['minimum_positive_assets']) is int and 1 <= group['minimum_positive_assets'] <= len(group['focus'])
                and all(type(group[key]) is bool for key in optional & set(group)),
                'AER group needs explicit assets, required count and boolean switch rules')


def campaign_gate_count(target_sets, decisions, rule):
    require({'candidate', rule['base'], rule['control']} <= set(target_sets),
            'AER gate contrast absent from campaign')
    return min(target_activity(target_sets['candidate'][0], target_sets[role][0], rule['criteria'])['interventions']
               for role in (rule['base'], rule['control']))


def campaign_gate(count, comparison_protocol, *, item, rule, receipt=None, cohort=None):
    require(receipt is None, 'AER event activity is evaluated separately on each original cohort')
    passed = count >= rule['criteria']['minimum_interventions']
    require(passed or comparison_protocol == 'descriptive_comparison_v1',
            'AER target activity below its original minimum', item=item, count=count)
    return {'rule': CAMPAIGN_GATE, 'count': count, 'minimum': rule['criteria']['minimum_interventions'],
            'activity_definition': rule['criteria']['activity_definition'], 'passed': passed,
            'descriptive_only': not passed, 'scope': 'Minimum original event count across deployed Base and necessary control.'}


def candidate_group_check(prepared, tables, *, delay, contract):
    """A prespecified group participation rule, with source-ready dates mapped by actual lag."""
    receipt, targets = prepared['details']['receipt'], prepared['targets']
    focus = contract['focus']
    ready = receipt.loc[receipt.risk_ready].copy()
    dates = pd.DatetimeIndex(ready.formation_date)
    orders, holdings = tables['order_ledger'].copy(), tables['holding_ledger'].copy()
    orders.signal_date = pd.to_datetime(orders.signal_date)
    holdings.trade_date = pd.to_datetime(holdings.trade_date)
    mapped = pd.DatetimeIndex([targets.index[position+delay] for position in targets.index.get_indexer(dates)
                              if position >= 0 and position+delay < len(targets)])
    buys = orders.loc[orders.signal_date.isin(dates) & orders.filled_shares.gt(0) & orders.ts_code.isin(focus)]
    held = holdings.loc[holdings.trade_date.isin(mapped) & holdings.ts_code.isin(focus) &
                        holdings.shares.gt(0) & holdings.market_value_cny.gt(1e-8)]
    dominant = held.sort_values(['trade_date', 'market_value_cny', 'ts_code'], ascending=[True, False, True])
    dominant = dominant.drop_duplicates('trade_date').ts_code
    switches = int(max(0, dominant.ne(dominant.shift()).sum()-1))
    by = {code: {'source_ready_new_buys': int(buys.ts_code.eq(code).sum()),
                 'source_ready_positive_holding_days': int(held.loc[held.ts_code.eq(code), 'trade_date'].nunique())}
          for code in focus}
    raw_switches = int(max(0, ready.selected.ne(ready.selected.shift()).sum()-1))
    raw_maps = int(ready.raw_weights.nunique())
    presence = pd.Series(mapped.isin(held.trade_date.unique()), index=mapped)
    presence_switches = int(max(0, presence.ne(presence.shift()).sum()-1))
    positive = sum(row['source_ready_new_buys'] > 0 and row['source_ready_positive_holding_days'] > 0
                   for row in by.values())
    passed = (positive >= contract['minimum_positive_assets'] and
              (not contract.get('require_dominant_switch', False) or switches > 0) and
              (not contract.get('require_raw_switch', False) or raw_switches > 0) and
              (not contract.get('require_presence_switch', False) or presence_switches > 0) and
              (not contract.get('require_variable_raw_map', False) or raw_maps > 1))
    return {'passed': bool(passed), 'kind': contract['label'], 'native_delay': delay,
        'active_source_ready_formation_days': len(dates), 'new_buy_orders': len(buys),
        'positive_holding_dates': int(held.trade_date.nunique()), 'actual_distinct_assets': sorted(held.ts_code.unique()),
        'multi_asset_holding_dates': int(held.groupby('trade_date').ts_code.nunique().ge(2).sum()),
        'source_ready_dominant_switches': switches, 'actual_group_presence_switches': presence_switches,
        'raw_selection_switches': raw_switches, 'distinct_adopted_raw_maps': raw_maps,
        'by_asset': by, 'scope': contract['scope']}


def target_events(a, b, criteria):
    """V2: daily substantive changes, capped by fixed origin/20-session blocks.

    No change in fixed exposure creates another event. Small daily scaling below
    the original threshold is excluded. Exits to zero active exposure do not
    create events. Accepted event starts are at least 20 sessions apart, including
    across block boundaries. Blocks bound counts, not independent power evidence.
    """
    assert a.index.equals(b.index) and a.columns.equals(b.columns)
    active = a-b
    changed = active.sub(active.shift().fillna(0.)).abs().sum(axis=1) > criteria['minimum_weight_gap']
    changed &= active.abs().sum(axis=1) > criteria['minimum_weight_gap']
    events = {}; previous = -20
    for i, day in enumerate(active.index):
        if changed.loc[day] and i-previous >= 20:
            events[day] = i//20; previous = i
    return events

def _event_effectiveness(a, b, ta, tb, criteria):
    events = target_events(ta, tb, criteria)
    def signed_fills(table):
        orders = table['order_ledger']
        if orders.empty:
            return pd.Series(dtype=float, index=pd.MultiIndex.from_arrays([[],[],[]], names=['signal_date','trade_date','ts_code']))
        # The formation identity links delayed execution across block boundaries.
        valid = orders[pd.to_datetime(orders.trade_date) > pd.to_datetime(orders.signal_date)].copy()
        valid['signal_date'] = pd.to_datetime(valid.signal_date)
        return valid.groupby(['signal_date','trade_date','ts_code']).filled_shares.sum()
    delta = signed_fills(a).sub(signed_fills(b), fill_value=0.)
    realized = set(delta[delta.ne(0)].index.get_level_values(0)) if len(delta) else set()
    return len(set(events.values())), len({block for day,block in events.items() if day in realized})

def effectiveness(a,b,ta,tb,criteria, *, initial_cash=50000.):
    """At most one substantive changed allocation event per 20-session block.

    An unchanged persistent active position or daily small scaling churn cannot
    create extra intervention counts. Filled-share differences are required.
    """
    dates=ta.index; active=ta-tb
    checkpoints=dates[::20]
    sampled=active.loc[checkpoints]
    meaningful=sampled.sub(sampled.shift().fillna(0.)).abs().sum(axis=1)>criteria['minimum_weight_gap']
    meaningful &= sampled.abs().sum(axis=1)>criteria['minimum_weight_gap']
    oa=a['order_ledger']; ob=b['order_ledger']
    def fills(frame):
        if not len(frame): return pd.DataFrame(0.,index=dates,columns=ta.columns)
        return frame.pivot_table(index='trade_date',columns='ts_code',values='filled_shares',aggfunc='sum').reindex(index=dates,columns=ta.columns).fillna(0.)
    changed=(fills(oa)-fills(ob)).abs().sum(axis=1)>0
    effective=0
    for i,day in enumerate(checkpoints):
        end=checkpoints[i+1] if i+1<len(checkpoints) else dates[-1]+pd.Timedelta(days=1)
        if meaningful.loc[day] and changed[(changed.index>day)&(changed.index<end)].any(): effective+=1
    definition = criteria.get('activity_definition', 'checkpoints_v1')
    if definition not in ('checkpoints_v1', 'event_blocks_v2'):
        raise ValueError('unknown activity definition')
    interventions = int(meaningful.sum())
    if definition == 'event_blocks_v2':
        interventions, effective = _event_effectiveness(a, b, ta, tb, criteria)
    da=a['daily_equity'].set_index('trade_date'); db=b['daily_equity'].set_index('trade_date')
    excess=da.daily_return-db.daily_return
    evidence={'interventions':interventions,'effective_interventions':effective,
        'active_days':int(excess.abs().gt(criteria['minimum_active_return_gap']).sum()),
        'maximum_weight_gap':float(active.abs().sum(axis=1).max()),
        'maximum_equity_gap':float((da.nav_cny-db.nav_cny).abs().max()/initial_cash),
        'maximum_active_return_gap':float(excess.abs().max())}
    checks={'interventions':evidence['interventions']>=criteria['minimum_interventions'],
        'effective_interventions':effective>=criteria['minimum_effective_interventions'],
        'active_days':evidence['active_days']>=criteria['minimum_active_days'],
        'equity_gap':evidence['maximum_equity_gap']>criteria['minimum_equity_gap'],
        'weight_gap':evidence['maximum_weight_gap']>criteria['minimum_weight_gap'],
        'return_gap':evidence['maximum_active_return_gap']>criteria['minimum_active_return_gap']}
    n=len(excess)//20
    blocks=excess.iloc[:n*20].to_numpy().reshape(n,20).mean(axis=1)*252
    se=float(blocks.std(ddof=1)/np.sqrt(n)) if n>=3 else None
    z=norm.ppf(1-.05/4)
    evidence['power_planning']={'source':'development smoke only; nonoverlapping 20-session blocks and four planned contrasts',
        'block_count':n,'annualized_standard_error':se,
        'mde_at_80pct_power':float((z+norm.ppf(.8))*se) if se else None,
        'power_for_1pp':float(norm.cdf(.01/se-z)) if se else None,
        'promotion_power_certified':False}
    checks['development_power']=evidence['power_planning']['power_for_1pp'] is not None and evidence['power_planning']['power_for_1pp']>=criteria['target_power']
    checks['development_mde']=evidence['power_planning']['mde_at_80pct_power'] is not None and evidence['power_planning']['mde_at_80pct_power']<=criteria['minimum_meaningful_effect']
    return {'passed':all(checks.values()),'checks':checks,'evidence':evidence}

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

def required_sleeve_feasibility(targets, marks, initial_cash, required, *, check=None):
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
                capital_check = allocation_feasibility(targets.loc[date, [code]], marks.loc[date, [code]],
                    initial_cash=initial_cash, required_instruments=[code])
                row.update(passed=True, capital_screen=capital_check)
            except EvidenceError as exc:
                row.update(passed=False, reason=exc.reason, context=exc.context)
        rows.append(row)
    result = {'passed': all(r['passed'] for r in rows), 'required_instruments': rows,
            'scope': 'First positive formation, observable close and declared initial capital with existing estimated fee buffer; necessary only. Actual future NAV, fills, stress costs and participation remain separate.'}
    proof = (check or {}).get('conditional_observation')
    if proof:
        code = proof['cell']['instrument']
        result['descriptive_complete'] = (check.get('status') == 'descriptive_condition_not_activated' and
            len(rows) == len(required) and any(r['instrument'] == code and r['passed'] is False and
                r.get('reason') == 'required sleeve never targeted' for r in rows) and
            all(r['passed'] for r in rows if r['instrument'] != code))
        result['original_requirement_passed'] = False
        result['authorization_ref'] = proof['authorization_ref']
    return result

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


def pre_account_evidence(prepared, *, criteria, initial_cash, control, base='deployed'):
    """Original return-blind target activity and all-role required-sleeve capital checks."""
    require({'candidate', base, control} <= set(prepared), 'AER target evidence needs all necessary contrasts')
    activity = {role: target_activity(prepared['candidate']['targets'], prepared[role]['targets'], criteria)
                for role in (base, control)}
    feasibility = {}
    for role, source in prepared.items():
        if role == base:
            continue
        declaration = source['details'].get('implementation')
        require(declaration is not None, 'AER role needs its frozen implementation declaration', role=role)
        feasibility[role] = required_sleeve_feasibility(source['targets'],
            getattr(source['adapter'], 'quotes', {}).get('close'), initial_cash, declaration['required_instruments'],
            check=source['details'].get('_implementation_check'))
    return {'target_activity': activity, 'required_sleeve_feasibility': feasibility,
            'target_passed': all(row['target_interventions_passed'] for row in activity.values()),
            'feasibility_passed': all(row['passed'] for row in feasibility.values()),
            'descriptive_feasibility_passed': all(row['passed'] or row.get('descriptive_complete') is True
                                                 for row in feasibility.values())}


def aer_descriptive_v1(accounts, *, prepared, mandate, variants, control, comparison_protocol,
                       base='deployed', group_contract=None, identities=None):
    """The original AER descriptive development judgment, on verified ordinary-role accounts.

    Candidate, true deployed Base and the frozen necessary control contribute the original
    four normal/cost effectiveness contrasts. Every declared role also contributes its delay
    comparison and economic review. Implementation and power remain separate evidence.
    """
    from quant_research.core.evaluation import metrics, paired_metrics
    require(comparison_protocol == 'descriptive_comparison_v1',
            'AER descriptive evaluator requires its frozen comparison protocol')
    require({'candidate', base, control} <= set(prepared) and {'normal', 'cost', 'delay'} <= set(variants),
            'AER descriptive evaluator needs candidate, deployed Base, necessary control and all three scenarios')
    expected = {role+':'+variant for role in prepared for variant in variants}
    require(set(accounts) == expected, 'AER descriptive account roles or scenarios incomplete')
    criteria, initial_cash = mandate['criteria'], mandate['execution']['initial_cash']
    evidence = pre_account_evidence(prepared, criteria=criteria, initial_cash=initial_cash, control=control, base=base)
    activity, feasibility = evidence['target_activity'], evidence['required_sleeve_feasibility']
    required, implementation = {}, {}
    for role, source in prepared.items():
        if role == base:
            continue
        declaration = source['details'].get('implementation')
        require(declaration is not None, 'AER role needs its original implementation declaration', role=role)
        required[role] = declaration['required_instruments']
        check = source['details'].get('_implementation_check')
        require(check is not None, 'AER implementation must be checked before account replay', role=role)
        for variant, (_, delay) in variants.items():
            key = role+':'+variant
            implementation[key] = required_sleeve_participation(source['targets'], accounts[key], required[role],
                check=check, delay=delay)
    if group_contract is not None:
        for variant, (_, delay) in variants.items():
            key = 'candidate:'+variant
            group = candidate_group_check(prepared['candidate'], accounts[key], delay=delay, contract=group_contract)
            implementation[key]['private_candidate_group'] = group
            implementation[key]['passed'] = implementation[key]['passed'] and group['passed']
    feasible = all(row['passed'] for row in feasibility.values())
    implemented = feasible and all(row['passed'] for row in implementation.values())
    from quant_research.continuity.implementation import conditional_observation_matches
    descriptive_complete = evidence['descriptive_feasibility_passed'] and all(
        row['passed'] or conditional_observation_matches(
            prepared[key.rsplit(':', 1)[0]]['details']['_implementation_check'], row)
        for key, row in implementation.items())
    gates = ({role+':'+variant: effectiveness(accounts['candidate:'+variant], accounts[role+':'+variant],
              prepared['candidate']['targets'], prepared[role]['targets'], criteria, initial_cash=initial_cash)
              for role in (base, control) for variant in ('normal', 'cost')} if descriptive_complete else {})
    passed = (implemented and all(row['target_interventions_passed'] for row in activity.values()) and
              bool(gates) and all(row['passed'] for row in gates.values()))
    judgment = ('descriptive_condition_not_activated' if descriptive_complete and not implemented else
                'blocked_qualification' if not implemented else
                'development_admissible' if passed else 'insufficient_effective_sample')
    development = {key: metrics(table['daily_equity'].daily_return.to_numpy()) for key, table in accounts.items()}
    comparisons = {role+':'+variant: paired_metrics(accounts['candidate:'+variant]['daily_equity'],
        accounts[role+':'+variant]['daily_equity']) for role in prepared if role != 'candidate' for variant in variants}
    aliases = {role: ('information' if role == 'candidate' else role) for role in prepared}
    renamed = {aliases[role]+':'+variant: accounts[role+':'+variant] for role in prepared for variant in variants}
    renamed_identities = ({aliases[role]+':'+variant: identities[role+':'+variant]
                          for role in prepared for variant in variants} if identities is not None else None)
    review = financial_review(renamed, control, initial_cash=initial_cash, scenarios=variants,
                              identities=renamed_identities)
    return {'judgment': judgment, 'target_activity': activity, 'gates': gates, 'development_metrics': development,
        'comparisons': comparisons, 'development_review': review, 'required_sleeve_participation': implementation,
        'required_sleeve_feasibility': feasibility, 'descriptive_comparison_complete': descriptive_complete,
        **({'original_required_participation_passed':False,
            'conditional_observations':{role:source['details']['_implementation_check']['conditional_observation']
                for role,source in prepared.items() if source['details'].get('_implementation_check', {}).get('conditional_observation')}}
           if any(source['details'].get('_implementation_check', {}).get('conditional_observation')
                  for source in prepared.values()) else {}),
        'full_candidate_replay_allowed': passed, 'deployment_qualified': False,
        'power_family': 'Four original normal/cost contrasts only; delay is descriptive.'}
