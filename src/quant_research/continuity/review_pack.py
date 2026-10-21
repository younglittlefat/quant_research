"""Full saved numeric records and explicit exceptions, not an economic verdict."""
from copy import deepcopy
from pathlib import Path

from ..adapters.storage import read_json, write_json
from ..core.experiment import canonical_hash
from .cell_spec import need, pinned, nas_output


def exceptions(value, path=''):
    rows = []
    if value is None:
        return [{'path': path, 'kind': 'NULL', 'value': None}]
    if isinstance(value, dict):
        for key, child in value.items():
            where = path + '/' + key
            if any(word in key.lower() for word in ('partial', 'odd', 'rights', 'tax', 'unknown', 'carry')):
                if child not in (None, [], {}, 0, False, ''):
                    rows.append({'path': where, 'kind': key, 'value': deepcopy(child)})
            rows.extend(exceptions(child, where))
        if 'last_target' in value and 'ending_holdings' in value:
            rows.append({'path': path, 'kind': 'target_and_actual_holdings_distinct_units',
                         'target': deepcopy(value['last_target']), 'actual': deepcopy(value['ending_holdings'])})
    elif isinstance(value, list):
        for i, child in enumerate(value):
            rows.extend(exceptions(child, path + '/' + str(i)))
    elif isinstance(value, str) and value.lower() in ('unknown', 'unavailable', 'not_accepted'):
        rows.append({'path': path, 'kind': 'unknown', 'value': value})
    return rows


def make_review_pack(accounts, *, required_numeric_flags=()):
    """Retain every numeric field; caller supplies original model-specific flags."""
    complete, anomalies = [], []
    for row in accounts:
        manifest = read_json(pinned(row['manifest_ref']))
        numeric = read_json(pinned(row['numeric_ref']))
        need(manifest['identity'] == row['identity'] and canonical_hash(row['identity']) == row['account_id'] and
             canonical_hash(manifest['identity']) == row['account_id'],
             'complete account NI differs')
        need(manifest['audit']['status'] == 'passed', 'failed original financial audit')
        for flag in required_numeric_flags:
            need(numeric.get(flag) is True, 'missing/failed original numeric bridge: ' + flag)
        complete.append({**deepcopy(row), 'complete_manifest': manifest, 'complete_numeric': numeric})
        anomalies.extend({'account_id': row['account_id'], **e} for e in exceptions(numeric))
    return {'schema': 'complete_saved_financial_review_pack_v1', 'accounts': complete,
            'exceptions': anomalies, 'financial_content_sha256': canonical_hash(complete),
            'full_numeric_fields_preserved': True, 'Root_economic_verdict': None,
            'independent_reviewer': False, 'new_subagents': 0, 'scientific_promotion': False}


def save_review_pack(accounts, output, *, required_numeric_flags=()):
    output = Path(output)
    nas_output(output.parent)
    need(not output.exists(), 'preserve original review pack')
    pack = make_review_pack(accounts, required_numeric_flags=required_numeric_flags)
    write_json(output, pack)
    return pack
