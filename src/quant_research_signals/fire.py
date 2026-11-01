"""Cash-income recipes; account funding and withdrawals remain external."""
import numpy as np
import pandas as pd


def income_features(values):
    f = values['features'].copy()
    valid = (f.formation_date-f.end_date).dt.days.between(0, 550) & f.available_at.le(f.formation_date)
    assets = f.total_assets.where(f.total_assets.gt(0))
    revenue = f.revenue.combine_first(f.total_revenue)
    payable = f.acct_payable.combine_first(f.accounts_pay)
    working = f.accounts_receiv+f.inventories
    fields = {'working_risk': -(working-payable)/assets,
        'operating_margin': f.operate_profit/revenue.where(revenue.gt(0)),
        'cash_conversion': f.n_cashflow_act/f.operate_profit.where(f.operate_profit.gt(1e6)),
        'low_turnover': -f.turnover_rate, 'low_beta': -f.beta120, 'low_vol': -f.vol120,
        'cash_working': f.n_cashflow_act/working.where(working.gt(1e6)),
        'working_parent': -(working-payable)/assets,
        'recurring_margin': pd.concat([f.operate_profit, f.profit_dedt], axis=1).min(axis=1, skipna=False)/revenue.where(revenue.gt(0)),
        'financing_gap': -(f.notes_payable+(f.c_pay_acq_const_fiolta-f.n_cashflow_act).clip(lower=0))/assets,
        'simple_debt': -f.debt_to_assets,
        'residual_payout': f.payout*(f.n_cashflow_act-f.c_pay_acq_const_fiolta)/(f.circ_mv*1e4).where(f.circ_mv.gt(0)),
        'cash_distribution_parent': f.n_cashflow_act/(f.circ_mv*1e4).where(f.circ_mv.gt(0))}
    for key, value in fields.items():
        f[key] = value.where(valid).replace([np.inf, -np.inf], np.nan)
    ranks = f.groupby('formation_date')[['operating_margin', 'cash_conversion']].rank(pct=True)
    f['cash_margin'] = ranks.min(axis=1).where(ranks.notna().all(axis=1))
    return f


def incremental_gross(values):
    """Rank incremental gross margin against same-pool sales and profit."""
    from quant_research_signals.model import Calculation
    from quant_research_signals.native import _financial_selection
    f = values['features'].copy()
    revenue = f.revenue.combine_first(f.total_revenue)
    old_revenue = f.prior57_income_detail_revenue.combine_first(f.prior57_income_detail_total_revenue)
    old_assets = f.prior_balance_total_assets.where(f.prior_balance_total_assets.gt(0))
    age = (f.formation_date-f.end_date).dt.days
    liquid = (f.available_at.le(f.formation_date) & age.between(0, 550) &
              f[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1) &
              f.circ_mv.gt(0) & f.adv20.gt(1e7) & f.payout.gt(0))
    nonfinancial = ~f.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
    revenue_change = revenue-old_revenue
    valid = (liquid & nonfinancial & old_assets.notna() & revenue.gt(1e6) & old_revenue.gt(1e6) &
             f.prior57_income_detail_visible.le(f.formation_date) & f.operate_profit.notna() &
             f.prior57_income_detail_operate_profit.notna() & f.oper_cost.notna() &
             f.prior57_income_detail_oper_cost.notna() & revenue_change.ge(.05*old_revenue))
    f['gross'] = ((revenue_change-(f.oper_cost-f.prior57_income_detail_oper_cost))/revenue_change).where(valid)
    f['sales'] = (revenue_change/old_assets).where(valid)
    f['profit'] = ((f.operate_profit-f.prior57_income_detail_operate_profit)/old_assets).where(valid)
    f[['gross', 'sales', 'profit']] = f[['gross', 'sales', 'profit']].replace([np.inf, -np.inf], np.nan)
    targets, receipts = {}, {}
    for role, key, direction in (('candidate', 'gross', 1), ('control', 'sales', 1),
                                 ('parent', 'profit', 1), ('reverse', 'gross', -1)):
        result = _financial_selection({'features': f}, key=key, start=values['start'], end=values['end'], stride=12,
            equity_weight=.075, require_payout=True, fixed_sleeves=(('511010.SH', .175), ('511260.SH', .075)),
            roles=(('selected', direction),))
        target = result.targets['selected'].copy()
        stocks = ~target.ts_code.isin(['511010.SH', '511260.SH'])
        target.loc[stocks, 'target_weight'] *= .5/.75
        target.loc[target.ts_code.eq('511010.SH'), 'target_weight'] = .35
        target.loc[target.ts_code.eq('511260.SH'), 'target_weight'] = .15
        targets[role] = target.sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
        receipts[role] = result.receipts['selected'].copy()
        receipts[role]['economic_policy'] = 'formation60'
    decisions = pd.DatetimeIndex(receipts['candidate'].formation_date)
    implementation = {'version': 2, 'signal_start': str(decisions.min().date()),
        'required_instruments': ['511010.SH', '511260.SH'],
        'participation': {'511010.SH': 'holding', '511260.SH': 'holding'}}
    return Calculation(targets, decisions, receipts, implementation, {'feature': 'incremental_gross'},
                       {role: {'mode': 'formation60'} for role in targets})


