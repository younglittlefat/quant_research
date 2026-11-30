"""Cash-income recipes; account funding and withdrawals remain external."""
import numpy as np
import pandas as pd


def bank_selection_features(values):
    """Observed monthly bank features; no IO or synthetic pre-listing history.

    The frozen formation list excludes partial months. Daily field carry is
    backward-only and does not fill an IPO prefix. Dividend rows retain their
    source order at equal announcement dates, including missing-cash rows.
    """
    from quant_research_signals.model import require

    calendar = pd.DatetimeIndex(values['calendar'])
    forms = pd.DatetimeIndex(values['formation_dates'])
    require(calendar.is_unique and calendar.is_monotonic_increasing
            and forms.is_unique and forms.is_monotonic_increasing
            and forms.isin(calendar).all(), 'invalid bank selection calendar')
    daily, listed, dividends = (values[key].copy() for key in ('bank_daily', 'bank_listed', 'bank_dividends'))
    require(not daily.duplicated(['trade_date', 'ts_code']).any(), 'duplicate observed bank day')
    require(not listed.ts_code.duplicated().any(), 'duplicate bank listing')
    codes = sorted(listed.ts_code)
    listed = listed.set_index('ts_code').list_date
    require(listed.notna().all() and daily.trade_date.ge(daily.ts_code.map(listed)).all(),
            'bank prices precede or lack verified listing dates')
    panels = {key: daily.pivot(index='trade_date', columns='ts_code', values=key)
              .reindex(index=calendar, columns=codes).ffill()
              for key in ('close', 'pb', 'dv_ttm')}
    amount = daily.pivot(index='trade_date', columns='ts_code', values='amount').reindex(
        index=calendar, columns=codes).fillna(0.)
    amount20 = amount.rolling(20, min_periods=5).mean()
    lagged = panels['dv_ttm'].shift(60)
    dividends = dividends.sort_values(['ts_code', 'ann_date'], kind='stable')
    dividends = dividends.loc[dividends.ann_date.notna()]
    positions = calendar.searchsorted(pd.DatetimeIndex(dividends.ann_date), side='right')
    dividends = dividends.loc[positions < len(calendar)].copy()
    dividends['visible_date'] = calendar[positions[positions < len(calendar)]]
    rows = []
    for day in forms:
        frame = pd.DataFrame({key: panel.loc[day] for key, panel in panels.items()})
        frame['dv_ttm_lag60'] = lagged.loc[day]
        frame['amount_ma20'] = amount20.loc[day]
        frame = frame.loc[listed.le(day) & frame.close.gt(0)]
        frame['div_cash_4'], frame['div_stability_4'] = 0., 0.
        visible = dividends.loc[dividends.visible_date.le(day)]
        for code, group in visible.groupby('ts_code', sort=False):
            if code not in frame.index:
                continue
            tail = group.tail(4)
            cash = tail.cash_div_tax.fillna(tail.cash_div).fillna(0.)
            frame.loc[code, 'div_cash_4'] = float(cash.sum())
            frame.loc[code, 'div_stability_4'] = 1./(1.+float(cash.std(ddof=0)))
        frame['formation_date'] = day
        rows.append(frame.rename_axis('ts_code').reset_index())
    require(rows, 'no monthly bank features')
    return {**values, 'bank_features': pd.concat(rows, ignore_index=True)}


def _bank_z(values):
    values = values.replace([np.inf, -np.inf], np.nan)
    deviation = values.std(ddof=0)
    if not np.isfinite(deviation) or deviation == 0:
        return pd.Series(0., index=values.index)
    return ((values-values.mean())/deviation).fillna(0.)


def bank_dividend_momentum_score(frame):
    """BFI13B2's actual log-PB formula on a declared executable universe."""
    frame = frame.loc[frame.pb.gt(0) & frame[['dv_ttm', 'dv_ttm_lag60']].notna().all(axis=1)]
    return (_bank_z(frame.dv_ttm-frame.dv_ttm_lag60) + _bank_z(frame.dv_ttm)
            - .3*_bank_z(np.log(frame.pb)))


def bank_announced_dividend_score(frame):
    """BFI09D1's two clipped z scores, with its original missing-cash rule."""
    return (_bank_z(frame.div_cash_4/frame.close.clip(lower=.01)).clip(-3., 3.)
            + .5*_bank_z(frame.div_stability_4).clip(-3., 3.)).clip(-5., 5.)


def _momentum_bank_selection(frame, score):
    if score.empty or score.abs().sum() == 0:
        return []
    chosen = score.sort_values(ascending=False).head(8)
    positive = chosen.loc[chosen.gt(0)]
    return list((positive if len(positive) >= 5 else chosen).index)


