"""Check actual feature windows and price decomposition, without candidate NAV."""
import json
from pathlib import Path
import numpy as np
from quant_research.adapters.storage import write_json
from quant_research.continuity.execution import prepare
from quant_research.continuity.contracts import require
from quant_research.continuity.session import session_scope
from workflow import context,SYMBOLS,WINDOW
root,out,report,ledger=context(Path(__file__).resolve().parents[3]);m=ledger.mandate(ledger.status()['state'])
with session_scope(ledger) as timer,timer.stage('actual_feature_windows'):
 p=prepare(m['benchmarks']['deployed'],{'mandate':m,'lane':'trend_following','execution':m['execution'],'constraints':m['constraints'],'window':WINDOW},root)
 q=p['adapter'].quotes
 def table(c):return q.pivot(index='trade_date',columns='ts_code',values=c)[SYMBOLS].sort_index()
 price=table('adjusted_close');r=price.pct_change(fill_method=None);o,c,h,l=(table(k) for k in ('open','close','high','low'))
 gap=np.log(o*price/c/price.shift(1));intra=np.log(c/o);err=(gap+intra-np.log(price/price.shift(1))).abs().max().max()
 amount=table('amount_cny');require(np.allclose(amount.to_numpy(),table('amount').to_numpy()*1000,equal_nan=True),'turnover units differ')
 features={'risk63':r.rolling(63,min_periods=63).std(),'prior63_excluding21':r.shift(21).rolling(63,min_periods=63).std(),'recent21':r.rolling(21,min_periods=21).std(),'session_corr63':gap.rolling(63,min_periods=63).corr(intra),'amount63':amount.rolling(63,min_periods=63).sum()}
 dates=p['sessions'];formation=dates[:-1][::20]
 data={k:{'first_date':{s:str(v[s].first_valid_index()) for s in SYMBOLS},'missing_on_formations':v.loc[formation].isna().sum().to_dict()} for k,v in features.items()}
 require(err<1e-12,'adjusted overnight/intraday decomposition differs')
 require((h.loc[dates]>=l.loc[dates]).all().all(),'invalid observed OHLC range')
 require(all(sum(v['missing_on_formations'].values())==0 for v in data.values()),'claimed feature window incomplete')
 record={'scope':'actual input/feature availability, no candidate portfolio returns','window':WINDOW,'feature_checks':data,'adjusted_log_decomposition_max_abs_error':float(err),'zero_range_days_by_asset':(h.loc[dates]==l.loc[dates]).sum().to_dict(),'formation_count':len(formation),'first_formation':str(formation[0]),'status':'passed'}
 write_json(out/'actual-feature-checks.json',record);print(json.dumps(record))
