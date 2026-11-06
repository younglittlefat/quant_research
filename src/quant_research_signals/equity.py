"""Annual-change and price/financial recipes, sharing one fifty-name selector."""
import numpy as np
import pandas as pd


def working_capital_release(values):
    """Annual change in operating funding on the original visible report pair."""
    from quant_research_signals.equity import fifty_names
    f = values['features'].copy()
    current_assets = f.total_assets.where(f.total_assets.gt(0))
    old_assets = f.previous_total_assets.where(f.previous_total_assets.gt(0))
    current_payables = f.acct_payable.combine_first(f.accounts_pay)
    old_payables = f.previous_acct_payable.combine_first(f.previous_accounts_pay)
    current_customer = f.contract_liab.combine_first(f.adv_receipts)
    old_customer = f.previous_contract_liab.combine_first(f.previous_adv_receipts)
    current = (f.accounts_receiv+f.inventories-current_payables-current_customer)/current_assets
    previous = (f.previous_accounts_receiv+f.previous_inventories-old_payables-old_customer)/old_assets
    legal = (f.formation_date-f.end_date).dt.days.le(550)
    f['working_capital_release'] = (-(current-previous)).where(f.annual_pair_contiguous.fillna(False) & legal)
    f['working_capital_release'] = f.working_capital_release.replace([np.inf, -np.inf], np.nan)
    return fifty_names(f, key='working_capital_release', flexible_slots=False, financial=True, implementation={},
                       roles=(('candidate', 1), ('control', 0), ('reverse', -1)))


def annual_changes(values, *, key):
    from quant_research_signals.equity import fifty_names
    f = values['features'].copy()
    current, previous = {}, {}
    for prefix, output in (('', current), ('previous_', previous)):
        a = f[prefix+'total_assets'].where(f[prefix+'total_assets'].gt(0))
        revenue = f[prefix+'revenue'].where(f[prefix+'revenue'].gt(0))
        output.update(cash_conversion_change=-(f[prefix+'n_income']-f[prefix+'n_cashflow_act'])/a,
            capex_coverage_change=f[prefix+'n_cashflow_act']/f[prefix+'c_pay_acq_const_fiolta'].where(f[prefix+'c_pay_acq_const_fiolta'].gt(0)),
            gross_margin_floor=(revenue-f[prefix+'oper_cost'])/revenue,
            intangible_release=-f[prefix+'intan_assets']/a)
    valid = f.annual_pair_contiguous.fillna(False) & current[key].notna() & previous[key].notna()
    value = np.minimum(current[key], previous[key]) if key == 'gross_margin_floor' else current[key]-previous[key]
    f[key] = value.where(valid).replace([np.inf, -np.inf], np.nan)
    f['parent_'+key] = current[key].where(f[key].notna())
    legal = (f.formation_date-f.end_date).dt.days.le(550)
    f[key], f['parent_'+key] = f[key].where(legal), f['parent_'+key].where(legal)
    return fifty_names(f, key=key, flexible_slots=False, financial=True, implementation={})


def price_statistics(close, previous, opening):
    valid = close.gt(0) & previous.gt(0) & opening.gt(0)
    logret = np.log(close/previous).where(valid).replace([np.inf, -np.inf], np.nan)
    overnight = np.log(opening/previous).where(valid).replace([np.inf, -np.inf], np.nan)
    intraday = np.log(close/opening).where(valid).replace([np.inf, -np.inf], np.nan)
    endpoint = np.expm1(logret.shift(20).rolling(100, min_periods=100).sum())
    persistence = np.sign(logret).shift(20).rolling(100, min_periods=100).mean().abs()
    return {'persistent_momentum': endpoint*persistence, 'parent_persistent_momentum': endpoint,
            'overnight_absorption': -overnight.rolling(20, min_periods=20).sum(),
            'parent_overnight_absorption': -overnight.rolling(20, min_periods=20).sum(),
            'intraday20': intraday.rolling(20, min_periods=20).sum()}