def _announced_bank_selection(frame, score):
    ranked = frame.loc[score.index, ['amount_ma20']].assign(score=score)
    return list(ranked.sort_values(['score', 'amount_ma20'], ascending=False).head(10).index)


def _inside_bank_allocation(values, *, start, end, budget, score_function, selection_function):
    """Replace only part of the actual Base bank targets, never a return series."""
    from quant_research_signals.model import Calculation, require

    calendar = pd.DatetimeIndex(values['calendar'])
    first = calendar.get_loc(pd.Timestamp(start))
    require(first >= 2 and 0 < budget <= 1., 'bank allocation lacks an entry margin or valid budget')
    dates = calendar[(calendar >= calendar[first-2]) & (calendar < pd.Timestamp(end))]
    base = crop_daily_carry_frame(values['base_targets'], calendar, start=start, end=end)
    require(not base.duplicated(['formation_date', 'ts_code']).any(), 'duplicate bank allocation Base target')
    wide = base.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.)
    wide = wide.reindex(wide.index.union(dates)).sort_index().ffill().reindex(dates)
    require(np.isfinite(wide.to_numpy()).all() and wide.ge(0).all().all()
            and wide.sum(axis=1).le(1.+1e-12).all(), 'invalid bank allocation Base')
    banks = set(values['bank_listed'].ts_code)
    codes = sorted(set(wide.columns) | banks)
    wide = wide.reindex(columns=codes, fill_value=0.)
    base_banks = sorted(banks & set(wide.columns))
    bank_gross = wide[base_banks].sum(axis=1)
    selected = {role: [] for role in ('candidate', 'equal_bank', 'reverse')}
    feature = values['bank_features']
    for day, group in feature.groupby('formation_date', sort=True):
        frame = group.set_index('ts_code').sort_index()
        score = score_function(frame)
        candidate = selection_function(frame, score)
        choices = {'candidate': candidate, 'equal_bank': list(score.index) if candidate else [],
                   'reverse': selection_function(frame, -score) if candidate else []}
        for role, members in choices.items():
            row = pd.Series(0., index=codes, name=day)
            if members:
                row.loc[members] = 1./len(members)
            selected[role].append(row)
    targets, receipts, implementations = {}, {}, {}
    for role, rows in selected.items():
        require(rows, 'bank allocation has no frozen formations')
        monthly = pd.DataFrame(rows)
        holdings = monthly.reindex(monthly.index.union(dates)).sort_index().ffill().reindex(dates).fillna(0.)
        allocation = bank_gross.clip(upper=budget).where(holdings.sum(axis=1).gt(0), 0.)
        funded = wide.copy()
        scale = (1.-allocation/bank_gross.replace(0., np.nan)).fillna(1.)
        funded[base_banks] = funded[base_banks].mul(scale, axis=0)
        funded += holdings.mul(allocation, axis=0)
        require(np.allclose(funded[base_banks].sum(axis=1), bank_gross, atol=1e-12, rtol=0),
                'bank funding changed total bank exposure')
        targets[role] = funded.rename_axis(index='formation_date', columns='ts_code').stack().rename(
            'target_weight').reset_index()
        receipts[role] = pd.DataFrame({'formation_date': dates, 'target_gross': funded.sum(axis=1).to_numpy(),
            'bank_budget': bank_gross.to_numpy(), 'reallocated_budget': allocation.to_numpy(),
            'economic_policy': 'deployed_daily_carry'})
        # The two-session retained prefix serves T+2. Participation starts at
        # the adjacent pre-entry formation (or a later first allocation), not
        # at an earlier warm-start row which this empty account cannot execute.
        active = dates[allocation.gt(0).to_numpy() & (dates >= calendar[first-1])]
        implementations[role] = {'version': 2, 'signal_start': str((active[0] if len(active) else dates[-1]).date()),
            'required_instruments': [], 'participation': {}}
    return Calculation(targets, dates, receipts, {},
        {'policy': 'within_deployed_bank_budget', 'maximum_nav_budget': budget,
         'conditional_pool': sorted(banks), 'required_instruments_reason': 'No individual ranked bank is mandatory; inspect actual selection and fills.',
         'return_proxy_equivalence_claimed': False},
        {role: {'mode': 'deployed_daily_carry'} for role in selected}, implementations)


def dividend_momentum_banks(values, *, start, end):
    return _inside_bank_allocation(values, start=start, end=end, budget=.10,
        score_function=bank_dividend_momentum_score, selection_function=_momentum_bank_selection)


def announced_dividend_banks(values, *, start, end):
    return _inside_bank_allocation(values, start=start, end=end, budget=.20,
        score_function=bank_announced_dividend_score, selection_function=_announced_bank_selection)


