"""Pre-outcome qualification rules for the admitted historical trend account.

Historical power describes precision at the frozen 1pp economic effect. It is
not observed-effect power and cannot turn exposed history into confirmation.
"""
from math import ceil, sqrt
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

from quant_research.adapters.storage import RunStore


def precision(delta, block, alpha, effect, target):
    values = np.asarray(delta, float)
    count = len(values)//block
    means = values[:count*block].reshape(count, block).mean(axis=1)
    # Nonoverlapping trading-month blocks retain within-block dependence.
    se = float(means.std(ddof=1)/sqrt(count)*252) if count >= 3 else None
    if se is None or se == 0:
        return {'status': 'insufficient_variation', 'blocks': count, 'power': None,
                'mde_annual': None, 'annual_standard_error': se}
    critical = float(norm.ppf(1-alpha))
    return {'status': 'estimated', 'blocks': count,
        'power': float(norm.cdf(effect/se-critical)),
        'mde_annual': float((critical+norm.ppf(target))*se),
        'annual_standard_error': se, 'assumed_effect_annual': effect,
        'method': 'nonoverlapping block means; normal planning approximation; exposed historical diagnostic only'}


def qualify(request):
    store = RunStore(Path(request['accounts_root']))
    accounts = {}
    for role, reference in request['accounts'].items():
        accounts[role], _ = store.load_account(reference['account_id'], reference['identity'], required=True)
    candidate, base = accounts['candidate:normal'], accounts['deployed:normal']
    r = candidate['daily_equity'].daily_return.to_numpy(float)
    b = base['daily_equity'].daily_return.to_numpy(float)
    mandate = request['mandate']
    criteria, stat = mandate['criteria'], mandate['statistics']
    power = precision(r-b, stat['block_sessions'], stat['alpha'],
                      criteria['min_annual_return_gap'], criteria['target_power'])
    def exposure(tables):
        nav = tables['daily_account'].set_index('trade_date').reported_nav
        frame = tables['positions'].pivot(index='trade_date', columns='ts_code', values='market_value')
        return frame.reindex(nav.index).fillna(0).div(nav, axis=0)
    weights, base_weights = exposure(candidate), exposure(base)
    left, right = weights.align(base_weights, join='outer', fill_value=0)
    active = (left-right).abs().sum(axis=1).to_numpy()
    blocks = [active[i:i+stat['block_sessions']] for i in range(0, len(active), stat['block_sessions'])]
    effective = sum(len(x) == stat['block_sessions'] and float(np.mean(x)) >= .02 for x in blocks)
    def es(values):
        return -float(np.mean(np.sort(values)[:max(1, ceil(.05*len(values)))]))
    candidate_es, base_es = es(r), es(b)
    comparisons = request['comparisons']
    controls = {role: {variant: value['annual_return_gap'] for variant, value in variants.items()}
                for role, variants in comparisons.items() if role.startswith('control:')}
    # Matched controls are economic falsifiers, never an extra research quota.
    mechanisms = [role for role in controls if role != 'control:cash']
    controls_pass = bool(mechanisms) and all(all(gap > 0 for gap in controls[role].values()) for role in mechanisms)
    cash_pass = 'control:cash' in controls and all(gap > 0 for gap in controls['control:cash'].values())
    used_assets = set(candidate['fills'].ts_code) | set(base['fills'].ts_code)
    initial_cash=float(request['execution']['initial_cash'])
    for tables in accounts.values():
        assert float(tables['execution_contract'].iloc[0].initial_cash)==initial_cash, 'qualification capital mismatch'
    switch_bound = (2*len(used_assets)*5 + .002*initial_cash)/initial_cash
    switching_economics = comparisons['deployed']['normal']['annual_return_gap'] > 2*switch_bound
    checks = {'point_in_time': False, 'execution': all(v['status'] == 'passed' for v in request['audits'].values()),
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
