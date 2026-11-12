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


def _visible_daily(source, date, count, age):
    cutoff = date.tz_localize('Asia/Shanghai')+pd.Timedelta(hours=23, minutes=59)
    visible = source.loc[source.available_at.le(cutoff) & source.trade_date.le(date)]
    visible = visible.sort_values(['trade_date', 'available_at']).drop_duplicates('trade_date', keep='last').tail(count)
    fresh = (len(visible) == count and 0 <= (date-visible.trade_date.iloc[-1]).days <= age and
             0 <= (cutoff-visible.available_at.iloc[-1]).total_seconds() <= age*86400)
    return visible, fresh


def _commodity_residual_signal(date, panels, risk, history):
    codes = ('159980.SZ', '159981.SZ', '159985.SZ')
    window = np.log1p(history.loc[:, codes].tail(83))
    train, test = window.iloc[:63], window.iloc[63:]
    common, current = train.mean(axis=1).to_numpy(), test.mean(axis=1).to_numpy()
    design = np.column_stack((np.ones(63), common))
    if float(np.var(common, ddof=1)) <= 1e-28 or np.linalg.matrix_rank(design, tol=1e-12) != 2:
        return False, {}, {'source_reason': 'common_commodity_train63_rank_variance'}
    errors, coefficients, raw = {}, {}, test.sum()
    for code in codes:
        alpha, beta = np.linalg.lstsq(design, train[code].to_numpy(), rcond=None)[0]
        errors[code] = float(np.mean(test[code].to_numpy()-alpha-beta*current))
        coefficients[code] = {'alpha': float(alpha), 'beta': float(beta)}
    picks = {'information': sorted(codes, key=lambda c: (errors[c], c))[0],
             'matched': sorted(codes, key=lambda c: (float(raw[c]), c))[0],
             'momentum': sorted(codes, key=lambda c: (-float(raw[c]), c))[0]}
    return True, picks, {'train_start': str(train.index[0].date()), 'train_end': str(train.index[-1].date()),
        'test_start': str(test.index[0].date()), 'test_end': str(test.index[-1].date()),
        'commodity_train_coefficients': json.dumps(coefficients, sort_keys=True),
        'commodity_test_residual_mean': json.dumps(errors, sort_keys=True),
        'commodity20_log_returns': json.dumps(raw.to_dict(), sort_keys=True)}


def _nominal_curve_signal(date, panels, risk, history):
    rows, fresh = _visible_daily(panels['treasury'], date, 22, 10)
    if not fresh or not np.isfinite(rows[['y5_nominal', 'y10_nominal']].to_numpy(float)).all():
        return False, {}, {'source_reason': 'US_nominal22_finite_age10'}
    quotes = {code: [Decimal(str(value)) for value in rows[code]] for code in ('y5_nominal', 'y10_nominal')}
    from quant_research_signals.model import require
    require(all(value.is_finite() for series in quotes.values() for value in series), 'nonfinite nominal Decimal')
    first, last = quotes['y10_nominal'][0]-quotes['y5_nominal'][0], quotes['y10_nominal'][-1]-quotes['y5_nominal'][-1]
    delta, level = last-first, quotes['y10_nominal'][-1]-quotes['y10_nominal'][0]
    return True, {'information': .1*float(delta < 0), 'matched': .1*float(level < 0)}, {
        'nominal_slope_first_pp': str(first), 'nominal_slope_last_pp': str(last),
        'nominal_slope_change_pp': str(delta), 'nominal10_level_change_pp': str(level),
        'source_first_underlying': str(rows.trade_date.iloc[0].date()),
        'source_last_underlying': str(rows.trade_date.iloc[-1].date()),
        'source_available_at': str(rows.available_at.iloc[-1]), 'numeric_sign_rule': 'Decimal original quotes exact; zero TEN'}


