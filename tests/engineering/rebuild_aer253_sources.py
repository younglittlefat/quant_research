"""Re-form the conditional gold allocation on each original cash-start calendar."""

import argparse
from pathlib import Path

import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity.contracts import require
from quant_research_signals.aer import bond_bad_gold_response
from quant_research_signals.model import SignalError
from tools.aer_historical_reconstruction import load_inputs


def ref(path):
    return {'path': str(path.resolve()), 'sha256': file_hash(path), 'bytes': path.stat().st_size}


def rebuild(freeze, output):
    records = read_json(freeze)['covered']['AER253-04']['plans']
    first = next(row for row in records if row['cohort'] == 'cash_start_2021')
    store = CentralStore()
    def document(reference):
        return read_json(store.resolve(reference['sha256']))
    plan = document(read_json(first['file'])['execution']['plan_ref'])
    catalog_ref = plan['delivery_contract']['base_provider']['config']['catalog_ref']
    cat = document(catalog_ref)
    candidate = cat['items']['AER253-04']
    config = candidate['definition']['candidate']['config']
    quote_map = document({'sha256': '038a25959caa29537c632cffd5b0ace59d2fc0bb3666bde70ad16b91cacd83a7'})
    original_quote = config['quote_ref']['sha256']
    extended_quote = quote_map['quote_extensions'][original_quote]['extended_ref']
    quotes = pd.read_parquet(store.resolve(extended_quote['sha256']), columns=['trade_date', 'ts_code', 'eligible'])
    quotes.trade_date = pd.to_datetime(quotes.trade_date)
    eligible = quotes.pivot(index='trade_date', columns='ts_code', values='eligible')
    snapshot = Snapshot(Path(cat['snapshot_root']))
    require(snapshot.identity == cat['snapshot_identity'], 'ETF execution snapshot changed')
    for key in ('base_quotes', 'etf_quotes'):
        frame = snapshot.table(key).copy()
        frame.trade_date = pd.to_datetime(frame.trade_date)
        fields = ['raw_open', 'raw_close', 'raw_volume'] if 'raw_open' in frame else ['open', 'close', 'volume']
        extra = frame.set_index(['trade_date', 'ts_code'])[fields].gt(0).all(axis=1).unstack()
        for code in extra.columns.difference(eligible.columns):
            eligible[code] = extra[code]
    shared = load_inputs(store.object_path('0' * 64).parents[2])
    returns, observed, base, _ = shared['panels']
    proof = {'schema': 'aer253_source_reconstruction_v1', 'item': 'AER253-04', 'catalog_ref': catalog_ref,
             'definition': candidate['candidate_id'], 'market': snapshot.identity, 'eligible_ref': extended_quote,
             'c889': shared['provenance'], 'cohorts': {}}
    for cohort in ['continuous', *(f'cash_start_{year}' for year in range(2020, 2027))]:
        period = cat['cohorts'].get(cohort)
        window = period['window'] if period else {'start': '2020-01-02', 'end':
                                                  '2026-09-30' if cohort == 'continuous' else '2020-12-31'}
        values = {'base': base.loc[window['start']:window['end']], 'returns': returns, 'observed': observed,
                  'panels': {'eligible': eligible}}
        cell = output / cohort
        cell.mkdir(exist_ok=True, parents=True)
        roles = {}
        for original, provider in candidate['providers'].items():
            role = 'information' if original == 'candidate' else original
            try:
                formed = bond_bad_gold_response(values, role=role)
            except SignalError as err:
                if cohort != 'cash_start_2020' or str(err) != 'no source-ready signal':
                    raise
                roles[role] = {'status': 'no_source_ready_signal'}
                continue
            target, receipt = formed.targets[role], formed.receipts[role]
            if period:
                oracle = period['providers'][provider]
                saved = pd.read_parquet(store.resolve(oracle['target_ref']['sha256'])).set_index('formation_date')
                pd.testing.assert_frame_equal(target.reindex(columns=saved.columns, fill_value=0.), saved,
                                              check_names=False, check_exact=True)
                pd.testing.assert_frame_equal(receipt, pd.read_parquet(store.resolve(oracle['receipt_ref']['sha256'])),
                                              check_exact=True)
            targets, receipts = cell/(role+'-targets.parquet'), cell/(role+'-receipt.parquet')
            target.to_parquet(targets)
            receipt.to_parquet(receipts, index=False)
            roles[role] = {'targets_ref': ref(targets), 'receipt_ref': ref(receipts),
                           'source_ready_days': int(receipt.risk_ready.sum())}
        proof['cohorts'][cohort] = {'window': window, 'roles': roles}
    write_json(output/'proof.json', proof)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('freeze', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    rebuild(args.freeze, args.output)
