"""Descriptive ETF trend attribution over an already audited native account.

The rule uses each instrument's own adjusted closes. It is a project rule
inspired by long-horizon trend research, not a market timing signal or gate.
"""

import numpy as np
import pandas as pd

from quant_research.continuity.account_summary import trend_attribute


REGIMES = ('up', 'down', 'mixed', 'unknown')
POLICY = 'own_etf_completed_month_10m_sma_12m_momentum_v1'
LABEL_COLUMNS = ('trade_date', 'ts_code', 'regime', 'episode_id', 'episode_start')
REQUIRED_BOOK = {
    'daily_account': {'trade_date', 'reported_nav', 'position_count'},
    'positions': {'trade_date', 'ts_code', 'market_value'},
    'fills': {'trade_date', 'ts_code', 'fill_notional', 'cost'},
    'corporate_actions': {'trade_date', 'ts_code', 'kind', 'receivable_delta'},
    'execution_contract': {'initial_cash'},
}


class AttributionUnavailable(ValueError):
    """The frozen source cannot support this optional descriptive measure."""


def unavailable(reason):
    return {'schema': 'trend_attribution_v1', 'status': 'unavailable', 'reason': str(reason)}


def _dates(values, name):
    try:
        dates = pd.DatetimeIndex(values).normalize()
    except (TypeError, ValueError) as exc:
        raise AttributionUnavailable(f'invalid {name} dates') from exc
    if dates.empty or dates.hasnans or not dates.is_unique or not dates.is_monotonic_increasing:
        raise AttributionUnavailable(f'invalid {name} calendar')
    return dates


def build_regimes(quotes, sessions, source_calendar, symbols=None):
    """Classify each ETF/session from thirteen fully observed preceding months.

    A source month closes only after the next official source session enters a
    different month. Its last close becomes usable on the following month.
    """
    required = {'trade_date', 'ts_code', 'adjusted_close'}
    if not isinstance(quotes, pd.DataFrame) or not required <= set(quotes):
        raise AttributionUnavailable('adjusted-close source columns missing')
    days = _dates(sessions, 'account')
    calendar = _dates(source_calendar, 'official source')
    if not days.isin(calendar).all():
        raise AttributionUnavailable('account sessions absent from official source calendar')
    symbols = sorted(set(quotes.ts_code.dropna()) if symbols is None else set(symbols))
    if not symbols:
        raise AttributionUnavailable('ETF symbol universe missing')
    source = quotes.loc[quotes.ts_code.isin(symbols), list(required)].copy()
    source['trade_date'] = pd.to_datetime(source.trade_date).dt.normalize()
    if source.duplicated(['trade_date', 'ts_code']).any():
        raise AttributionUnavailable('duplicate adjusted-close source row')
    months = calendar.to_period('M')
    month_days = {month: calendar[months == month] for month in months.unique()}
    # The first month may start after its first official session; there is no
    # preceding calendar evidence to certify it as a whole month.
    complete_months = set()
    for month, dates in month_days.items():
        next_dates = calendar[calendar > dates[-1]]
        if month != months[0] and len(next_dates) and next_dates[0].to_period('M') != month:
            complete_months.add(month)
    regimes = []
    for symbol in symbols:
        symbol_source = source.loc[source.ts_code.eq(symbol)]
        if symbol_source.empty:
            raise AttributionUnavailable(f'ETF adjusted-close source missing: {symbol}')
        last_source = symbol_source.trade_date.max()
        # Pre-IPO sessions remain frozen unknown slots in the common research
        # calendar; only the source's last observed day limits future labels.
        symbol_days = days[days <= last_source]
        if symbol_days.empty:
            raise AttributionUnavailable(f'ETF source does not cover requested registry dates: {symbol}')
        session_months = symbol_days.to_period('M')
        values = symbol_source.set_index('trade_date').adjusted_close.reindex(calendar)
        valid = pd.to_numeric(values, errors='coerce').astype(float)
        valid = valid.where(np.isfinite(valid) & valid.gt(0))
        closes = {}
        for month in complete_months:
            section = valid.reindex(month_days[month])
            if section.notna().all():
                closes[month] = float(section.iloc[-1])
        month_regime = {}
        for month in session_months.unique():
            previous = month - 1
            window = [previous - back for back in range(13)]
            if not all(period in closes for period in window):
                month_regime[month] = 'unknown'
                continue
            latest = closes[previous]
            average = float(np.mean([closes[previous - back] for back in range(10)]))
            momentum = latest / closes[previous - 12] - 1.
            month_regime[month] = ('up' if latest > average and momentum > 0 else
                                   'down' if latest < average and momentum < 0 else 'mixed')
        frame = pd.DataFrame({'trade_date': symbol_days, 'ts_code': symbol,
                              'regime': [month_regime[month] for month in session_months]})
        starts = frame.regime.ne(frame.regime.shift()).cumsum()
        bounds = frame.groupby(starts, sort=False).trade_date.agg(['min', 'max'])
        frame['episode_start'] = starts.map(bounds['min']).to_numpy()
        frame['episode_id'] = (symbol + ':' + frame.regime + ':'
                               + frame.episode_start.dt.strftime('%Y-%m-%d'))
        regimes.append(frame)
    return pd.concat(regimes, ignore_index=True)[list(LABEL_COLUMNS)]


