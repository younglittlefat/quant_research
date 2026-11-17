"""Project an admitted FIRE market and append observed execution inputs.

The historical cells and events are immutable.  This narrow preparation is for
an explicitly frozen carrier set, not a new general market-data service.
"""
from copy import deepcopy
from pathlib import Path

import numpy as np
import pandas as pd

from quant_research.adapters.market_inputs import stock_actions
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref


def _reference(path):
    path = Path(path).resolve()
    return {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def _response(ref, workspace):
    body = read_json(verify_ref(ref, workspace))
    require(body.get('code') == 0 and isinstance(body.get('data'), dict), 'source RPC failed')
    data = body['data']
    return pd.DataFrame(data['items'], columns=data['fields'])


def retain_bank_daily(query, *, codes, start, end, destination):
    """Retain the same bank price/amount fields used by monthly feature recipes."""
    root = Path(destination)
    require(not root.exists() and codes and len(codes) == len(set(codes)), 'invalid bank daily retention')
    sql = ("SELECT ts_code,trade_date,close_price,amount FROM instrument_daily WHERE data_type='stock' "
           "AND ts_code IN ("+','.join(['%s']*len(codes))+") AND trade_date BETWEEN %s AND %s ORDER BY trade_date,ts_code")
    params = (*codes, pd.Timestamp(start).strftime('%Y%m%d'), pd.Timestamp(end).strftime('%Y%m%d'))
    frame = query(sql, params)
    require(isinstance(frame, pd.DataFrame), 'bank daily query must return a DataFrame')
    root.mkdir(parents=True)
    path = root/'daily.parquet'
    frame.to_parquet(path, index=False)
    from datetime import datetime, timezone
    write_json(root/'source.json', {'sql': sql, 'params': list(params), 'ref': _reference(path),
        'rows': len(frame), 'retained_at': datetime.now(timezone.utc).isoformat(),
        'visibility': 'retained_database_version_not_first_publication'})
    return _reference(path)


def freeze_bank_selection_inputs(*, daily_ref, basic_capture_ref, listed_ref,
                                dividend_ref, calendar_ref, base_targets_ref, destination,
                                dividend_details=False):
    """Normalize retained bank observations for the ordinary signal input reader.

    This does not rank banks or admit company actions. Daily amount is converted
    from the official CNY-thousand unit; source rows and stable dividend order
    remain bound by their references. Financial transforms stay in signals.fire.
    """
    from quant_research_signal_runtime.emn_inputs import official_frame

    workspace, root = Path.cwd(), Path(destination)
    require(not root.exists(), 'bank input destination already exists')
    references = {'daily': daily_ref, 'basic_capture': basic_capture_ref,
                  'listed': listed_ref, 'dividends': dividend_ref, 'calendar': calendar_ref,
                  'base_targets': base_targets_ref}
    for ref in references.values():
        verify_ref(ref, workspace)
    def captured(ref, endpoint):
        body = read_json(verify_ref(ref, workspace))
        parts = []
        for row in body['rows']:
            if row['request']['api_name'] != endpoint:
                continue
            frame = official_frame({'response_ref': row['ref'], 'request': row['request']}, workspace=workspace)
            require(len(frame) == row['rows'], 'bank capture row count changed')
            parts.append(frame)
        require(parts, 'bank capture missing endpoint', endpoint=endpoint)
        result = pd.concat(parts, ignore_index=True)
        require(not result.duplicated(['trade_date', 'ts_code']).any(), 'bank capture pages overlap')
        result['trade_date'] = pd.to_datetime(result.trade_date, format='%Y%m%d')
        return result
    daily = pd.read_parquet(verify_ref(daily_ref, workspace)).rename(columns={'close_price': 'close'})
    require(not daily.duplicated(['trade_date', 'ts_code']).any(), 'duplicate retained bank daily quote')
    daily['trade_date'] = pd.to_datetime(daily.trade_date, format='%Y%m%d')
    basic = captured(basic_capture_ref, 'daily_basic')
    daily = daily[['trade_date', 'ts_code', 'close', 'amount']].merge(
        basic[['trade_date', 'ts_code', 'pb', 'dv_ttm']], on=['trade_date', 'ts_code'], how='outer', validate='one_to_one')
    for field in ('close', 'amount', 'pb', 'dv_ttm'):
        daily[field] = pd.to_numeric(daily[field], errors='raise')
    daily['amount'] *= 1000.
    listed = pd.DataFrame(read_json(verify_ref(listed_ref, workspace))['rows'])[['ts_code', 'list_date']]
    listed['list_date'] = pd.to_datetime(listed.list_date, format='%Y%m%d')
    div = pd.DataFrame(read_json(verify_ref(dividend_ref, workspace))['rows'])
    div_dates = ['ann_date']
    div_numbers = ['cash_div_tax', 'cash_div']
    div_fields = ['ts_code', *div_dates, *div_numbers]
    if dividend_details:
        div_dates += ['end_date', 'imp_ann_date', 'record_date', 'ex_date', 'pay_date', 'div_listdate']
        div_numbers += ['stk_div', 'stk_bo_rate', 'stk_co_rate']
        div_fields = ['id', 'ts_code', 'div_proc', *div_dates, *div_numbers]
    require(set(div_fields) <= set(div.columns), 'retained dividend detail fields missing')
    div = div[div_fields].copy()
    for field in div_dates:
        div[field] = pd.to_datetime(div[field], format='%Y%m%d', errors='coerce')
    for field in div_numbers:
        div[field] = pd.to_numeric(div[field], errors='raise')
    cal = _response(calendar_ref, workspace)
    days = pd.DatetimeIndex(pd.to_datetime(cal.loc[cal.is_open.eq(1), 'cal_date'], format='%Y%m%d')).sort_values()
    require(days.is_unique and len(days) and daily.trade_date.max() == days[-1], 'bank input cutoff differs')
    # Keep the original observed-history start. Earlier calendar rows remain
    # useful for defining genuine 60-session gaps but never invent daily inputs.
    forms = pd.Series(days, index=days).groupby(days.to_period('M')).last()
    forms = forms.loc[forms.index < days[-1].to_period('M')]
    forms = forms.loc[forms >= daily.trade_date.min()]
    root.mkdir(parents=True)
    refs, formats = {}, {}
    for name, frame, dates in [('bank_daily', daily, ['trade_date']), ('bank_listed', listed, ['list_date']),
                               ('bank_dividends', div, div_dates)]:
        path = root/(name+'.parquet')
        frame.to_parquet(path, index=False)
        refs[name], formats[name] = _reference(path), {'format': 'parquet', 'dates': dates}
    for name, sequence in [('calendar', days), ('formation_dates', forms)]:
        path = root/(name+'.json')
        write_json(path, [str(pd.Timestamp(day).date()) for day in sequence])
        refs[name], formats[name] = _reference(path), {'format': 'json'}
    refs['base_targets'], formats['base_targets'] = base_targets_ref, {'format': 'parquet', 'dates': ['formation_date']}
    result = {'references': refs, 'formats': formats,
              'limitations': ['retained_versions_not_first_publication', 'current_bank_list_with_dated_listing_filter',
                              'missing_dividend_amount_zero_is_legacy_feature_rule_not_no_event_proof']}
    write_json(root/'view.json', result)
    write_json(root/'source-lineage.json', {'source_refs': references, 'rows': len(daily),
        'formations': len(forms), 'amount_unit': 'CNY; official amount multiplied by 1000',
        'status': 'input_normalization_not_execution_admission'})
    return result


def freeze_execution_market(parent_root, *, codes, calendar_ref, receipts_ref, destination):
    """Retain the old cash book; append complete, raw official quote sessions.

    Every selected stock/fund needs quote and distribution replies; every stock
    also needs limit and suspension replies.  Empty distribution replies are
    preserved evidence, not inferred from an absent file.  New ADV is prior-row
    20-observation amount in CNY; observed vintage precision differences are
    reported and never overwrite historical capacity values.
    """
    workspace, root = Path.cwd(), Path(destination)
    require(not root.exists(), 'execution market destination already exists')
    old = Snapshot(Path(parent_root)/'fire')
    source = read_json(old.root/'market.json')
    require(codes and len(set(codes)) == len(codes) and set(codes) <= set(source['codes']),
            'projection needs distinct existing carriers')
    stocks = set(codes) & set(source['stocks'])
    require(stocks and stocks != set(codes), 'FIRE projection needs its declared stock and fund carriers')
    calendar = _response(calendar_ref, workspace)
    require(set(calendar.exchange) == {'SSE'} and not calendar.cal_date.duplicated().any(),
            'invalid official SSE calendar')
    sessions = pd.DatetimeIndex(pd.to_datetime(calendar.loc[calendar.is_open.eq(1), 'cal_date'], format='%Y%m%d')).sort_values()
    old_dates = pd.DatetimeIndex(source['calendar'])
    require(sessions.max() > old_dates.max() and
            old_dates[old_dates >= sessions.min()].equals(sessions[sessions <= old_dates.max()]),
            'official calendar differs from historical execution sessions')
    tail = sessions[sessions > old_dates.max()]
    days = old_dates.append(tail)
    receipts = read_json(verify_ref(receipts_ref, workspace))
    by_request = {(row['api_name'], row['params']['ts_code']): row for row in receipts}
    require(len(by_request) == len(receipts), 'duplicate execution source request')
    frames, overlap = {}, []
    for code in codes:
        for endpoint in (('daily', 'dividend', 'stk_limit', 'suspend_d') if code in stocks else
                         ('fund_daily', 'fund_div')):
            receipt = by_request.get((endpoint, code))
            require(receipt is not None and receipt.get('response_code') == 0, 'missing successful source reply')
            frame = _response(receipt['ref'], workspace)
            require(len(frame) == receipt['rows'] and len(frame) < 1000 and
                    (frame.empty or set(frame.ts_code) == {code}), 'source page incomplete or identity differs')
            frames[endpoint, code] = frame
    columns = [source['codes'].index(code) for code in codes]
    arrays = {}
    with np.load(old.root/'quotes.npz', allow_pickle=False) as loaded:
        for field in loaded.files:
            original = loaded[field][:, columns]
            arrays[field] = np.concatenate([original, np.full((len(tail), len(codes)), np.nan)])
            require(np.array_equal(arrays[field][:len(old_dates)], original, equal_nan=True),
                    'historical execution projection changed')
    suspensions = {(pd.Timestamp(day), code) for day, code in source['suspensions'] if code in codes}
    for index, code in enumerate(codes):
        quote = frames['daily' if code in stocks else 'fund_daily', code].copy()
        quote['trade_date'] = pd.to_datetime(quote.trade_date, format='%Y%m%d')
        quote = quote.sort_values('trade_date').rename(columns={'vol': 'volume'})
        require(not quote.trade_date.duplicated().any(), 'duplicate raw execution quote')
        quote['adv20'] = (pd.to_numeric(quote.amount)*1000).rolling(20, min_periods=20).mean().shift(1)
        shared = quote.loc[quote.trade_date.isin(old_dates)].set_index('trade_date')
        old_rows = old_dates.get_indexer(shared.index)
        for field in ('open', 'close', 'pre_close', 'volume', 'adv20'):
            original, current = arrays[field][old_rows, index], shared[field].to_numpy(float)
            equal = np.array_equal(original, current, equal_nan=True)
            overlap.append({'code': code, 'field': field, 'rows': len(shared), 'exact': equal,
                'historical_cells_replaced': 0,
                'max_abs_finite_difference': float(np.nanmax(np.abs(original-current)))})
            if field in ('open', 'close', 'pre_close'):
                require(equal, 'overlapping raw execution source changed', code=code, field=field)
        selected = quote.set_index('trade_date').reindex(tail)
        require(np.isfinite(selected[['open', 'close', 'pre_close', 'volume', 'adv20']].to_numpy(float)).all()
                and selected[['open', 'close', 'pre_close', 'adv20']].gt(0).all().all()
                and selected.volume.ge(0).all(), 'execution tail has missing/invalid quote or capacity')
        for field in ('open', 'close', 'pre_close', 'volume', 'adv20'):
            arrays[field][len(old_dates):, index] = selected[field].to_numpy(float)
        if code in stocks:
            limits = frames['stk_limit', code].copy()
            limits.trade_date = pd.to_datetime(limits.trade_date, format='%Y%m%d')
            require(not limits.trade_date.duplicated().any(), 'duplicate stock limit')
            limits = limits.set_index('trade_date').reindex(tail)
            require(np.isfinite(limits[['up_limit', 'down_limit']].to_numpy(float)).all()
                    and limits.down_limit.gt(0).all() and limits.up_limit.gt(limits.down_limit).all(),
                    'missing or invalid official stock limit')
            for field in ('up_limit', 'down_limit'):
                arrays[field][len(old_dates):, index] = limits[field].to_numpy(float)
            halted = frames['suspend_d', code]
            # Nonempty intervals need their actual duration/resumption semantics;
            # this finite preparation must not turn an interval into one day.
            require(halted.empty, 'nonempty suspension history requires interval admission')
    actions = [deepcopy(event) for event in source['actions'] if event['ts_code'] in codes]
    raw_dividends = pd.concat([frames['dividend', code] for code in sorted(stocks)], ignore_index=True)
    ex_dates = pd.to_datetime(raw_dividends.ex_date, format='%Y%m%d', errors='coerce')
    new_events, issues = stock_actions(raw_dividends.loc[ex_dates > old_dates.max()], days, stocks)
    require(not issues,
            'stock distribution source contains unresolved fiscal events')
    require(all(event['record_date'] > old_dates.max() for event in new_events),
            'new dividend crosses historical frozen record date')
    actions.extend(new_events)
    for code in set(codes)-stocks:
        distributions = frames['fund_div', code]
        if not distributions.empty:
            ex = pd.to_datetime(distributions.ex_date, format='%Y%m%d', errors='coerce')
            require(not ex.between(tail.min(), tail.max()).any(),
                    'new fund distribution requires per-unit/event admission', code=code)
        index = codes.index(code)
        require(np.array_equal(arrays['pre_close'][len(old_dates):, index],
                               arrays['close'][len(old_dates)-1:-1, index]),
                'fund tail has an unadmitted price-basis action', code=code)
    market = {**deepcopy(source), 'calendar': [str(day.date()) for day in days], 'codes': list(codes),
        'stocks': sorted(stocks), 'actions': actions,
        'action_issues': [issue for issue in source['action_issues'] if any(code in str(issue) for code in codes)],
        'suspensions': [[str(day.date()), code] for day, code in sorted(suspensions)],
        'delisted': {key: value for key, value in source['delisted'].items() if key in codes},
        'pauses': {key: value for key, value in source['pauses'].items() if key in codes}}
    fire_root, stock_root = root/'fire', root/'stocks'
    fire_root.mkdir(parents=True); stock_root.mkdir()
    write_json(fire_root/'market.json', market)
    np.savez_compressed(fire_root/'quotes.npz', **arrays)
    base = pd.read_parquet(old.root/'base_targets.parquet')
    require(set(base.ts_code) <= set(codes), 'Base target stream leaves projected carrier set')
    base.to_parquet(fire_root/'base_targets.parquet', index=False)
    quote_rows = []
    for code in sorted(stocks):
        index = codes.index(code)
        frame = pd.DataFrame({field: values[:, index] for field, values in arrays.items()})
        frame['trade_date'], frame['ts_code'] = days, code
        frame['is_suspended'] = [(day, code) in suspensions for day in days]
        quote_rows.append(frame)
    pd.concat(quote_rows, ignore_index=True).to_parquet(stock_root/'quotes.parquet', index=False)
    raw_dividends.to_parquet(stock_root/'dividend.parquet', index=False)
    evidence = {'parent_manifest_ref': _reference(old.root/'manifest.json'), 'codes': codes,
        'calendar_ref': calendar_ref, 'receipts_ref': receipts_ref, 'overlap': overlap,
        'historical_values_and_events_preserved': True, 'new_events': new_events,
        'new_adv_rule': 'amount_CNY_thousands * 1000; rolling20 actual rows; shift1',
        'visibility': 'retained source versions; no first-publication claim'}
    write_json(root/'preparation.json', evidence)
    for domain, entries in [('fire', {'market.json': 'market.json', 'quotes.npz': 'quotes.npz',
                                     'base_targets.parquet': 'base_targets.parquet'}),
                            ('stocks', {'quotes': 'quotes.parquet', 'dividend': 'dividend.parquet'})]:
        directory = root/domain
        write_json(directory/'manifest.json', {'schema': 'quant_snapshot.v1', 'domain': domain,
            'entries': {key: {'file': name, 'sha256': file_hash(directory/name)} for key, name in entries.items()},
            'preparation_ref': _reference(root/'preparation.json'),
            'limitations': ['Finite declared FIRE carrier set; no financial-feature universe or first-publication claim.']})
        Snapshot(directory)
    return _reference(root/'preparation.json')
