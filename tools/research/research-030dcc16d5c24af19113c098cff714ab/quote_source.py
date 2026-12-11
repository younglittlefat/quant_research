"""Verify original T-close quote range for two CSI300 ETF carriers."""
from pathlib import Path
import json
import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-030dcc16d5c24af19113c098cff714ab'
ART = ROOT / 'artifacts/research-sessions' / RUN
mandate = read_json(ART / 'contract.json')
codes = ('159919.SZ', '510300.SH')
with Snapshot.reuse_scope():
    q = Snapshot(mandate['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
q = q[(q.ts_code.isin(codes)) & (q.trade_date >= '2021-07-01') &
      (q.trade_date <= '2023-12-29')].copy().sort_values(['trade_date', 'ts_code'])
q['trade_date'] = pd.to_datetime(q.trade_date)
cols = ['raw_open', 'raw_high', 'raw_low', 'raw_close', 'raw_pre_close']
rows = {}
for code in codes:
    x = q[q.ts_code == code]
    assert len(x) == 609 and x.observed_quote.all() and x.eligible.all(), code
    for col in cols:
        assert np.isfinite(x[col]).all() and x[col].gt(0).all(), (code, col)
    assert x.raw_high.ge(x[['raw_open', 'raw_close', 'raw_low']].max(axis=1)).all(), code
    assert x.raw_low.le(x[['raw_open', 'raw_close', 'raw_high']].min(axis=1)).all(), code
    rows[code] = {'rows': len(x), 'min_low_cny_per_share': float(x.raw_low.min()),
                  'max_high_cny_per_share': float(x.raw_high.max())}
out = ART / 'quote-panel.parquet'
q[['trade_date', 'ts_code', *cols]].to_parquet(out, index=False)
write_json(ART / 'quote-source.json', {
    'quote_ref': session.reference(out), 'rows': rows,
    'unit': 'retained raw CNY/share; high/low ratio is unitless and known after T close',
    'clock': 'T close observed source for T+1/T+2 execution; first vintage and opening depth unproven',
    'first_publication_certified': False,
    'candidate_targets_computed': False, 'candidate_returns_computed': False,
})
print(json.dumps({'rows': rows}, ensure_ascii=False))