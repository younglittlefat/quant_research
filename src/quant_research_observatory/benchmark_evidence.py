"""Read the dashboard's frozen market evidence without querying or writing MySQL.

The Git manifest binds current-vintage provider factors and one documented halt.
It does not update research inputs or declare any absent quote to be executable.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore


MANIFEST_PATH = Path(__file__).with_suffix('.json')


def _object(store, ref):
    path = store.object_path(ref['sha256'])
    raw = path.read_bytes()
    if len(raw) != ref['byte_size'] or hashlib.sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError('Benchmark evidence bytes differ from frozen manifest')
    return path


def load_benchmark_evidence(store=None, manifest_path=None):
    """Return exact daily factors, explicit halt metadata and reproducible sources.

    No fallback to rounded database factors is permitted by this loader. A missing
    provider session remains missing. The consumer may value an existing holding
    on the one declared halt at its previous session's adjusted close, but must
    reject a cohort whose first session is that halt.
    """
    store = store or CentralStore()
    raw = Path(manifest_path or MANIFEST_PATH).read_bytes()
    manifest = json.loads(raw)
    if manifest.get('schema') != 'observatory_benchmark_evidence.v1':
        raise ValueError('Unknown benchmark evidence schema')
    factors, halts = {}, {}
    for spec in manifest['factors']:
        if spec['code'] in factors:
            raise ValueError('Duplicate benchmark factor source')
        frame = pd.read_parquet(_object(store, spec['ref']))
        if len(frame) != spec['rows'] or set(frame.ts_code) != {spec['code']}:
            raise ValueError('Benchmark factor response identity mismatch')
        days = pd.to_datetime(frame.trade_date.astype(str), format='%Y%m%d').dt.strftime('%Y-%m-%d')
        values = pd.to_numeric(frame.adj_factor).astype(float)
        if days.duplicated().any() or any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError('Invalid or duplicate benchmark factors')
        if days.min().replace('-', '') != spec['start'] or days.max().replace('-', '') != spec['end']:
            raise ValueError('Benchmark factor coverage mismatch')
        factors[spec['code']] = dict(zip(days, values))
    for spec in manifest['halts']:
        mark = json.loads(_object(store, spec['ref']).read_text(encoding='utf-8'))
        if (mark['code'], mark['date']) != (spec['code'], spec['date']):
            raise ValueError('Suspension evidence identity mismatch')
        if (mark.get('tradable') is not False or mark.get('observed_quote') is not False
                or mark.get('valuation_only') is not True
                or mark.get('adjusted_value_policy') != 'previous_session_adjusted_close'
                or mark['previous_session'] >= mark['date']
                or mark['resume_session'] <= mark['date']):
            raise ValueError('Invalid suspension valuation policy')
        if mark['split_ratio'] <= 0 or not math.isclose(
                mark['previous_raw_close'] / mark['split_ratio'], mark['raw_valuation_mark'],
                rel_tol=0, abs_tol=1e-12):
            raise ValueError('Suspension valuation contradicts declared split')
        matching = [row for row in mark['source_rows'] if row['trade_date'][:10] == mark['date']]
        if len(matching) != 1 or matching[0]['observed_quote'] is not False or matching[0]['volume'] != 0:
            raise ValueError('Suspension requires original non-trading source observation')
        if not math.isclose(matching[0]['close'], mark['raw_valuation_mark'], rel_tol=0, abs_tol=1e-12):
            raise ValueError('Suspension quote disagrees with its source')
        _object(store, mark['announcement_ref'])
        code_halts = halts.setdefault(mark['code'], {})
        if mark['date'] in code_halts:
            raise ValueError('Duplicate suspension declaration')
        code_halts[mark['date']] = {**mark, 'evidence_ref': spec['ref']}
    for key in ['receipt_ref', 'requests_ref', 'timing_ref', 'collection_ref']:
        _object(store, manifest[key])
    return {'factors': factors, 'halts': halts, 'source': {
        'generated_at': manifest['generated_at'],
        'source_revision': hashlib.sha256(raw).hexdigest(),
        'method': manifest['factor_method'],
        'factor_sources': deepcopy(manifest['factors']),
        'halt_sources': deepcopy(manifest['halts']),
        'receipt_ref': manifest['receipt_ref'],
        'requests_ref': manifest['requests_ref'],
        'timing_ref': manifest['timing_ref'],
        'collection_ref': manifest['collection_ref'],
        'network_calls': manifest['network_calls'],
        'production_changed': False,
        'mysql_written': False,
    }}
