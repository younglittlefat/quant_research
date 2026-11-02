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


def annual_productivity(values, *, key):
    """Two unseen annual productivity formulas on the frozen report-pair API."""
    from quant_research_signals.equity import fifty_names
    from quant_research_signals.model import require
    require(key in ('capacity_monetization', 'operating_scalability'), 'unknown annual productivity formula')
    f = values['features'].copy()
    sales, prior_sales = f.revenue.where(f.revenue.gt(0)), f.previous_revenue.where(f.previous_revenue.gt(0))
    if key == 'capacity_monetization':
        capacity = (f.fix_assets+f.cip).where(lambda v: v > 0)
        prior_capacity = (f.previous_fix_assets+f.previous_cip).where(lambda v: v > 0)
        value = sales/capacity-prior_sales/prior_capacity
    else:
        prior_assets = f.previous_total_assets.where(f.previous_total_assets.gt(0))
        value = (f.operate_profit-f.previous_operate_profit-
                 (sales-prior_sales)*f.previous_operate_profit/prior_sales)/prior_assets
    valid = f.annual_pair_contiguous.fillna(False) & (f.formation_date-f.end_date).dt.days.le(550)
    f[key] = value.where(valid).replace([np.inf, -np.inf], np.nan)
    return fifty_names(f, key=key, flexible_slots=False, financial=True, implementation={},
                       roles=(('candidate', 1), ('control', 0), ('reverse', -1)))


def relative_path(values, *, arm, model, policy_config_sha256, source_gate_sha256):
    """Relative path and relief rules using the frozen shared allocation lifecycle."""
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.trend import allocation_policy, weighted_target, live_risk_cap
    require(model in ('path_efficiency', 'relief_downside', 'relief_direction'), 'unknown relative-path formula')
    require(arm in ('trend', 'no_trend', 'cash', 'reverse', 'simple'), 'unknown relative-path arm')
    prices, returns, sigma = values['prices'], values['returns'], values['sigma']
    ret63 = prices/prices.shift(63)-1
    if model == 'path_efficiency':
        signal = returns.rolling(63, min_periods=63).sum()/returns.abs().rolling(63, min_periods=63).sum()
        signal = signal.sub(signal.median(axis=1), axis=0)
        denominator = sigma
    else:
        signal = returns.shift(21).rolling(63, min_periods=63).std()-returns.rolling(21, min_periods=21).std()
        denominator = (sigma if model == 'relief_direction' else
                       np.sqrt(returns.clip(upper=0).pow(2).rolling(63, min_periods=63).mean()*252))
    if model == 'relief_direction':
        require({'close', 'high', 'low', 'amount_cny'} <= set(values['quotes']), 'original parent price fields missing')
    records = []
    def target_rule(view, day, role, formula):
        history = returns.loc[:day, prices.columns].tail(63)
        if formula != 'relief_direction':
            require(len(history) == 63 and history.notna().all().all(), 'correlation window unavailable')
        valid = sigma.loc[day].gt(0) & ret63.loc[day].notna() & signal.loc[day].notna()
        if formula == 'relief_direction':
            chosen = valid & (signal.loc[day].lt(0) if role == 'reverse' else
                              signal.loc[day].gt(0) & (True if role == 'simple' else ret63.loc[day].gt(0)))
        elif formula == 'relief_downside':
            valid &= denominator.loc[day].gt(0)
            chosen = valid & signal.loc[day].gt(0) & (ret63.loc[day].lt(0) if role == 'reverse' else ret63.loc[day].gt(0))
        else:
            chosen = valid & (signal.loc[day].lt(0) if role == 'reverse' else signal.loc[day].gt(0))
        score = 1/denominator.loc[day]
        require(score.loc[chosen].notna().all() and score.loc[chosen].gt(0).all(), 'allocation score unavailable')
        weight = weighted_target(view, day, chosen, score.loc[chosen])
        if role == 'cash':
            weight *= 0
        elif role == 'no_trend':
            require(score.loc[valid].notna().all() and score.loc[valid].gt(0).all(), 'allocation score unavailable')
            neutral = weighted_target(view, day, valid, score.loc[valid])
            weight = (live_risk_cap((neutral*weight.sum()/neutral.sum()).clip(upper=.1875), view, day)
                      if neutral.sum() > 0 else neutral)
        records.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()),
                        'valid_assets': int(valid.sum()), 'signal': signal.loc[day].to_dict()})
        return valid, weight
    result = allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=target_rule, trace=True)
    receipt = result.receipts[arm].copy()
    receipt['signal_clock'] = 'T close to next raw open'
    receipt['optional_assets_reason'] = 'All seven macro ETF carriers are optional; the rule selects a conditional subset or a whole-pool regime.'
    if model == 'relief_direction':
        receipt['signal_clock'] = 'T close to next raw open; no Base warm-up'
        receipt['optional_assets_reason'] = 'Each rule conditionally selects among seven optional macro ETF carriers; no one instrument is required for the hypothesis.'
    declaration = {'version': 2, 'signal_start': str(values['sessions'][0].date()),
                   'required_instruments': [], 'participation': {}}
    return replace(result, receipts={arm: receipt}, implementation=declaration,
        details={arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(records)}})