def _cross_venue_signal(date, panels, risk, history):
    cn, hk = '159919.SZ', '159920.SZ'
    window = history.loc[:, (cn, hk)].tail(64)
    relative = (window[hk]-window[cn]).to_numpy()
    design = np.column_stack((np.ones(63), window[cn].to_numpy()[:-1], window[hk].to_numpy()[:-1]))
    autoregressive = np.column_stack((np.ones(63), relative[:-1]))
    if np.linalg.matrix_rank(design, tol=1e-12) != 3 or np.linalg.matrix_rank(autoregressive, tol=1e-12) != 2:
        return False, {}, {'source_reason': 'lagged_pairs63_common_rank'}
    coefficients = np.linalg.lstsq(design, relative[1:], rcond=None)[0]
    own = np.linalg.lstsq(autoregressive, relative[1:], rcond=None)[0]
    prediction = float(np.array([1., window[cn].iloc[-1], window[hk].iloc[-1]])@coefficients)
    own_prediction = float(np.array([1., relative[-1]])@own)
    price = float(np.log1p(window[hk].tail(20)).sum()-np.log1p(window[cn].tail(20)).sum())
    return True, {'information': hk if prediction > 0 else cn, 'matched': hk if own_prediction > 0 else cn,
                  'price': hk if price > 0 else cn}, {
        'lagged_prediction_close_to_close_proxy': prediction, 'own_relative_AR_prediction': own_prediction,
        'relative_log20': price, 'information_coefficients': json.dumps(coefficients.tolist()),
        'AR_coefficients': json.dumps(own.tolist()), 'source_first_underlying': str(window.index[0].date()),
        'source_last_underlying': str(window.index[-1].date()),
        'adoption_rule': 'daily latest close; T1 open cannot receive elapsed overnight'}


def _financing_recycling_signal(date, panels, risk, history):
    rows, fresh = _visible_daily(panels['margin'], date, 83, 10)
    if (not fresh or not np.isfinite(rows[['rzye', 'rzmre', 'rzche']].to_numpy(float)).all() or
            not rows.rzye.gt(0).all() or not rows[['rzmre', 'rzche']].ge(0).all().all()):
        return False, {}, {'source_reason': 'margin83_positive_balance_nonnegative_flows_age10'}
    values = 2*np.minimum(rows.rzmre.to_numpy(float), rows.rzche.to_numpy(float))/rows.rzye.to_numpy(float)
    recent, prior = float(np.mean(values[-20:])), float(np.mean(values[:63]))
    net = float((rows.rzmre-rows.rzche).tail(20).sum())
    return True, {'information': '512880.SH' if recent > prior else '512800.SH',
                  'matched': '512880.SH' if net > 0 else '512800.SH'}, {
        'recycling_recent20_mean': recent, 'recycling_prior63_mean': prior, 'recycling_increment': recent-prior,
        'net_financing20_source_unit': net, 'source_first_underlying': str(rows.trade_date.iloc[0].date()),
        'source_last_underlying': str(rows.trade_date.iloc[-1].date()),
        'source_available_at': str(rows.available_at.iloc[-1]),
        'unit': 'same monetary unit cancels in v; net competition is not exact A19606 replication'}


