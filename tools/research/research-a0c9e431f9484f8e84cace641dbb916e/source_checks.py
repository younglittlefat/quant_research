"""Inspect actual feature windows, units, and timing before any candidate target or NAV."""
from pathlib import Path
import json
import numpy as np
from quant_research.adapters.storage import write_json
from quant_research.continuity.execution import prepare
from quant_research.continuity.contracts import require
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.session import session_scope

ROOT = Path(__file__).resolve().parents[3]
RUN = 'research-a0c9e431f9484f8e84cace641dbb916e'
OUT = ROOT / 'artifacts/research-sessions' / RUN
SYMBOLS = ['510300.SH', '159920.SZ', '513520.SH', '518880.SH',
           '159980.SZ', '159981.SZ', '159985.SZ']
WINDOW = {'start': '2020-08-13', 'end': '2026-09-08'}
ledger = MySQLResearchLedger('trend_following', workspace=ROOT)
mandate = ledger.mandate(ledger.status()['state'])
with session_scope(ledger) as timer, timer.stage('actual_feature_windows'):
    item = prepare(mandate['benchmarks']['deployed'],
                   {'mandate': mandate, 'lane': 'trend_following',
                    'execution': mandate['execution'], 'constraints': mandate['constraints'],
                    'window': WINDOW}, ROOT)
    q = item['adapter'].quotes
    def table(column):
        return q.pivot(index='trade_date', columns='ts_code', values=column)[SYMBOLS].sort_index()
    price = table('adjusted_close')
    ret = price.pct_change(fill_method=None)
    amount = table('amount_cny')
    vol = ret.rolling(63, min_periods=63).std()
    features = {
        'return63': price / price.shift(63) - 1,
        'vol63': vol,
        'prior_relief63': ret.shift(21).rolling(63, min_periods=63).std(),
        'recent_relief21': ret.rolling(21, min_periods=21).std(),
        'downside63': np.sqrt(ret.clip(upper=0).pow(2).rolling(63, min_periods=63).mean()),
        'path_abs63': ret.abs().rolling(63, min_periods=63).sum(),
    }
    formations = item['sessions'][:-1][::20]
    missing = {key: int(value.loc[formations].isna().sum().sum()) for key, value in features.items()}
    corr_unavailable = 0
    for day in formations:
        window = ret.loc[:day, SYMBOLS].tail(63)
        if len(window) != 63 or window.isna().any().any():
            corr_unavailable += 1
    require(all(value == 0 for value in missing.values()), 'actual feature missing at formation')
    require(corr_unavailable == 0, 'correlation window missing at formation')
    require(np.allclose(amount.to_numpy(), table('amount').to_numpy() * 1000, equal_nan=True),
            'turnover unit mismatch')
    require((table('high').loc[item['sessions']] >= table('low').loc[item['sessions']]).all().all(),
            'invalid OHLC')
    record = {'window': WINDOW, 'formation_count': len(formations),
              'first_formation': str(formations[0]), 'last_formation': str(formations[-1]),
              'features_missing_at_formations': missing, 'correlation_windows_missing': corr_unavailable,
              'price_unit': 'CNY per ETF share; adjusted close uses admitted action factor',
              'amount_unit': 'full-session CNY turnover, not opening capacity',
              'information_clock': 'T close features to T+1 raw open, stress T+2; current revision lacks first vintage',
              'research_event_unit': 'formation decisions; source days are not effective interventions or power',
              'candidate_targets_or_NAV_inspected': False, 'status': 'passed'}
    write_json(OUT / 'actual-feature-checks.json', record)
    print(json.dumps(record, ensure_ascii=False))