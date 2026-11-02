"""Callable compositions over admitted ETF, stock and monthly sector features.

Feature preparation remains in its owning source adapter. These functions do not
import old providers, fetch data or choose a candidate by its identifier.
"""
import hashlib
import numpy as np
import pandas as pd


def etf_rotation(values, *, key, roles=(('candidate', 1), ('control', 0), ('reverse', -1)),
                 start='2021-07-01', end='2026-07-16'):
    return _etf(values, key=key, trend=False, roles=roles, start=start, end=end)


def trend_confirmation(values, *, key, roles=(('candidate', 1), ('control', 0), ('reverse', -1)),
                       start='2021-07-01', end='2026-07-16'):
    return _etf(values, key=key, trend=True, roles=roles, start=start, end=end)


def _etf(values, *, key, trend, roles, start, end):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import capped_selection
    calendar = values['calendar']
    days = calendar[(calendar >= start) & (calendar <= end)]
    decisions = days[::5 if trend else 20]
    feature = values['features'][key].replace([np.inf, -np.inf], np.nan)
    targets = {role: pd.DataFrame(0., index=days, columns=values['codes']) for role, _ in roles}
    records = {role: [] for role, _ in roles}
    family = values['family'].to_dict()
    for day in decisions:
        eligible = values['eligible'].loc[day] & feature.loc[day].notna()
        raw = feature.loc[day, eligible]
        require(len(raw) >= 4, f'too few source-qualified ETF carriers: {day}/{key}')
        std = raw.std()
        z = (raw-raw.mean())/max(std, 1e-9)
        score = values['score'].loc[day, eligible].copy()
        if trend:
            score = score[(values['mom'].loc[day, eligible] > 0) & (values['mom126'].loc[day, eligible] > 0)]
        for role, direction in roles:
            ranked = (score if trend else score+direction*z).sort_values(ascending=False, kind='stable')
            selected = capped_selection(ranked.index, family, 4, 1)
            for code in selected:
                weight = .25
                if trend and direction:
                    weight *= float(np.clip(1+direction*.5*np.tanh(z[code]), .5, 1.))
                targets[role].at[day, code] = weight
            records[role].append({'formation_date': day, 'source_qualified': int(eligible.sum()),
                                  'feature_std': float(std), 'target_count': len(selected),
                                  'gross': float(targets[role].loc[day].sum())})
    for role in targets:
        targets[role].loc[days.difference(decisions)] = np.nan
        targets[role] = targets[role].ffill().fillna(0)
    return Calculation(targets, decisions, {r: pd.DataFrame(v) for r, v in records.items()},
                       values.get('implementation', {}),
                       {'feature': key, 'family_cap': 1, 'unused_slots': 'cash', 'formation_stride': 5 if trend else 20})


def equity_residual(values, *, key, end='2026-09-08'):
    return _financial_selection(values, key=key, end=end, stride=4, equity_weight=.1,
                                require_payout=False, fixed_sleeves=())


def fire_income(values, *, key, end='2025-12-31'):
    return _financial_selection(values, key=key, end=end, stride=12, equity_weight=.075,
                                require_payout=True, fixed_sleeves=(('511010.SH', .175), ('511260.SH', .075)))


def _matched_control(pool, chosen, *, match_beta=True):
    from quant_research_signals.model import require
    x = pd.DataFrame({'size': np.log(pool.circ_mv), 'liquidity': np.log(pool.adv20), 'beta': pool.beta120}, index=pool.index)
    if not match_beta:
        x = x[['size', 'liquidity']]
    x = (x-x.mean())/x.std().clip(lower=1e-9)
    codes, industries = pool.ts_code.to_numpy(), pool.industry.to_numpy()
    used, matches = np.isin(codes, [r.ts_code for r in chosen]), []
    for row in chosen:
        positions = np.flatnonzero((industries == row.industry) & ~used)
        require(len(positions) > 0, 'no independent industry matched control')
        # Retain pandas subtraction, squaring, missing-value sum and stable
        # distance sort. Only repeated full feature-frame filtering is removed.
        distance = (x.iloc[positions]-x.loc[row.Index]).pow(2).sum(axis=1)
        index = distance.sort_values(kind='stable').index[0]
        matches.append(index)
        used |= codes == pool.at[index, 'ts_code']
    # Materialise the selected rows once. Rebuilding an iterator over every
    # feature column for each match dominated the admitted financial cohorts.
    return list(pool.loc[matches].itertuples())