def validate_extension(previous_labels, new_labels):
    """Reject any revision to frozen labels; allow only new ETFs or tail dates.

    This compares the five persisted fields exactly. Recomputing labels from a
    revised price source is permitted only when its previously covered rows
    remain byte-equivalent at the field level.
    """
    def checked(frame, name):
        if not isinstance(frame, pd.DataFrame) or not set(LABEL_COLUMNS) <= set(frame):
            raise AttributionUnavailable(f'{name} registry label columns missing')
        selected = frame[list(LABEL_COLUMNS)].copy()
        if selected[['trade_date', 'ts_code', 'regime', 'episode_id', 'episode_start']].isna().any().any():
            raise AttributionUnavailable(f'{name} registry contains null label fields')
        try:
            dates = pd.to_datetime(selected.trade_date)
            starts = pd.to_datetime(selected.episode_start)
        except (TypeError, ValueError) as exc:
            raise AttributionUnavailable(f'{name} registry contains invalid dates') from exc
        if (dates.dt.normalize().ne(dates).any() or starts.dt.normalize().ne(starts).any()
                or selected.duplicated(['ts_code', 'trade_date']).any()
                or not set(selected.regime) <= set(REGIMES)
                or not selected.ts_code.map(lambda value: isinstance(value, str) and bool(value)).all()):
            raise AttributionUnavailable(f'{name} registry labels invalid or duplicated')
        return selected.sort_values(['ts_code', 'trade_date']).reset_index(drop=True)

    previous = checked(previous_labels, 'previous')
    current = checked(new_labels, 'new')
    if current.empty:
        raise AttributionUnavailable('new registry labels empty')
    old_keys = pd.MultiIndex.from_frame(previous[['ts_code', 'trade_date']])
    new_keys = pd.MultiIndex.from_frame(current[['ts_code', 'trade_date']])
    if not old_keys.isin(new_keys).all():
        raise AttributionUnavailable('new registry deletes a previously frozen ETF/date label')
    if len(previous):
        retained = current.set_index(['ts_code', 'trade_date']).loc[old_keys].reset_index()[list(LABEL_COLUMNS)]
        try:
            pd.testing.assert_frame_equal(previous, retained, check_exact=True, check_dtype=True)
        except AssertionError as exc:
            raise AttributionUnavailable('new registry revises a previously frozen label field') from exc
        added = current.loc[~new_keys.isin(old_keys)]
        old_ends = previous.groupby('ts_code').trade_date.max()
        if any(day <= old_ends[symbol] for symbol, day in added[['ts_code', 'trade_date']].itertuples(index=False)
               if symbol in old_ends):
            raise AttributionUnavailable('new registry inserts a date inside previous ETF coverage')
    else:
        added = current
    changed = current.regime.ne(current.groupby('ts_code').regime.shift())
    runs = changed.groupby(current.ts_code).cumsum()
    starts = current.groupby([current.ts_code, runs]).trade_date.transform('first')
    expected_id = current.ts_code + ':' + current.regime + ':' + starts.dt.strftime('%Y-%m-%d')
    if not current.episode_start.equals(starts) or not current.episode_id.equals(expected_id):
        raise AttributionUnavailable('new registry resets or changes an episode identity')
    return {'status': 'passed', 'previous_rows': len(previous), 'appended_rows': len(added),
            'new_symbols': sorted(set(current.ts_code) - set(previous.ts_code))}


