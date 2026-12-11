"""Read-only parent check of the inherited v3 source and incomplete FIRE bridge."""
from pathlib import Path
import importlib.util
import traceback

from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.lanes.adapters import Context, StockResearch


def main():
    root = Path(__file__).resolve().parents[3]
    workspace = Path('D:/git/quant-research-r5-acceptance-fire')
    source = Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3')
    path = workspace / 'tools/research/round5-onboarding/provider.py'
    spec = importlib.util.spec_from_file_location('round5_fire_unmerged_bridge', path)
    provider = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(provider)
    request = {'lane': 'bank_fire_cashflow', 'config': {'lane': 'bank_fire_cashflow',
               'snapshot_root': str(source)}, 'execution': {'initial_cash': 50000},
               'window': {'start': '2022-01-04', 'end': '2025-12-31'}}
    with Snapshot.reuse_scope():
        prepared = provider.prepare(request)
        adapter = prepared['adapter']
        try:
            adapter.preflight(prepared['targets'], prepared['details'])
            preflight = {'status': 'passed'}
        except Exception as exc:
            preflight = {'status': 'failed', 'exception': type(exc).__name__, 'reason': str(exc),
                         'traceback': traceback.format_exc()}
        stocks = Snapshot(source / 'stocks')
        quote_codes = set(stocks.table('quotes').ts_code)
        quote_codes.update(stocks.table('quote_supplement').ts_code)
        emn = StockResearch('equity_market_neutral', Context(source, initial_cash=1000000))
        result = {'source_root': str(source), 'source_revision_ref': {
                      'path': str(root / 'reports/second-pass-v1/source_revision.json'),
                      'sha256': file_hash(root / 'reports/second-pass-v1/source_revision.json')},
                  'provider_ref': {'path': str(path), 'sha256': file_hash(path)},
                  'stock_source_identity': stocks.identity,
                  'stock_manifest_sha256': file_hash(stocks.root / 'manifest.json'),
                  'fire_sources': adapter.sources, 'sessions': len(prepared['sessions']),
                  'target_rows': len(prepared['targets']),
                  'missing_base_market_codes': sorted(set(prepared['targets'].ts_code) - set(adapter.market.codes)),
                  'actual_fire_adapter_preflight': preflight,
                  'emn_stock_adapter_constructed': True, 'emn_sources': emn.sources,
                  'stock_quote_codes_including_supplement': len(quote_codes),
                  'central_mutations': 0, 'account_replays': 0,
                  'conclusion': 'Prior v2 duplicate-action failure is real but already addressed by the existing v3 adjudication. v3 prepare is not successful Base execution preflight; FIRE bridge omits a real gold ETF. EMN full Base coverage/slots/market rules remain separate questions.'}
        assert result['missing_base_market_codes'] == ['518880.SH']
        assert preflight['status'] == 'failed'
        write_json(root / 'reports/research-efficiency-round5/receipts/v3-source-and-fire-bridge.json', result)
        print({k: result[k] for k in ('stock_source_identity', 'sessions', 'target_rows',
                                    'missing_base_market_codes', 'emn_stock_adapter_constructed')})


if __name__ == '__main__':
    main()
