"""Trend qualification on verified books, with the frozen historical planning rules.

The table calculation is shared by ordinary trials and cohort evaluation. Its
historical precision measure retains the original exposed-window limitations.
"""
from math import ceil, sqrt
from pathlib import Path

import numpy as np
from scipy.stats import norm

from quant_research.adapters.storage import RunStore
from quant_research.continuity.contracts import require


def precision(delta, block, alpha, effect, target):
    values = np.asarray(delta, float)
    count = len(values)//block
    means = values[:count*block].reshape(count, block).mean(axis=1)
    se = float(means.std(ddof=1)/sqrt(count)*252) if count >= 3 else None
    if se is None or se == 0:
        return {'status': 'insufficient_variation', 'blocks': count, 'power': None,
                'mde_annual': None, 'annual_standard_error': se}
    critical = float(norm.ppf(1-alpha))
    return {'status': 'estimated', 'blocks': count, 'power': float(norm.cdf(effect/se-critical)),
            'mde_annual': float((critical+norm.ppf(target))*se), 'annual_standard_error': se,
            'assumed_effect_annual': effect,
            'method': 'nonoverlapping block means; normal planning approximation; exposed historical diagnostic only'}


def _exposure(tables):
    nav = tables['daily_account'].set_index('trade_date').reported_nav
    frame = tables['positions'].pivot(index='trade_date', columns='ts_code', values='market_value')
    return frame.reindex(nav.index).fillna(0).div(nav, axis=0)


def _expected_shortfall(values):
    return -float(np.mean(np.sort(values)[:max(1, ceil(.05*len(values)))]))


def _active_blocks(weights, base_weights, block):
    left, right = weights.align(base_weights, join='outer', fill_value=0)
    active = (left-right).abs().sum(axis=1).to_numpy()
    blocks = [active[i:i+block] for i in range(0, len(active), block)]
    return sum(len(x) == block and float(np.mean(x)) >= .02 for x in blocks)


def qualify_tables(accounts, *, mandate, comparisons, audits, initial_cash):
    """The original trend qualification, including its full control and switching checks."""
    candidate, base = accounts['candidate:normal'], accounts['deployed:normal']
    r = candidate['daily_equity'].daily_return.to_numpy(float)
    b = base['daily_equity'].daily_return.to_numpy(float)
    criteria, stat = mandate['criteria'], mandate['statistics']
    power = precision(r-b, stat['block_sessions'], stat['alpha'],
                      criteria['min_annual_return_gap'], criteria['target_power'])
    weights, base_weights = _exposure(candidate), _exposure(base)
    effective = _active_blocks(weights, base_weights, stat['block_sessions'])
    candidate_es, base_es = _expected_shortfall(r), _expected_shortfall(b)
    controls = {role: {variant: value['annual_return_gap'] for variant, value in variants.items()}
                for role, variants in comparisons.items() if role.startswith('control:')}
    mechanisms = [role for role in controls if role != 'control:cash']
    controls_pass = bool(mechanisms) and all(all(gap > 0 for gap in controls[role].values()) for role in mechanisms)
    cash_pass = 'control:cash' in controls and all(gap > 0 for gap in controls['control:cash'].values())
    used_assets = set(candidate['fills'].ts_code) | set(base['fills'].ts_code)
    initial_cash = float(initial_cash)
    for tables in accounts.values():
        assert float(tables['execution_contract'].iloc[0].initial_cash) == initial_cash, 'qualification capital mismatch'
    switch_bound = (2*len(used_assets)*5 + .002*initial_cash)/initial_cash
    switching_economics = comparisons['deployed']['normal']['annual_return_gap'] > 2*switch_bound
    checks = {'point_in_time': False, 'execution': all(v['status'] == 'passed' for v in audits.values()),
              'capacity': False, 'risk_exposure': candidate_es <= 1.05*base_es,
              'negative_controls': controls_pass, 'switching': False,
              'cash_hurdle': cash_pass, 'switching_economics': switching_economics,
              'effective_interventions': effective >= criteria['minimum_effective_interventions'],
              'power': power['power'] is not None and power['power'] >= criteria['target_power'],
              'future_confirmation': False}
    return {'checks': checks, 'eligible': all(checks.values()), 'power': power,
            'effective_intervention_blocks': effective, 'daily_es95': {'candidate': candidate_es, 'deployed': base_es},
            'controls': controls, 'switching_cost_fraction_conservative_bound': switch_bound,
            'average_gross': float(weights.sum(axis=1).mean()),
            'max_single_asset_nav_weight': float(weights.max(axis=1).max()) if len(weights.columns) else 0.,
            'limitations': ['Current-revision historical prices lack certified first-publication vintage.',
                'Daily turnover is not opening depth; live capacity remains unverified.',
                'All history was exposed before registration; future confirmation and paired shadow are absent.',
                'Switching cost bound is an economic screen; replacement and rollback review remain pending.']}