def registry_view(labels, sessions, *, symbols=None, as_of):
    """Slice immutable labels while deriving global episode bounds from that version.

    An open episode keeps its original label ID in later registry versions;
    only the derived end bound extends as new immutable daily rows are added.
    """
    if not isinstance(labels, pd.DataFrame) or not set(LABEL_COLUMNS) <= set(labels):
        raise AttributionUnavailable('frozen registry label columns missing')
    days = _dates(sessions, 'account')
    try:
        end = pd.Timestamp(as_of).normalize()
    except (TypeError, ValueError) as exc:
        raise AttributionUnavailable('frozen registry as_of invalid') from exc
    if days[-1] > end:
        raise AttributionUnavailable('account cohort exceeds frozen registry coverage')
    labels = labels[list(LABEL_COLUMNS)].copy()
    labels['trade_date'] = pd.to_datetime(labels.trade_date).dt.normalize()
    labels['episode_start'] = pd.to_datetime(labels.episode_start).dt.normalize()
    if labels.duplicated(['trade_date', 'ts_code']).any() or labels.trade_date.max() != end:
        raise AttributionUnavailable('frozen registry coverage or uniqueness differs')
    if not set(labels.regime) <= set(REGIMES):
        raise AttributionUnavailable('frozen registry contains an unknown regime token')
    labels = labels.sort_values(['ts_code', 'trade_date']).reset_index(drop=True)
    selected_symbols = sorted(set(labels.ts_code) if symbols is None else set(symbols))
    if not selected_symbols or not set(selected_symbols) <= set(labels.ts_code):
        raise AttributionUnavailable('selected ETF absent from frozen registry')
    registry_days = pd.DatetimeIndex(sorted(labels.trade_date.unique()))
    selected = labels.loc[labels.ts_code.isin(selected_symbols)].copy()
    if any(not pd.DatetimeIndex(group.trade_date).equals(
               registry_days[(registry_days >= group.trade_date.min()) &
                             (registry_days <= group.trade_date.max())])
           for _, group in selected.groupby('ts_code', sort=False)):
        raise AttributionUnavailable('frozen registry ETF calendar coverage differs')
    changed = selected.regime.ne(selected.groupby('ts_code').regime.shift())
    runs = changed.groupby(selected.ts_code).cumsum()
    starts = selected.groupby([selected.ts_code, runs]).trade_date.transform('min')
    expected_id = selected.ts_code + ':' + selected.regime + ':' + starts.dt.strftime('%Y-%m-%d')
    if not selected.episode_start.equals(starts) or not selected.episode_id.equals(expected_id):
        raise AttributionUnavailable('frozen registry episode identity differs')
    selected['episode_end'] = selected.groupby('episode_id').trade_date.transform('max')
    symbol_ends = selected.groupby('ts_code').trade_date.transform('max')
    selected['ongoing'] = selected.episode_end.eq(symbol_ends)
    view = selected.loc[selected.trade_date.isin(days)].reset_index(drop=True)
    if any(not pd.DatetimeIndex(group.trade_date).equals(days)
           for _, group in view.groupby('ts_code', sort=False)) or set(view.ts_code) != set(selected_symbols):
        raise AttributionUnavailable('selected ETF cohort dates exceed frozen registry coverage')
    return view


def _regime_sums(rows):
    totals = rows.groupby('regime').pnl_cny.sum()
    return {name: float(totals.get(name, 0.)) for name in REGIMES}


