"""Two source-specific mechanisms composed with the same Base risk operators.

Source qualification stays explicit; neither source implies original-vintage PIT.
"""
import json
from decimal import Decimal
import numpy as np
import pandas as pd


def tracking_cost(values, *, capital):
    """Joint covariance/diagonal tracking-cost policies on the admitted Base."""
    from quant_research_signals.model import Calculation
    from quant_research_signals.operators import common_risk_cap, covariance_sigma, risk_windows
    base, returns = values['base'], values['returns']
    roles = ('information', 'no_correlation')
    outputs = {role: base.copy()*0. for role in roles}
    previous, records = {role: None for role in roles}, []
    def fee(before, after):
        notionals = np.abs(after-before)*capital
        active = notionals > 1e-9
        return float((np.maximum(5., .0003*notionals[active])+.0002*notionals[active]).sum()/capital)
    # The second aligned view is unused; A197 has no observation-mask gate.
    for day, sample, _ in risk_windows(base, returns, returns):
        target = base.loc[day].to_numpy(float)
        row = {'formation_date': day, 'risk_rows': len(sample), 'gross': float(target.sum())}
        if len(sample) != 63 or not np.isfinite(sample.to_numpy()).all():
            for role in roles:
                outputs[role].loc[day] = target
                previous[role] = target.copy()
            row['warmup_base_fallback'] = True
            records.append(row)
            continue
        covariance = sample.cov().to_numpy()
        base_sigma = covariance_sigma(target, covariance)
        raw = {}
        for role in roles:
            old = previous[role]
            if old is None:
                old = target.copy()
            old_sigma = covariance_sigma(old, covariance)
            retained = old*(min(1., base_sigma/old_sigma) if old_sigma > 1e-14 else 1.)
            difference = retained-target
            metric = covariance if role == 'information' else np.diag(np.diag(covariance))
            tracking_loss = np.sqrt(2/np.pi)*np.sqrt(max(0., difference@metric@difference))
            follow_cost, retain_cost = fee(old, target), fee(old, retained)
            keep = tracking_loss+retain_cost < follow_cost-1e-14
            raw[role] = retained if keep else target.copy()
            row.update({role+'_retained': bool(keep), role+'_estimated_tracking_loss': float(tracking_loss),
                        role+'_follow_cost': follow_cost, role+'_retain_cost': retain_cost})
        accepted, facts = common_risk_cap(raw, target, covariance, zero_vol_scale=1., gross_limit=1.)
        row['warmup_base_fallback'] = False
        row.update(facts)
        for role in roles:
            outputs[role].loc[day] = accepted[role]
            previous[role] = accepted[role]
        records.append(row)
    receipt = pd.DataFrame(records)
    declaration = {'version': 2, 'signal_start': str(base.index[0].date()),
                   'required_instruments': [], 'participation': {}}
    return Calculation(outputs, base.index, {role: receipt.copy() for role in roles}, {},
                       {'scope': 'one-day covariance and diagonal tracking costs'}, {},
                       {'information': declaration})


def day_night_scores(risk, values, day):
    from quant_research_signals.model import require
    intraday = values['day_returns'].loc[:day].tail(63)
    overnight = values['night_returns'].loc[:day].tail(63)
    require(len(intraday) == len(overnight) == 63, 'component lookback differs from risk sample')
    volatility = risk.std()
    day_mean, night_mean = intraday.mean(), overnight.mean()
    eligible = intraday.notna().all() & overnight.notna().all() & volatility.gt(1e-14)
    scores = {'information': pd.concat([day_mean, night_mean], axis=1).min(axis=1)/volatility,
              'total_trend': (day_mean+night_mean)/(2*volatility)}
    return {role: score.where(eligible) for role, score in scores.items()}, eligible