def qualify(request):
    store = RunStore(Path(request['accounts_root']))
    accounts = {role: store.load_account(ref['account_id'], ref['identity'], required=True)[0]
                for role, ref in request['accounts'].items()}
    return qualify_tables(accounts, mandate=request['mandate'], comparisons=request['comparisons'],
                          audits=request['audits'], initial_cash=request['execution']['initial_cash'])


def qualify_annual(accounts_by_cohort, *, mandate, comparisons, audits_by_cohort, initial_cash,
                   continuous_name='continuous'):
    """Pool complete within-year blocks and use the separately replayed continuous ES.

    ``comparisons`` is the annual evaluator's role -> variant -> comparison
    mapping. Its ``weighted`` gaps use all matched annual sessions. Only the
    planning-power calculation drops each account's incomplete trailing block.
    """
    names = [name for name in accounts_by_cohort if name != continuous_name]
    require(names and continuous_name in accounts_by_cohort, 'annual trend qualification needs annual and continuous books')
    require(set(audits_by_cohort) == set(accounts_by_cohort) and all(
        set(accounts) <= set(audits_by_cohort[name]) for name, accounts in accounts_by_cohort.items()),
        'annual trend qualification requires every account audit')
    weighted = {role: {variant: row['weighted'] for variant, row in variants.items()}
                for role, variants in comparisons.items()}
    audits = {name+'/'+role: audit for name, values in audits_by_cohort.items() for role, audit in values.items()}
    result = qualify_tables(accounts_by_cohort[continuous_name], mandate=mandate, comparisons=weighted,
                            audits=audits, initial_cash=initial_cash)
    stat, criteria = mandate['statistics'], mandate['criteria']
    block = stat['block_sessions']
    deltas, evidence, used_assets = [], [], set()
    effective, gross_sum, sessions, maximum_weight = 0, 0., 0, 0.
    for name in names:
        accounts = accounts_by_cohort[name]
        for tables in accounts.values():
            assert float(tables['execution_contract'].iloc[0].initial_cash) == float(initial_cash), 'qualification capital mismatch'
        candidate, base = accounts['candidate:normal'], accounts['deployed:normal']
        r = candidate['daily_equity'].daily_return.to_numpy(float)
        b = base['daily_equity'].daily_return.to_numpy(float)
        complete = len(r)//block*block
        deltas.append((r-b)[:complete])
        evidence.append({'cohort': name, 'sessions': len(r), 'complete_blocks': complete//block,
                         'discarded_tail_dates': [str(value) for value in candidate['daily_equity'].trade_date.iloc[complete:]]})
        weights, base_weights = _exposure(candidate), _exposure(base)
        effective += _active_blocks(weights, base_weights, block)
        gross_sum += float(weights.sum(axis=1).sum())
        sessions += len(weights)
        maximum_weight = max(maximum_weight, float(weights.max(axis=1).max()) if len(weights.columns) else 0.)
        used_assets.update(candidate['fills'].ts_code)
        used_assets.update(base['fills'].ts_code)
    power = precision(np.concatenate(deltas), block, stat['alpha'], criteria['min_annual_return_gap'], criteria['target_power'])
    switch_bound = (2*len(used_assets)*5 + .002*float(initial_cash))/float(initial_cash)
    result['power'] = power
    result['effective_intervention_blocks'] = effective
    result['switching_cost_fraction_conservative_bound'] = switch_bound
    result['average_gross'] = gross_sum/sessions
    result['max_single_asset_nav_weight'] = maximum_weight
    result['checks'].update(effective_interventions=effective >= criteria['minimum_effective_interventions'],
        power=power['power'] is not None and power['power'] >= criteria['target_power'],
        switching_economics=weighted['deployed']['normal']['annual_return_gap'] > 2*switch_bound)
    result['eligible'] = all(result['checks'].values())
    result['power_block_cohorts'] = evidence
    result['risk_cohort'] = continuous_name
    return result