def _directional_variation_signal(date, panels, risk, history):
    from quant_research_signals.model import require
    rows, fresh = _visible_daily(panels['shibor'], date, 64, 7)
    if not fresh or not np.isfinite(rows.rate_on).all():
        return False, {}, {'source_reason': 'SHIBOR64_finite_age7'}
    quotes = [Decimal(str(value)) for value in rows.rate_on]
    require(all(value.is_finite() for value in quotes), 'nonfinite rate Decimal')
    changes = [b-a for a, b in zip(quotes, quotes[1:])]
    up = sum((max(value, Decimal(0))**2 for value in changes), Decimal(0))
    down = sum((max(-value, Decimal(0))**2 for value in changes), Decimal(0))
    net = quotes[-1]-quotes[0]
    changes = np.diff(rows.rate_on.to_numpy(float))
    recent, prior = float(np.std(changes[-21:], ddof=1)), float(np.std(changes[:42], ddof=1))
    return True, {'information': '511010.SH' if up > down else '511260.SH',
                  'matched': '511010.SH' if net > 0 else '511260.SH',
                  'parent': '511010.SH' if recent > prior else '511260.SH'}, {
        'upward_quadratic_variation_pp2': str(up), 'downward_quadratic_variation_pp2': str(down),
        'signed_net63_pp': str(net), 'parent_recent21_std_pp': recent, 'parent_prior42_std_pp': prior,
        'source_first_underlying': str(rows.trade_date.iloc[0].date()),
        'source_last_underlying': str(rows.trade_date.iloc[-1].date()),
        'source_available_at': str(rows.available_at.iloc[-1]),
        'sign_rule': 'original Decimal quotes; U=D TEN; source quote directions are not financing shocks'}


def _bond_core_weights(selected):
    return {selected: .1, '511260.SH': .9}


def _gold_core_weights(fraction):
    return {'511260.SH': 1-fraction, **({'518880.SH': fraction} if fraction > 0 else {})}


def _bond_bad_gold_signal(date, panels, risk, history):
    bad = risk['511260.SH'].lt(0)
    good = ~bad
    if int(bad.sum()) < 8 or int(good.sum()) < 8:
        return False, {}, {'source_reason': 'TEN_bad_good_each_min8_in63'}
    conditional = float(risk.loc[bad, '518880.SH'].mean())
    unconditional = float(risk['518880.SH'].mean())
    increment = conditional-unconditional
    return True, {'information': .1*float(increment > 0), 'matched': .1*float(unconditional > 0)}, {
        'TEN_negative_days': int(bad.sum()), 'TEN_nonnegative_days': int(good.sum()),
        'GOLD_conditional_mean': conditional, 'GOLD_unconditional_mean': unconditional,
        'conditional_increment': increment}


def _duration_weights(selected):
    return {selected: 1.}