def fixed_sleeve_allocation(values, *, start, end, allocations):
    """Look through a deployed target stream and add fixed, tradable sleeves.

    A blend of daily portfolio returns is not an executable target.  Here each
    role declares its Base fraction and actual fund weights; the ordinary FIRE
    book rebalances the resulting targets, including drift, lots and costs.
    Uninvested cash in the Base remains cash rather than being normalized away.
    """
    from quant_research_signals.model import Calculation, require

    base = crop_daily_carry_frame(values['base_targets'], values['calendar'], start=start, end=end)
    require({'formation_date', 'ts_code', 'target_weight'} <= set(base), 'incomplete FIRE Base targets')
    require(not base.duplicated(['formation_date', 'ts_code']).any(), 'duplicate FIRE Base target')
    require(len(base) > 0 and allocations, 'empty FIRE allocation inputs')
    weights = base.target_weight.to_numpy(dtype=float)
    require(np.isfinite(weights).all() and (weights >= 0).all(), 'invalid FIRE Base weight')
    gross = base.groupby('formation_date', sort=True).target_weight.sum()
    require(gross.le(1.).all(), 'leveraged FIRE Base targets')
    calendar = pd.DatetimeIndex(values['calendar'])
    first = calendar.get_loc(pd.Timestamp(start))
    require(first >= 2, 'fixed sleeves need the admitted T+1/T+2 entry margin')
    dates = calendar[(calendar >= calendar[first-2]) & (calendar < pd.Timestamp(end))]
    wide = base.pivot(index='formation_date', columns='ts_code', values='target_weight').fillna(0.)
    # These are daily allocation decisions using the latest observed Base,
    # not synthetic observations in the Base's source stream.
    wide = wide.reindex(wide.index.union(dates)).sort_index().ffill().reindex(dates)
    require(wide.notna().all().all(), 'fixed sleeves lack a known entry Base target')
    base = wide.rename_axis(index='formation_date', columns='ts_code').stack().rename('target_weight').reset_index()
    decisions = dates
    targets, receipts, implementations = {}, {}, {}
    for role, allocation in allocations.items():
        require(set(allocation) == {'base_weight', 'sleeves'}, 'unknown fixed-allocation fields')
        fraction, sleeves = allocation['base_weight'], allocation['sleeves']
        require(isinstance(sleeves, dict) and all(isinstance(code, str) and code for code in sleeves),
                'invalid fixed sleeve identifiers')
        amounts = np.asarray([fraction, *sleeves.values()], dtype=float)
        require(np.isfinite(amounts).all() and (amounts >= 0).all() and amounts.sum() <= 1.,
                'fixed allocation must be finite, long-only and fully funded')
        frame = base[['formation_date', 'ts_code', 'target_weight']].copy()
        frame.target_weight = frame.target_weight * fraction
        additions = pd.DataFrame([
            {'formation_date': day, 'ts_code': code, 'target_weight': weight}
            for day in dates for code, weight in sleeves.items() if weight > 0])
        if len(additions):
            frame = pd.concat([frame, additions], ignore_index=True)
        frame = frame.groupby(['formation_date', 'ts_code'], as_index=False, sort=True).target_weight.sum()
        receipt = frame.groupby('formation_date', as_index=False).agg(target_gross=('target_weight', 'sum'))
        receipt['economic_policy'] = 'deployed_daily_carry'
        targets[role], receipts[role] = frame, receipt
        required = [code for code, weight in sleeves.items() if weight > 0]
        implementations[role] = {'version': 2, 'signal_start': str(calendar[first-1].date()),
            'required_instruments': required, 'participation': {code: 'holding' for code in required}}
    return Calculation(targets, decisions, receipts, {},
        {'policy': 'look_through_base_plus_fixed_sleeves', 'allocations': allocations,
         'return_proxy_equivalence_claimed': False},
        {role: {'mode': 'deployed_daily_carry'} for role in allocations}, implementations)


def crop_coherent_frame(frame, calendar, *, start, end):
    """Retain the original FIRE stream's two-session entry margin and end cut."""
    from quant_research_signals.model import require
    calendar = pd.DatetimeIndex(calendar)
    require(calendar.is_unique and calendar.is_monotonic_increasing, 'invalid FIRE source calendar')
    require(calendar[0] <= pd.Timestamp(start) < pd.Timestamp(end) <= calendar[-1],
            'FIRE cohort exceeds the coherent source calendar')
    index = calendar.searchsorted(pd.Timestamp(start))
    first = calendar[max(0, index-2)]
    dates = pd.to_datetime(frame.formation_date)
    return frame[dates.ge(first) & dates.lt(end)].sort_values(
        'formation_date', kind='stable').reset_index(drop=True)