def return_sign_scores(risk, values, day):
    from quant_research_signals.model import require
    observed = values['observed'].loc[:day].tail(63)
    require(observed.index.equals(risk.index) and not observed.isna().any().any(), 'observation mask differs from risk sample')
    volatility = risk.std()
    eligible = observed.all() & np.isfinite(risk).all() & volatility.gt(1e-14)
    magnitude = (np.log1p(risk).sum()/volatility).where(eligible)
    continuity = ((risk.gt(0).sum()-risk.lt(0).sum())/len(risk)).clip(lower=0)
    return {'information': magnitude*continuity, 'magnitude': magnitude}, eligible


def whole_base_rotation(values, *, score_rule, roles, report_score=False):
    """Periodic selection with daily eligibility and all-role common Base cap."""
    from quant_research_signals.operators import risk_windows, common_risk_cap, shared_daily_result
    base = values['base']
    outputs = {role: base.copy()*0. for role in roles}
    selected, have_selected, records = dict.fromkeys(roles), False, []
    for ordinal, (day, risk, _) in enumerate(risk_windows(base, values['returns'], values['returns'])):
        b = base.loc[day].to_numpy(float)
        row = {'formation_date': day, 'rebalance': False, 'warmup_base_fallback': False}
        if len(risk) != 63 or not np.isfinite(risk.to_numpy()).all():
            for role in roles:
                outputs[role].loc[day] = b
            have_selected = False
            row['warmup_base_fallback'] = True
            records.append(row)
            continue
        scores, eligible = score_rule(risk, values, day)
        if not have_selected or ordinal % 20 == 0:
            for role in roles:
                ranked = scores[role].reindex(sorted(base.columns)).dropna()
                selected[role] = str(ranked.idxmax()) if len(ranked) and ranked.max() > 0 else None
            have_selected, row['rebalance'] = True, True
        raw = {}
        for role in roles:
            code = selected[role]
            if code is not None and not eligible[code]:
                selected[role] = code = None
            weights = np.zeros(len(base.columns))
            if code is not None:
                weights[base.columns.get_loc(code)] = b.sum()
            raw[role] = weights
            row[role+'_selected'] = code
            row[role+('_selected_current_score' if report_score else '_eligible')] = (
                float(scores[role][code]) if code is not None else None) if report_score else bool(code is not None and eligible[code])
        accepted, facts = common_risk_cap(raw, b, risk.cov().to_numpy())
        row.update(facts)
        for role in roles:
            outputs[role].loc[day] = accepted[role]
        row['eligible_carriers'] = int(eligible.sum())
        records.append(row)
    return shared_daily_result(outputs, records, values, 'whole Base periodic selection')


def day_night_concordance(values):
    return whole_base_rotation(values, score_rule=day_night_scores, roles=('information', 'total_trend'))


def return_sign_continuity(values):
    return whole_base_rotation(values, score_rule=return_sign_scores, roles=('information', 'magnitude'), report_score=True)


