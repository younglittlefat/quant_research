"""Append observed AER execution sessions without rewriting admitted history."""
import json
from decimal import Decimal, ROUND_HALF_EVEN, ROUND_HALF_UP
from pathlib import Path
import shutil

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research_signal_runtime.provider import reference


def _read(ref, workspace):
    return json.loads(verify_ref(ref, workspace).read_bytes())


def _append(original, addition, fields, *, retained_precision=None):
    """Keep history exact; accept only declared storage rounding in overlaps."""
    original, addition = original.copy(), addition.copy()
    for frame in (original, addition):
        frame.trade_date = pd.to_datetime(frame.trade_date)
        require(not frame.duplicated(['trade_date', 'ts_code']).any(), 'duplicate AER market key')
    old = original.set_index(['trade_date', 'ts_code'])
    new = addition.set_index(['trade_date', 'ts_code'])
    shared = old.index.intersection(new.index)
    rounding_counts = {}
    for field in fields:
        left, right = old.loc[shared, field], new.loc[shared, field]
        equal = (left == right) | (left.isna() & right.isna())
        if field in (retained_precision or {}):
            unit, rounding = retained_precision[field]
            rounded = right.map(lambda value: float(Decimal(str(value)).quantize(
                Decimal(unit), rounding=rounding)) if pd.notna(value) else value)
            explained = ~equal & left.eq(rounded)
            rounding_counts[field] = int(explained.sum())
            equal |= explained
        require(equal.all(),
                'AER observed market overlap differs', field=field)
    last = original.trade_date.max()
    tail = addition.loc[addition.trade_date > last].reindex(columns=original.columns)
    result = pd.concat([original, tail], ignore_index=True)
    pd.testing.assert_frame_equal(result.iloc[:len(original)], original, check_exact=True)
    return result, {'overlap_rows': len(shared), 'appended_rows': len(tail),
                    'original_rows': len(original), 'historical_cells_replaced': 0,
                    'retained_rounding_cells': rounding_counts}


