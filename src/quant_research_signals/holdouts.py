"""Private engineering holdout recipes; implemented only after the core freeze."""
import numpy as np
import pandas as pd


def deleveraging(values, *, key='deleveraging'):
    from quant_research_signals.equity import fifty_names
    f = values['features'].copy()
    current, prior = -f.debt_to_assets, -f.previous_debt_to_assets
    valid = f.annual_pair_contiguous.eq(True) & current.notna() & prior.notna()
    f[key] = (current-prior).where(valid).replace([np.inf, -np.inf], np.nan)
    f['parent_'+key] = current.where(f[key].notna())
    legal = (f.formation_date-f.end_date).dt.days.le(550)
    f[key], f['parent_'+key] = f[key].where(legal), f['parent_'+key].where(legal)
    return fifty_names(f, key=key, flexible_slots=False, financial=True, implementation={})


def customer_receivable(values, *, key='customer_receivable_bridge'):
    from quant_research_signals.equity import fifty_names
    f = values['features'].copy()
    legal = (f.formation_date-f.end_date).dt.days.between(0, 550) & f.available_at.notna() & f.available_at.le(f.formation_date)
    for name in ('customer', 'accounts_receiv', 'revenue'):
        f[name] = pd.to_numeric(f[name], errors='coerce').where(legal).replace([np.inf, -np.inf], np.nan)
    revenue = f.revenue.where(f.revenue.gt(0))
    f[key] = (f.customer.where(f.customer.ge(0))-f.accounts_receiv.where(f.accounts_receiv.ge(0)))/revenue
    f['parent_'+key] = (-f.accounts_receiv/revenue).where(f[key].notna())
    f.replace([np.inf, -np.inf], np.nan, inplace=True)
    return fifty_names(f, key=key, flexible_slots=True, financial=True,
        implementation={'version': 2, 'signal_start': str(f.formation_date.min().date()), 'required_instruments': [], 'participation': {}})


def cash_income(values, *, key):
    from quant_research_signals.fire import income_portfolio
    from quant_research_signals.model import require
    require(key in ('debt_cash', 'physical_cash'), 'unknown cash coverage recipe')
    f = values['features'].copy()
    valid = (f.formation_date-f.end_date).dt.days.between(0, 550) & f.available_at.le(f.formation_date)
    assets = f.total_assets.where(f.total_assets.gt(0))
    if key == 'debt_cash':
        debt = assets*f.debt_to_assets/100
        value = (f.n_cashflow_act-f.c_pay_acq_const_fiolta)/debt.where(debt.gt(1e6))
        parent, level = 'self_funded_capex', (f.n_cashflow_act-f.c_pay_acq_const_fiolta)/assets
    else:
        physical = f.fix_assets+f.cip
        value = f.n_cashflow_act/physical.where(physical.gt(1e6))
        parent, level = 'cash_on_assets', f.n_cashflow_act/assets
    f[key], f[parent] = (x.where(valid).replace([np.inf, -np.inf], np.nan) for x in (value, level))
    return income_portfolio(f, key=key, parent=parent)


def sector_ranking(values, *, key, direct_parent=False, parent=None, implementation=None):
    from quant_research_signals.sector import ranked_monthly_result
    from quant_research_signals.operators import panel_at_rows
    from quant_research_signals.model import require
    close, opening = values['close'], values['opening'].reindex_like(values['close'])
    if key == 'overnight_intraday_disagreement':
        score = -np.log(opening/close.shift(1)).rolling(63, min_periods=42).corr(close/opening-1)
    else:
        require(key == 'dividend_price_trap_filter', 'unknown sector holdout')
        dividend, momentum = values['dividend'], close.div(close.shift(126))
        score = (dividend.clip(0, 20)*momentum.ge(1).astype(float)).where(dividend.notna() & momentum.notna())
    formed = panel_at_rows(score.replace([np.inf, -np.inf], np.nan).shift(1), values['features'])
    return ranked_monthly_result(values, key=key, score=formed, direct_parent=direct_parent,
                                 parent=parent, implementation=implementation)


def trend_target(values, day, arm, model):
    from quant_research_signals.trend import eligibility, weighted_target, standard_target
    from quant_research_signals.model import require
    require(model in ('strength_budget', 'breadth_budget'), 'unknown trend holdout')
    if model == 'strength_budget':
        valid = eligibility(values, day, arm)
        eligible = valid.index[valid]
        score = 1/values['sigma'].loc[day, eligible]
        if arm == 'trend':
            score = score*values['momentum'].loc[day, eligible]
        return valid, weighted_target(values, day, valid, score)
    valid, target = standard_target(values, day, arm, 'parent')
    if valid.any():
        target *= int(valid.sum())/len(valid)
    return valid, target


def allocation(values, *, arm, model, policy_config_sha256, source_gate_sha256, trace=False, daily_parent=False):
    from quant_research_signals.trend import allocation_policy
    from quant_research_signals.holdouts import trend_target
    return allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=trend_target, trace=trace, daily_parent=daily_parent)


def gold_signal(visible):
    if len(visible) != 1:
        return None
    row = visible.iloc[-1]
    values = row[['quantity_10000_oz', 'previous_quantity_10000_oz', 'quantity_change_10000_oz']].to_numpy(float)
    if not np.isfinite(values).all() or abs(values[0]-values[1]-values[2]) >= 1e-9:
        return None
    return {'gold_fraction': 1. if values[2] > 0 else 0., 'quantity_10000_oz': float(values[0]),
        'previous_quantity_10000_oz': float(values[1]), 'quantity_change_10000_oz': float(values[2]),
        'latest_observation_month': row.month, 'latest_available_at': row.available_at}


def gold_quantity(values):
    from quant_research_signals.aer import release_overlay
    from quant_research_signals.holdouts import gold_signal
    from quant_research_signals.model import require
    require(not values['gold_quantity'].month.duplicated().any(), 'duplicate gold observation month')
    return release_overlay(values, source='gold_quantity', source_rule=gold_signal, carriers=('518880.SH', '511260.SH'),
        control='fixed_gold', fraction='gold_fraction', order=['month'], count=1, age=62, periodic=True)


def reserve_signal(visible):
    columns = ['reserve_balances_weekly_average', 'reserve_balances_published_week_change',
               'reserve_balances_published_year_change', 'reserve_balances_wednesday_stock']
    if len(visible) != 1 or not np.isfinite(visible[columns].to_numpy(float)).all():
        return None
    row = visible.iloc[-1]
    change = float(row.reserve_balances_published_week_change)
    return {'us_fraction': 1. if change > 0 else 0., 'published_reserve_week_change_million_usd': change,
        'reported_reserve_average_million_usd': float(row.reserve_balances_weekly_average),
        'source_available_at': row.available_at, 'source_release_date': row.explicit_release_date,
        'source_report_date': row.report_date, 'source_sha256': row.source_sha256}


def reserve_change(values):
    from quant_research_signals.aer import release_overlay
    from quant_research_signals.holdouts import reserve_signal
    from quant_research_signals.model import require
    releases = values['reserve_release']
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing, 'unordered reserve clock')
    require(releases.explicit_release_date.is_unique and not releases.explicit_release_date.eq('2025-01-02').any(),
            'duplicate or quarantined reserve release')
    return release_overlay(values, source='reserve_release', source_rule=reserve_signal, carriers=('513500.SH', '511260.SH'),
        control='fixed_us', fraction='us_fraction', order=['available_at'], count=1, age=21)