def _financial_selection(values, *, key, end, stride, equity_weight, require_payout, fixed_sleeves,
                         roles=(('candidate', 1), ('control', 0), ('reverse', -1)), size_liquidity_only=False,
                         start='2022-01-04'):
    from quant_research_signals.model import Calculation, require
    from quant_research_signals.operators import ranked_residual, capped_selection
    frame = values['features']
    days = pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    days = days[(days >= start) & (days <= end)]
    decisions = days[::stride]
    rows, receipts = {r: [] for r, _ in roles}, {r: [] for r, _ in roles}
    for day, group in frame[frame.formation_date.isin(decisions)].groupby('formation_date', sort=True):
        valid = (group[key].notna() & group[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
                 & group.circ_mv.gt(0) & group.adv20.gt(1e7))
        if require_payout:
            valid &= group.payout.notna() & group.payout.gt(0)
        admitted = group[valid].copy()
        admitted = admitted[admitted.groupby('industry').ts_code.transform('size').ge(4)].copy()
        require(len(admitted) >= 40, f'insufficient financial source cohort: {day}/{key}')
        residual = ranked_residual(admitted, admitted[key],
            axes=('size', 'liquidity') if size_liquidity_only else ('size', 'liquidity', 'beta', 'vol'))
        for role, direction in roles:
            pool = admitted.copy()
            pool['selection'] = (direction or 1)*residual
            pool = pool.sort_values(['selection', 'ts_code'], ascending=[False, True])
            selected = capped_selection(pool.index, pool.industry, 10, 2)
            require(len(selected) == 10, 'cannot satisfy industry cap')
            chosen = list(pool.loc[selected].itertuples())
            if direction == 0:
                chosen = _matched_control(pool, chosen, match_beta=not size_liquidity_only)
            for row in chosen:
                rows[role].append({'formation_date': day, 'ts_code': row.ts_code, 'target_weight': equity_weight,
                                   'available_at': row.available_at, 'industry': row.industry, 'feature': getattr(row, key),
                                   'beta120': row.beta120, 'circ_mv': row.circ_mv, 'adv20': row.adv20})
            rows[role].extend({'formation_date': day, 'ts_code': c, 'target_weight': w, 'available_at': day,
                               'industry': 'government_fund'} for c, w in fixed_sleeves)
            receipts[role].append({'formation_date': day, 'source_qualified': len(pool), 'selected': len(chosen),
                                   'residual_std': float(residual.std()), 'source_ann_max': pool.source_ann_date.max(),
                                   'formation_gross': 1.})
    receipts = {r: pd.DataFrame(v) for r, v in receipts.items()}
    return Calculation({r: pd.DataFrame(v) for r, v in rows.items()},
                       pd.DatetimeIndex(next(iter(receipts.values())).formation_date), receipts,
                       values.get('implementation', {}), {'feature': key, 'industry_cap': 2,
                       'control': 'independent industry/size/beta/liquidity match', 'formation_stride': stride})


def sector_rank(values, *, key, qualified_sector=None):
    """Monthly within-sector ranks, including the original deterministic control."""
    return _sector(values, key=key, allocation=_sector_rank_weights, qualified_sector=qualified_sector)


def sector_risk_budget(values, *, key='sector_risk_budget'):
    """Whole-portfolio sector risk budgets, a distinct construction rule."""
    return _sector(values, key=key, allocation=_sector_risk_weights, qualified_sector=None)


def _sector_rank_weights(trace, direction, key):
    score = trace.score.where(trace.qualified)
    if direction == -1:
        score = -score
    if direction == 2:
        score = pd.Series([int(hashlib.sha256(f'{key}:{d}:{c}:731'.encode()).hexdigest()[:12], 16)/16**12
                           for d, c in zip(trace.formation_date, trace.ts_code)], index=trace.index).where(trace.qualified)
    trace['rank'] = score.groupby([trace.formation_date, trace.subindustry]).rank(pct=True).fillna(.5)
    trace['raw_weight'] = trace.base_weight*(.5+trace['rank'])
    budget = trace.groupby(['formation_date', 'subindustry']).base_weight.transform('sum')
    trace['target_weight'] = trace.raw_weight/trace.groupby(['formation_date', 'subindustry']).raw_weight.transform('sum')*budget


def _sector_risk_weights(trace, direction, key):
    factor = trace.score.fillna(1.)
    if direction == -1:
        factor = 1/factor
    if direction == 2:
        mapped = {}
        for day, group in trace.groupby('formation_date'):
            sectors = sorted(group.subindustry.unique())
            vals = [float(group[group.subindustry.eq(s)].score.iloc[0]) for s in sectors]
            seed = int(hashlib.sha256(f'{day}:sector:731'.encode()).hexdigest()[:8], 16)
            shuffled = np.random.default_rng(seed).permutation(vals)
            mapped.update({(day, s): v for s, v in zip(sectors, shuffled)})
        factor = pd.Series([mapped[d, g] for d, g in zip(trace.formation_date, trace.subindustry)], index=trace.index).fillna(1.)
    trace['target_weight'] = trace.base_weight*factor
    trace['target_weight'] /= trace.groupby('formation_date').target_weight.transform('sum')


def _sector(values, *, key, allocation, qualified_sector):
    from quant_research_signals.model import Calculation
    merged = values['base'].merge(values['features'], on=['formation_date', 'ts_code', 'subindustry'], validate='one_to_one')
    merged['base_weight'] = merged.target_weight
    merged['score'] = merged[key]
    qualified = merged.score.notna()
    if qualified_sector is not None:
        qualified &= merged.subindustry.eq(qualified_sector)
    merged['qualified'] = qualified
    merged['source_qualified'] = qualified.groupby(merged.formation_date).transform('sum')
    targets, receipts, traces = {}, {}, {}
    for role, direction in [('candidate', 1), ('control', 0), ('reverse', -1), ('random', 2), ('financial', 3), ('bank', 4)]:
        if direction in (3, 4):
            trace = values['financial_targets'][['formation_date', 'ts_code', 'subindustry', 'target_weight']].copy()
            trace.formation_date = pd.to_datetime(trace.formation_date)
            trace = trace[trace.formation_date.isin(values['base'].formation_date.unique())].copy()
            if direction == 4:
                trace = trace[trace.subindustry.eq('bank')].copy()
                trace['target_weight'] = 1/trace.groupby('formation_date').ts_code.transform('count')
            trace['source_qualified'] = trace.groupby('formation_date').ts_code.transform('count')
        else:
            trace = merged.copy()
            if direction == 0:
                trace['score'] = 0.
                trace['source_qualified'] = trace.groupby('formation_date').ts_code.transform('count')
            else:
                allocation(trace, direction, key)
        targets[role] = trace[['formation_date', 'ts_code', 'target_weight']].reset_index(drop=True)
        receipts[role] = trace.groupby('formation_date', as_index=False).source_qualified.min()
        traces[role] = trace
    decisions = pd.DatetimeIndex(sorted(targets['candidate'].formation_date.unique()))
    return Calculation(targets, decisions, receipts, values.get('implementation', {}), {'trace': traces, 'feature': key})
