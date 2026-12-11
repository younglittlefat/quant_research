"""Check retained CSI300 raw quote range before any target or return evaluation."""
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-83106ab18190477b91e5c172c35b33a3'
ART = ROOT / 'artifacts/research-sessions' / RUN
mandate = read_json(ART / 'contract.json')
with Snapshot.reuse_scope():
    q = Snapshot(mandate['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
q = q[(q.ts_code == '159919.SZ') & (q.trade_date >= '2021-07-01') &
      (q.trade_date <= '2023-12-29')].copy().sort_values('trade_date')
q['trade_date'] = pd.to_datetime(q.trade_date)
assert len(q) == 609 and q.observed_quote.all() and q.eligible.all()
cols = ['raw_open', 'raw_high', 'raw_low', 'raw_close', 'raw_pre_close']
for col in cols:
    assert np.isfinite(q[col]).all() and q[col].gt(0).all(), col
assert q.raw_high.ge(q[['raw_open', 'raw_close', 'raw_low']].max(axis=1)).all()
assert q.raw_low.le(q[['raw_open', 'raw_close', 'raw_high']].min(axis=1)).all()
out = ART / 'quote-panel.parquet'
q[['trade_date', *cols]].to_parquet(out, index=False)
write_json(ART / 'quote-source.json', {
    'quote_ref': session.reference(out), 'rows': len(q), 'code': '159919.SZ',
    'minimum_raw_low_cny_per_share': float(q.raw_low.min()),
    'maximum_raw_high_cny_per_share': float(q.raw_high.max()),
    'unit': 'retained raw CNY/share; high/low ratio unitless and known after T close',
    'clock': 'T-close observed source for T+1/T+2 execution; first vintage and opening depth unproven',
    'first_publication_certified': False, 'candidate_targets_computed': False,
    'candidate_returns_computed': False})
print({'rows': len(q), 'min_low': float(q.raw_low.min())})