def crop_daily_carry_frame(frame, calendar, *, start, end):
    """Keep the last known target needed by T+1/T+2 at a cash-start boundary.

    The deployed loader can have gaps in its source calendar. Daily carry must
    retain the preceding known target even when it is older than two sessions.
    This does not synthesize observations or reset the original signal phase.
    """
    selected = crop_coherent_frame(frame, calendar, start=start, end=end)
    calendar = pd.DatetimeIndex(calendar)
    first = calendar[max(0, calendar.searchsorted(pd.Timestamp(start))-2)]
    dates = pd.to_datetime(frame.formation_date)
    earlier = dates[dates < first]
    if len(earlier) and not dates.eq(first).any():
        prior = frame.loc[dates.eq(earlier.max())]
        selected = pd.concat([prior, selected], ignore_index=True)
    return selected.sort_values('formation_date', kind='stable').reset_index(drop=True)


def coherent_stream(values, *, item, candidate_id, start, end):
    """Assemble admitted historical targets without recomputing their features.

    Catalog targets, receipts, gaps and the global formation phase retain the
    original period provider's source vintage. Each independent account uses
    that stream's first eligible formation, including its prior-session case.
    """
    from copy import deepcopy
    from quant_research_signals.model import Calculation, require
    catalog = values['catalog']
    row = catalog['items'][item]
    require(catalog.get('coherent_streams') is True and row['candidate_id'] == candidate_id,
            'FIRE coherent catalog identity differs')
    calendar = pd.DatetimeIndex(values['calendar'])
    index = calendar.searchsorted(pd.Timestamp(start))
    first = calendar[max(0, index-2)]
    prior = calendar[index-1] if index else None
    expected = pd.DatetimeIndex(catalog['global_formations'])
    expected = expected[(expected >= first) & (expected < end)]
    targets, receipts, details, declarations = {}, {}, {}, {}
    for role, direction in row['target_directions'].items():
        source = row['directions'][str(direction)]
        require(source.get('coherent_stream') is True and
                source['status'] == 'coherent_source_targets_prepared_pending_native_admission',
                'FIRE source lacks a complete coherent stream')
        gaps = [gap for gap in source['source_gaps'] if str(first.date()) <= gap['date'] < end]
        require(not gaps, 'missing original FIRE formation inputs')
        target = crop_coherent_frame(values['targets_'+role], calendar, start=start, end=end)
        receipt = crop_coherent_frame(values['receipt_'+role], calendar, start=start, end=end)
        dates = pd.DatetimeIndex(sorted(pd.to_datetime(target.formation_date).unique()))
        receipt_dates = pd.DatetimeIndex(sorted(pd.to_datetime(receipt.formation_date).unique()))
        require(len(dates) > 0 and dates.equals(expected) and receipt_dates.equals(expected),
                'FIRE full required formation schedule is incomplete')
        original = deepcopy(source.get('implementation')) or {
            'signal_start': str(pd.Timestamp((source.get('expected_dates') or catalog['global_formations'])[0]).date()),
            'required_instruments': ['511010.SH', '511260.SH']}
        eligible = dates[dates >= pd.Timestamp(original['signal_start'])]
        eligible = eligible[(eligible >= start) | (eligible == prior)]
        require(len(eligible) > 0, 'original FIRE mechanism has no active formation in cohort')
        declaration = deepcopy(original)
        declaration['signal_start'] = str(eligible[0].date())
        if eligible[0] < pd.Timestamp(start) and declaration.get('version', 1) == 1:
            declaration.update(version=2, participation={
                code: 'new_trade' for code in declaration['required_instruments']})
        targets[role], receipts[role], declarations[role] = target, receipt, declaration
        details[role] = {'mode': 'formation60', 'original_implementation': original,
            'source_version_targets_ref': source['targets_ref'],
            'source_version_receipt_ref': source['receipt_ref'],
            'original_target_ref': source['original_target_ref'], 'coherent_stream': True}
    return Calculation(targets, expected, receipts, {},
        {'source': 'admitted coherent target/receipt stream', 'item': item,
         'feature_recomputation': False}, details, declarations)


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
    return factor_portfolio(values, f, {'candidate': 'gross', 'control': 'sales', 'parent': 'profit', 'reverse': 'gross'})


def factor_portfolio(values, frame, factors, *, retention=False):
    """One formation/selection/50-35-15 policy for same-pool financial factors."""
    from quant_research_signals.model import Calculation
    from quant_research_signals.native import _financial_selection
    targets, receipts, states = {}, {}, {}
    for role, key in factors.items():
        result = _financial_selection({'features': frame}, key=key, start=values['start'], end=values['end'], stride=12,
            equity_weight=.075, require_payout=True, fixed_sleeves=(('511010.SH', .175), ('511260.SH', .075)),
            roles=(('selected', -1 if role == 'reverse' else 1),))
        target = result.targets['selected'].copy()
        if retention and role != 'parent':
            target, states[role] = retained_sleeves(frame, values['actions'], target, role=role)
        else:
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
    return Calculation(targets, decisions, receipts, implementation, {'factors': factors, 'formation_state': states},
                       {role: {'mode': 'formation60'} for role in targets})