def income(values, *, key, parent, budget='fixed', size_liquidity_only=False, parent_is_control=False):
    from quant_research_signals.fire import income_features, income_portfolio
    return income_portfolio(income_features(values), key=key, parent=parent, budget=budget,
                            size_liquidity_only=size_liquidity_only, parent_is_control=parent_is_control)


def income_portfolio(frame, *, key, parent, budget='fixed', size_liquidity_only=False, parent_is_control=False):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.native import _financial_selection
    require(budget in ('fixed', 'low_turnover', 'working_risk'), 'unknown cash income budget')
    roles = (('candidate', 1), ('control', 0), ('reverse', -1), ('parent', 2))
    targets, receipts, cache = {}, {}, {}
    for role, direction in roles:
        factor = parent if direction == 2 else key
        actual = (0 if parent_is_control else 1) if direction == 2 else direction
        if budget == 'working_risk':
            actual = 1
        identity = factor, actual
        if identity not in cache:
            cache[identity] = _financial_selection({'features': frame}, key=factor, end='2025-12-31', stride=12,
                equity_weight=.04 if size_liquidity_only else .075, require_payout=True,
                fixed_sleeves=(('511010.SH', .42), ('511260.SH', .18)) if size_liquidity_only else (('511010.SH', .175), ('511260.SH', .075)),
                roles=(('selected', actual),), size_liquidity_only=size_liquidity_only)
        result = cache[identity]
        target = result.targets['selected'].copy()
        if budget != 'fixed':
            rows = []
            for day, group in target.groupby('formation_date', sort=True):
                stock = ~group.ts_code.isin(['511010.SH', '511260.SH'])
                if budget == 'working_risk':
                    vol = frame[frame.formation_date.eq(day) & frame.ts_code.isin(group.loc[stock, 'ts_code'])].vol120
                    require(len(vol) == 10 and vol.gt(0).all(), 'working capital budget risk missing')
                    dynamic = min(.75, .10/float(vol.median()))
                    weight = {1: dynamic, 0: .375, 2: .75, -1: .75-dynamic}[direction]
                else:
                    weight = .4
                group = group.copy()
                group.loc[stock, 'target_weight'] = weight/10
                group.loc[group.ts_code.eq('511010.SH'), 'target_weight'] = (1-weight)*.7
                group.loc[group.ts_code.eq('511260.SH'), 'target_weight'] = (1-weight)*.3
                rows.extend(group.to_dict('records'))
            target = pd.DataFrame(rows)
        targets[role] = target.sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
        receipts[role] = result.receipts['selected'].copy()
        receipts[role]['economic_policy'] = 'formation60'
    implementation = {'version': 2, 'signal_start': '2022-01-04', 'required_instruments': ['511010.SH', '511260.SH'],
                      'participation': {'511010.SH': 'holding', '511260.SH': 'holding'}}
    return Calculation(targets, pd.DatetimeIndex(receipts['candidate'].formation_date), receipts, implementation,
                       {'feature': key, 'parent': parent}, {r: {'mode': 'formation60'} for r in targets})
