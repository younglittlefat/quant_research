"""Report-row EPS revisions on a historical-name, formation-visible midcap pool."""
import numpy as np
import pandas as pd

from quant_research_signals.model import Calculation, require


def amount_average(values):
    return pd.to_numeric(values, errors='coerce').rolling(20, min_periods=15).mean()


def execution_capacity(daily):
    """Native stock capacity in CNY, visible from the preceding observation."""
    frame = daily.reset_index(drop=True).sort_values(['ts_code', 'trade_date'], kind='stable')
    amount = pd.to_numeric(frame.amount, errors='coerce') * 1000.
    capacity = amount.groupby(frame.ts_code, sort=False).transform(
        lambda values: values.rolling(20, min_periods=20).mean().shift(1))
    return pd.Series(capacity.reindex(range(len(daily))).to_numpy(), index=daily.index, name='adv20')


def price_panel(daily, observation_offsets):
    """Original observed-row price arithmetic with explicit pre-window counts."""
    frame = daily.copy().sort_values(['ts_code', 'trade_date'], kind='stable').reset_index(drop=True)
    require(not frame.duplicated(['trade_date', 'ts_code']).any(), 'duplicate raw stock observation')
    offsets = frame.ts_code.map(observation_offsets)
    require(offsets.notna().all() and offsets.ge(0).all(), 'missing original observation-count anchor')
    for field in ('close_price', 'adj_factor', 'amount'):
        frame[field] = pd.to_numeric(frame[field], errors='coerce')
    frame['adjusted_close'] = frame.close_price * frame.adj_factor
    grouped = frame.groupby('ts_code', sort=False)
    frame['obs_count_to_date'] = grouped.cumcount() + 1 + offsets.astype(int)
    observed_close = grouped.adjusted_close.ffill()
    frame['ret_60'] = observed_close / observed_close.groupby(frame.ts_code, sort=False).shift(60) - 1.
    frame['amount_ma20'] = grouped.amount.transform(amount_average)
    return frame


def formations(calendar, *, anchor, step=20):
    days = pd.DatetimeIndex(calendar)
    require(days.is_unique and days.is_monotonic_increasing, 'invalid EMN calendar')
    require(type(step) is int and step > 0 and pd.Timestamp(anchor) in days,
            'EMN phase needs its observed anchor and positive session interval')
    return days[(np.arange(len(days)) - days.get_loc(pd.Timestamp(anchor))) % step == 0]


def midcap(panel, names, instruments, *, rank_min=301, rank_max=1800):
    """Current name/status and future exit fields never participate in eligibility."""
    require(0 < rank_min <= rank_max, 'invalid midcap rank interval')
    frame = panel.copy().sort_values(['trade_date', 'ts_code'], kind='stable')
    require(not frame.duplicated(['trade_date', 'ts_code']).any(), 'duplicate EMN panel key')
    require(not instruments.ts_code.duplicated().any(), 'duplicate EMN instrument lifecycle')
    lifecycle_fields = ['ts_code', 'list_date', 'delist_date'] + [field for field in
        ('symbol_start_date', 'symbol_end_date') if field in instruments]
    frame = frame.merge(instruments[lifecycle_fields], on='ts_code', how='left',
                        validate='many_to_one')
    market_value = frame.db_circ_mv.combine_first(frame.circ_mv)
    legal = (frame.ts_code.str.endswith(('.SH', '.SZ')) & frame.obs_count_to_date.ge(252)
             & frame.amount_ma20.ge(20000.) & market_value.gt(0) & frame.adjusted_close.gt(0)
             & frame.is_suspended.eq(0))
    frame = frame.loc[legal].copy()
    frame['circ_mv_ref'] = market_value.loc[legal]
    require(frame.list_date.notna().all(), 'eligible EMN stock lacks listing-date evidence')
    frame = frame[frame.list_date.le(frame.trade_date)
                  & (frame.delist_date.isna() | frame.delist_date.gt(frame.trade_date))].copy()
    for field, start in (('symbol_start_date', True), ('symbol_end_date', False)):
        if field in frame:
            active = frame[field].le(frame.trade_date) if start else frame[field].gt(frame.trade_date)
            frame = frame[frame[field].isna() | active].copy()
    rows = []
    for day, group in frame.groupby('trade_date', sort=True):
        visible = names[names.start_date.le(day) & names.available_at.le(day + pd.Timedelta(hours=23, minutes=59))]
        visible = visible.sort_values(['ts_code', 'start_date', 'available_at'], kind='stable')
        latest = visible.drop_duplicates('ts_code', keep='last').set_index('ts_code')
        historical = group.ts_code.map(latest['name'])
        require(historical.notna().all(), 'eligible EMN stock lacks visible historical-name evidence')
        group = group.loc[~historical.str.contains('ST|退', regex=True)].copy()
        group['historical_name'] = historical.loc[group.index]
        group = group.sort_values(['circ_mv_ref', 'ts_code'], ascending=[False, True], kind='stable')
        group['circ_mv_rank_desc'] = np.arange(1, len(group) + 1)
        rows.append(group[group.circ_mv_rank_desc.between(rank_min, rank_max)])
    return pd.concat(rows, ignore_index=True) if rows else frame.assign(
        historical_name=pd.Series(dtype=str), circ_mv_rank_desc=pd.Series(dtype=int))