def release_overlay(values, *, source, source_rule, carriers, control, fraction,
                    order, count, age, periodic=False, common=False, transfer=False,
                    minimum_releases=1, source_on_refresh=False):
    """Visible-release selection and daily Base overlays shared by quantity policies.

    Source rules own adjacency, units, signs and original receipt fields. This
    loop owns only the common risk eligibility, refresh clock and accumulation.
    """
    from quant_research_signals.model import require
    from quant_research_signals.operators import (risk_windows, complete_risk_window,
        base_overlay, common_risk_cap, shared_daily_result)
    base, releases = values['base'], values[source].copy()
    releases['available_at'] = pd.to_datetime(releases.available_at)
    require(set(carriers) <= set(base.columns), 'predefined source carrier absent')
    require(1 <= minimum_releases <= count and (age is None or age >= 0), 'invalid release window')
    roles = ('information', control)
    outputs, records, selected, previous = {r: base.copy()*0. for r in roles}, [], None, None
    visible, visible_count = None, -1
    for ordinal, (date, risk, seen) in enumerate(risk_windows(base, values['returns'], values['observed'])):
        b, cutoff = base.loc[date].to_numpy(float), date+pd.Timedelta(hours=23, minutes=59)
        admitted = releases.available_at.le(cutoff)
        # A fixed release table has the same visible rows until another release
        # arrives. Sort the filtered rows exactly as before, including ties;
        # sorting the full table first could change historical quicksort order.
        admitted_count = int(admitted.sum())
        if admitted_count != visible_count:
            visible = releases.loc[admitted].sort_values(order).tail(count)
            visible_count = admitted_count
        expiry = None if age is None else cutoff-pd.Timedelta(days=age)
        ready = (complete_risk_window(risk, seen, carriers) and len(visible) >= minimum_releases
                 and (expiry is None or visible.available_at.max() >= expiry))
        refresh = (not periodic or selected is None or ordinal % 20 == 0 or
                   (expiry is not None and selected['latest_available_at'] < expiry))
        facts = (source_rule(visible) if not source_on_refresh or refresh else selected) if ready else None
        row = {'formation_date': date, 'rebalance' if periodic else 'source_changed': False,
               'warmup_base_fallback': False}
        ready = ready and facts is not None
        if not ready:
            targets, selected, previous = {r: b for r in roles}, None, None
            row['warmup_base_fallback'] = True
        else:
            if periodic:
                if refresh:
                    selected = facts
                    row['rebalance'] = True
            else:
                selected = facts
            row.update(selected)
            if not periodic:
                row['source_changed'] = previous != selected['source_sha256']
                previous = selected['source_sha256']
                row['source_age_days'] = (cutoff-selected['source_available_at']).total_seconds()/86400
            allocations = {r: [(carriers[0], p), (carriers[1], 1.-p)] for r, p in
                           [('information', selected[fraction]), (control, .5)]}
            if common:
                raw = {}
                for role, allocation in allocations.items():
                    if transfer:
                        w = b.copy()
                        move = .5*b[base.columns.get_loc(carriers[1])]*allocation[0][1]
                        w[base.columns.get_loc(carriers[1])] -= move
                        w[base.columns.get_loc(carriers[0])] += move
                    else:
                        w = .8*b
                        for code, weight in allocation:
                            w[base.columns.get_loc(code)] += .2*b.sum()*weight
                    raw[role] = w
                targets, risk_facts = common_risk_cap(raw, b, risk.cov().to_numpy())
            else:
                targets, risk_facts = base_overlay(b, base.columns, risk.cov().to_numpy(), allocations)
            row.update(risk_facts)
        for role in roles:
            outputs[role].loc[date] = targets[role]
        records.append(row)
    return shared_daily_result(outputs, records, values, 'retained visible releases; original source qualification unchanged')


def fiscal_signal(visible):
    from quant_research_signals.model import require
    if visible.empty:
        return None
    row = visible.iloc[-1]
    value = float(row.fiscal_deposit)
    require(np.isfinite(value), 'missing fiscal deposit field')
    return {'fiscal_deposit_change': value, 'short_fraction': 1. if value > 0 else 0. if value < 0 else .5,
            'latest_observation_month': row.month, 'latest_available_at': row.available_at}


def fiscal_maturity(values):
    from quant_research_signals.aer import release_overlay, fiscal_signal
    from quant_research_signals.model import require
    require(not values['deposit_source'].month.duplicated().any(), 'duplicate fiscal month')
    return release_overlay(values, source='deposit_source', source_rule=fiscal_signal, carriers=('511010.SH', '511260.SH'),
        control='fixed_duration', fraction='short_fraction', order=['available_at', 'month'], count=1, age=62,
        periodic=True, common=True, transfer=True)


def fx_signal(visible):
    if len(visible) != 3:
        return None
    last = pd.Period(visible.month.iloc[-1], 'M')
    values = visible[['loan_change', 'deposit_change']].to_numpy(float)
    if visible.month.tolist() != [str(p) for p in pd.period_range(last-2, last, freq='M')] or not np.isfinite(values).all():
        return None
    loan, deposit = values.sum(axis=0)
    net = float(loan-deposit)
    return {'loan_flow_sum': float(loan), 'deposit_flow_sum': float(deposit), 'net_fx_borrowing_change': net,
        'us_fraction': .5 if abs(net) <= 1e-12 else 1. if net < 0 else 0., 'source_months': 3,
        'latest_observation_month': str(last), 'latest_available_at': visible.available_at.max()}


