"""Append captured FSTA price inputs; no strategy, account, IO or source permission.

Old rows retain precedence. The caller must review overlap changes and separately
admit corporate actions: a lifecycle delisting flag is not a zero recovery proof.
Only these returned tables are refreshed; old financial filings are not current.
"""
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

from ..continuity.contracts import require


KEYS = ['trade_date', 'ts_code']


def dates(frame, column='trade_date'):
    frame = frame.copy()
    frame[column] = pd.to_datetime(frame[column], format='mixed', errors='raise')
    return frame


def _append(old, new, boundary, label, overlaps):
    require(not old.duplicated(KEYS).any() and not new.duplicated(KEYS).any(),
            'duplicate source key', table=label)
    same = old.merge(new, on=KEYS, suffixes=('_old', '_new'), validate='one_to_one')
    differences = {}
    for column in old.columns.difference(KEYS):
        left, right = same[column+'_old'], same[column+'_new']
        unequal = ~(left.eq(right) | (left.isna() & right.isna()))
        differences[column] = int(unequal.sum())
    overlaps.append({'table': label, 'overlap_rows': len(same), 'different_rows': differences,
                     'precedence': 'original rows preserved; only dates after boundary appended'})
    return pd.concat([old, new.loc[new.trade_date.gt(boundary), old.columns]], ignore_index=True)