def features(universe, reports):
    """Means count every report row, including distinct forecasts for one quarter."""
    require(not reports.report_key.duplicated().any(), 'duplicate report identity requires source adjudication')
    chunks = []
    for day, group in universe.groupby('trade_date', sort=True):
        visible = reports[reports.report_date.lt(day)
                          & reports.available_at.le(day + pd.Timedelta(hours=23, minutes=59))
                          & reports.report_date.ge(day - pd.Timedelta(days=120))]
        recent = visible[visible.report_date.ge(day - pd.Timedelta(days=60))].groupby('ts_code').eps.mean()
        previous = visible[visible.report_date.lt(day - pd.Timedelta(days=60))].groupby('ts_code').eps.mean()
        group = group.copy()
        group['r60_eps'] = group.ts_code.map(recent)
        group['p60_eps'] = group.ts_code.map(previous)
        group['eps_rev_60'] = group.r60_eps - group.p60_eps
        chunks.append(group)
    frame = pd.concat(chunks, ignore_index=True) if chunks else universe.assign(
        r60_eps=pd.Series(dtype=float), p60_eps=pd.Series(dtype=float), eps_rev_60=pd.Series(dtype=float))
    for name in ('eps_rev_60', 'ret_60'):
        values = pd.to_numeric(frame[name], errors='coerce').replace([np.inf, -np.inf], np.nan)
        by_day = values.groupby(frame.trade_date)
        frame['z_' + name] = (values - by_day.transform('mean')) / by_day.transform('std').replace(0, np.nan)
    frame['score'] = (frame.z_eps_rev_60 - .2 * frame.z_ret_60).replace([np.inf, -np.inf], np.nan)
    return frame


def prepare(values, *, window, anchor, step=20, rank_min=301, rank_max=1800):
    calendar = pd.DatetimeIndex(values['calendar'])
    start, end = pd.Timestamp(window['start']), pd.Timestamp(window['end'])
    require(start in calendar and end in calendar and start < end, 'EMN window leaves source calendar')
    dates = formations(calendar, anchor=anchor, step=step)
    earliest = calendar[max(0, calendar.get_loc(start) - 2)]
    dates = dates[(dates >= earliest) & (dates <= end)]
    panel = values['panel'][values['panel'].trade_date.isin(dates)].copy()
    require(dates.isin(pd.DatetimeIndex(panel.trade_date.unique())).all(), 'missing EMN formation panel')
    universe = midcap(panel, values['names'], values['instruments'], rank_min=rank_min, rank_max=rank_max)
    require(dates.isin(pd.DatetimeIndex(universe.trade_date.unique())).all(), 'empty EMN formation universe')
    return {'features': features(universe, values['reports']), 'decisions': dates, 'calendar': calendar,
            'window': dict(window)}


def build(values, *, selection='eps_revision', role='candidate', top_n=50):
    require(selection in ('eps_revision', 'size_stratified', 'eps_removed', 'reverse_eps_revision'),
            'unknown EMN selection')
    require(type(top_n) is int and top_n > 0, 'invalid EMN portfolio size')
    frame, dates = values['features'], pd.DatetimeIndex(values['decisions'])
    targets, receipts = [], []
    for day, group in frame.groupby('trade_date', sort=True):
        finite = group[np.isfinite(group.score)].copy()
        if selection == 'size_stratified':
            require(len(group) >= top_n, 'EMN reference has fewer stocks than fixed size strata')
            ordered = group.sort_values(['circ_mv_ref', 'ts_code'], ascending=[False, True], kind='stable')
            positions = np.floor((np.arange(top_n) + .5) * len(ordered) / top_n).astype(int)
            chosen = ordered.iloc[positions]
        else:
            ordering = finite.assign(selection_score=-.2 * finite.z_ret_60 if selection == 'eps_removed'
                                     else finite.score)
            chosen = ordering.sort_values(['selection_score', 'ts_code'],
                ascending=[selection == 'reverse_eps_revision', True], kind='stable').head(top_n)
        # No finite score is an observed no-instruction day. Existing holdings continue.
        if len(chosen):
            targets.extend({'formation_date': day, 'ts_code': row.ts_code, 'target_weight': 1. / len(chosen),
                            'available_at': day, 'score': np.nan if selection == 'size_stratified' else row.score}
                           for row in chosen.itertuples())
        receipts.append({'formation_date': day, 'source_qualified': len(group), 'finite_scores': len(finite),
                         'selected': len(chosen), 'target_gross': 1. if len(chosen) else 0.,
                         'status': 'formed' if len(chosen) else 'no_instruction',
                         'normal_execution_in_window': values['calendar'].get_loc(day) + 1
                             <= values['calendar'].get_loc(pd.Timestamp(values['window']['end'])),
                         'delay_execution_in_window': values['calendar'].get_loc(day) + 2
                             <= values['calendar'].get_loc(pd.Timestamp(values['window']['end']))})
    require(len(dates) > 0, 'EMN cohort has no scheduled formation')
    columns = ['formation_date', 'ts_code', 'target_weight', 'available_at', 'score']
    implementation = {'version': 2, 'signal_start': str(dates[0].date()),
                      'required_instruments': [], 'participation': {}}
    target_frame = pd.DataFrame(targets, columns=columns)
    target_frame['formation_date'] = pd.to_datetime(target_frame.formation_date)
    target_frame['target_weight'] = target_frame.target_weight.astype(float)
    return Calculation({role: target_frame}, dates,
                       {role: pd.DataFrame(receipts)}, implementation,
                       {'selection': selection, 'score': 'z(eps_rev_60)-0.2*z(ret_60)',
                        'standard_deviation_ddof': 1, 'report_windows': '60 natural days each'})
