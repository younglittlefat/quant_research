"""Bounded source reads and explicit date/visibility normalization for EMN."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

from quant_research.continuity.contracts import require, verify_ref


LIMITATIONS = (
    'report_date plus one calendar day is a visibility proxy, without first-publication vintage certification',
    'historical names and listing/delisting dates are current source revisions of dated events',
    'report-row means mix forecast quarters exactly as the original EPS-revision formula',
)


def _require_requested_fields(body, fields):
    # Tushare can return code=0 after silently dropping unknown field names.
    # An empty result still needs its requested schema to prove an empty query.
    requested = {name.strip() for name in fields.split(',') if name.strip()}
    returned = (body.get('data') or {}).get('fields')
    available = set(returned) if isinstance(returned, list) else set()
    require(requested <= available, 'official source reply omitted requested fields',
            missing_fields=sorted(requested-available))


def capture_official(api, params, fields, *, token_path, destination, timeout=25, max_bytes=32 << 20):
    """Capture one bounded Tushare reply without persisting request credentials."""
    require(api in ('report_rc', 'stock_basic', 'namechange', 'daily', 'daily_basic', 'adj_factor',
                    'stk_limit', 'suspend_d', 'dividend', 'trade_cal', 'fund_daily', 'fund_adj',
                    'etf_limit', 'fund_div', 'index_daily'), 'unsupported official source endpoint')
    require(0 < timeout <= 25 and max_bytes > 0, 'invalid EMN source request bound')
    path = Path(destination)
    receipt_path = path.with_suffix('.receipt.json')
    request_identity = {'api_name': api, 'parameters': params, 'fields': fields}
    if receipt_path.exists():
        receipt = json.loads(receipt_path.read_bytes())
        require(receipt['request'] == request_identity, 'captured source request differs')
        require(receipt.get('response_code') == 0 and receipt.get('response_ref'),
                'earlier source attempt failed; preserve it and use a new explicit attempt path')
        captured = verify_ref(receipt['response_ref'], Path.cwd())
        _require_requested_fields(json.loads(captured.read_bytes()), fields)
        return receipt
    require(not path.exists(), 'source response exists without its capture receipt')
    path.parent.mkdir(parents=True, exist_ok=True)
    token = Path(token_path).read_text(encoding='utf8').strip()
    payload = json.dumps({'api_name': api, 'token': token, 'params': params, 'fields': fields}).encode('utf8')
    request = Request('http://api.tushare.pro', data=payload, headers={'Content-Type': 'application/json'})
    receipt = {'request': request_identity, 'retrieved_at': datetime.now(timezone.utc).isoformat()}
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read(max_bytes+1)
        require(len(data) <= max_bytes, 'official source response exceeds byte bound')
        body = json.loads(data)
        path.write_bytes(data)
        receipt['response_ref'] = {'path': str(path.resolve()), 'sha256': hashlib.sha256(data).hexdigest(),
                                   'bytes': len(data)}
        receipt['response_code'] = body.get('code')
        receipt['rows'] = len((body.get('data') or {}).get('items') or [])
        if receipt['response_code'] == 0:
            _require_requested_fields(body, fields)
    except Exception as exc:
        receipt['error_type'] = type(exc).__name__
        receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
        raise
    receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    require(receipt['response_code'] == 0, 'official source RPC failed', api=api)
    return receipt


def official_frame(receipt, *, workspace):
    body = json.loads(verify_ref(receipt['response_ref'], workspace).read_bytes())
    require(body.get('code') == 0 and isinstance(body.get('data'), dict), 'invalid official source reply')
    _require_requested_fields(body, receipt.get('request', receipt).get('fields', ''))
    data = body['data']
    return pd.DataFrame(data['items'] or [], columns=data['fields'])


def report_identity(frame):
    """Reproduce the retained table's six-field MD5 publication key."""
    frame = frame.copy()
    lengths = {'ts_code': 20, 'report_date': 8, 'org_name': 128, 'author_name': 128,
               'quarter': 16, 'report_title': 512}
    for field, limit in lengths.items():
        frame[field] = frame[field].map(lambda value: '' if pd.isna(value) else str(value)[:limit])
    frame['report_key'] = [hashlib.md5('|'.join(row).encode('utf8')).hexdigest()
                           for row in frame[list(lengths)].itertuples(index=False, name=None)]
    require(not frame.report_key.duplicated().any(), 'official report page union repeats publication identities')
    return frame