def fx_quantity(values):
    from quant_research_signals.aer import release_overlay, fx_signal
    from quant_research_signals.model import require
    require(not values['fx_quantity'].month.duplicated().any(), 'duplicate FX month')
    return release_overlay(values, source='fx_quantity', source_rule=fx_signal, carriers=('513500.SH', '510300.SH'),
        control='fixed_geography', fraction='us_fraction', order=['month'], count=3, age=62, periodic=True, common=True)


def drought_signal(visible):
    if len(visible) != 2:
        return None
    prior, current = visible.iloc[0], visible.iloc[1]
    field = 'conus_cumulative_d1'
    if (pd.Timestamp(current.map_date)-pd.Timestamp(prior.map_date) != pd.Timedelta(days=7)
            or not np.isfinite(visible[field].to_numpy(float)).all() or not visible[field].between(0, 100).all()):
        return None
    change = float(current[field]-prior[field])
    return {'soymeal_fraction': 1. if change > 0 else 0., 'drought_change_pp': change,
        'drought_current_pct': float(current[field]), 'drought_prior_pct': float(prior[field]),
        'source_available_at': current.available_at, 'source_release_date': current.release_date,
        'source_map_date': current.map_date, 'source_sha256': current.source_sha256,
        'prior_available_at': prior.available_at, 'prior_release_date': prior.release_date,
        'prior_map_date': prior.map_date, 'prior_source_sha256': prior.source_sha256}


def drought(values):
    from quant_research_signals.aer import release_overlay, drought_signal
    from quant_research_signals.model import require
    source = values['drought_release'].copy()
    for field in ('available_at', 'map_date'):
        source[field] = pd.to_datetime(source[field])
        require(source[field].is_unique and source[field].is_monotonic_increasing, 'unordered drought clock')
    return release_overlay({**values, 'drought_release': source}, source='drought_release', source_rule=drought_signal,
        carriers=('159985.SZ', '511260.SH'), control='fixed_soymeal', fraction='soymeal_fraction',
        order=['available_at'], count=2, age=21)


def energy_signal(visible):
    if visible.empty or not np.isfinite(visible.crude_commercial_stock_change.to_numpy(float)).all():
        return None
    row = visible.iloc[-1]
    change = float(row.crude_commercial_stock_change)
    return {'energy_fraction': float(change < 0), 'commercial_flow_kbd': change,
        'source_available_at': row.available_at, 'source_release_date': row.release_date,
        'source_data_week': row.data_week, 'source_sha256': row.source_sha256, 'source_schema': row.schema}


def energy_balance(values):
    from quant_research_signals.aer import release_overlay, energy_signal
    from quant_research_signals.model import require
    releases = values['petroleum_release']
    require(releases.data_week.is_unique, 'duplicate energy data week')
    require(releases.available_at.notna().all() and releases.available_at.is_monotonic_increasing, 'unordered energy clock')
    return release_overlay(values, source='petroleum_release', source_rule=energy_signal, carriers=('159930.SZ', '511260.SH'),
        control='fixed_energy', fraction='energy_fraction', order=['available_at', 'data_week'], count=1, age=21)