def _ex_date_cash(actions, codes, day):
    """Economic share-clock contract, including its one-year validity window."""
    recent = day - pd.Timedelta(days=365)
    paid = actions.loc[actions.cash_per_share.gt(0) & actions.pay_date.ge(recent)
                       & actions.pay_date.lt(day) & actions.ts_code.isin(codes) & actions.ts_code.notna()]
    share = actions.loc[actions.share_ratio.ne(0) & actions.ex_date.lt(day)]
    bad_cash = paid.record_date.isna() | paid.ex_date.isna()
    bad_share = share.share_ratio.le(-1)
    excluded = set(paid.loc[bad_cash, 'ts_code']) | set(share.loc[bad_share, 'ts_code'])
    paid = paid.loc[~paid.ts_code.isin(excluded)]
    share = share.loc[share.ts_code.isin(paid.ts_code)]
    issued = {code: (group.ex_date.array, 1. + group.share_ratio)
              for code, group in share.groupby('ts_code', sort=False)}
    amounts = {}
    for code, record_date, pay_date, cash in paid[
            ['ts_code', 'record_date', 'pay_date', 'cash_per_share']].itertuples(index=False, name=None):
        divisor = 1.
        if code in issued:
            dates, factors = issued[code]
            divisor = float(factors[dates > record_date].prod())
            if not np.isfinite(divisor) or divisor <= 0:
                raise ValueError(f'invalid ex-date share divisor for {code} at {day}: {divisor}')
        amounts[code] = amounts.get(code, 0.) + float(cash) / divisor
    return amounts


def ex_date_paid_features(frame, actions, *, dates):
    """FIRE settled cash per formation share, using the economic ex-date contract."""
    result = frame.copy()
    for day in dates:
        group = result.loc[result.formation_date.eq(day)]
        amounts = _ex_date_cash(actions, group.ts_code, day)
        cash = group.ts_code.map(amounts).astype(float)
        valid = (group.formation_date-group.end_date).dt.days.between(0, 550) & group.available_at.le(day)
        income = (cash/group.close_price.where(group.close_price.gt(0))).where(valid)
        result.loc[group.index, 'paid_cash_1y'] = cash.to_numpy()
        result.loc[group.index, 'paid_yield_1y'] = income.to_numpy()
        result.loc[group.index, 'paid_price_common'] = income.where(group.momentum.notna()).to_numpy()
        result.loc[group.index, 'momentum_price_common'] = group.momentum.where(income.gt(0)).to_numpy()
    return result


def paid_yield(frame, actions, *, start, end):
    """Actual historical payments per current share, with separate share clock.

    Event order and scalar sums retain the original arithmetic. The three-year
    validity check is required even though these recipes use only one-year cash.
    """
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= start) & (days <= end)][::12]
    return paid_yield_at_dates(frame, actions, dates=days)