def summarize(tables, regimes, *, symbols=None):
    """Allocate native net instrument PnL without replay or selected-day compounding."""
    if not isinstance(regimes, pd.DataFrame) or not {'trade_date', 'ts_code', 'regime', 'episode_id',
                                                      'episode_start', 'episode_end', 'ongoing'} <= set(regimes):
        return unavailable('regime source missing')
    if not isinstance(tables, dict):
        return unavailable('native account tables missing')
    for name, columns in REQUIRED_BOOK.items():
        if name not in tables or not columns <= set(tables[name]):
            return unavailable(f'native {name} fields missing')
    book = tables['daily_account']
    if book.empty or tables['execution_contract'].empty:
        return unavailable('native account calendar or execution contract empty')
    _, wide = trend_attribute(tables)
    initial = float(tables['execution_contract'].iloc[0].initial_cash)
    if not np.isfinite(initial) or initial <= 0:
        return unavailable('native initial cash invalid')
    if wide.empty and len(wide.columns) == 0:
        if symbols is None:
            rows = pd.DataFrame(columns=['trade_date', 'ts_code', 'pnl_cny'])
        else:
            wide = wide.reindex(columns=sorted(set(symbols)), fill_value=0.)
            rows = wide.rename_axis(index='trade_date', columns='ts_code').stack().rename('pnl_cny').reset_index()
    else:
        if symbols is not None:
            wide = wide.reindex(columns=sorted(set(symbols) | set(wide.columns)), fill_value=0.)
        rows = wide.rename_axis(index='trade_date', columns='ts_code').stack().rename('pnl_cny').reset_index()
    rows['trade_date'] = pd.to_datetime(rows.trade_date)
    regimes = regimes.copy()
    regimes['trade_date'] = pd.to_datetime(regimes.trade_date)
    rows = rows.merge(regimes, on=['trade_date', 'ts_code'], how='left', validate='1:1')
    if rows.regime.isna().any() or not set(rows.regime.dropna()) <= set(REGIMES):
        return unavailable('traded ETF regime coverage missing')
    held = tables['positions'][['trade_date', 'ts_code', 'market_value']].copy()
    held['trade_date'] = pd.to_datetime(held.trade_date)
    held = held.groupby(['trade_date', 'ts_code']).market_value.sum().gt(0).rename('held').reset_index()
    rows = rows.merge(held, on=['trade_date', 'ts_code'], how='left', validate='1:1')
    rows['held'] = rows.held.eq(True)
    totals = _regime_sums(rows)
    final_nav = float(book.reported_nav.iloc[-1])
    if abs(sum(totals.values()) - (final_nav - initial)) > 1e-5:
        raise AssertionError('trend regime PnL fails native final NAV reconciliation')
    years = {str(year): _regime_sums(group) for year, group in rows.groupby(rows.trade_date.dt.year)}
    instruments = {str(symbol): _regime_sums(group) for symbol, group in rows.groupby('ts_code')}
    episodes = []
    for (symbol, episode), group in rows.groupby(['ts_code', 'episode_id'], sort=False):
        episodes.append({'ts_code': str(symbol), 'episode_id': episode, 'regime': group.regime.iloc[0],
                         'start': str(group.episode_start.iloc[0].date()),
                         'end': str(group.episode_end.iloc[0].date()),
                         'ongoing': bool(group.ongoing.iloc[0]),
                         'observation_start': str(group.trade_date.min().date()),
                         'observation_end': str(group.trade_date.max().date()),
                         'pnl_cny': float(group.pnl_cny.sum()),
                         'held_sessions': int(group.held.sum())})
    count = len(rows)
    known = int(rows.regime.ne('unknown').sum())
    return {'schema': 'trend_attribution_v1', 'status': 'available',
            'scope': 'own_ETF_adjusted_close_trend_descriptive',
            'initial_cash_cny': initial, 'final_nav_cny': final_nav,
            'pnl_by_regime_cny': totals, 'trend_income_cny': totals['up'],
            'trend_income_over_initial_cash': totals['up'] / initial,
            'year': years, 'instrument': instruments, 'episodes': episodes,
            'coverage': {'account_sessions': int(len(book)), 'instrument_sessions': count,
                         'opportunity_pool_scope': ('observed_native_pnl_symbols_only' if symbols is None else
                                                    'declared_account_assets_plus_native_pnl'),
                         'opportunity_symbols': sorted(set(rows.ts_code)),
                         'known_instrument_sessions': known, 'unknown_instrument_sessions': count - known,
                         'known_instrument_session_fraction': known / count if count else None,
                         'held_instrument_sessions': int(rows.held.sum()),
                         'cash_only_sessions': int(book.position_count.eq(0).sum())}}