def treasury_auction(values):
    from quant_research_signals.model import require
    from quant_research_signals.operators import risk_windows, covariance_sigma, shared_daily_result
    base, queries = values['base'], pd.DataFrame(values['auction_queries'])
    queries.formation_date = pd.to_datetime(queries.formation_date)
    queries = queries.set_index('formation_date')
    bond = '511260.SH'
    require(bond in base.columns and queries.index.is_unique and base.index.isin(queries.index).all(), 'auction source/carrier incomplete')
    roles = ('information', 'fixed_weekday')
    output, records, position = {r: base.copy()*0. for r in roles}, [], base.columns.get_loc(bond)
    for date, risk, seen in risk_windows(base, values['returns'], values['observed']):
        b, q = base.loc[date].to_numpy(float), queries.loc[date]
        row = {'formation_date': date, 'source_known': bool(q['known']), 'source_reason': q['reason'],
               'announced_auction_date': q['event_date'], 'warmup_base_fallback': False,
               'information_reduction': False, 'fixed_weekday_reduction': False}
        ready = (bool(q['known']) and len(risk) == 63 and np.isfinite(risk.to_numpy()).all()
                 and seen.index.equals(risk.index) and not seen[bond].isna().any() and bool(seen[bond].all()))
        if not ready:
            for role in roles:
                output[role].loc[date] = b
            row['warmup_base_fallback'] = True
        else:
            require(isinstance(q['event_ids'], list) and pd.Timestamp(q['event_date']) > date, 'invalid announced auction')
            flags = {'information': bool(q['event_ids']), 'fixed_weekday': pd.Timestamp(q['event_date']).weekday() in [2, 4]}
            row['announced_event_count'], row['base_bond_weight'] = len(q['event_ids']), b[position]
            covariance = risk.cov().to_numpy()
            base_sigma = covariance_sigma(b, covariance)
            row['base_exante_vol'] = base_sigma*np.sqrt(252)
            for role in roles:
                raw = b.copy()
                if flags[role]:
                    raw[position] *= .5
                vol = covariance_sigma(raw, covariance)
                scale = min(1., base_sigma/vol) if vol > 1e-14 else 1.
                weights = raw*scale
                require(weights.min() >= -1e-12 and weights.sum() <= b.sum()+1e-10, 'auction gross failure')
                require(covariance_sigma(weights, covariance) <= base_sigma+1e-12, 'auction risk exceeds Base')
                output[role].loc[date] = weights
                row.update({role+'_reduction': flags[role], role+'_risk_scale': scale,
                            role+'_exante_vol': covariance_sigma(weights, covariance)*np.sqrt(252), role+'_bond_weight': weights[position]})
        records.append(row)
    return shared_daily_result(output, records, values, 'visible announced coupon auction schedule')


def billings_signal(records, cutoff):
    visible = [r for r in records if pd.Timestamp(r['available_at']) <= cutoff]
    if not visible:
        return None
    current = max(visible, key=lambda r: r['period'])
    previous_period = str(pd.Period(current['period'], freq='M')-1)
    prior = next((r for r in visible if r['period'] == previous_period), None)
    if prior is None:
        return None
    a, b = Decimal(current['values']['worldwide']), Decimal(prior['values']['worldwide'])
    if not a.is_finite() or not b.is_finite() or a <= 0 or b <= 0:
        return None
    change = a-b
    return {'semiconductor_fraction': float(change > 0), 'reported_level_change_billions': float(change),
            'current_level_billions': float(a), 'prior_level_billions': float(b),
            'source_period': current['period'], 'prior_period': prior['period'],
            'source_sha256': current['source_sha256'], 'prior_sha256': prior['source_sha256'],
            'source_available_at': pd.Timestamp(current['available_at']),
            'prior_available_at': pd.Timestamp(prior['available_at'])}


def semiconductor_billings(values):
    from quant_research_signals.model import require
    from quant_research_signals.operators import risk_windows, base_overlay, complete_risk_window, shared_daily_result
    base, source = values['base'], values['records']
    equity, bond = '512480.SH', '511260.SH'
    require({equity, bond} <= set(base.columns), 'predefined billings carrier absent')
    require(len({r['period'] for r in source}) == len(source), 'duplicate billings month')
    require(all(pd.Timestamp(r['available_at']).tzinfo is not None for r in source), 'billings requires aware clocks')
    roles = ('information', 'fixed_semiconductor')
    outputs, records, previous = {r: base.copy()*0. for r in roles}, [], None
    for date, risk, seen in risk_windows(base, values['returns'], values['observed']):
        b = base.loc[date].to_numpy(float)
        cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize('Asia/Shanghai').tz_convert('UTC')
        selected = billings_signal(source, cutoff)
        ready = complete_risk_window(risk, seen, (equity, bond))
        row = {'formation_date': date, 'cutoff': cutoff, 'source_pair_available': selected is not None,
               'risk_ready': ready, 'source_changed': False, 'warmup_base_fallback': selected is None or not ready}
        if selected is not None:
            row.update(selected)
        if row['warmup_base_fallback']:
            targets, previous = {r: b for r in roles}, None
        else:
            pair = (selected['source_sha256'], selected['prior_sha256'])
            row['source_changed'] = previous != pair
            previous = pair
            row['source_age_days'] = (cutoff-selected['source_available_at']).total_seconds()/86400
            allocations = {r: [(equity, p), (bond, 1.-p)] for r, p in
                           [('information', selected['semiconductor_fraction']), ('fixed_semiconductor', .5)]}
            targets, facts = base_overlay(b, base.columns, risk.cov().to_numpy(), allocations)
            row.update(facts)
        for role in roles:
            outputs[role].loc[date] = targets[role]
        records.append(row)
    return shared_daily_result(outputs, records, values, 'retained worldwide nominal billings sequence')


