"""Compare selected Parquet books from two fully verified engineering service receipts."""

import argparse
from collections import Counter
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import pandas as pd

from .compare_trend_execution_cost import issued_round


ACCOUNT_KEY = ('role', 'cohort', 'scenario')
ROW_KEY = ('trade_date', 'date', 'formation_date', 'signal_date', 'ts_code', 'order_id',
           'target_id', 'event_id', 'side', 'acquired', 'collection_date')


def exact(left, right):
    try:
        pd.testing.assert_frame_equal(left, right, check_exact=True, check_index_type=True,
                                      check_column_type=True)
    except AssertionError:
        return False
    return True


def display(value):
    if pd.api.types.is_scalar(value) and pd.isna(value):
        return None
    if hasattr(value, 'item') and pd.api.types.is_scalar(value):
        value = value.item()
    if isinstance(value, (int, bool, str)) or value is None:
        return value
    if isinstance(value, float) and float('-inf') < value < float('inf'):
        return value
    return str(value)


def row_key(frame, pos):
    if pos >= len(frame):
        return None
    return {'index': display(frame.index[pos]),
            **{key: display(frame[key].iloc[pos]) for key in ROW_KEY if key in frame}}


def first_difference(left, right):
    """Keep signed row order. Locate the earliest unequal prefix, including an extra trailing row."""
    if exact(left, right):
        return None
    if not left.columns.is_unique or not right.columns.is_unique:
        raise ValueError('Duplicate ledger columns')
    if not left.columns.identical(right.columns) or not left.dtypes.equals(right.dtypes):
        return {'kind': 'schema', 'left': list(zip(left.columns, map(str, left.dtypes))),
                'right': list(zip(right.columns, map(str, right.dtypes)))}
    common = min(len(left), len(right))
    if common and not exact(left.iloc[:common], right.iloc[:common]):
        lo, hi = 0, common - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if exact(left.iloc[:mid + 1], right.iloc[:mid + 1]):
                lo = mid + 1
            else:
                hi = mid
        pos = lo
        one, two = left.iloc[[pos]], right.iloc[[pos]]
        diff = {'kind': 'index_or_metadata'}
        for field in left.columns:
            if not exact(one[[field]].reset_index(drop=True), two[[field]].reset_index(drop=True)):
                diff = {'kind': 'value', 'field': field, 'left_value': display(left[field].iloc[pos]),
                        'right_value': display(right[field].iloc[pos])}
                break
    elif len(left) != len(right):
        pos = common
        diff = {'kind': 'only_left_row' if len(left) > common else 'only_right_row'}
    else:
        return {'kind': 'index_or_metadata', 'left_index': repr(left.index), 'right_index': repr(right.index)}
    return {**diff, 'row': pos, 'left_key': row_key(left, pos), 'right_key': row_key(right, pos)}


def account_tables(account):
    tables = {}
    for ref in account['evidence']:
        name = Path(ref['path']).name
        if name.endswith('.parquet'):
            if name in tables:
                raise ValueError(f"Ambiguous signed table {name} in {account['computation_id']}")
            tables[name] = ref
    return tables


def read_table(files, ref):
    raw = files[ref['path']].read_bytes()
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise ValueError(f"Signed table changed during comparison: {ref['path']}")
    return pd.read_parquet(BytesIO(raw))


def compare_table(name, left, right, left_files, right_files, fields):
    if left is None or right is None:
        status = 'only_left' if left else 'only_right' if right else 'absent_both'
        return {'table': name, 'status': status}
    if not fields and left['sha256'] == right['sha256']:
        if left['bytes'] != right['bytes']:
            raise ValueError(f'Inconsistent signed byte length for {name}')
        return {'table': name, 'status': 'same_signed_bytes'}
    a, b = read_table(left_files, left), read_table(right_files, right)
    if fields:
        missing_a = [c for c in fields if c not in a]
        missing_b = [c for c in fields if c not in b]
        if missing_a or missing_b:
            return {'table': name, 'status': 'missing_fields', 'left': missing_a, 'right': missing_b}
    diff = first_difference(a[fields] if fields else a, b[fields] if fields else b)
    if diff and 'row' in diff:
        diff.update(left_key=row_key(a, diff['row']), right_key=row_key(b, diff['row']))
    return {'table': name, 'status': 'different' if diff else 'same_values',
            'left_rows': len(a), 'right_rows': len(b), **({'first_difference': diff} if diff else {})}