def _periodic_base_cap(values, *, role, label, source_codes, source_rule, allocation, fixed,
                       participation, source_rows=63, daily=False, separate_history=True):
    """Common causal source gate, retained selection and independent full-Base covariance cap."""
    from quant_research_signals.model import Calculation, require
    require(role in participation, 'unknown declared AER role')
    base, returns, observed, panels = (values[name] for name in ('base', 'returns', 'observed', 'panels'))
    require(all(frame.index.is_unique and frame.index.is_monotonic_increasing for frame in (base, returns, observed)),
            'AER Base, return and observation calendars must be unique and ordered')
    output, columns = base*0., list(base.columns)
    indices = {code: i for i, code in enumerate(columns)}
    origin, pending, weights, adopted, metadata, rows = None, False, None, None, {}, []
    for position, date in enumerate(base.index):
        before = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        history = returns.loc[:date].tail(source_rows).reindex(columns=columns)
        needed = set(source_codes) | set(base.columns[before > 1e-12])
        source = list(source_codes)
        ready = (len(risk) == 63 and len(history) == source_rows and np.isfinite(risk.to_numpy()).all() and
            np.isfinite(history[source].to_numpy()).all() and history[source].gt(-1).all().all() and
            observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False).all().all())
        if separate_history:
            ready = ready and observed.reindex(index=history.index, columns=source).fillna(False).all().all()
        ready = bool(ready and panels['eligible'].reindex(index=[date], columns=sorted(needed))
                     .eq(True).fillna(False).iloc[0].all())
        signal, facts = {}, {}
        if ready:
            ready, signal, facts = source_rule(date, panels, risk, history)
        reset = origin is not None and (position-origin) % 20 == 0
        row = {'formation_date': date, 'kind': label, 'role': role, 'base_gross': float(before.sum()),
            'risk_ready': bool(ready), 'base_fallback': not ready, 'selected': 'fallback',
            'scheduled_reset': bool(reset and not daily), 'origin_position': origin, **facts}
        if not ready:
            if reset and not daily:
                pending = True
            output.loc[date] = before
            row.update(fallback_reason=facts.get('source_reason', 'risk_observation_or_formation_eligibility'),
                       selection_updated=False, pending_selection=pending)
            rows.append(row)
            continue
        if origin is None:
            origin = position
            row['origin_position'] = position
        raw = before*0.
        refresh = weights is None or reset or pending or daily
        if role in fixed:
            active, refresh = fixed[role], False
        else:
            if refresh:
                weights = allocation(signal[role])
            active = weights
        for code, weight in active.items():
            raw[indices[code]] = weight
        if refresh:
            adopted, metadata = date, facts.copy()
        covariance = risk.cov().to_numpy(float)
        ceiling, variance = max(0., float(before@covariance@before)), max(0., float(raw@covariance@raw))
        factor = min(1., np.sqrt(ceiling/variance)) if variance > 1e-28 else 0.
        target = raw*factor
        require(np.isfinite(target).all() and target.min() >= -1e-12 and target.sum() <= 1+1e-10 and
                float(target@covariance@target) <= ceiling+1e-12, 'full44 Base cap broken')
        output.loc[date], pending = target, False
        row.update(selected='|'.join(sorted(code for code, weight in active.items() if weight > 1e-12)),
            selection_updated=bool(refresh), raw_estimation_date=str(adopted.date()) if adopted is not None else None,
            adopted_estimation_metadata=json.dumps(metadata, sort_keys=True, default=str),
            raw_weights=json.dumps(active, sort_keys=True), raw_vs_base_l1=float(abs(raw-before).sum()),
            risk_scale=factor, base_variance=ceiling, final_variance=float(target@covariance@target),
            target_gross=float(target.sum()), raw_gross=float(raw.sum()), pending_selection=False)
        rows.append(row)
    receipt = pd.DataFrame(rows)
    ready_dates = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(ready_dates) > 0, 'no source-ready signal')
    required = participation[role]
    declaration = {'version': 2, 'signal_start': str(pd.Timestamp(ready_dates.iloc[0]).date()),
                   'required_instruments': list(required), 'participation': dict(required)}
    return Calculation({role: output}, base.index, {role: receipt}, declaration,
                       {'scope': 'source-visible retained allocation and full Base downward covariance cap'})


def commodity_common_residual_reversal(values, *, role='information'):
    ten, commodities = '511260.SH', ('159980.SZ', '159981.SZ', '159985.SZ')
    return _periodic_base_cap(values, role=role, label='commodity_common_residual_reversal',
        source_codes=(*commodities, ten), source_rule=_commodity_residual_signal, allocation=_bond_core_weights,
        fixed={'fixed': {ten: .9, **{code: .1/3 for code in commodities}}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'holding'}, 'matched': {ten: 'holding'}, 'momentum': {ten: 'holding'},
                       'fixed': {code: 'holding' for code in (*commodities, ten)}, 'ten': {ten: 'holding'}},
        source_rows=83)


def us_nominal_curve_shape(values, *, role='information'):
    ten, gold = '511260.SH', '518880.SH'
    return _periodic_base_cap(values, role=role, label='us_nominal_curve_shape', source_codes=(ten, gold),
        source_rule=_nominal_curve_signal, allocation=_gold_core_weights,
        fixed={'fixed': {gold: .1, ten: .9}, 'gold': {gold: 1.}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'holding', gold: 'new_trade'}, 'matched': {ten: 'holding', gold: 'new_trade'},
                       'fixed': {ten: 'holding', gold: 'holding'}, 'gold': {gold: 'holding'}, 'ten': {ten: 'holding'}})


