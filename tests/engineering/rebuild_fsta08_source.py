"""Re-form FSTA08-04 from membership, monthly quotes and raw daily price/amount."""

import argparse
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from time import perf_counter

import pandas as pd

from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from quant_research.runner import frame_identity
from quant_research_backtest_service.historical_replay import _Accounts, _frozen_frame, _read_original_manifest
from quant_research_backtest_service.historical_replay_catalog import historical_catalog_scope
from quant_research_signal_runtime import adapter
from quant_research_signals import native, operators, preparation, sector


ITEM = 'FSTA08-04'
DEFINITION = '68af4e01e5dee7689641264a626f7ff898a04f874e7108e1cf1fc7afaf3fefff'
CATALOG = '42d85a9e61e21c09b3735e2d189b047319f26bcc3f45ec336d8fcdba39bacbfd'
SNAPSHOT = '2c4c1a5333d0c14bea72a29f5cafcb3a9575ea7f5a0b5d8611c5997ec4f5ece5'
KEY = 'downside_impact_asymmetry'
KEYS = ['formation_date', 'ts_code']
WORKSPACE = Path(__file__).resolve().parents[2]


def reference(path):
    return {'path': str(path.resolve()), 'bytes': path.stat().st_size, 'sha256': file_hash(path)}


def rebuild_members(values, cutoff):
    raw = values['raw_daily'].dropna(subset=['open_price', 'close_price', 'adj_factor'])
    panel = values['panel'].dropna(subset=['open', 'close'])
    quotes = pd.concat([panel.loc[panel.trade_date.le(cutoff)], raw.loc[raw.trade_date.gt(cutoff)]])
    quoted = quotes.groupby('trade_date').ts_code.agg(set)
    dates = pd.DatetimeIndex(sorted(values['prices'].trade_date.unique()))
    ends = pd.Series(dates).groupby(dates.to_period('M')).max()
    members = values['memberships'].copy()
    for field in ('in_date', 'out_date'):
        members[field] = pd.to_datetime(members[field], format='mixed')
    for name in ('base_targets', 'financial_targets'):
        formed = []
        industries = ['broker', 'insurer', 'other_financial']
        if name == 'financial_targets':
            industries.append('bank')
        for day in ends:
            group = members.loc[members.in_date.le(day) & (members.out_date.isna() | members.out_date.ge(day))
                                & members.ts_code.isin(quoted[day]) & members.subindustry.isin(industries)]
            require(group.groupby('ts_code').subindustry.nunique().le(1).all(), 'conflicting active industries')
            group = group.drop_duplicates('ts_code')[['ts_code', 'subindustry']].copy()
            weight = 1. / len(group)
            if day <= cutoff:
                # The admitted prefix came through the original pandas CSV reader.
                weight = pd.read_csv(StringIO('weight\n' + str(weight) + '\n')).weight.iloc[0]
            formed.append(group.assign(formation_date=day, target_weight=weight))
        data = pd.concat(formed, ignore_index=True)
        expected = values[name][[*KEYS, 'subindustry', 'target_weight']].copy()
        expected.formation_date = pd.to_datetime(expected.formation_date)
        # Only restore the frozen row order. Membership and weights are independently reconstructed.
        ordered = expected[KEYS].merge(data, on=KEYS, how='left', validate='one_to_one')
        require(len(ordered) == len(data), 'extra reconstructed members', table=name)
        pd.testing.assert_frame_equal(ordered, expected, check_exact=True)
        values[name] = ordered