def compare_runs(left, right, *, roles=None, cohort=None, scenario=None, table=None, fields=None):
    """By default compare the union of both complete account matrices and all signed Parquet tables."""
    if fields and (not table or len(set(fields)) != len(fields)):
        raise ValueError('Specify one table and distinct fields for a column comparison')
    if left[1]['lane'] != right[1]['lane']:
        raise ValueError('Signed runs belong to different lanes')
    matrices = []
    identities = []
    for idx, (plan, manifest, _) in enumerate((left, right)):
        identities.append({key: manifest[key] for key in (
            'environment', 'lane', 'run_id', 'trial_id', 'definition_sha256', 'build_sha256',
            'plan_sha256', 'artifact_ref')} | {'runner': plan['runner'], 'signed_accounts': len(manifest['accounts'])})
        matrix = {}
        for account in manifest['accounts']:
            role, c, s = (account[key] for key in ACCOUNT_KEY)
            if (roles and roles[idx] != role) or (cohort and cohort != c) or (scenario and scenario != s):
                continue
            key = (roles[0] if roles else role, c, s)
            if key in matrix:
                raise ValueError(f'Duplicate signed account {key}')
            matrix[key] = account
        matrices.append(matrix)
    keys = sorted(matrices[0].keys() | matrices[1].keys())
    if not keys:
        raise ValueError('No signed accounts match the requested selection')
    counts = Counter()
    accounts = []
    for key in keys:
        a, b = (matrix.get(key) for matrix in matrices)
        row = dict(zip(ACCOUNT_KEY, key))
        for side, account in (('left', a), ('right', b)):
            row[side] = ({k: account[k] for k in ('role', 'computation_id')} if account else None)
        if a is None or b is None:
            row['status'] = 'only_left_account' if a else 'only_right_account'
        else:
            x, y = account_tables(a), account_tables(b)
            names = [table] if table else sorted(x.keys() | y.keys())
            row['tables'] = [compare_table(name, x.get(name), y.get(name), left[2], right[2], fields)
                             for name in names]
            row['status'] = ('equal' if names and all(t['status'] in ('same_signed_bytes', 'same_values')
                                                      for t in row['tables']) else 'different')
        counts[row['status']] += 1
        accounts.append(row)
    return {'left': identities[0], 'right': identities[1],
            'selection': {'roles': roles, 'cohort': cohort, 'scenario': scenario, 'table': table, 'fields': fields},
            'compared_accounts': dict(counts), 'equal_in_selection': counts['equal'] == len(keys),
            'accounts': accounts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for side in ('left', 'right'):
        parser.add_argument('--' + side, required=True, nargs=3, metavar=('RELEASE_DIR', 'RUN_ID', 'RUNNER'))
    parser.add_argument('--roles', nargs=2, metavar=('LEFT_ROLE', 'RIGHT_ROLE'))
    parser.add_argument('--cohort')
    parser.add_argument('--scenario')
    parser.add_argument('--table', help='Signed Parquet basename including its extension')
    parser.add_argument('--fields', nargs='+', help='Compare these exact columns of the selected table')
    args = parser.parse_args()
    runs = [issued_round(Path(path).resolve(strict=True), run, runner=runner)
            for path, run, runner in (args.left, args.right)]
    report = compare_runs(*runs, roles=args.roles, cohort=args.cohort, scenario=args.scenario,
                          table=args.table, fields=args.fields)
    print(json.dumps(report, ensure_ascii=False, allow_nan=False))
    return 0 if report['equal_in_selection'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