def restore_symbol_metadata(raw, changes, *, workspace):
    """Restore dated old-symbol metadata from an evidenced one-for-one code change.

    This only restores source eligibility. The account still requires its actual
    position/FIFO continuity at the effective session when an old symbol is held.
    """
    result = {name: frame.copy() for name, frame in raw.items()}
    instruments, names = result['instruments'], result['names']
    for change in changes:
        verify_ref(change['document_ref'], workspace)
        require(change.get('quantity_ratio') == [1, 1], 'metadata restoration requires one-for-one code continuity')
        old, new = change['old_code'], change['new_code']
        effective = pd.Timestamp(change['effective_date'])
        require(pd.Timestamp(change['announcement_date']) < effective, 'code-change announcement must precede activation')
        require(not instruments.ts_code.eq(old).any(), 'old symbol metadata already exists; adjudicate conflicting sources')
        successor = instruments[instruments.ts_code.eq(new)]
        require(len(successor) == 1, 'code successor lacks unique lifecycle evidence')
        for field in ('symbol_start_date', 'symbol_end_date'):
            if field not in instruments:
                instruments[field] = pd.NaT
        instruments.loc[instruments.ts_code.eq(new), 'symbol_start_date'] = effective
        predecessor = successor.copy()
        predecessor['ts_code'] = old
        predecessor['symbol_start_date'] = pd.NaT
        predecessor['symbol_end_date'] = pd.Series(effective, index=predecessor.index, dtype='datetime64[ns]')
        instruments = pd.concat([instruments, predecessor], ignore_index=True)
        require(not names.ts_code.eq(old).any(), 'old symbol historical names already exist')
        history = names[names.ts_code.eq(new) & _dates(names.start_date).lt(effective)].copy()
        require(not history.empty, 'code successor lacks pre-change historical names')
        history['ts_code'] = old
        names = pd.concat([names, history], ignore_index=True)
    result['instruments'], result['names'] = instruments, names
    return result


def _dates(series):
    text = series.astype('string').str.replace('-', '', regex=False).str.slice(0, 8)
    return pd.to_datetime(text, format='%Y%m%d', errors='coerce')


def normalize(raw, calendar, *, report_visibility, missing_name_announcement='reject'):
    require(report_visibility == 'report_date_next_calendar_day_proxy', 'EMN report visibility must be explicit')
    require(missing_name_announcement in ('reject', 'effective_date_proxy'), 'unknown name announcement policy')
    values = {name: frame.copy() for name, frame in raw.items()}
    for key, fields in {'panel': ('trade_date',), 'reports': ('report_date',),
                        'instruments': ('list_date', 'delist_date'),
                        'names': ('start_date', 'ann_date')}.items():
        for field in fields:
            values[key][field] = _dates(values[key][field])
        values[key]['ts_code'] = values[key].ts_code.astype(str).str.strip()
    for field in ('symbol_start_date', 'symbol_end_date'):
        if field in values['instruments']:
            values['instruments'][field] = _dates(values['instruments'][field])
    for field in ('adjusted_close', 'obs_count_to_date', 'amount_ma20', 'circ_mv', 'db_circ_mv',
                  'ret_60', 'is_suspended'):
        values['panel'][field] = pd.to_numeric(values['panel'][field], errors='coerce').replace(
            [np.inf, -np.inf], np.nan)
    values['reports']['eps'] = pd.to_numeric(values['reports'].eps, errors='coerce').replace(
        [np.inf, -np.inf], np.nan)
    reports = values['reports']
    require(reports[['report_key', 'ts_code', 'report_date']].notna().all().all(), 'invalid report event identity')
    reports['available_at'] = reports.report_date + pd.Timedelta(days=1)
    names = values['names']
    require(names[['ts_code', 'name', 'start_date']].notna().all().all(), 'invalid historical name event')
    names['available_at'] = names.ann_date
    if missing_name_announcement == 'effective_date_proxy':
        names['available_at'] = names.available_at.fillna(names.start_date)
    conflicts = names.groupby(['ts_code', 'start_date', 'available_at']).name.nunique()
    require(conflicts.le(1).all(), 'conflicting historical-name versions')
    require(not values['instruments'].ts_code.duplicated().any(), 'duplicate stock lifecycle source')
    values['calendar'] = pd.DatetimeIndex(calendar)
    return values


def _frame(cursor, sql, parameters, max_rows):
    cursor.execute(sql+' LIMIT %s', (*parameters, max_rows+1))
    return pd.DataFrame(cursor.fetchall(), columns=[item[0] for item in cursor.description])