def calculate(root, *, item_id=ITEM, definition=DEFINITION):
    market = root / 'fsta'
    catalog = root / 'targets' / 'manifest.json'
    require(file_hash(market / 'manifest.json') == SNAPSHOT and file_hash(catalog) == CATALOG,
            'FSTA raw snapshot or comparison catalog differs')
    snapshot = read_json(market / 'manifest.json')
    inputs = {}
    tables = ['memberships', 'panel', 'raw_daily', 'daily_basic', 'prices', 'base_targets', 'financial_targets']
    if item_id == 'FSTA09-03':
        tables.extend(['financial_indicator', 'balance_sheet', 'state', 'shibor'])
    for name in tables:
        row = snapshot['entries'][name]
        path = market / row['file']
        require(file_hash(path) == row['sha256'], 'raw source differs', table=name)
        inputs[name] = pd.read_parquet(path)
    for name in ('panel', 'raw_daily', 'prices'):
        inputs[name]['trade_date'] = pd.to_datetime(inputs[name].trade_date)
    admission = read_json(verify_ref(snapshot['source_admission_ref'], WORKSPACE))
    rebuild_members(inputs, pd.Timestamp(admission['preserved_prefix_end']))
    body = read_json(catalog)
    group = item_id[4:6]
    item = body['items'][group+':'+item_id]
    require(item['candidate_id'] == definition, 'wrong FSTA strategy')
    if item_id == 'FSTA09-03':
        require(item['key'] == 'annual_profitability_level', 'unexpected financial signal')
        calculation = sector.monthly_ranking(adapter.prepare_sector_inputs(inputs), key=item['key'], direct_parent=True)
    else:
        require(item_id == ITEM and item['key'] == KEY, 'unsupported FSTA source')
        calculation = sector.monthly_ranking(adapter.prepare_sector_prices(inputs), key=KEY)
    for role, direction in body['groups'][group]['target_directions'].items():
        expected = item['directions'][str(direction)]['tables']
        for table, current in [('targets', calculation.targets[role]), ('receipt', calculation.receipts[role])]:
            ref = body['files'][expected[table]]
            path = catalog.parent / (expected[table] + '.parquet')
            require(file_hash(path) == ref['sha256'], 'original comparison table differs')
            pd.testing.assert_frame_equal(current, pd.read_parquet(path), check_exact=True)
    return calculation


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('freeze', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--item', choices=(ITEM, 'FSTA09-03'), default=ITEM)
    cli.add_argument('--source', type=Path, default=Path('D:/bt_shared_data/quant_research/period-coverage-20261006/fsta-native'))
    args = cli.parse_args()
    require(Path(sector.__file__).resolve().is_relative_to(WORKSPACE/'src'), 'signal imported from different checkout')
    start = perf_counter()
    definition = DEFINITION if args.item == ITEM else '2d56d2e1e1351f6c451c1d62d6187fa959cb4488ec5bcb60851baaf2fb95af5f'
    schema = 'fsta08_source_reconstruction_v1' if args.item == ITEM else 'fsta09_source_reconstruction_v1'
    result = {'schema': schema, 'item': args.item, 'definition_sha256': definition,
              'started_at': datetime.now(timezone.utc).isoformat(), 'catalog_sha256': CATALOG,
              'snapshot_sha256': SNAPSHOT, 'cohorts': {}, 'funded_accounts': 0,
              'code_refs': [reference(Path(p)) for p in (__file__, adapter.__file__, native.__file__,
                                                         operators.__file__, preparation.__file__, sector.__file__)]}
    calculation = calculate(args.source, item_id=args.item, definition=definition)
    result['formation_seconds'] = perf_counter() - start
    args.output.mkdir()
    for cell in read_json(args.freeze)['plans']:
        path = Path(cell['template'])
        require(file_hash(path) == cell['template_sha256'], 'historical FSTA template changed')
        plan = read_json(path)
        execution = plan['execution']
        with historical_catalog_scope(execution):
            adapter_state = _Accounts(execution)
            dates = pd.DatetimeIndex(adapter_state.plan['delivery_contract']['sessions'])
            roles = {}
            for role in calculation.targets:
                members = {n: v['account_id'] for n, v in adapter_state.gold.items()
                           if adapter_state.role_inputs[n] == role}
                require(members, 'role missing from source account inventory', role=role)
                row = {'original_accounts': members}
                for table, full, artifact in [('targets', calculation.targets[role], 'frozen_targets'),
                                              ('receipt', calculation.receipts[role], 'formation_receipt')]:
                    fresh = full.loc[full.formation_date.ge(dates[0]) & full.formation_date.lt(dates[-2])].reset_index(drop=True)
                    original = adapter_state.gold[next(iter(members))]
                    folder, manifest = _read_original_manifest(adapter_state.source_root, original, WORKSPACE)
                    pd.testing.assert_frame_equal(fresh, _frozen_frame(folder, manifest, artifact, WORKSPACE), check_exact=True)
                    field = 'targets' if table == 'targets' else 'formation_receipt'
                    identity = frame_identity(fresh)
                    require(all(adapter_state.gold[n]['identity'][field] == identity for n in members), 'account input differs')
                    fn = args.output / f"{cell['cohort']}-{role}-{table}.parquet"
                    fresh.to_parquet(fn, index=False)
                    row[table+'_ref'] = reference(fn)
                row['decision_dates'] = pd.DatetimeIndex(fresh.formation_date).strftime('%Y-%m-%d').tolist()
                roles[role] = row
            result['cohorts'][cell['cohort']] = {'comparison_id': plan['trial_id'], 'original_plan_ref': execution['plan_ref'],
                                                'market_plan_ref': reference(path), 'roles': roles}
            print(cell['cohort'], 'exact', flush=True)
    require(len(result['cohorts']) == 8, 'incomplete FSTA source matrix')
    result['wall_seconds'] = perf_counter() - start
    write_json(args.output/'source-proof.json', result)


if __name__ == '__main__':
    main()