class PaidCashHistory:
    """Historical payments per formation share, shared by price panels on the same event input."""

    def __init__(self, actions):
        paid = actions.cash_per_share.gt(0) & actions.ts_code.notna()
        self._paid = actions.loc[paid, ['ts_code', 'record_date', 'pay_date', 'cash_per_share']].copy()
        issued = actions.loc[actions.share_ratio.ne(0) & actions.share_available_date.notna()]
        invalid = issued.share_ratio.isna() | issued.share_ratio.le(-1)
        self._invalid_from = issued.loc[invalid].groupby('ts_code').share_available_date.min()
        self._shares = {code: (group.share_available_date.to_numpy(copy=True), (1 + group.share_ratio).to_numpy())
                        for code, group in issued.loc[~invalid].groupby('ts_code', sort=False)}
        self._days = {}

    def _payments(self, day):
        if day not in self._days:
            paid = self._paid
            window = paid.loc[paid.pay_date.ge(day - pd.DateOffset(years=3)) & paid.pay_date.lt(day)]
            excluded = set(window.loc[window.record_date.isna(), 'ts_code'])
            excluded.update(self._invalid_from.index[self._invalid_from.lt(day)])
            payments = {}
            today = day.to_datetime64()
            for code, record, when, cash in window.itertuples(index=False, name=None):
                if code in excluded:
                    continue
                divisor = 1.
                if code in self._shares:
                    dates, factors = self._shares[code]
                    divisor = float(factors[(dates > record.to_datetime64()) & (dates < today)].prod())
                    if not np.isfinite(divisor) or divisor <= 0:
                        excluded.add(code)
                        payments.pop(code, None)
                        continue
                payments.setdefault(code, []).append((when, float(cash) / divisor))
            self._days[day] = payments
        return self._days[day]

    def profiles(self, frame, *, dates):
        """Return the three-year cash panel and per-stock twelve-month price-scaled profiles."""
        columns = ['paid_cash_3y', 'paid_cash_1y', 'paid_cash_prior_1y', 'paid_yield_3y', 'paid_yield_1y', 'paid_growth']
        out = pd.DataFrame(np.nan, index=frame.index, columns=columns)
        profiles = {}
        for day in pd.DatetimeIndex(dates):
            group = frame.loc[frame.formation_date.eq(day)]
            recent, earlier = day - pd.Timedelta(days=365), day - pd.Timedelta(days=730)
            payments = self._payments(day)
            unique_price = ~group.ts_code.duplicated(keep=False)
            rows = []
            for code, price, unique in zip(group.ts_code, group.close_price, unique_price):
                history = payments.get(code)
                if not history:
                    rows.append([np.nan] * len(columns))
                    continue
                total = sum(x for _, x in history)
                last = [(dt, x) for dt, x in history if dt >= recent]
                one = sum(x for _, x in last)
                previous = sum(x for dt, x in history if earlier <= dt < recent)
                good = np.isfinite(price) and price > 0
                if good and unique:
                    monthly = np.zeros(12)
                    for dt, cash in last:
                        monthly[dt.month - 1] += cash / float(price)
                    profiles[day, code] = monthly
                rows.append([total, one, previous, total / (3 * price) if good and one > 0 else np.nan,
                             one / price if good and one > 0 else np.nan,
                             np.log(one / previous) if one > 0 and previous > 0 else np.nan])
            if rows:
                out.loc[group.index, columns] = rows
        return out.replace([np.inf, -np.inf], np.nan), profiles


def paid_yield_at_dates(frame, actions, *, dates):
    """Calculate settled yield using the caller's frozen formation dates or prepared events."""
    history = actions if isinstance(actions, PaidCashHistory) else PaidCashHistory(actions)
    output = pd.Series(np.nan, index=frame.index)
    for day in pd.DatetimeIndex(dates):
        group = frame[frame.formation_date.eq(day)]
        recent = day - pd.Timedelta(days=365)
        amounts = {code: sum(value for when, value in values if when >= recent)
                   for code, values in history._payments(day).items()}
        cash = group.ts_code.map(amounts).to_numpy()
        price = group.close_price.to_numpy(dtype=float)
        output.loc[group.index] = np.where(np.isfinite(price) & (price > 0) & (cash > 0), cash/price, np.nan)
    return output.replace([np.inf, -np.inf], np.nan)


