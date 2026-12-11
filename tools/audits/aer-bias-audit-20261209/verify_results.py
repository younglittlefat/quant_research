"""Independently read the frozen website deliveries and identify the booked account code."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

from quant_research_observatory.data import ObservatoryData


def inspect_result(reader, row):
    ref = row['result_ref']
    item = dict(comparison_id=row['comparison_id'], candidate_id=row['candidate_id'],
                result_sha256=ref['sha256'], delivery_status=row['status'])
    try:
        result = reader._json(ref)
    except (ValueError, RuntimeError, OSError) as error:
        return {**item, 'read_error': str(error)}
    if result.get('delivery_comparison_id') not in (None, row['comparison_id']):
        raise ValueError(f"Wrong comparison in verified bytes for {row['comparison_id']}")
    accounts = result.get('accounts') or result.get('account_refs') or {}
    role = row['candidate_role']
    account = accounts.get(role) or accounts.get(role + ':normal') or {}
    files = account.get('identity', {}).get('computation_files', {})
    qual = result.get('qualification')
    limits = qual.get('limitations', {}) if isinstance(qual, dict) else {}
    return {**item, 'candidate_account': account.get('account_id'),
            'account_files': {k: v for k, v in files.items() if 'account' in k},
            'confirmed_limitations': [k for k, v in limits.items()
                                      if isinstance(v, dict) and v.get('status') == 'confirmed'],
            'service_run_id': result.get('service_run_id')}


if __name__ == '__main__':
    here = Path(__file__).resolve().parent
    scope = json.loads((here / 'scope.json').read_bytes())
    reader = ObservatoryData()
    with ThreadPoolExecutor(max_workers=2) as workers:
        rows = list(workers.map(lambda row: inspect_result(reader, row), scope['comparisons']))
    (here / 'result-readback.json').write_text(json.dumps(rows, ensure_ascii=False), encoding='utf-8')
    print(Counter('missing' if 'read_error' in row else 'verified' for row in rows))
