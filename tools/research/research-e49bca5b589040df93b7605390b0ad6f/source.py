"""Return-blind source, clock, identity and lot feasibility check for AER240."""
from pathlib import Path
import json
import shutil
import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import Snapshot, file_hash, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-e49bca5b589040df93b7605390b0ad6f'
ART = ROOT / 'artifacts/research-sessions' / RUN
SOURCE = ART / 'restored-originals'
manifest = read_json(ART / 'history-readback.json')
contract = read_json(ART / 'contract.json')
assert contract['execution']['initial_cash'] == 50000
assert len(contract['constraints']['assets']) == 44
basic_sha = 'f39c63db4600debbe25dd4d8f9b1859efdf32715d34510226bca58e2d21226ff'
basic_path = SOURCE / 'etf-basic.parquet'
shutil.copyfile(CentralStore().resolve(basic_sha), basic_path)
assert file_hash(basic_path) == basic_sha
returns_path = SOURCE / 'return-library44.parquet'
observed_path = SOURCE / 'observed-components44.parquet'
quote_path = SOURCE / 'quote-panel.parquet'
returns = pd.read_parquet(returns_path).set_index('trade_date').loc['2021-07-01':'2023-12-29']
observed = pd.read_parquet(observed_path).set_index('trade_date').loc['2021-07-01':'2023-12-29']
quote = pd.read_parquet(quote_path)
basic = pd.read_parquet(basic_path)
assert returns.shape == (609, 44) and observed.shape == returns.shape
assert set(returns.columns) == set(contract['constraints']['assets'])
assert len(quote.trade_date.unique()) == 609
previous = read_json(SOURCE / 'prior-selected-sources.json')
prechecked = tuple(previous['codes'])
assert len(prechecked) == 14
all_quote = {}
with Snapshot.reuse_scope():
    etf = Snapshot(contract['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
etf = etf[(etf.trade_date >= '2021-07-01') & (etf.trade_date <= '2023-12-29')]
for code in returns.columns:
    q = etf[etf.ts_code == code]
    all_quote[code] = {'rows': int(len(q)), 'eligible': int(q.eligible.sum()),
                       'return_missing': int(returns[code].isna().sum()),
                       'observed_false': int((~observed[code].astype(bool)).sum())}
quoted = sum(v['rows'] > 0 for v in all_quote.values())
assert quoted == 36
chosen = ('159919.SZ', '510300.SH', '159920.SZ', '511010.SH', '511260.SH', '518880.SH',
          '512480.SH', '512880.SH', '512800.SH', '512660.SH', '159928.SZ', '512170.SH')
assert set(chosen).issubset(set(prechecked))
rows = {}
for code in chosen:
    q = quote[quote.ts_code == code]
    r = returns[code]
    o = observed[code].astype(bool)
    idrow = basic[basic.ts_code == code]
    assert len(q) == 609 and len(r) == 609 and o.all() and r.notna().all(), code
    assert len(idrow) == 1 and idrow.iloc[0]['cname'] and idrow.iloc[0]['index_name'], code
    for col in ('raw_open', 'raw_high', 'raw_low', 'raw_close', 'raw_pre_close', 'raw_amount'):
        assert np.isfinite(q[col]).all() and q[col].gt(0).all(), (code, col)
    assert q.raw_high.ge(q[['raw_open', 'raw_close', 'raw_low']].max(axis=1)).all(), code
    assert q.raw_low.le(q[['raw_open', 'raw_close', 'raw_high']].min(axis=1)).all(), code
    rows[code] = {'identity': idrow[['cname', 'index_name']].iloc[0].to_dict(),
                  'quotes': len(q), 'observed': int(o.sum()), 'returns_missing': int(r.isna().sum()),
                  'open_min_cny_per_share': float(q.raw_open.min()),
                  'open_max_cny_per_share': float(q.raw_open.max()),
                  'one_lot_open_max_cny': float(100 * q.raw_open.max()),
                  'amount_unit': 'CNY thousand', 'return_unit': 'decimal total return'}
write_json(ART / 'source-audit.json', {
    'cohort': ['2021-07-01', '2023-12-29'], 'sessions': 609,
    'return_library_columns': 44, 'assets_with_quote_rows': quoted,
    'prechecked_full_609_carriers': len(prechecked), 'prechecked_codes': list(prechecked),
    'proposed_actual_rule_carriers': len(chosen), 'actual_codes': list(chosen),
    'quote_scope': all_quote, 'chosen': rows,
    'returns_ref': session.reference(returns_path), 'observed_ref': session.reference(observed_path),
    'quote_ref': session.reference(quote_path), 'identity_ref': session.reference(basic_path),
    'first_publication_pit_certified': False, 'exact_opening_capacity_certified': False,
    'candidate_targets_or_returns_computed': False,
    'clock': 'Retained formation T-close source, native T+1/T+2 opening execution; current-vintage limitation retained.'})
print(json.dumps({'return_columns': 44, 'quoted': quoted, 'prechecked': len(prechecked),
                  'actual_rule_codes': len(chosen), 'chosen_lot_max':
                  {c: round(v['one_lot_open_max_cny'], 2) for c, v in rows.items()}}, ensure_ascii=False))