def earning_book(values):
    """ROE change and paid-yield control in the original industry-relative PB pool."""
    f = values['features'].copy()
    book = f.paid_yield_1y.gt(0) & f.pb.gt(0) & np.isfinite(f.pb)
    median = f.pb.where(book).groupby([f.formation_date, f.industry]).transform('median')
    valid = ((f.formation_date-f.end_date).dt.days.between(0, 550) & f.available_at.le(f.formation_date)
             & f[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
             & f.circ_mv.gt(0) & f.adv20.gt(1e7) & f.payout.gt(0))
    observed = book & valid & f.roe.notna() & f.prior57_indicator_roe.notna() & f.prior57_indicator_visible.le(f.formation_date)
    low = observed & f.pb.le(median)
    f['book_delta'] = (f.roe-f.prior57_indicator_roe).where(low)
    f['book_paid'] = f.paid_yield_1y.where(low)
    f['wide_delta'] = (f.roe-f.prior57_indicator_roe).where(observed)
    f[['book_delta', 'book_paid', 'wide_delta']] = f[['book_delta', 'book_paid', 'wide_delta']].replace([np.inf, -np.inf], np.nan)
    return factor_portfolio(values, f, {'candidate': 'book_delta', 'control': 'book_paid',
                                       'parent': 'wide_delta', 'reverse': 'book_delta'})


def margin_retention(values):
    """Paid challengers plus margin-supported prior income assignments."""
    return factor_portfolio(values, values['features'],
        {'candidate': 'paid_price_common', 'control': 'paid_price_common',
         'parent': 'momentum_price_common', 'reverse': 'paid_price_common'}, retention=True)


def retained_sleeves(frame, actions, template, *, role):
    """Local formation state; each call starts empty, never account holdings."""
    from quant_research_signals.model import require
    from quant_research_signals.operators import ranked_residual
    previous, rows, records = None, [], []
    for day, original in template.groupby('formation_date'):
        group = frame[frame.formation_date.eq(day)]
        state = {'date': str(day.date()), 'role': role}
        old = [] if previous is None else previous['income']
        if role != 'control':
            source = group.set_index('ts_code').reindex(old)
            revenue = source.revenue.combine_first(source.total_revenue)
            prior = source.prior57_income_detail_revenue.combine_first(source.prior57_income_detail_total_revenue)
            valid = (np.isfinite(revenue) & np.isfinite(prior) & revenue.gt(0) & prior.gt(0)
                     & source.prior57_income_detail_visible.le(day) & source.available_at.le(day)
                     & (day-source.end_date).dt.days.between(0, 550)
                     & np.isfinite(source.operate_profit) & np.isfinite(source.prior57_income_detail_operate_profit)
                     & source.operate_profit.gt(0) & (source.operate_profit/revenue).ge(source.prior57_income_detail_operate_profit/prior))
            kept = source.index[valid].tolist()
            state.update(old_count=len(old), supported_old_count=len(kept), removed_old_count=len(old)-len(kept))
            old = kept
        valid = (group.paid_price_common.notna() & group.momentum_price_common.notna()
                 & group[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
                 & group.circ_mv.gt(0) & group.adv20.gt(1e7) & group.payout.gt(0))
        pool = group[valid].copy()
        pool = pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
        require(len(pool) >= 40, 'insufficient paid income pool')
        pool['income_score'] = ranked_residual(pool, pool.paid_price_common)
        pool['price_score'] = ranked_residual(pool, pool.momentum_price_common)
        new = set() if previous is None else set(actions.loc[
            actions.pay_date.ge(previous['date']) & actions.pay_date.lt(day) & actions.cash_per_share.gt(0), 'ts_code'])
        admitted = set(pool.ts_code) & (set(old) | new)
        fallback = previous is not None and len(admitted) < 5
        state.update(new_paid_codes_in_pool=len(set(pool.ts_code) & new), old_codes_in_pool=len(set(pool.ts_code) & set(old)),
                     income_pool_before_fallback=len(pool) if previous is None else len(admitted), fallback_full_pool=fallback)
        income_pool = pool if previous is None or fallback else pool[pool.ts_code.isin(admitted)]
        selected, sleeves, industries, assignments = [], {}, {}, []
        for sleeve, universe in (('income', income_pool), ('price', pool)):
            sleeves[sleeve] = []
            for row in universe.sort_values([sleeve+'_score', 'ts_code'], ascending=[role == 'reverse', True]).itertuples():
                if row.ts_code in selected or industries.get(row.industry, 0) >= 2:
                    continue
                selected.append(row.ts_code)
                industries[row.industry] = industries.get(row.industry, 0)+1
                sleeves[sleeve].append(row.ts_code)
                assignments.append({'code': row.ts_code, 'sleeve': sleeve,
                                    'income_score': float(row.income_score), 'price_score': float(row.price_score)})
                if len(sleeves[sleeve]) == 5:
                    break
            require(len(sleeves[sleeve]) == 5, 'cannot fill two disjoint income/price sleeves')
        for code in selected:
            row = pool.loc[pool.ts_code.eq(code)].iloc[0]
            rows.append({'formation_date': day, 'ts_code': code, 'target_weight': .05,
                         'available_at': row.available_at, 'industry': row.industry, 'feature': row.paid_price_common,
                         'beta120': row.beta120, 'circ_mv': row.circ_mv, 'adv20': row.adv20})
        rows.extend(original[original.ts_code.isin(['511010.SH', '511260.SH'])].to_dict('records'))
        previous = {'date': day, 'income': sleeves['income']}
        state.update(**sleeves, overlap=[], new_paid_codes_since_prior=len(new), assignments=assignments, eligible_pool=len(pool))
        records.append(state)
    return pd.DataFrame(rows), records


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


def goodwill_balance(values, *, start, end):
    """Positive goodwill intensity and its direct same-pool financial controls.

    Frozen annual observations keep their own visibility clocks and explicit
    zero/missing distinctions. Formation receipts retain the paid-yield template
    used by the historical comparison, including its original denominator.
    """
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.native import _financial_selection
    from quant_research_signals.operators import capped_selection
    frame, events = values['features'], values['actions']
    require(frame.formation_date.between(start, end).any(),
            'FIRE goodwill source has no formation in the declared window')
    template = _financial_selection({'features': frame}, key='paid_price_common', start=start, end=end,
        stride=12, equity_weight=.075, require_payout=True,
        fixed_sleeves=(('511010.SH', .175), ('511260.SH', .075)), roles=(('selected', 1),))
    roles = ('candidate', 'control', 'parent', 'extra', 'reverse')
    pieces = {role: [] for role in roles}
    for day, original in template.targets['selected'].groupby('formation_date', sort=True):
        group = frame[frame.formation_date.eq(day)]
        valid = (group.paid_price_common.notna() & group.momentum_price_common.notna()
                 & group[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
                 & group.circ_mv.gt(0) & group.adv20.gt(1e7) & group.payout.gt(0)
                 & (group.formation_date-group.end_date).dt.days.between(0, 550) & group.available_at.le(day))
        pool = group[valid].copy()
        pool = pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
        require(len(pool) >= 40, 'insufficient FIRE common financial pool')
        unknown = events[events.share_ratio.ne(0) & events.ex_date.isna()
            & (events.record_date.lt(day) | events.pay_date.lt(day) | events.share_available_date.le(day))]
        split = events[events.share_ratio.ne(0) & events.ex_date.eq(day)]
        pool = pool[~pool.ts_code.isin(set(unknown.ts_code) | set(split.ts_code))
                    & pool.close_price.gt(0) & pool.close_price.mul(100).le(38000.)].copy()
        fields = ['balance78_goodwill', 'balance78_intan_assets', 'balance78_total_assets',
                  'cash76_n_cashflow_act', 'prior64_balance_total_assets']
        valid = (pool[fields].notna().all(axis=1) & pool.balance78_goodwill.gt(0)
            & pool.balance78_intan_assets.ge(0) & pool.balance78_total_assets.gt(0)
            & pool.prior64_balance_total_assets.gt(0)
            & ~pool.industry_name.fillna('').str.contains('银行|证券|保险|非银金融|多元金融|信托')
            & pool.balance78_comp_type.eq(1) & pool.cash76_comp_type.astype(str).eq('1')
            & pool.balance78_visible.lt(day) & pool.balance78_available.le(day)
            & pool.cash76_visible.lt(day) & pool.cash76_available.le(day)
            & pool.prior64_balance_visible.lt(day)
            & pool.prior64_balance_fiscal_end.eq(pool.end_date-pd.DateOffset(years=1))
            & pool.available_at.le(day) & (day-pool.end_date).dt.days.between(0, 550))
        pool = pool[valid].copy()
        scores = {'candidate': -pool.balance78_goodwill/pool.balance78_total_assets,
                  'control': -pool.balance78_intan_assets/pool.balance78_total_assets,
                  'parent': pool.cash76_n_cashflow_act/pool.prior64_balance_total_assets,
                  'extra': pool.paid_yield_1y}
        require(len(pool) >= 40 and int(pool.groupby('industry').size().clip(upper=2).sum()) >= 8,
                'insufficient FIRE goodwill source or industry capacity')
        require(np.isfinite(pd.DataFrame(scores).to_numpy(float)).all(), 'nonfinite FIRE goodwill score')
        for role in roles:
            scored = pool.assign(score=scores['candidate' if role == 'reverse' else role])
            scored = scored.sort_values(['score', 'ts_code'], ascending=[role == 'reverse', True])
            selected = capped_selection(scored.index, scored.industry, 8, 2)
            require(len(selected) == 8, 'cannot fill FIRE goodwill stock sleeves')
            stocks = scored.loc[selected, ['ts_code', 'available_at', 'industry', 'score',
                                          'beta120', 'circ_mv', 'adv20']].rename(columns={'score': 'feature'})
            stocks.insert(0, 'formation_date', day)
            stocks.insert(2, 'target_weight', .0625)
            stocks['available_at'] = scored.loc[selected,
                ['available_at', 'balance78_available', 'cash76_available']].max(axis=1)
            bonds = original[original.ts_code.isin(['511010.SH', '511260.SH'])].copy()
            bonds.loc[bonds.ts_code.eq('511010.SH'), 'target_weight'] = .25
            bonds.loc[bonds.ts_code.eq('511260.SH'), 'target_weight'] = .15
            pieces[role].append(pd.concat([stocks, bonds], ignore_index=True))
    targets = {role: pd.concat(parts).sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
               for role, parts in pieces.items()}
    receipt = template.receipts['selected']
    implementation = {'version': 2, 'signal_start': str(template.decisions[0].date()),
        'required_instruments': ['511010.SH', '511260.SH'],
        'participation': {'511010.SH': 'holding', '511260.SH': 'holding'}}
    return Calculation(targets, template.decisions, {role: receipt.copy() for role in roles}, implementation,
        {'feature': 'positive_goodwill_to_assets', 'controls': ['intangible_to_assets', 'cfo_to_prior_assets', 'paid_yield']},
        {role: {'mode': 'formation60'} for role in roles})