def extend_snapshot(snapshot_root, receipts_ref, calendar_ref, event_review_ref, destination, *, execution_codes,
                    workspace=None):
    """Extend the three native execution tables and confirmed cash events only.

    A complete observed tail is required. Missing prints, unreviewed actions or
    changing overlapping prices stop preparation. No marks or eligibility are
    inferred across a missing tail session, and no signal/model is evaluated.
    """
    workspace, root = Path(workspace or Path.cwd()), Path(destination)
    old = Snapshot(snapshot_root)
    require(not root.exists(), 'AER execution destination already exists')
    receipt = _read(receipts_ref, workspace)
    require(receipt.get('status') == 'complete', 'AER official source retrieval is incomplete')
    calendar = _read(calendar_ref, workspace)
    verify_ref(calendar['source_ref'], workspace)
    sessions = pd.DatetimeIndex([pd.Timestamp(row['date']) for row in calendar['rows'] if row['is_open']])
    base = old.table('base_quotes').copy()
    base.trade_date = pd.to_datetime(base.trade_date)
    last = base.trade_date.max()
    tail_dates = sessions[(sessions > last) & (sessions <= pd.Timestamp(receipt['cutoff']))]
    codes = sorted(execution_codes)
    require(codes and len(codes) == len(set(codes)) and set(codes) <= set(base.ts_code),
            'AER execution carrier scope differs from its parent')
    require(len(tail_dates) > 0, 'AER execution has no new official sessions')
    observed = {}
    for entry in receipt['receipts']:
        code, endpoint = entry['parameters']['ts_code'], entry['endpoint']
        require(code in codes and (code, endpoint) not in observed, 'unexpected or duplicate AER API source')
        raw = _read(entry['ref'], workspace)
        require(raw.get('code') == 0 and isinstance(raw.get('data'), dict), 'AER API failed')
        frame = pd.DataFrame(raw['data']['items'], columns=raw['data']['fields'])
        require(len(frame) == entry['rows'] and len(frame) < 2000, 'AER API page incomplete')
        require(frame.empty or set(frame.ts_code) == {code}, 'AER API carrier differs')
        observed[code, endpoint] = frame
    review = _read(event_review_ref, workspace)
    require(review.get('status') == 'passed' and review['start'] == str(tail_dates[0].date())
            and review['end'] == str(tail_dates[-1].date()), 'AER cash-event review leaves tail scope')
    events = review['events']
    for event in events:
        verify_ref(event['document_ref'], workspace)
        require(event['ts_code'] in codes and event['status'] == 'confirmed'
                and event['action_type'] == 'cash_dividend' and event['cash_per_share'] > 0
                and pd.Timestamp(event['known_date']) <= pd.Timestamp(event['record_date'])
                < pd.Timestamp(event['ex_date']) <= pd.Timestamp(event['pay_date']),
                'invalid admitted AER cash event')
    quote_frames, marks, capacity = [], [], []
    for code in codes:
        require(all((code, endpoint) in observed for endpoint in ('fund_daily', 'fund_adj', 'fund_div')),
                'AER source closure omits a carrier endpoint', code=code)
        quote = observed[code, 'fund_daily'].copy()
        quote.trade_date = pd.to_datetime(quote.trade_date, format='%Y%m%d')
        quote = quote.sort_values('trade_date').rename(columns={'vol': 'volume'})
        require(not quote.trade_date.duplicated().any(), 'duplicate official ETF print')
        selected = quote.set_index('trade_date').reindex(tail_dates)
        require(np.isfinite(selected[['open', 'close', 'pre_close', 'volume', 'amount']]).all().all()
                and selected[['open', 'close', 'pre_close', 'amount']].gt(0).all().all()
                and selected.volume.gt(0).all(), 'AER tail needs observed positive executable prints', code=code)
        dividends = observed[code, 'fund_div'].copy()
        ex = pd.to_datetime(dividends.ex_date, format='%Y%m%d', errors='coerce') if len(dividends) else pd.Series(dtype='datetime64[ns]')
        future = dividends.loc[ex.isin(tail_dates)]
        declared = [e for e in events if e['ts_code'] == code]
        require(len(future) == len(declared), 'unreviewed or missing ETF distribution', code=code)
        for row in future.itertuples():
            match = [e for e in declared if pd.Timestamp(e['ex_date']) == pd.Timestamp(row.ex_date)]
            require(len(match) == 1 and float(row.div_cash) == match[0]['cash_per_share']
                    and pd.Timestamp(row.record_date) == pd.Timestamp(match[0]['record_date'])
                    and pd.Timestamp(row.pay_date) == pd.Timestamp(match[0]['pay_date']),
                    'ETF API distribution differs from issuer review', code=code)
        factors = observed[code, 'fund_adj'].copy()
        factors.trade_date = pd.to_datetime(factors.trade_date, format='%Y%m%d')
        factors = factors.sort_values('trade_date').set_index('trade_date').adj_factor
        require(factors.index.is_unique and factors.reindex(tail_dates).notna().all(), 'missing ETF action factor')
        changed = factors.index[factors.diff().ne(0) & factors.diff().notna()]
        require(set(changed.intersection(tail_dates)) <= {pd.Timestamp(e['ex_date']) for e in declared},
                'unadmitted ETF share/action factor change', code=code)
        quote['observed_quote'] = True
        quote_frames.append(quote[['ts_code', 'trade_date', 'open', 'close', 'pre_close', 'volume', 'observed_quote']])
        mark = quote[['ts_code', 'trade_date', 'open', 'close']].rename(
            columns={'open': 'valuation_open', 'close': 'valuation_close'})
        mark['eligible'] = True
        marks.append(mark)
        capacity.append(quote[['ts_code', 'trade_date', 'amount']])
    generated = {'base_quotes': (pd.concat(quote_frames, ignore_index=True), ['open', 'close', 'pre_close', 'volume']),
                 'execution_marks': (pd.concat(marks, ignore_index=True), ['eligible', 'valuation_open', 'valuation_close']),
                 'capacity_amounts': (pd.concat(capacity, ignore_index=True), ['amount'])}
    outputs, comparisons = {}, {}
    for name, (addition, fields) in generated.items():
        # The admitted DB uses integral volume and DECIMAL(...,2) amount;
        # later official patches retain raw precision. Never rewrite either.
        precision = {'volume': ('1', ROUND_HALF_EVEN)} if name == 'base_quotes' else (
            {'amount': ('.01', ROUND_HALF_UP)} if name == 'capacity_amounts' else {})
        outputs[name], comparisons[name] = _append(
            old.table(name), addition, fields, retained_precision=precision)
        require(set(codes) <= set(outputs[name].ts_code), 'AER market carrier coverage differs')
    root.mkdir(parents=True)
    for entry in old.manifest['entries'].values():
        target = root/entry['file']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(old.root/entry['file'], target)
        require(file_hash(target) == entry['sha256'], 'AER source transport changed bytes')
    manifest = json.loads((old.root/'manifest.json').read_bytes())
    for name, frame in outputs.items():
        entry = manifest['entries'][name]
        frame.to_parquet(root/entry['file'], index=False)
        # Retained table metadata must describe the appended file, not its parent.
        if 'rows' in entry:
            entry['rows'] = len(frame)
        if 'columns' in entry:
            entry['columns'] = list(frame.columns)
    for name in ('base_cash_events', 'actions_cash_events'):
        path = root/manifest['entries'][name]['file']
        prior = json.loads(path.read_bytes())
        require(isinstance(prior, list), 'AER cash event schema differs')
        require(not ({e['event_id'] for e in prior} & {e['event_id'] for e in events}), 'duplicate AER cash event')
        write_json(path, [*prior, *events])
    for entry in manifest['entries'].values():
        entry['sha256'] = file_hash(root/entry['file'])
    evidence = {'schema': 'aer_execution_extension_v1', 'status': 'passed',
                'parent_manifest_ref': reference(old.root/'manifest.json'),
                'receipts_ref': receipts_ref, 'calendar_ref': calendar_ref, 'event_review_ref': event_review_ref,
                'code_ref': reference(Path(__file__)), 'comparisons': comparisons,
                'new_sessions': len(tail_dates), 'codes': codes,
                'clock': 'first_tradable_print; daily source is not exact opening-depth certification'}
    write_json(root/'preparation.json', evidence)
    manifest['preparation_ref'] = reference(root/'preparation.json')
    write_json(root/'manifest.json', manifest)
    Snapshot(root)
    return reference(root/'preparation.json')
