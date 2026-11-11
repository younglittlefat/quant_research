"""FIRE campaign evaluation on saved native household accounts."""
from .evaluation import campaign_v1, daily_returns, metrics, paired_metrics
from .experiment import EvidenceError


VARIANTS = ('normal', 'cost', 'delay', 'withdrawal', 'withdrawal_cost')
ACCOUNT_TABLES = frozenset(('daily_equity', 'orders', 'positions', 'corporate_actions', 'tax_ledger',
                            'accounting', 'targets', 'frozen_targets', 'formation_receipt'))
REQUIRED_ROLES = ('candidate', 'control', 'reverse', 'candidate_cost', 'control_cost',
    'candidate_delay', 'control_delay', 'candidate_withdrawal', 'control_withdrawal',
    'candidate_withdrawal_cost', 'control_withdrawal_cost')
QUALIFICATION_LIMITATIONS = (
    "candidate inputs cover 2022-01-04 through 2025-12-31, not the deployed Base's 2019-01-02 start",
    'the full comparison sample and the legacy FIRE family are historically viewed',
    'native descriptive accounts do not authorize a production signal change')


def assess_native(evidence, *, limitations=QUALIFICATION_LIMITATIONS):
    """Original frozen FIRE household qualification, source SHA 1c0cb59f132d.

    The exposed descriptive mandate retains its independent-sample failure.
    The caller declares source/coverage limitations for its actual cohort.
    """
    if not isinstance(evidence, dict):
        raise EvidenceError('continuity', 'FIRE native qualification evidence is missing')
    roles, audits = evidence.get('roles', []), evidence.get('audits', {})
    source, household, risk = [evidence.get(key, {}) for key in ('source', 'household', 'risk')]
    checks = {
        'point_in_time': source.get('point_in_time_certified') is True,
        'execution': roles == list(REQUIRED_ROLES) and set(audits) == set(REQUIRED_ROLES)
            and all(row.get('status') == 'passed' for row in audits.values()),
        'capacity': risk.get('max_adv_participation') is not None and risk['max_adv_participation'] <= .01,
        'risk_exposure': risk.get('return_gap') is not None and risk['return_gap'] >= .01
            and risk.get('volatility_increment') is not None and risk['volatility_increment'] <= 0
            and risk.get('drawdown_increment') is not None and risk['drawdown_increment'] <= 0,
        'negative_controls': risk.get('reverse_beaten') is True,
        'switching': risk.get('cost_positive') is True and risk.get('delay_positive') is True,
        'spending_and_reserve_coverage': household.get('unmet_withdrawal_cny') == 0
            and household.get('reserve_breaches') == 0,
        'withdrawal_stress': household.get('withdrawal_gap_positive') is True,
        'cashflow_reconciliation': household.get('reconciled') is True,
        'independent_sample': False}
    return {'checks': checks, 'eligible': all(checks.values()), 'deployment_allowed': False,
            'limitations': list(limitations)}


def household_cash(tables, initial_cash):
    """The original actual-payment coverage and cash bridge, with explicit denominators."""
    daily, orders, actions, accounting = [tables[name] for name in
        ('daily_equity', 'orders', 'corporate_actions', 'accounting')]
    paid = actions[actions.phase.isin(['pay_close', 'weekend_pay_open'])] if len(actions) else actions
    amount = float(paid.cash.sum()) if len(paid) else 0.
    tax, fee = float(orders.dividend_tax_cny.sum()), float(orders.fee_cny.sum())
    purchases = float((orders.loc[orders.fill_quantity.gt(0), 'fill_quantity']
                      *orders.loc[orders.fill_quantity.gt(0), 'execution_price']).sum())
    sales = float((-orders.loc[orders.fill_quantity.lt(0), 'fill_quantity']
                  *orders.loc[orders.fill_quantity.lt(0), 'execution_price']).sum())
    withdrawals = float(daily.withdrawal_cny.sum())
    end_cash = float(daily.cash_cny.iloc[-1])
    residual = initial_cash+sales-purchases+amount-tax-fee-withdrawals-end_cash
    if abs(residual) >= .02 or abs(amount-float(accounting.settlement_cashflow.sum())) >= .02:
        raise EvidenceError('accounting', 'FIRE household cash bridge fails to reconcile')
    return {'cash_paid_cny': amount, 'tax_paid_cny': tax, 'trade_fee_cny': fee,
        'purchases_cny': purchases, 'sales_cny': sales, 'withdrawals_cny': withdrawals,
        'net_paid_coverage': (amount-tax)/withdrawals if withdrawals else None,
        'terminal_cash_cny': end_cash, 'terminal_nav_cny': float(daily.nav_cny.iloc[-1]),
        'principal_change_cny': float(daily.nav_cny.iloc[-1])-initial_cash,
        'bridge_residual_cny': residual, 'minimum_cash_cny': float(daily.cash_cny.min())}