def load_sources(connection, *, formation_dates, max_rows):
    """Read existing materializations with no writes or source-collection side effects.

    Missing materialized tail dates fail explicitly. A separately admitted tail
    source can be concatenated before normalization under its own frozen reference.
    """
    dates = pd.DatetimeIndex(formation_dates)
    require(len(dates) > 0 and dates.is_unique and dates.is_monotonic_increasing, 'invalid source formation dates')
    require(type(max_rows) is int and max_rows > 0, 'EMN source row budget required')
    compact = dates.strftime('%Y%m%d').tolist()
    placeholders = ','.join(['%s'] * len(compact))
    with connection.cursor() as cursor:
        panel = _frame(cursor, f'''SELECT p.trade_date,p.ts_code,p.adjusted_close,p.obs_count_to_date,
            p.amount_ma20,p.circ_mv,p.ret_60,p.is_suspended,b.circ_mv AS db_circ_mv
            FROM research_stock_daily_panel p LEFT JOIN stock_daily_basic b
              ON b.ts_code=p.ts_code AND b.trade_date=p.trade_date
            WHERE p.trade_date IN ({placeholders}) ORDER BY p.trade_date,p.ts_code''', tuple(compact), max_rows)
        require(len(panel) <= max_rows, 'EMN source row budget exceeded')
        found = pd.DatetimeIndex(_dates(panel.trade_date).unique())
        require(dates.isin(found).all(), 'materialized EMN formation tail is incomplete')
        reports = _frame(cursor, '''SELECT report_key,ts_code,report_date,eps,create_time,created_at,updated_at
            FROM tushare_report_rc WHERE report_date >= %s AND report_date < %s
            ORDER BY report_date,ts_code,report_key''',
            ((dates[0] - pd.Timedelta(days=120)).strftime('%Y%m%d'), compact[-1]), max_rows-len(panel))
        require(len(panel) + len(reports) <= max_rows, 'EMN source row budget exceeded')
        names = _frame(cursor, '''SELECT source_hash,ts_code,name,start_date,end_date,ann_date,change_reason
            FROM research_emn52_namechange WHERE start_date <= %s ORDER BY ts_code,start_date,ann_date,source_hash''',
            (compact[-1],), max_rows-len(panel)-len(reports))
        require(len(panel)+len(reports)+len(names) <= max_rows, 'EMN source row budget exceeded')
        instruments = _frame(cursor, '''SELECT ts_code,list_date,delist_date FROM instrument_basic
            WHERE data_type='stock' ORDER BY ts_code''', (), max_rows-len(panel)-len(reports)-len(names))
    result = {'panel': panel, 'reports': reports, 'names': names, 'instruments': instruments}
    require(sum(len(frame) for frame in result.values()) <= max_rows, 'EMN source row budget exceeded')
    return result


def load_price_history(connection, *, start, end, max_rows):
    """Read the original materializer's raw-price/daily-basic inner-join domain."""
    require(start <= end and type(max_rows) is int and max_rows > 0, 'invalid bounded price history request')
    with connection.cursor() as cursor:
        frame = _frame(cursor, '''SELECT d.ts_code,d.trade_date,d.close_price,d.adj_factor,d.amount,
            b.circ_mv FROM instrument_daily d INNER JOIN stock_daily_basic b
              ON b.ts_code=d.ts_code AND b.trade_date=d.trade_date
            WHERE d.data_type='stock' AND d.trade_date BETWEEN %s AND %s
              AND d.close_price IS NOT NULL AND d.adj_factor IS NOT NULL
            ORDER BY d.ts_code,d.trade_date''', (start, end), max_rows)
    require(len(frame) <= max_rows, 'raw price history exceeds row budget')
    frame['trade_date'] = _dates(frame.trade_date)
    return frame