def downside_sector_beta(values):
    from quant_research_signals.operators import panel_at_rows
    from quant_research_signals.sector import ranked_monthly_result
    close, sectors = values['close'], values['sectors']
    returns = close.pct_change(fill_method=None)
    score = pd.DataFrame(np.nan, index=close.index, columns=close.columns)
    for name in ('broker', 'insurer', 'other_financial', 'bank'):
        sector = returns.where(sectors.eq(name)).mean(axis=1)
        down = sector.where(sector.lt(0))
        covariance = returns.where(sectors.eq(name)).rolling(126, min_periods=40).cov(down)
        beta = -covariance.div(down.rolling(126, min_periods=40).var(), axis=0)
        score = score.where(~sectors.eq(name), beta)
    score = score.replace([np.inf, -np.inf], np.nan).shift(1)
    return ranked_monthly_result(values, key='downside_sector_beta', score=panel_at_rows(score, values['features']))


def asset_growth(values):
    from quant_research_signals.sector import ranked_monthly_result
    source, calendar = values['balance_sheet'].copy(), values['close'].index
    for name in ('ann_date', 'f_ann_date', 'end_date'):
        source[name] = pd.to_datetime(source[name], format='%Y%m%d', errors='coerce')
    source['visible_date'] = source[['ann_date', 'f_ann_date']].max(axis=1)
    source = source[source.end_date.dt.month.eq(12) & source.end_date.dt.day.eq(31) & source.visible_date.notna()].copy()
    source['available_at'] = source.visible_date.map(lambda day: calendar[calendar.searchsorted(day, side='right')]
        if calendar.searchsorted(day, side='right') < len(calendar) else pd.NaT)
    groups, scores = dict(tuple(source.groupby('ts_code'))), []
    for day, code in zip(values['features'].formation_date, values['features'].ts_code):
        group = groups.get(code)
        visible = (group[group.available_at.le(day)].sort_values(['end_date', 'visible_date'])
                   .drop_duplicates('end_date', keep='last')) if group is not None else pd.DataFrame()
        score = np.nan
        if len(visible) >= 2:
            latest, previous = visible.iloc[-1], visible.iloc[-2]
            current, prior = float(latest.total_assets), float(previous.total_assets)
            if (day-latest.end_date).days <= 550 and np.isfinite(current) and np.isfinite(prior) and current > 0 and prior > 0:
                score = current/prior-1
        scores.append(score)
    return ranked_monthly_result(values, key='asset_growth', score=scores)