def bond_bad_gold_response(values, *, role='information'):
    """Retained 63-session conditional GOLD response and its original fixed controls."""
    ten, gold = '511260.SH', '518880.SH'
    return _periodic_base_cap(values, role=role, label='bond_bad_gold_response', source_codes=(ten, gold),
        source_rule=_bond_bad_gold_signal, allocation=_gold_core_weights,
        fixed={'fixed': {gold: .1, ten: .9}, 'gold': {gold: 1.}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'holding', gold: 'new_trade'}, 'matched': {ten: 'holding', gold: 'new_trade'},
                       'fixed': {ten: 'holding', gold: 'holding'}, 'gold': {gold: 'holding'}, 'ten': {ten: 'holding'}})


def style_estimated_continuation(values, *, role='information', fixed_reference=False):
    """Daily 63-session market fit followed by the disjoint 20-session style error."""
    from quant_research_signals.model import Calculation, require
    require(role in ('information', 'matched') and (not fixed_reference or role == 'matched'),
            'unknown style-continuation role')
    base, returns, observed = (values[name] for name in ('base', 'returns', 'observed'))
    require(all(frame.index.is_unique and frame.index.is_monotonic_increasing for frame in (base, returns, observed)),
            'AER Base, return and observation calendars must be unique and ordered')
    cn, mid, red = '159919.SZ', '510500.SH', '510880.SH'
    source_codes, columns = (cn, mid, red), list(base.columns)
    indices = {code: columns.index(code) for code in source_codes}
    output, rows = base*0., []
    for date in base.index:
        before = base.loc[date].to_numpy(float)
        risk = returns.loc[:date].tail(63).reindex(columns=columns)
        needed = set(source_codes) | set(base.columns[before > 0])
        seen = observed.reindex(index=risk.index, columns=sorted(needed)).fillna(False)
        history = returns.loc[:date, list(source_codes)].tail(83)
        ready = (len(risk) == 63 and np.isfinite(risk.to_numpy()).all() and seen.all().all() and
                 len(history) == 83 and np.isfinite(history.to_numpy()).all() and
                 observed.reindex(index=history.index, columns=list(source_codes)).fillna(False).all().all())
        fits = {}
        if ready:
            train, signal = history.iloc[:63], history.iloc[63:]
            x = train[cn].to_numpy(float)
            denominator = float(np.sum((x-x.mean())**2))
            ready = denominator > 1e-28
            if ready:
                for code in (mid, red):
                    y = train[code].to_numpy(float)
                    beta = float(np.sum((x-x.mean())*(y-y.mean()))/denominator)
                    fits[code] = (float(y.mean()-beta*x.mean()), beta)
        row = {'formation_date': date, 'risk_ready': bool(ready), 'base_fallback': not ready,
               'base_gross': float(before.sum()),
               'kind': 'style_fixed_reference' if fixed_reference else 'style_estimated_continuation', 'role': role}
        if not ready:
            output.loc[date] = before
            rows.append(row)
            continue
        errors, raw_returns = {}, {}
        for code in (mid, red):
            alpha, beta = fits[code]
            errors[code] = float((signal[code]-alpha-beta*signal[cn]).sum())
            raw_returns[code] = float(np.prod(1.+signal[code])-1.)
            row.update({code+'_alpha': alpha, code+'_beta': beta,
                        code+'_error20': errors[code], code+'_raw20': raw_returns[code]})
        scores = errors if role == 'information' else raw_returns
        difference = scores[mid]-scores[red]
        share = .5 if abs(difference) <= 1e-12 else .7 if difference > 0 else .3
        if fixed_reference:
            share = .5
        raw = before*0.
        raw[indices[mid]], raw[indices[red]] = float(before.sum())*share, float(before.sum())*(1.-share)
        covariance = risk.cov().to_numpy(float)
        ceiling, variance = max(0., float(before@covariance@before)), max(0., float(raw@covariance@raw))
        factor = min(1., np.sqrt(ceiling/variance)) if variance > 1e-28 else 0.
        target = raw*factor
        require(np.isfinite(target).all() and target.min() >= -1e-12 and
                target.sum() <= before.sum()+1e-10 and float(target@covariance@target) <= ceiling+1e-12,
                'Base risk/gross cap broken')
        output.loc[date] = target
        row.update(mid_share=share, selected='mid' if share > .5 else 'red' if share < .5 else 'fixed',
                   risk_scale=float(factor), base_variance=ceiling,
                   target_gross=float(target.sum()), raw_gross=float(raw.sum()))
        rows.append(row)
    receipt = pd.DataFrame(rows)
    receipt['information_clock'] = 'Retained T-close prefix; first-vintage/opening depth uncertified'
    ready_dates = receipt.loc[receipt.risk_ready, 'formation_date']
    require(len(ready_dates) > 0, 'no source-ready formation')
    participation = {mid: 'holding', red: 'holding'} if fixed_reference else {mid: 'new_trade', red: 'new_trade'}
    declaration = {'version': 2, 'signal_start': str(pd.Timestamp(ready_dates.iloc[0]).date()),
                   'required_instruments': list(participation), 'participation': participation}
    return Calculation({role: output}, base.index, {role: receipt}, declaration,
                       {'scope': 'Original disjoint training and error windows, daily adoption and full Base cap'})


