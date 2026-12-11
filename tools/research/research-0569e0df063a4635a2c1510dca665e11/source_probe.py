from pathlib import Path
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch, wide
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.continuity.implementation import prepare_check
from quant_research.continuity import session
R=Path(__file__).resolve().parents[3]; RUN='research-0569e0df063a4635a2c1510dca665e11'; A=R/'artifacts/research-sessions'/RUN
L='financial_sector_tactical_allocation'; l=MySQLResearchLedger(L,workspace=R)
with session.session_scope(l) as timer,timer.stage('source_contract_probe'):
 a=FSTAResearch(L,Context(Path('D:/git/quant-research/artifacts/research-inputs/round5'),initial_cash=100000000))
 raw=a.snapshot.table('raw_daily'); daily=raw.assign(adjusted_close=raw.close_price*raw.adj_factor)
 close=wide(daily,'adjusted_close'); dates=pd.DatetimeIndex(sorted(a.base.formation_date.unique()))
 m=l.mandate(l.status()['state']); rows={}
 for role,d in a.target_directions.items():
  t,detail=a.targets('residual_variance',d)
  detail['implementation']={'version':2,'signal_start':str(dates.min().date()),'required_instruments':[],'participation':{}}
  record={'native_preflight':a.preflight(t,detail),'first_decision':str(dates.min().date()),'sessions':len(a.calendar),'formation_count':len(dates),'observed_cadence':sorted(set(np.diff(a.calendar.get_indexer(dates)).tolist()))}
  try: record['implementation']=prepare_check(a,t,detail,a.evaluation_sessions,m['constraints'])
  except Exception as e: record['implementation_error']={'type':type(e).__name__,'message':str(e)}
  rows[role]=record
 result={'source_identity':a.sources,'fields':list(raw.columns),'raw_start':str(close.index.min()),'raw_end':str(close.index.max()),'raw_shape':close.shape,'amount_unit':'Tushare thousand CNY, conversion *1000 in native feature engine','formation_start':str(dates.min()),'all_roles':rows,'accounts_created':0}
 write_json(A/'source-contract-probe.json',result); print(json.dumps(result,ensure_ascii=False))