def extend_prices(tables, captured, calendar, lifecycle):
    """Reproduce the original adjusted-unit input arithmetic on a captured tail.

    `captured` contains complete daily/adj_factor/daily_basic/stk_limit/suspend_d
    responses. Empty suspension responses need their declared columns retained.
    Returns candidate inputs plus unresolved gaps; it never marks them admitted.
    """
    old_prices = dates(tables['prices'])
    boundary = old_prices.trade_date.max()
    calendar = pd.DatetimeIndex(calendar).sort_values()
    require(calendar.is_unique and len(calendar) and calendar[-1] > boundary,
            'calendar must extend the frozen source')
    require(set(old_prices.trade_date) <= set(calendar), 'calendar drops frozen sessions')
    symbols = sorted(old_prices.ts_code.unique())
    require(set(tables['lifecycle'].ts_code) <= set(lifecycle.ts_code) and not lifecycle.ts_code.duplicated().any(),
            'current lifecycle is incomplete or duplicated')
    overlaps, result = [], {}
    daily = dates(captured['daily']).rename(columns={
        'open': 'open_price', 'high': 'high_price', 'low': 'low_price',
        'close': 'close_price', 'vol': 'volume'})
    daily = daily.loc[daily.ts_code.isin(symbols)].copy()
    for field, precision in [('amount', '.01'), ('volume', '1')]:
        daily[field] = daily[field].map(
            lambda x: float(Decimal(str(x)).quantize(Decimal(precision), rounding=ROUND_HALF_UP)))
    factor = dates(captured['adj_factor'])
    daily = daily.merge(factor, on=KEYS, validate='one_to_one', how='left')
    require(daily.adj_factor.notna().all() and daily.adj_factor.gt(0).all(),
            'quoted stock has no positive adjustment factor')
    for table, current in [('raw_daily', daily), ('daily_basic', dates(captured['daily_basic'])),
                           ('limits', dates(captured['stk_limit']))]:
        old = dates(tables[table])
        new = current.loc[current.ts_code.isin(symbols), old.columns]
        result[table] = _append(old, new, boundary, table, overlaps)
    suspensions = dates(captured['suspend_d'])
    old = dates(tables['suspensions'])
    result['suspensions'] = pd.concat([old, suspensions.loc[
        suspensions.trade_date.gt(boundary) & suspensions.ts_code.isin(symbols), old.columns]],
        ignore_index=True).drop_duplicates(KEYS+['suspend_type'])
    life = lifecycle.loc[lifecycle.ts_code.isin(tables['lifecycle'].ts_code), tables['lifecycle'].columns].copy()
    life['delist_date'] = pd.to_datetime(life.delist_date, format='mixed', errors='coerce')
    result['lifecycle'] = life
    suspended = result['suspensions'].loc[result['suspensions'].suspend_type.eq('S')]
    suspended = set(zip(suspended.trade_date, suspended.ts_code))
    rows, gaps, repairs = [], [], []
    for code in symbols:
        raw = result['raw_daily'].loc[result['raw_daily'].ts_code.eq(code)].sort_values('trade_date').set_index('trade_date')
        limits = result['limits'].loc[result['limits'].ts_code.eq(code)].set_index('trade_date')
        history = raw.reindex(raw.index.union(calendar)).sort_index()
        history['prior_mark'] = (history.close_price*history.adj_factor).ffill().shift(1)
        history['adv20'] = history.amount.rolling(20, min_periods=10).mean().shift(1)*1000
        dead_on = life.loc[life.ts_code.eq(code), 'delist_date'].iloc[0]
        for day in calendar[calendar > boundary]:
            row = history.loc[day]
            dead = pd.notna(dead_on) and day >= dead_on
            missing = not np.isfinite(row.open_price) or not np.isfinite(row.close_price)
            halted = (day, code) in suspended
            if dead:
                opening = close = up = down = 0.
                halted, reason = True, 'delisted_requires_separate_corporate_action_admission'
            elif missing and halted:
                opening = close = float(row.prior_mark)
                up, down, reason = float('inf'), -float('inf'), 'documented_suspension_prior_mark'
            elif missing:
                gaps.append({'date': str(day.date()), 'ts_code': code, 'field': 'quote_or_suspension'})
                continue
            else:
                opening, close = float(row.open_price*row.adj_factor), float(row.close_price*row.adj_factor)
                if day not in limits.index:
                    gaps.append({'date': str(day.date()), 'ts_code': code, 'field': 'limits'})
                    continue
                up, down = float(limits.at[day, 'up_limit']*row.adj_factor), float(limits.at[day, 'down_limit']*row.adj_factor)
                halted = halted or not (np.isfinite(row.volume) and row.volume > 0)
                reason = 'raw_daily'
            require(np.isfinite(opening) and np.isfinite(close), 'missing causal quote anchor')
            rows.append({'trade_date': day, 'ts_code': code, 'open': opening, 'close': close,
                         'is_suspended': halted, 'up_limit': up, 'down_limit': down,
                         'adv20': float(row.adv20) if np.isfinite(row.adv20) else 0., 'is_delisted': bool(dead)})
            if reason != 'raw_daily':
                repairs.append({'trade_date': day, 'ts_code': code, 'reason': reason, 'mark': close,
                                'delist_date': dead_on})
    result['prices'] = pd.concat([old_prices, pd.DataFrame(rows)], ignore_index=True)
    result['quote_repairs'] = pd.concat([tables['quote_repairs'], pd.DataFrame(repairs)], ignore_index=True)
    return result, {'status': 'candidate_inputs_not_admitted', 'boundary': str(boundary.date()),
                    'cutoff': str(calendar[-1].date()), 'overlap_checks': overlaps,
                    'unresolved_gaps': gaps, 'tail_sessions': int((calendar > boundary).sum()),
                    'corporate_actions_must_be_reviewed': True}


def require_unchanged_memberships(original, current):
    """A retrospective membership revision requires an explicit PIT/Base decision."""
    columns = ['ts_code', 'in_date', 'out_date']
    columns += ['l1_name', 'l2_name', 'l3_name'] if 'l1_name' in original else ['subindustry']
    require(set(columns) <= set(current), 'current membership capture is incomplete')
    frames = []
    for frame in (original, current):
        frame = frame.loc[frame.l1_name.isin(['银行', '非银金融'])] if 'l1_name' in frame else frame
        frame = frame[columns].copy()
        for name in ('in_date', 'out_date'):
            frame[name] = pd.to_datetime(frame[name], errors='coerce')
        frames.append(frame.astype(str).sort_values(columns).reset_index(drop=True))
    require(frames[0].equals(frames[1]),
            'membership source changed; preserve originals and review PIT/Base before extension')


