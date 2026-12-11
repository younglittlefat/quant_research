"""Verify actual feature windows and units before candidate targets or NAV."""
from pathlib import Path
import json
import numpy as np
from quant_research.adapters.storage import write_json
from quant_research.continuity.execution import prepare
from quant_research.continuity.contracts import require
from quant_research.continuity.session import session_scope
from workflow import context, SYMBOLS, WINDOW
root, out, report, ledger = context(Path(__file__).resolve().parents[3])
m = ledger.mandate(ledger.status()['state'])
with session_scope(ledger) as timer, timer.stage('actual_feature_windows'):
    item = prepare(m['benchmarks']['deployed'], {'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':WINDOW}, root)
    q = item['adapter'].quotes
    def table(c):
        return q.pivot(index='trade_date', columns='ts_code', values=c)[SYMBOLS].sort_index()
    p = table('adjusted_close'); r = p.pct_change(fill_method=None); a = table('amount_cny')
    high, low, close = (table(c) for c in ('high','low','close'))
    span = high - low
    loc = ((2*close-high-low)/span.where(span>0)).where(span>0,0.).where(close.notna()&high.notna()&low.notna())
    features = {'risk63':r.rolling(63,min_periods=63).std(), 'prior63_excluding21':r.shift(21).rolling(63,min_periods=63).std(), 'recent21':r.rolling(21,min_periods=21).std(), 'return63':p/p.shift(63)-1, 'weighted_location63':(loc*a).rolling(63,min_periods=63).sum()/a.rolling(63,min_periods=63).sum(), 'median_location63':loc.rolling(63,min_periods=63).median(), 'skew63':r.rolling(63,min_periods=63).skew(), 'serial63':r.rolling(63,min_periods=63).corr(r.shift(1))}
    formations = item['sessions'][:-1][::20]
    missing = {k:int(v.loc[formations].isna().sum().sum()) for k,v in features.items()}
    require(all(x==0 for x in missing.values()), 'actual feature missing on formation')
    require(np.allclose(a.to_numpy(), table('amount').to_numpy()*1000,equal_nan=True),'turnover unit mismatch')
    require((high.loc[item['sessions']] >= low.loc[item['sessions']]).all().all(),'invalid OHLC')
    record = {'window':WINDOW,'formation_count':len(formations),'first_formation':str(formations[0]),'features_missing_at_formations':missing,'amount_unit':'CNY; T close information','price_unit':'CNY per ETF share; adjusted_close uses admitted corporate-action factor','zero_range_days_by_asset':(span.loc[item['sessions']]==0).sum().to_dict(),'candidate_targets_or_NAV_inspected':False,'status':'passed'}
    write_json(out/'actual-feature-checks.json', record)
    print(json.dumps(record))