def financial_pair_pool(frame):
    revenue = frame.revenue.combine_first(frame.total_revenue)
    previous = frame.prior57_income_detail_revenue.combine_first(frame.prior57_income_detail_total_revenue)
    assets = frame.prior_balance_total_assets.where(frame.prior_balance_total_assets.gt(0))
    valid = ((frame.formation_date-frame.end_date).dt.days.between(0, 550) & frame.available_at.le(frame.formation_date)
        & frame[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
        & frame.circ_mv.gt(0) & frame.adv20.gt(1e7) & frame.payout.gt(0)
        & ~frame.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')
        & assets.notna() & revenue.gt(1e6) & previous.gt(1e6)
        & frame.prior57_income_detail_visible.le(frame.formation_date)
        & frame.prior57_balance_detail_visible.le(frame.formation_date))
    return revenue-previous, assets, valid


def customer_obligation(values):
    from quant_research_signals.fire import factor_portfolio
    f = values['features'].copy()
    delta, assets, valid = financial_pair_pool(f)
    contract = f.contract_liab.notna() & f.prior57_balance_detail_contract_liab.notna()
    advance = f.adv_receipts.notna() & f.prior57_balance_detail_adv_receipts.notna()
    current = f.contract_liab.where(contract, f.adv_receipts.where(advance))
    prior = f.prior57_balance_detail_contract_liab.where(contract, f.prior57_balance_detail_adv_receipts.where(advance))
    pool = valid & (contract | advance) & prior.gt(0) & delta.gt(0)
    released = pool & current.lt(prior)
    f['release'] = ((prior-current)/prior).where(released)
    f['sales'] = (delta/assets).where(pool)
    f['narrow_sales'] = (delta/assets).where(released)
    f[['release', 'sales', 'narrow_sales']] = f[['release', 'sales', 'narrow_sales']].replace([np.inf, -np.inf], np.nan)
    return factor_portfolio(values, f, {'candidate': 'release', 'control': 'sales', 'parent': 'narrow_sales', 'reverse': 'release'})


def sales_after_capex(values):
    from quant_research_signals.fire import factor_portfolio
    f = values['features'].copy()
    delta, assets, valid = financial_pair_pool(f)
    capex = f.prior_cash_c_pay_acq_const_fiolta
    pool = (valid & f.prior_balance_fix_assets.gt(0) & f.fix_assets.notna() & f.prior_cash_visible.le(f.formation_date)
            & capex.ge(.01*assets) & f.fix_assets.gt(f.prior_balance_fix_assets) & delta.gt(0)
            & f.n_cashflow_act.notna() & f.prior_cash_n_cashflow_act.notna())
    f['capex_sales'] = (delta/capex).where(pool)
    f['sales'] = (delta/assets).where(pool)
    f['cash'] = ((f.n_cashflow_act-f.prior_cash_n_cashflow_act)/capex).where(pool)
    f[['capex_sales', 'sales', 'cash']] = f[['capex_sales', 'sales', 'cash']].replace([np.inf, -np.inf], np.nan)
    return factor_portfolio(values, f, {'candidate': 'capex_sales', 'control': 'sales', 'parent': 'cash', 'reverse': 'capex_sales'})


def retained_announced_cash(values):
    from quant_research_signals.aer import announced_cash
    from quant_research_signals.model import require
    active = values['active'].copy()
    active.formation_date = pd.to_datetime(active.formation_date)
    raw = values['schedules']['schedules']
    schedules = {row['schedule_id']: row for row in raw}
    require(len(raw) == len(schedules), 'duplicate schedule definition')
    calendar = pd.DatetimeIndex(sorted({pd.Timestamp(row['cal_date']) for row in values['calendar'] if row['is_open']}))
    return announced_cash({**values, 'active': active, 'schedules': schedules, 'calendar': calendar})


def annual_shareholder_policy(values, *, key):
    from quant_research_signals.equity import fifty_names
    from quant_research_signals.model import require
    require(key in ('shareholder_capture_change', 'lagged_research_payoff'), 'unknown shareholder formula')
    f = values['features'].copy()
    if key == 'shareholder_capture_change':
        value = (f.n_income_attr_p/f.n_income.where(f.n_income.gt(1e6))-
                 f.previous_n_income_attr_p/f.previous_n_income.where(f.previous_n_income.gt(1e6)))
    else:
        value = (f.operate_profit-f.previous_operate_profit)/f.previous_rd_exp.where(f.previous_rd_exp.gt(0))
    valid = f.annual_pair_contiguous.fillna(False) & (f.formation_date-f.end_date).dt.days.le(550)
    f[key] = value.where(valid).replace([np.inf, -np.inf], np.nan)
    return fifty_names(f, key=key, flexible_slots=False, financial=True, implementation={},
                       roles=(('candidate', 1), ('control', 0), ('reverse', -1)))


def cross_asset_gate(values, *, arm, model, policy_config_sha256, source_gate_sha256):
    from dataclasses import replace
    from quant_research_signals.model import require
    from quant_research_signals.trend import allocation_policy, weighted_target, live_risk_cap
    require(model in ('breadth_gate', 'low_correlation'), 'unknown cross-asset gate')
    require(arm in ('trend', 'cash', 'no_trend', 'reverse', 'simple'), 'unknown gate arm')
    prices, returns, sigma = values['prices'], values['returns'], values['sigma']
    ret63, records = prices/prices.shift(63)-1, []
    def target_rule(view, day, role, formula):
        history = returns.loc[:day, prices.columns].tail(63)
        require(len(history) == 63 and history.notna().all().all(), 'correlation window unavailable')
        valid = sigma.loc[day].gt(0) & ret63.loc[day].notna()
        signal = ret63.loc[day]
        if formula == 'breadth_gate':
            breadth = int(signal.gt(0).sum())
            chosen = valid & (True if role == 'simple' else breadth < 4 if role == 'reverse' else breadth >= 4)
        else:
            signal = history.corr().abs().where(~np.eye(len(prices.columns), dtype=bool)).mean(axis=1)
            chosen = valid & (signal.gt(signal.loc[valid].median()) if role == 'reverse' else
                              signal.lt(signal.loc[valid].median()))
        score = 1/sigma.loc[day]
        weight = weighted_target(view, day, chosen, score.loc[chosen])
        if role == 'cash':
            weight *= 0
        elif role == 'no_trend':
            neutral = weighted_target(view, day, valid, score.loc[valid])
            weight = live_risk_cap((neutral*weight.sum()/neutral.sum()).clip(upper=.1875), view, day) if neutral.sum() > 0 else neutral
        records.append({'date': day, 'target_gross': float(weight.sum()), 'selected_assets': int((weight > 0).sum()),
                        'valid_assets': int(valid.sum()), 'signal': signal.to_dict()})
        return valid, weight
    result = allocation_policy(values, arm=arm, model=model, policy_config_sha256=policy_config_sha256,
        source_gate_sha256=source_gate_sha256, target_rule=target_rule, trace=True)
    receipt = result.receipts[arm].copy()
    receipt['signal_clock'] = 'T close to next raw open'
    receipt['optional_assets_reason'] = 'All seven macro ETF carriers are optional; the rule selects a conditional subset or a whole-pool regime.'
    return replace(result, receipts={arm: receipt},
        implementation={'version': 2, 'signal_start': str(values['sessions'][0].date()), 'required_instruments': [], 'participation': {}},
        details={arm: {'decision_mode': 'declared_target_policy', 'formation_trace': pd.DataFrame(records)}})


def loan_composition_signal(visible):
    from quant_research_signals.model import require
    rows = visible.sort_values('month').tail(3)
    require(len(rows) == 3, 'three published credit months required')
    last = pd.Period(rows.month.iloc[-1], 'M')
    require(rows.month.tolist() == [str(p) for p in pd.period_range(last-2, last, freq='M')], 'nonadjacent credit months')
    fields = ['corporate_long', 'corporate_short', 'corporate_bills']
    require(np.isfinite(rows[fields].to_numpy(float)).all(), 'missing credit field')
    long, short, bills = rows[fields].sum().to_numpy(float)
    denominator = abs(long)+abs(short)+abs(bills)
    composition = float(np.clip((long-bills)/denominator, -1., 1.)) if denominator > 1e-12 else 0.
    return {'loan_composition': composition, 'equity_fraction': (1.+composition)/2.,
            'latest_observation_month': str(last), 'source_months': 3, 'latest_available_at': rows.available_at.max(),
            'long_flow_sum': float(long), 'short_flow_sum': float(short), 'bill_flow_sum': float(bills)}


def loan_composition(values):
    from quant_research_signals.aer import release_overlay
    from quant_research_signals.model import require
    require(not values['credit'].month.duplicated().any(), 'duplicate credit observation month')
    return release_overlay(values, source='credit', source_rule=loan_composition_signal,
        carriers=('510300.SH', '511260.SH'), control='fixed_mix', fraction='equity_fraction',
        order=['month'], count=3, age=None, periodic=True, common=True,
        minimum_releases=3, source_on_refresh=True)
