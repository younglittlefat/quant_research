"""Re-form the four EMN56-01 directions and check the dated source gaps."""

import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.lanes.stocks import annual_source
from quant_research_signals.equity import annual_and_price
from quant_research_signals.preparation import annual_report_grid


def compare_formation(calculated, saved):
    keys = ['formation_date', 'ts_code']
    cols = keys + ['target_weight']
    def ordered(frame):
        result = frame[cols].copy()
        result.formation_date = pd.to_datetime(result.formation_date)
        return result.sort_values(keys).reset_index(drop=True)
    actual, old = ordered(calculated), ordered(saved)
    require(set(actual.formation_date) == set(old.formation_date), 'EMN formation dates differ')
    groups = dict(tuple(old.groupby('formation_date')))
    return [str(day.date()) for day, rows in actual.groupby('formation_date')
            if not rows.reset_index(drop=True).equals(groups[day].reset_index(drop=True))]


def calculate(snap, days, *, stable=False):
    fields = {'balance_detail': ['total_assets', 'intan_assets', 'accounts_receiv', 'contract_liab', 'adv_receipts'],
              'income_detail': ['revenue', 'total_revenue'], 'income': ['n_income'],
              'cashflow': ['n_cashflow_act', 'c_pay_acq_const_fiolta']}
    reports = None
    for name, columns in fields.items():
        table = annual_source(snap, name, columns)
        reports = table if reports is None else reports.merge(table, on=['ts_code', 'end_date'], how='outer',
                                                              validate='one_to_one')
    calendar = pd.DatetimeIndex(pd.to_datetime(snap.table('quotes').trade_date).unique()).sort_values()
    frame = annual_report_grid(reports, snap.table('formation_features'), calendar, days, paired=False,
                               stable_fiscal_ties=stable)
    return annual_and_price({'features': frame}, key='net_cash_yield')


def run(descriptor, dest, original_snapshot):
    cfg = read_json(descriptor)['original_base_provider']['config']
    catalog_ref = cfg['target_catalog_ref']
    catalog = read_json(verify_ref(catalog_ref, Path.cwd()))
    snap = Snapshot(Path(cfg['snapshot_root']) / 'stocks')
    require(snap.identity == cfg['source_identity'], 'stock snapshot changed')
    available = pd.DatetimeIndex(pd.to_datetime(snap.table('formation_features').formation_date).unique()).sort_values()
    base = pd.read_parquet(verify_ref(cfg['base_targets_ref'], Path.cwd()), columns=['formation_date'])
    days = pd.DatetimeIndex(pd.to_datetime(base.formation_date).unique()).sort_values()
    prior = available.get_indexer(days, method='pad')
    supported = (prior >= 0) & ((days - available[prior]).days <= 10)
    directions = catalog['items']['EMN56-01']['directions']
    gaps = [{'day': str(day.date()), 'latest_source': str(available[pos].date()) if pos >= 0 else None}
            for day, pos in zip(days[~supported], prior[~supported])]
    versions = {'cfe8148613935e237083622d71c64668aa6b0aeaa85c2ffbbf88c0d8dced1e81': True,
                '557fe0078eda2e60119f58b47f974aaa99cbedb851d2060ad03b49442e6a9e08': False}
    stable = versions[catalog_ref['sha256']]
    prior = Snapshot(original_snapshot)
    require(prior.identity == catalog['groups']['56']['original_source_identities']['stocks'],
            'original development stock snapshot changed')
    old_dates = None
    for row in directions.values():
        receipts = pd.read_parquet(verify_ref(row['original_refs']['formation_receipt'], Path.cwd()))
        dates = pd.DatetimeIndex(pd.to_datetime(receipts.formation_date)).sort_values()
        require(old_dates is None or dates.equals(old_dates), 'development calendars differ by role')
        old_dates = dates
    developed = calculate(prior, old_dates)
    calculated = calculate(snap, days[supported].difference(old_dates), stable=stable)
    dest.mkdir(exist_ok=True, parents=True)
    matches = {}
    for direction, row in directions.items():
        role = row['role']
        expected = pd.read_parquet(verify_ref(catalog['files'][row['tables']['targets']], Path.cwd()))
        actual = pd.concat([developed.targets[role], calculated.targets[role]], ignore_index=True)
        actual = actual.sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
        actual_receipt = pd.concat([developed.receipts[role], calculated.receipts[role]], ignore_index=True)
        actual_receipt = actual_receipt.sort_values('formation_date').reset_index(drop=True)
        differences = compare_formation(actual, expected)
        expected_receipt = pd.read_parquet(verify_ref(catalog['files'][row['tables']['receipt']], Path.cwd()))
        expected = expected.sort_values(['formation_date', 'ts_code']).reset_index(drop=True)
        expected_receipt = expected_receipt.sort_values('formation_date').reset_index(drop=True)
        def different_fields(left, right):
            require(set(left) == set(right) and len(left) == len(right), 'source comparison shape differs')
            return [key for key in left if not left[key].equals(right[key])]
        path = dest / (role + '-targets.parquet')
        actual.to_parquet(path, index=False)
        receipt_path = dest / (role + '-receipts.parquet')
        actual_receipt.to_parquet(receipt_path, index=False)
        matches[role] = {'direction': direction, 'different_dates': differences,
                         'different_target_fields': different_fields(actual, expected),
                         'different_receipt_fields': different_fields(actual_receipt, expected_receipt),
                         'targets_ref': {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': file_hash(path)},
                         'receipt_ref': {'path': str(receipt_path.resolve()), 'bytes': receipt_path.stat().st_size,
                                         'sha256': file_hash(receipt_path)}}
    write_json(dest/'source-comparison.json', {'schema': 'emn56_source_reconstruction_v1', 'item': 'EMN56-01', 'snapshot': snap.identity,
               'catalog_ref': catalog_ref, 'stable_fiscal_ties': stable, 'roles': matches,
               'expected_dates': len(days), 'supported_dates': int(supported.sum()), 'missing': gaps})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('descriptor', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--original-snapshot', type=Path,
                        default=Path('D:/bt_shared_data/quant_research/round6-emn-snapshots-v1/stocks'))
    args = parser.parse_args()
    run(args.descriptor, args.destination, args.original_snapshot)