def fire_household_v1(item):
    """Original campaign fields plus every declared control/Base and cash scenario.

    Account names are the public campaign's ``role:variant``. Context supplies
    ``roles`` and ``initial_cash``. Every non-reverse role requires all five
    historical scenarios, while reverse requires its original normal account.
    """
    context = item.get('context') or {}
    roles, accounts = context.get('roles', ()), item['accounts']
    base = context.get('mandate', {}).get('target', 'base')
    reverse = 'control:reverse' if 'control:reverse' in roles else 'reverse'
    if not {'candidate', base, reverse} <= set(roles) or not context.get('initial_cash'):
        raise EvidenceError('evaluation', 'FIRE household evaluation needs its roles, Base and capital')
    required = {role+':'+variant for role in roles for variant in VARIANTS
                if role != reverse or variant == 'normal'}
    if set(accounts) != required:
        raise EvidenceError('evaluation', 'FIRE household account scenarios differ from frozen obligations',
                            missing=sorted(required-set(accounts)), extra=sorted(set(accounts)-required))
    accounts = dict(accounts)
    for name, tables in accounts.items():
        if not ACCOUNT_TABLES <= set(tables):
            loader = context.get('load_account')
            if not callable(loader):
                raise EvidenceError('evaluation', 'FIRE household evaluation requires every native account table', role=name)
            accounts[name] = loader(name)
            if not ACCOUNT_TABLES <= set(accounts[name]):
                raise EvidenceError('evaluation', 'saved FIRE household account lacks native tables', role=name)
    # Keep the original campaign fields and arithmetic, including the original
    # four candidate/control household summaries and their key names.
    control = 'control' if 'control' in roles else 'control:control'
    if control not in roles:
        raise EvidenceError('evaluation', 'FIRE household evaluation needs the original mechanism control')
    legacy = {name+('' if variant == 'normal' else '_'+variant): accounts[role+':'+variant]
              for role, name in (('candidate', 'candidate'), (control, 'control'), (reverse, 'reverse'))
              for variant in VARIANTS if role != reverse or variant == 'normal'}
    base_daily = {'base:'+name: accounts[base+':'+variant]
                  for name, variant in (('candidate', 'normal'), ('candidate_cost', 'cost'),
                      ('candidate_delay', 'delay'), ('candidate_withdrawal', 'withdrawal'),
                      ('candidate_withdrawal_cost', 'withdrawal_cost'))}
    result = campaign_v1(legacy, interventions=item['interventions'],
        comparison_protocol=item['comparison_protocol'], implementation_check=item['implementation_check'],
        stateful=item['stateful'], base_daily=base_daily, fire=True)
    result['comparisons'] = {role: {variant: paired_metrics(daily_returns(accounts['candidate:'+variant]),
        daily_returns(accounts[role+':'+variant])) for variant in VARIANTS}
        for role in roles if role not in ('candidate', reverse)}
    result['household_cash'] = {role+':'+variant: household_cash(accounts[role+':'+variant], context['initial_cash'])
        for role in roles if role != reverse for variant in ('withdrawal', 'withdrawal_cost')}
    result['account_metrics'] = {}
    for name, tables in accounts.items():
        daily, orders = tables['daily_equity'], tables['orders']
        result['account_metrics'][name] = {**metrics(daily.daily_return),
            'cost_cny': float(daily.cost_cny.sum()), 'trade_fee_cny': float(orders.fee_cny.sum()),
            'dividend_tax_cny': float(orders.dividend_tax_cny.sum()),
            'terminal_nav_cny': float(daily.nav_cny.iloc[-1]),
            'total_wealth_cny': float(daily.total_wealth_cny.iloc[-1]),
            'withdrawal_cny': float(daily.withdrawal_cny.sum()),
            'unmet_withdrawal_cny': float(daily.unmet_withdrawal_cny.sum()),
            'reserve_breaches': int(daily.reserve_breach.sum()), 'forced_sales': int(daily.forced_sale_count.sum())}
    refs = context.get('account_refs', {})
    if set(refs) != required:
        raise EvidenceError('evaluation', 'FIRE qualification requires every saved account audit')
    mapping = {name: role+':'+variant
        for role, name_prefix in (('candidate', 'candidate'), (control, 'control'), (reverse, 'reverse'))
        for variant in VARIANTS if role != reverse or variant == 'normal'
        for name in [name_prefix+('' if variant == 'normal' else '_'+variant)]}
    audits = {name: refs[mapping[name]]['audit'] for name in REQUIRED_ROLES}
    capacity = 0.
    for tables in accounts.values():
        orders = tables['orders']
        filled = orders[orders.fill_quantity.ne(0)]
        participation = filled.fill_quantity.abs()*filled.execution_price/filled.adv20_cny
        capacity = max(capacity, float(participation.max()) if len(participation) else 0.)
    normal = result['comparisons'][base]['normal']
    household = [result['account_metrics']['candidate:'+variant] for variant in ('withdrawal', 'withdrawal_cost')]
    evidence = {'roles': list(REQUIRED_ROLES), 'audits': audits,
        'source': context.get('qualification_source', {'point_in_time_certified': False}),
        'risk': {'max_adv_participation': capacity, 'return_gap': normal['annual_return_gap'],
            'volatility_increment': normal['volatility_increment'], 'drawdown_increment': normal['drawdown_increment'],
            'reverse_beaten': result['reverse_comparison']['annual_return_gap'] > 0,
            'cost_positive': result['comparisons'][base]['cost']['annual_return_gap'] >= 0,
            'delay_positive': result['comparisons'][base]['delay']['annual_return_gap'] >= 0},
        'household': {'unmet_withdrawal_cny': max(row['unmet_withdrawal_cny'] for row in household),
            'reserve_breaches': max(row['reserve_breaches'] for row in household),
            'withdrawal_gap_positive': result['comparisons'][base]['withdrawal']['annual_return_gap'] >= 0,
            'reconciled': all(ref['status'] == 'passed' for ref in audits.values())}}
    result['native_qualification'] = assess_native(evidence,
        limitations=context.get('qualification_limitations', QUALIFICATION_LIMITATIONS))
    return result
