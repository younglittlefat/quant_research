"""Form AER255's archived target stream under the R105-D execution contract."""

import argparse
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pandas as pd

from ops.backtest_service.admit_research_orders import archive_order_inputs, publish_spec, reference, store_for
from ops.blind_oracle.aer_orders import account_market, capacity
from ops.blind_oracle.etf_orders import EngineeringInputs
from ops.blind_oracle.r105d_nomination import START, dense, form
from quant_research_backtest_service.daily import daily_release
from quant_research_blind_oracle.adapters.trend_etf import TrendETF


LIVE_MANIFEST = Path('reports/blind-oracle-live-bases-20261210/manifest.json')
TRIAL = 'r105d-aer255-matched-execution-20261211'


def prepare(root):
    live = json.loads(LIVE_MANIFEST.read_bytes())['accounts']['aer255_live_base'][0]
    source = (Path(os.environ['BT_ARCHIVE_ROOT']) / live['path']).parent
    manifest_path = source / 'manifest.json'
    manifest_ref = reference(manifest_path)
    if manifest_ref['sha256'] != live['account_manifest_sha256']:
        raise ValueError('Central AER255 account manifest differs')
    manifest = json.loads(manifest_path.read_bytes())
    identity = manifest['identity']
    if identity['initial_cash'] != 50000 or identity['account_window'] != dict(start=START, end=live['end']):
        raise ValueError('Unexpected AER255 period or capital')
    folder = root / 'aer255-matched'
    folder.mkdir(exist_ok=True)
    inputs = EngineeringInputs(folder)
    inputs.pin(manifest_path)
    def archived_table(name):
        member = manifest['tables'][name]
        path = source / member['file']
        if inputs.pin(path)['sha256'] != member['sha256']:
            raise ValueError(f'Central AER255 table differs: {name}')
        return pd.read_parquet(path).set_index('formation_date')

    targets = archived_table('frozen_targets')
    formation = archived_table('formation_receipt')
    if not targets.index.equals(formation.index):
        raise ValueError('AER255 target and event calendars differ')
    days = targets.index.strftime('%Y-%m-%d').tolist()
    market = json.loads((root / 'market.json').read_bytes())
    if days != [day for day in market['sessions'] if day <= live['end']]:
        raise ValueError('AER255 and R105-D trading calendars differ')
    market['sessions'] = days
    codes = sorted(targets.columns[targets.ne(0).any()])
    events = formation.actual_target_event
    grid = {day.strftime('%Y-%m-%d'): {code: w for code, w in row.items() if w > 0}
            for day, row in targets.loc[events, codes].iterrows()}
    pd.testing.assert_frame_equal(dense(grid, days, codes), targets[codes], check_exact=True,
                                  check_dtype=False, check_index_type=False)
    release = daily_release()
    settings = json.loads((release / 'installation.json').read_bytes())
    binary = release / 'qr-backtest.exe'
    if reference(binary)['sha256'] != settings['build_sha256']:
        raise ValueError('Installed Rust build differs')
    store = store_for(settings)
    amount = TrendETF().bars(codes, START, days[-1])['amount']
    account = account_market(inputs, market, days, codes)
    with store.batch_connections(), store.verified_cas_scope():
        capacity_ref = capacity(inputs, store, SimpleNamespace(cache={'source_amount': amount}), days, codes)
    market['execution'] = dict(aer_inputs_ref=capacity_ref)
    market_ref = inputs.save('market', market)
    strategy = inputs.save('strategy', dict(schema='central-aer255-reference-v1', central_account=live,
        original_targets=manifest['tables']['frozen_targets'], original_events=manifest['tables']['formation_receipt'],
        central_manifest=manifest_ref, formation_code=inputs.pin(Path(__file__))))
    admission, rows = form(inputs, account, binary, {'candidate': grid}, strategy, market_ref,
                           dict(exact_central_targets=True, central_manifest=manifest_ref), TRIAL)
    with store.batch_connections():
        archive_order_inputs(store, {path: digest for digest, path in inputs.paths.items()}, io_workers=4)
    print(publish_spec(release, folder, admission, rows))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    prepare(parser.parse_args().output.resolve())
