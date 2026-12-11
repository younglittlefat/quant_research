"""Read-only FIRE55 breadth-input audit against independent raw price endpoints."""
from pathlib import Path
import json

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import file_hash, read_json, write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT = Path(__file__).resolve().parents[3]
CHILD = Path('D:/git/quant-research-fire-ten-20261001-07')
RUN = 'research-a2b3ce51afa64d5fb07862f1c71af783'
REPORT = ROOT / 'reports/fire-ten-rounds-20261001'
OUT = ROOT / 'artifacts/fire-ten-rounds-20261001/round-07-momentum-probe.json'


def main():
    assert not OUT.exists()
    design_path = CHILD / 'artifacts/research-sessions' / RUN / 'designs.json'
    design = read_json(design_path)
    assert file_hash(Path(design['study_ref']['path'])) == design['study_ref']['sha256']
    adapter = FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'), initial_cash=1e6))
    # These columns reach the private breadth selector unchanged through the
    # financial left/asof joins. No portfolio targets or accounts are requested.
    f = adapter.context.snapshot('stocks').table('formation_features').copy()
    f.formation_date = pd.to_datetime(f.formation_date)
    days = pd.DatetimeIndex(sorted(f.formation_date.unique()))
    days = days[(days >= '2022-01-04') & (days <= '2025-12-31')][::12]
    f = f[f.formation_date.isin(days)]
    valid = (f.momentum.notna() & f[['circ_mv', 'adv20', 'beta120', 'vol120']].notna().all(axis=1)
             & f.circ_mv.gt(0) & f.adv20.gt(1e7) & f.payout.gt(0))
    rows = f.loc[valid, ['formation_date', 'ts_code', 'momentum']].copy()
    assert not rows.duplicated(['formation_date', 'ts_code']).any()
    assert len(days) == 17 and np.isfinite(rows.momentum).all()
    codes = set(rows.ts_code)
    index_path = Path('D:/bt_shared_data/research_cache/equity_market_neutral/emn52_data_native_v2/stock_panel_cache_refs.json')
    chunks, sources = [], []
    for ref in read_json(index_path):
        if ref['materialized_coverage']['min_trade_date'] > '20251231':
            continue
        path = Path(ref['data_path'])
        data = pd.read_pickle(path) if path.suffix == '.pkl' else pd.read_parquet(path)
        assert len(data) == ref['row_count']
        selected = data[data.ts_code.isin(codes)][['ts_code', 'trade_date', 'adjusted_close']].copy()
        chunks.append(selected)
        sources.append({**reference(path), 'original_rows': len(data), 'selected_rows': len(selected)})
    panel = pd.concat(chunks, ignore_index=True)
    panel.trade_date = pd.to_datetime(panel.trade_date)
    panel.adjusted_close = pd.to_numeric(panel.adjusted_close, errors='coerce')
    prices = panel.pivot(index='trade_date', columns='ts_code', values='adjusted_close').sort_index()
    calculated = prices.shift(20) / prices.shift(120) - 1
    observed = np.asarray([calculated.at[r.formation_date, r.ts_code] for r in rows.itertuples()], float)
    expected = rows.momentum.to_numpy(float)
    assert np.isfinite(observed).all()
    assert np.allclose(observed, expected, rtol=1e-8, atol=1e-13)
    definition = ROOT / 'reports/research-92f234c3451648efa72bbf0583fe06df/receipts/source-feature-definition.py'
    assert file_hash(definition) == 'acbfa193527ccc4a7f8cc0f87b6cd203a5000b2614f24961725a281f403d1fae'
    per_day = []
    for day, group in rows.groupby('formation_date'):
        i = prices.index.get_loc(day)
        breadth = float(group.momentum.gt(0).mean())
        per_day.append({'formation': str(day.date()), 'rows': len(group),
                        'start_endpoint': str(prices.index[i-120].date()),
                        'end_endpoint': str(prices.index[i-20].date()),
                        'positive_fraction': breadth, 'implied_equity_target': .25 + .35*breadth})
    result = {'run_id': RUN, 'scope': 'FIRE55-04 complete frozen breadth population; no targets or accounts run',
              'design_ref': reference(design_path), 'study_ref': design['study_ref'],
              'source_identities': adapter.sources, 'source_index': reference(index_path),
              'source_panels': sources, 'source_definition': reference(definition),
              'rows_checked': len(rows), 'unique_codes': len(codes),
              'max_absolute_error': float(np.max(np.abs(observed-expected))), 'source_missing_rows': 0,
              'formula': 'adjusted_close.shift(20)/adjusted_close.shift(120)-1',
              'per_formation': per_day,
              'limitations': 'Historical price-window consistency only; not first-publication PIT, independent confirmation or an account result.'}
    write_json(OUT, result)
    store = CentralStore()
    refs = [reference(OUT), reference(Path(__file__)), reference(design_path),
            design['study_ref'], reference(index_path), reference(definition)] + sources
    counts = store.archive_evidence(refs, ROOT)
    store.resolve_many(r['sha256'] for r in refs)
    receipt = REPORT / 'receipts/round-07-momentum-probe-archive.json'
    assert not receipt.exists()
    write_json(receipt, {'probe_ref': reference(OUT), 'refs': refs, 'archive': counts,
                         'NAS_readback': True, 'rows_checked': len(rows),
                         'max_absolute_error': result['max_absolute_error'], 'account_recalculation': False})
    store.archive_evidence([reference(receipt)], ROOT)
    print(json.dumps({'rows': len(rows), 'codes': len(codes), 'max_absolute_error': result['max_absolute_error'],
                      'probe_ref': reference(OUT), 'equity_min': min(r['implied_equity_target'] for r in per_day),
                      'equity_max': max(r['implied_equity_target'] for r in per_day)}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
