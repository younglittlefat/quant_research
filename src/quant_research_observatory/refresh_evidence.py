"""Explicitly refresh frozen dashboard factors; no legacy imports or MySQL writes."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import time

import pandas as pd

from quant_research.adapters.central import CentralStore
from .benchmark_evidence import MANIFEST_PATH, load_benchmark_evidence


PROVIDER_CAP = 2600
CODES = ('511010.SH', '510300.SH', '513100.SH')
FIELDS = ('ts_code', 'trade_date', 'adj_factor')


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def _provider_query(token_file=None):
    # Same plain UTF-8 text format as the existing authorized token mechanism.
    token = os.environ.get('TUSHARE_TOKEN', '').strip()
    if not token and token_file is not None:
        token = Path(token_file).read_text(encoding='utf-8').strip()
    if not token:
        raise RuntimeError('Set TUSHARE_TOKEN or pass --token-file')
    import tushare
    return tushare.pro_api(token, timeout=25).query


def _factor_page(query, parameters):
    """Only these three ETFs and fund_adj are accepted by the source reader."""
    if parameters['ts_code'] not in CODES:
        raise ValueError('Unsupported benchmark code')
    start, end = (datetime.strptime(parameters[key], '%Y%m%d') for key in ('start_date', 'end_date'))
    if start > end or parameters['start_date'] != '20000101':
        raise ValueError('Invalid benchmark date range')
    frame = query('fund_adj', **parameters)
    if not isinstance(frame, pd.DataFrame) or not set(FIELDS) <= set(frame.columns):
        raise ValueError('Invalid provider response schema')
    frame = frame.loc[:, list(FIELDS)].copy()
    if len(frame) > PROVIDER_CAP:
        raise ValueError('Provider response exceeds declared cap')
    if len(frame):
        if set(frame.ts_code) != {parameters['ts_code']} or frame.trade_date.duplicated().any():
            raise ValueError('Provider response has wrong identity or duplicate dates')
        days = pd.to_datetime(frame.trade_date.astype(str), format='%Y%m%d')
        if days.lt(start).any() or days.gt(end).any():
            raise ValueError('Provider response exceeds requested dates')
        if any(not math.isfinite(float(v)) or float(v) <= 0 for v in frame.adj_factor):
            raise ValueError('Provider response has invalid factors')
        frame['trade_date'] = days.dt.strftime('%Y%m%d')
    return frame


def refresh(output, manifest_path=MANIFEST_PATH, end=None, *, query=None, store=None, token_file=None):
    """Stage verified factor pages and atomically replace the derived Git manifest.

    ``query(endpoint, **parameters)`` and the archive store are injectable for
    offline verification. Only the CLI's explicit refresh invocation reads a
    token or makes network calls; normal dashboard reads never call this module.
    """
    output, manifest_path = Path(output), Path(manifest_path)
    output.mkdir(parents=True, exist_ok=False)
    started = datetime.now(timezone.utc).isoformat()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    store = store or CentralStore()
    query = query if query is not None else _provider_query(token_file)
    ends = {code: end or date.today().strftime('%Y%m%d') for code in CODES}
    request_end = dict(ends)
    frames, sources, calls = {code: [] for code in CODES}, [], 0
    for page in range(4):
        if not ends:
            break
        specs = [{'endpoint': 'fund_adj', 'minimum_points': 2000,
                  'parameters': {'ts_code': code, 'start_date': '20000101', 'end_date': last},
                  'required_fields': list(FIELDS), 'row_limit': PROVIDER_CAP}
                 for code, last in ends.items()]
        request_path, page_dir = output / f'requests-{page}.json', output / f'provider-{page}'
        _write_json(request_path, {'requests': specs})
        page_dir.mkdir()
        receipts, following = [], {}
        for index, spec in enumerate(specs):
            call_started = time.perf_counter()
            request = {**spec, 'calls': 1}
            receipts.append(request)
            calls += 1
            try:
                frame = _factor_page(query, spec['parameters'])
                path = page_dir / f'{index:02d}-fund_adj.parquet'
                frame.to_parquet(path, index=False)
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                request.update(status='received' if len(frame) else 'empty_response',
                               rows=len(frame), file=path.name, sha256=digest)
            except Exception as exc:
                # Provider exceptions can contain authentication payloads.
                request.update(status='request_failed', error_type=type(exc).__name__)
                raise RuntimeError('Factor request failed; previous manifest retained') from None
            finally:
                request['seconds'] = time.perf_counter() - call_started
                _write_json(page_dir / 'receipt.json', {'requests': receipts, 'calls': len(receipts),
                            'production_changed': False, 'credential_disclosed': False})
            code = spec['parameters']['ts_code']
            frames[code].append(frame)
            sources.append({'parameters': spec['parameters'], 'rows': len(frame),
                            'ref': store.stage_object(path, expected=digest),
                            'default_cap': PROVIDER_CAP,
                            'response_at_default_cap': len(frame) == PROVIDER_CAP})
            if len(frame) == PROVIDER_CAP:
                minimum = datetime.strptime(str(frame.trade_date.min()), '%Y%m%d').date()
                next_end = (minimum - timedelta(days=1)).strftime('%Y%m%d')
                if not '20000101' <= next_end < ends[code]:
                    raise ValueError('Provider pagination did not advance')
                following[code] = next_end
        sources.append({'request_ref': store.stage_object(request_path),
                        'receipt_ref': store.stage_object(page_dir / 'receipt.json')})
        ends = following
    if ends:
        raise ValueError('Provider paging limit reached; previous manifest retained')
    factors = []
    for code, pages in frames.items():
        frame = pd.concat(pages, ignore_index=True)
        if not len(frame) or frame.trade_date.duplicated().any():
            raise ValueError('Incomplete or overlapping factor pages')
        frame = frame.sort_values('trade_date').reset_index(drop=True)
        path = output / f'{code}-fund-adj-combined.parquet'
        frame.to_parquet(path, index=False)
        factors.append({'code': code, 'rows': len(frame), 'start': str(frame.trade_date.min()),
                        'end': str(frame.trade_date.max()), 'ref': store.stage_object(path),
                        'pages': len(pages), 'request_start': '20000101',
                        'request_end': request_end[code], 'paging_complete': True})
    completed = datetime.now(timezone.utc).isoformat()
    _write_json(output / 'collection.json', {'endpoint': 'fund_adj', 'pages': sources,
                'default_cap': PROVIDER_CAP, 'calls': calls, 'completed_at': completed,
                'paging_rule': 'Earlier date pages; final page shorter than cap; exact unique code/date keys.'})
    _write_json(output / 'timing.json', {'started_at': started, 'completed_at': completed})
    first_page = next(source for source in sources if 'receipt_ref' in source)
    manifest.update(factors=factors, generated_at=completed, network_calls=calls,
                    collection_ref=store.stage_object(output / 'collection.json'),
                    receipt_ref=first_page['receipt_ref'], requests_ref=first_page['request_ref'],
                    timing_ref=store.stage_object(output / 'timing.json'))
    candidate = output / 'benchmark-evidence-manifest.json'
    _write_json(candidate, manifest)
    load_benchmark_evidence(store, candidate)
    temporary = manifest_path.with_suffix('.json.pending')
    temporary.write_bytes(candidate.read_bytes())
    temporary.replace(manifest_path)
    return {'status': 'refreshed', 'network_calls': calls, 'rows': {x['code']: x['rows'] for x in factors},
            'generated_at': completed, 'mysql_written': False, 'manifest': str(manifest_path)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New NAS engineering evidence directory')
    parser.add_argument('--token-file', type=Path, help='Explicit existing UTF-8 token file; never displayed')
    parser.add_argument('--manifest', type=Path, default=MANIFEST_PATH)
    parser.add_argument('--end', help='Optional final provider date, YYYYMMDD')
    args = parser.parse_args()
    print(json.dumps(refresh(args.out.resolve(), args.manifest.resolve(), args.end, token_file=args.token_file)))


if __name__ == '__main__':
    main()