def annual_and_price(values, *, key):
    from quant_research_signals.equity import fifty_names, price_statistics
    from quant_research_signals.operators import panel_at_rows
    f = values['features'].copy()
    legal = (f.formation_date-f.end_date).dt.days.between(0, 550) & f.available_at.notna() & f.available_at.le(f.formation_date)
    for col in ('total_assets', 'intan_assets', 'accounts_receiv', 'customer', 'revenue', 'n_income', 'n_cashflow_act', 'c_pay_acq_const_fiolta'):
        f[col] = pd.to_numeric(f[col], errors='coerce').where(legal).replace([np.inf, -np.inf], np.nan)
    assets = f.total_assets.where(f.total_assets.gt(0))
    mv = f.circ_mv.where(f.circ_mv.gt(0))*10000
    f['net_cash_yield'] = (f.n_cashflow_act-f.c_pay_acq_const_fiolta.where(f.c_pay_acq_const_fiolta.ge(0)))/mv
    f['parent_net_cash_yield'] = (f.n_cashflow_act/mv).where(f.net_cash_yield.notna())
    f['solvent_tangible'] = (-f.intan_assets.where(f.intan_assets.ge(0))/assets).where(f.n_income.notna() & f.n_cashflow_act.notna())
    f['parent_solvent_tangible'] = f.solvent_tangible
    financial = key in ('net_cash_yield', 'solvent_tangible')
    if not financial:
        for name, frame in price_statistics(values['close'], values['pre_close'], values['open']).items():
            f[name] = panel_at_rows(frame, f)
    f.replace([np.inf, -np.inf], np.nan, inplace=True)
    return fifty_names(f, key=key, flexible_slots=True, financial=financial,
        implementation={'version': 2, 'signal_start': str(f.formation_date.min().date()),
                        'required_instruments': [], 'participation': {}})


def fifty_names(frame, *, key, flexible_slots, financial, implementation,
                roles=(('candidate', 1), ('control', 0), ('reverse', -1), ('parent', 2))):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import ranked_residual, capped_selection
    from quant_research_signals.native import _matched_control
    rows, receipts = {r: [] for r, _ in roles}, {r: [] for r, _ in roles}
    for day, group in frame.groupby('formation_date', sort=True):
        cache = {}
        for role, direction in roles:
            branch = 'parent' if direction == 2 else 'tested'
            score_key = 'parent_'+key if direction == 2 else key
            if branch not in cache:
                fields = [key, 'circ_mv', 'adv20', 'beta120', 'vol120']+(['parent_'+key] if flexible_slots else [])
                valid = group[fields].notna().all(axis=1) & group.circ_mv.gt(0) & group.adv20.gt(1e7)
                if flexible_slots:
                    valid &= group.industry.notna()
                    if direction != 2 and key == 'solvent_tangible':
                        valid &= group.n_income.gt(0) & group.n_cashflow_act.gt(0)
                    if direction != 2 and key == 'overnight_absorption':
                        valid &= group.intraday20.gt(0)
                pool = group[valid].copy()
                pool = pool[pool.groupby('industry').ts_code.transform('size').ge(2 if flexible_slots else 14)].copy()
                require(len(pool) >= 100, 'insufficient financial source cohort')
                caps = (pool.groupby('industry').size()//2).clip(upper=7).to_dict() if flexible_slots else 7
                pool['score'] = ranked_residual(pool, pool[score_key])
                cache[branch] = pool, caps
            pool, caps = cache[branch]
            sign = -1 if direction == -1 else 1
            order = pool.assign(selection=sign*pool.score).sort_values(['selection', 'ts_code'], ascending=[False, True])
            selected = capped_selection(order.index, order.industry, 50, caps)
            require(len(selected) == 50, 'cannot fill fifty industry-capped slots')
            chosen = list(pool.loc[selected].itertuples())
            if direction == 0:
                chosen = _matched_control(pool, chosen)
            rows[role].extend({'formation_date': day, 'ts_code': r.ts_code, 'target_weight': .02,
                'available_at': r.available_at if financial else day, 'industry': r.industry,
                'feature': getattr(r, score_key), 'beta120': r.beta120, 'circ_mv': r.circ_mv, 'adv20': r.adv20} for r in chosen)
            receipts[role].append({'formation_date': day, 'source_qualified': len(pool), 'selected': 50,
                                  'source_ann_max': pool.source_ann_date.max() if financial else day, 'target_gross': 1.})
    return Calculation({r: pd.DataFrame(v) for r, v in rows.items()}, pd.DatetimeIndex([r['formation_date'] for r in receipts['candidate']]),
                       {r: pd.DataFrame(v) for r, v in receipts.items()}, implementation, {'feature': key})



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
