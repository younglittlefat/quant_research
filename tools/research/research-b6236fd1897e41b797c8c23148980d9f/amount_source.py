"""冻结前核二级ETF成交额来源；仅给AER231-04提供T收盘已知数据。"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import Snapshot, read_json, write_json
from quant_research.continuity import session

ROOT = Path.cwd().resolve()
RUN = 'research-b6236fd1897e41b797c8c23148980d9f'
ART = ROOT / 'artifacts/research-sessions' / RUN
m = read_json(ART / 'contract.json')
codes = ('159919.SZ', '159922.SZ')
with Snapshot.reuse_scope():
    q = Snapshot(m['benchmarks']['deployed']['config']['snapshot_root']).table('etf_quotes')
q = q[(q.trade_date >= '2021-07-01') & (q.trade_date <= '2023-12-29') & q.ts_code.isin(codes)].copy()
q['trade_date'] = pd.to_datetime(q['trade_date'])
assert len(q) == 1218 and q.groupby('ts_code').size().eq(609).all()
rows = {}
for code in codes:
    x = q[q.ts_code == code].sort_values('trade_date')
    amounts = pd.to_numeric(x.raw_amount, errors='coerce')
    assert x.observed_quote.all() and x.eligible.all() and np.isfinite(amounts).all()
    assert amounts.gt(0).all()
    rows[code] = {'count': len(x), 'missing': int(amounts.isna().sum()),
                  'nonpositive': int(amounts.le(0).sum()), 'min_thousand_cny': float(amounts.min()),
                  'median_thousand_cny': float(amounts.median()),
                  'max_thousand_cny': float(amounts.max()),
                  'first_40_session_date': str(x.trade_date.iloc[39].date())}
panel = q.pivot(index='trade_date', columns='ts_code', values='raw_amount').sort_index()
assert list(panel.columns) == sorted(codes) and panel.notna().all().all()
panel.index.name = 'trade_date'
panel.to_parquet(ART / 'turnover-amount-panel.parquet')
write_json(ART / 'turnover-amount-source.json', {
    'rows': rows, 'panel_ref': session.reference(ART / 'turnover-amount-panel.parquet'),
    'source_ref': session.reference(ART / 'contract.json'),
    'unit': 'raw_amount is retained fund_daily transaction value in thousand CNY, not ETF share units; ratio of rolling means is dimensionless',
    'clock': 'T raw_amount available at T close for T+1/T+2; 20+20 observed sessions, no zero denominator; current vintage, first publication unproven',
    'scope': 'These are ETF secondary-market transactions, not index constituent turnover, net inflow, or observed transfer of size-segment capital.',
    'candidate_targets_computed': False, 'candidate_returns_computed': False})
print(json.dumps(rows, ensure_ascii=False))