def delivery_signal(vintage):
    from quant_research_signals.model import require
    frame = vintage.sort_values('observation_month')
    require(len(frame) == 13 and frame.observation_month.nunique() == 13, 'delivery needs 13 distinct vintage rows')
    period = pd.Period(frame.release_month.iloc[0], 'M')
    require(frame.observation_month.tolist() == [str(x) for x in pd.period_range(period-12, period, freq='M')],
            'delivery vintage month sequence mismatch')
    require(frame.release_month.nunique() == 1 and frame.available_at.nunique() == 1, 'mixed release vintages')
    x, y = frame.new_orders.to_numpy(float)-50., 50.-frame.supplier_delivery.to_numpy(float)
    require(np.isfinite(x).all() and np.isfinite(y).all(), 'missing PMI field')
    design = np.column_stack([np.ones(12), x[:-1]])
    if np.ptp(x[:-1]) <= 1e-12:
        predicted, rank = float(y[:-1].mean()), 1
    else:
        beta, _, rank, _ = np.linalg.lstsq(design, y[:-1], rcond=None)
        predicted = float(np.array([1., x[-1]])@beta)
    residual = float(y[-1]-predicted)
    return {'information': residual > 1e-12, 'raw_delivery': float(y[-1]) > 1e-12,
            'release_month': str(period), 'predicted_delay': predicted, 'actual_delay': float(y[-1]),
            'conditional_delay': residual, 'training_rows': 12, 'regression_rank': int(rank),
            'release_available_at': frame.available_at.iloc[0]}


def supplier_delivery(values):
    from quant_research_signals.model import require
    from quant_research_signals.operators import risk_windows, common_risk_cap, complete_risk_window, shared_daily_result
    domestic = ('159915.SZ', '510050.SH', '510300.SH', '510500.SH', '510880.SH',
                '512000.SH', '512100.SH', '512880.SH', '515000.SH')
    gold = '518880.SH'
    base, vintages = values['base'], values['vintages']
    require(set(domestic+(gold,)) <= set(base.columns), 'predefined delivery carrier absent')
    roles = ('information', 'raw_delivery')
    outputs, records = {r: base.copy()*0. for r in roles}, []
    tables = {str(month): f.copy() for month, f in vintages.groupby('release_month')}
    releases = vintages[['release_month', 'available_at']].drop_duplicates().sort_values('available_at')
    require(not releases.release_month.duplicated().any(), 'ambiguous release availability')
    positions = releases.available_at.searchsorted(base.index+pd.Timedelta(hours=23, minutes=59), side='right')-1
    cache, selected = {}, None
    for i, (date, risk, seen) in enumerate(risk_windows(base, values['returns'], values['observed'])):
        b = base.loc[date].to_numpy(float)
        row = {'formation_date': date, 'rebalance': False, 'warmup_base_fallback': False}
        if not complete_risk_window(risk, seen, (gold,)) or positions[i] < 0:
            targets, selected = {r: b for r in roles}, None
            row['warmup_base_fallback'] = True
        else:
            if selected is None or i % 20 == 0:
                month = str(releases.iloc[positions[i]].release_month)
                if month not in cache:
                    cache[month] = delivery_signal(tables[month])
                selected = cache[month]
                row['rebalance'] = True
            row.update(selected)
            raw = {}
            for role in roles:
                w, transfer = b.copy(), 0.
                if selected[role]:
                    for code in domestic:
                        j = base.columns.get_loc(code)
                        amount = w[j]*.5
                        w[j] -= amount
                        transfer += amount
                    w[base.columns.get_loc(gold)] += transfer
                raw[role] = w
            targets, facts = common_risk_cap(raw, b, risk.cov().to_numpy())
            row.update(facts)
        for role in roles:
            outputs[role].loc[date] = targets[role]
        records.append(row)
    return shared_daily_result(outputs, records, values, 'demand-conditioned supplier delivery')