def capture_amount_history(connection, *, start, end, formation_dates, destination, max_rows, max_seconds):
    """Stream the original rolling history, retaining only one stock's state."""
    import pyarrow as pa
    import pyarrow.parquet as pq
    import pymysql.cursors
    from quant_research_signals.report_revision import amount_average

    root = Path(destination)
    require(not root.exists() and max_rows > 0 and max_seconds > 0, 'invalid fresh amount-history capture')
    root.mkdir(parents=True)
    path = root/'amount-history.parquet'
    schema = pa.schema([('ts_code', pa.string()), ('trade_date', pa.string()), ('amount', pa.float64())])
    requested = set(pd.DatetimeIndex(formation_dates).strftime('%Y%m%d'))
    selected, group_dates, group_values = [], [], []
    previous, count, started = None, 0, time.monotonic()

    def finish_group():
        if previous is not None:
            means = amount_average(pd.Series(group_values, dtype=float))
            selected.extend({'ts_code': previous, 'trade_date': day, 'amount_ma20': float(mean)}
                for day, mean in zip(group_dates, means) if day in requested)

    with pq.ParquetWriter(path, schema, compression='zstd') as writer:
        with connection.cursor(pymysql.cursors.SSCursor) as cursor:
            cursor.execute('''SELECT d.ts_code,d.trade_date,d.amount FROM instrument_daily d
                INNER JOIN stock_daily_basic b ON b.ts_code=d.ts_code AND b.trade_date=d.trade_date
                WHERE d.data_type='stock' AND d.trade_date BETWEEN %s AND %s
                  AND d.close_price IS NOT NULL AND d.adj_factor IS NOT NULL
                  AND (d.ts_code LIKE %s OR d.ts_code LIKE %s)
                ORDER BY d.ts_code,d.trade_date LIMIT %s''', (start, end, '%.SH', '%.SZ', max_rows+1))
            while rows := cursor.fetchmany(50000):
                count += len(rows)
                require(count <= max_rows and time.monotonic()-started <= max_seconds,
                        'amount-history capture reached its declared bound')
                codes, days, amounts = [], [], []
                for code, day, value in rows:
                    amount = float(value) if value is not None else np.nan
                    codes.append(code)
                    days.append(day)
                    amounts.append(amount)
                    if code != previous:
                        finish_group()
                        previous, group_dates, group_values = code, [], []
                    group_dates.append(day)
                    group_values.append(amount)
                writer.write_table(pa.Table.from_pydict({'ts_code': codes, 'trade_date': days, 'amount': amounts},
                                                       schema=schema))
    finish_group()
    result = pd.DataFrame(selected)
    result['trade_date'] = _dates(result.trade_date)
    result.to_parquet(root/'formation-amount-means.parquet', index=False)
    receipt = {'rows': count, 'start': start, 'end': end, 'seconds': time.monotonic()-started,
               'raw_ref': {'path': str(path.resolve()), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                           'bytes': path.stat().st_size}, 'formation_rows': len(result),
               'math': 'pandas original rolling20 min_periods15, full observed-row history per code'}
    (root/'receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    return receipt


def freeze_stock_snapshot(parent_quote_refs, observed_quotes, dividend, *, codes, calendar,
                          destination, source_refs, workspace):
    """Project immutable native quotes and fill only source-absent keys."""
    from quant_research.adapters.storage import Snapshot, file_hash

    root = Path(destination)
    require(not root.exists() and codes and len(set(codes)) == len(codes), 'invalid fresh EMN execution snapshot')
    days = pd.DatetimeIndex(calendar)
    keys = ['trade_date', 'ts_code']
    fields = ['open', 'close', 'pre_close', 'volume', 'adv20', 'up_limit', 'down_limit', 'is_suspended']
    parent = pd.concat([pd.read_parquet(verify_ref(ref, workspace), columns=[*keys, *fields])
                        for ref in parent_quote_refs], ignore_index=True)
    parent = parent[parent.ts_code.isin(codes) & pd.to_datetime(parent.trade_date).isin(days)].copy()
    parent['trade_date'] = pd.to_datetime(parent.trade_date)
    observed = observed_quotes.loc[observed_quotes.ts_code.isin(codes), [*keys, *fields]].copy()
    observed['trade_date'] = pd.to_datetime(observed.trade_date)
    observed = observed[observed.trade_date.isin(days)].copy()
    require(not parent.duplicated(keys).any() and not observed.duplicated(keys).any(), 'duplicate native execution quote')
    same = parent.merge(observed, on=keys, suffixes=('_old', '_new'), validate='one_to_one')
    overlap = {field: int((~(same[field+'_old'].eq(same[field+'_new']) |
                            (same[field+'_old'].isna() & same[field+'_new'].isna()))).sum()) for field in fields}
    existing = pd.MultiIndex.from_frame(parent[keys])
    additions = observed[~pd.MultiIndex.from_frame(observed[keys]).isin(existing)]
    quotes = pd.concat([parent, additions], ignore_index=True).sort_values(keys, kind='stable').reset_index(drop=True)
    require(set(codes) <= set(quotes.ts_code), 'execution snapshot lacks requested carriers')
    require(days.equals(pd.DatetimeIndex(quotes.trade_date.unique()).sort_values()), 'execution snapshot calendar differs')
    root.mkdir(parents=True)
    quotes.to_parquet(root/'quotes.parquet', index=False)
    dividend[dividend.ts_code.isin(codes)].to_parquet(root/'dividend.parquet', index=False)
    projection = {'parent_quote_refs': parent_quote_refs, 'source_refs': source_refs, 'codes': codes,
                  'original_rows_preserved': len(parent), 'added_source_rows': len(additions),
                  'overlap_rows': len(same), 'overlap_different_cells': overlap,
                  'precedence': 'parent quote cells retained exactly; only missing keys appended'}
    (root/'projection.json').write_text(json.dumps(projection, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    manifest = {'schema': 'quant_snapshot.v1', 'domain': 'stocks', 'entries':
        {key: {'file': key+'.parquet', 'sha256': file_hash(root/(key+'.parquet'))} for key in ('quotes', 'dividend')},
        'projection_ref': {'path': str((root/'projection.json').resolve()), 'sha256': file_hash(root/'projection.json'),
                           'bytes': (root/'projection.json').stat().st_size}}
    (root/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf8')
    Snapshot(root)
    return projection