def cross_venue_lagged_response(values, *, role='information'):
    cn, hk, ten = '159919.SZ', '159920.SZ', '511260.SH'
    return _periodic_base_cap(values, role=role, label='cross_venue_lagged_response', source_codes=(cn, hk, ten),
        source_rule=_cross_venue_signal, allocation=_bond_core_weights,
        fixed={'fixed': {cn: .05, hk: .05, ten: .9}, 'cn': {cn: .1, ten: .9},
               'hk': {hk: .1, ten: .9}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'holding'}, 'matched': {ten: 'holding'}, 'price': {ten: 'holding'},
            'fixed': {cn: 'holding', hk: 'holding', ten: 'holding'}, 'cn': {ten: 'holding', cn: 'holding'},
            'hk': {ten: 'holding', hk: 'holding'}, 'ten': {ten: 'holding'}}, source_rows=64,
        daily=role in ('information', 'matched', 'price'))


def financing_recycling_intensity(values, *, role='information'):
    bank, security, ten = '512800.SH', '512880.SH', '511260.SH'
    return _periodic_base_cap(values, role=role, label='financing_recycling_intensity',
        source_codes=(bank, security, ten), source_rule=_financing_recycling_signal, allocation=_bond_core_weights,
        fixed={'fixed': {security: .05, bank: .05, ten: .9}, 'bank': {bank: .1, ten: .9},
               'sec': {security: .1, ten: .9}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'holding'}, 'matched': {ten: 'holding'},
            'fixed': {bank: 'holding', security: 'holding', ten: 'holding'}, 'bank': {ten: 'holding', bank: 'holding'},
            'sec': {ten: 'holding', security: 'holding'}, 'ten': {ten: 'holding'}})


def shibor_directional_quadratic_variation(values, *, role='information'):
    ten, five = '511260.SH', '511010.SH'
    return _periodic_base_cap(values, role=role, label='shibor_directional_quadratic_variation',
        source_codes=(ten, five), source_rule=_directional_variation_signal, allocation=_duration_weights,
        fixed={'fixed': {ten: .5, five: .5}, 'five': {five: 1.}, 'ten': {ten: 1.}},
        participation={'information': {ten: 'new_trade', five: 'new_trade'},
            'matched': {ten: 'new_trade', five: 'new_trade'}, 'parent': {ten: 'new_trade', five: 'new_trade'},
            'fixed': {ten: 'holding', five: 'holding'}, 'five': {five: 'holding'}, 'ten': {ten: 'holding'}},
        separate_history=False)