def claims(values):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import risk_windows, base_overlay
    base, releases = values["base"], values["releases"]
    equity, bond = "513500.SH", "511260.SH"
    columns = ["initial_ma4_sa_current", "initial_ma4_sa_prior", "initial_ma4_sa_change"]
    require({equity, bond} <= set(base.columns), "predefined claims carrier absent")
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing,
            "release clock not unique/ordered")
    require(releases.release_date.is_unique, "duplicate release")
    roles = ("information", "fixed_us")
    outputs = {r: base.copy()*0. for r in roles}
    records, previous = [], None
    cutoffs = base.index+pd.Timedelta(hours=23, minutes=59)
    positions = releases.available_at.searchsorted(cutoffs, side="right")-1
    for i, (date, risk, seen) in enumerate(risk_windows(base, values["returns"], values["observed"])):
        b = base.loc[date].to_numpy(float)
        cutoff = cutoffs[i]
        visible = releases.iloc[[positions[i]]] if positions[i] >= 0 else releases.iloc[:0]
        row = {"formation_date": date, "source_changed": False, "warmup_base_fallback": False}
        ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.index.equals(risk.index)
                 and not seen.isna().any().any() and bool(seen[[equity, bond]].all().all())
                 and len(visible) == 1 and np.isfinite(visible[columns].to_numpy(float)).all()
                 and visible.available_at.max() >= cutoff-pd.Timedelta(days=21))
        if not ready:
            for role in roles:
                outputs[role].loc[date] = b
            previous = None
            row["warmup_base_fallback"] = True
        else:
            source = visible.iloc[-1]
            change = float(source.initial_ma4_sa_change)
            selected = {"us_fraction": float(change < 0), "published_ma4_change_claims": change,
                        "reported_ma4_current_claims": float(source.initial_ma4_sa_current),
                        "reported_ma4_prior_claims": float(source.initial_ma4_sa_prior),
                        "source_available_at": source.available_at, "source_release_date": source.release_date,
                        "initial_week_end": source.initial_week_end, "source_sha256": source.source_sha256}
            row.update(selected)
            row["source_changed"] = previous != selected["source_sha256"]
            previous = selected["source_sha256"]
            row["source_age_days"] = (cutoff-selected["source_available_at"]).total_seconds()/86400
            allocations = {r: [(equity, p), (bond, 1.-p)] for r, p in
                           [("information", selected["us_fraction"]), ("fixed_us", .5)]}
            targets, facts = base_overlay(b, base.columns, risk.cov().to_numpy(), allocations)
            row.update(facts)
            for role in roles:
                outputs[role].loc[date] = targets[role]
        records.append(row)
    receipt = pd.DataFrame(records)
    return Calculation(outputs, base.index, {r: receipt.copy() for r in roles},
                       values.get("implementation", {}), {"scope": "conditional retained claims releases"})