def membership_versions(original, current, vintages):
    """Validate retained versions without inventing historical publication dates.

    The original snapshot keeps its original limitations. Each later full
    financial-universe capture becomes visible only at its aware retrieval time.
    Permission and the raw capture references belong to the caller's Source
    admission; passing a table here does not grant financial admission.
    """
    if vintages is None:
        require_unchanged_memberships(original, current)
        return []
    require(bool(vintages), 'observed membership versions must not be empty')
    versions = []
    for vintage in vintages:
        instant = pd.Timestamp(vintage['retrieved_at'])
        require(pd.notna(instant) and instant.tzinfo is not None,
                'membership retrieval time must include a timezone')
        instant = instant.tz_convert('UTC')
        require(not versions or instant > versions[-1][0],
                'membership versions must have strictly increasing retrieval times')
        members = vintage['memberships'].copy()
        require({'ts_code', 'in_date', 'out_date', 'subindustry'} <= set(members),
                'observed membership version is incomplete')
        for column in ('in_date', 'out_date'):
            members[column] = pd.to_datetime(members[column], errors='raise')
        require(members.in_date.notna().all(), 'membership entry date is absent')
        versions.append((instant, members))
    require_unchanged_memberships(versions[-1][1], current)
    return versions


def extend_monthly_base(tables, raw, calendar, *, current_memberships, membership_vintages=None):
    """Append true month ends using original membership and observed quote rules.

    Suspension/valuation carry marks never create formation eligibility. These
    are the unchanged Base and financial-universe control, not new candidates.
    """
    versions = membership_versions(tables['memberships'], current_memberships, membership_vintages)
    calendar = pd.DatetimeIndex(calendar).sort_values()
    monthends = pd.Series(calendar, index=calendar).groupby(calendar.to_period('M')).max()
    # The latest incomplete month is not a new formation. Its signals would not
    # execute in the frozen window, even if the source calendar ends mid-month.
    monthends = monthends.loc[monthends.dt.to_period('M') < calendar[-1].to_period('M')]
    members = tables['memberships'].copy()
    for column in ('in_date', 'out_date'):
        members[column] = pd.to_datetime(members[column], errors='coerce')
    available = dates(raw).dropna(subset=['open_price', 'close_price', 'adj_factor'])
    output = {}
    for name, categories in [('base_targets', ['broker', 'insurer', 'other_financial']),
                              ('financial_targets', ['broker', 'insurer', 'other_financial', 'bank'])]:
        original = dates(tables[name], 'formation_date')
        formed = []
        # A prior capture may have ended at a not-yet-executable month end.
        # Fill that formation when later sessions arrive; the price boundary
        # alone must not make it disappear from every subsequent snapshot.
        for day in monthends.loc[monthends > original.formation_date.max()]:
            # Preserve the FSTA definition's 23:59 Shanghai formation clock.
            # Publication/retrieval after that instant affects later decisions.
            cutoff = day.tz_localize('Asia/Shanghai') + pd.Timedelta(hours=23, minutes=59)
            visible = members
            for instant, version in versions:
                if instant > cutoff:
                    break
                visible = version
            active = visible.loc[visible.in_date.le(day) & (visible.out_date.isna() | visible.out_date.ge(day))
                                  & visible.subindustry.isin(categories)].copy()
            require(not active.groupby('ts_code').subindustry.nunique().gt(1).any(), 'conflicting membership')
            active = active.sort_values('in_date').drop_duplicates('ts_code', keep='last')
            active = active.loc[active.ts_code.isin(available.loc[available.trade_date.eq(day), 'ts_code'])].copy()
            require(len(active) > 0, 'monthly Base has no observed eligible quotes')
            active['formation_date'], active['target_weight'] = day, 1/len(active)
            formed.append(active)
        output[name] = pd.concat([original, *formed], ignore_index=True)
    return output