def cash_eligible(rows, schedules, calendar, date):
    from quant_research_signals.model import require
    where = calendar.get_loc(date)
    if where+1 == len(calendar):
        return rows.iloc[:0].copy()
    entry = calendar[where+1]
    cutoff = (date+pd.Timedelta(hours=23, minutes=59)).tz_localize("Asia/Shanghai")
    keep = []
    for index, row in rows.iterrows():
        require(row.schedule_id in schedules, "schedule missing")
        schedule = schedules[row.schedule_id]
        clock = pd.Timestamp(schedule["conditional_available_at"])
        require(clock.tzinfo is not None, "naive source clock")
        if clock > cutoff:
            continue
        require(row.share_unit_and_clock_ready and row.observed_quote, "unit or price not qualified")
        require(np.isfinite(row.cash_to_raw_close) and row.cash_to_raw_close > 0, "invalid declared cash ratio")
        require(all(pd.Timestamp(c["conditional_available_at"]) <= cutoff for c in json.loads(row.basis_clocks)), "future unit basis")
        if entry <= pd.Timestamp(schedule["record_date"]) and entry < pd.Timestamp(schedule["ex_date"]):
            keep.append(index)
    return rows.loc[keep]


def announced_cash(values):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import risk_windows, base_overlay
    base, active, schedules = values["base"], values["active"], values["schedules"]
    calendar = pd.DatetimeIndex(values["calendar"])
    require(calendar.is_unique and calendar.is_monotonic_increasing and base.index.isin(calendar).all(), "invalid calendar")
    require(not active.duplicated(["formation_date", "code", "schedule_id"]).any(), "duplicate active schedule")
    require(set(active.code) <= set(base.columns), "cash carrier absent")
    groups = {day: group for day, group in active.groupby("formation_date", sort=False)}
    roles = ("information", "equal_announced")
    outputs = {r: base.copy()*0. for r in roles}
    records = []
    for date, history, marks in risk_windows(base, values["returns"], values["observed"]):
        b = base.loc[date].to_numpy(float)
        rows = cash_eligible(groups.get(date, active.iloc[:0]), schedules, calendar, date)
        codes = sorted(set(rows.code))
        ready = len(history) == 63 and np.isfinite(history.to_numpy()).all() and marks.index.equals(history.index)
        ready = bool(ready and codes and not marks[codes].isna().any().any() and marks[codes].all().all())
        row = {"formation_date": date, "eligible_codes": json.dumps(codes),
               "eligible_schedule_ids": json.dumps(sorted(rows.schedule_id)), "eligible_count": len(codes),
               "risk_ready": ready, "base_fallback": not ready,
               "conditional_scope": "Retained schedules only; no active observation is not proof of no real event."}
        if not ready:
            for role in roles:
                outputs[role].loc[date] = b
        else:
            amounts = rows.groupby("code").cash_to_raw_close.sum().reindex(codes)
            require(np.isfinite(amounts.to_numpy()).all() and (amounts > 0).all(), "invalid cash basket")
            allocations = {"information": list((amounts/amounts.sum()).items()),
                           "equal_announced": list(pd.Series(1./len(codes), index=codes).items())}
            targets, facts = base_overlay(b, base.columns, history.cov().to_numpy(), allocations)
            row["base_exante_vol"] = facts.pop("base_exante_vol")
            row["declared_cash_ratios"] = json.dumps(amounts.to_dict(), sort_keys=True)
            row.update(facts)
            for role in roles:
                outputs[role].loc[date] = targets[role]
        records.append(row)
    receipt = pd.DataFrame(records)
    return Calculation(outputs, base.index, {r: receipt.copy() for r in roles},
                       values.get("implementation", {}), {"scope": "conditional retained announced schedules"})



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
    from quant_research_signals.aer import gold_signal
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
    from quant_research_signals.aer import reserve_signal
    from quant_research_signals.model import require
    releases = values['reserve_release']
    require(releases.available_at.is_unique and releases.available_at.is_monotonic_increasing, 'unordered reserve clock')
    require(releases.explicit_release_date.is_unique and not releases.explicit_release_date.eq('2025-01-02').any(),
            'duplicate or quarantined reserve release')
    return release_overlay(values, source='reserve_release', source_rule=reserve_signal, carriers=('513500.SH', '511260.SH'),
        control='fixed_us', fraction='us_fraction', order=['available_at'], count=1, age=21)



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
