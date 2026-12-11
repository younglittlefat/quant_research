from common import *
from study_v2 import make_adapter,CANDIDATES
import pandas as pd
from quant_research.core.experiment import canonical_hash
l=ledger()
with session.session_scope(l) as timer,timer.stage('source_event_unit_correction'):
 a=make_adapter();cal=a.market.calendar;proof={};cards=read_json(OUT/'feasibility_v2.json')
 for item,key,offset,width in [('EMN56-03','persistent_momentum',20,100),('EMN56-04','overnight_absorption',0,20)]:
  f=a.features[a.features[key].notna()&a.features['parent_'+key].notna()];parts=[]
  for code,g in f.groupby('ts_code'):
   consumed=set()
   for day in pd.DatetimeIndex(g.formation_date):
    at=cal.get_loc(day);consumed.update(range(at-offset-width+1,at-offset+1))
   dates=[str(cal[i].date()) for i in sorted(consumed)]
   parts.append({'ts_code':code,'actual_daily_bar_count':len(dates),'first':dates[0],'last':dates[-1],'consumed_calendar_sha256':canonical_hash(dates)})
  count=sum(p['actual_daily_bar_count'] for p in parts)
  proof[item]={'actual_source_events':count,'unit':'distinct company/exchange-session closing bar actually consumed by a complete registered lookback; pre_close/open/close jointly one bar, overlapping windows deduplicated','price_path_formations':int(f.formation_date.nunique()),'company_formation_paths':len(f),'components':parts,'independent_observations_or_power':False}
  cards[item]['effective_events']=count;cards[item]['event_unit']=proof[item]['unit'];cards[item]['coverage']+=' Corrected source count is the actual consumed daily-bar union; original company-formation count remains descriptive grid coverage.'
 freeze(OUT/'source-price-event-audit.json',proof);ref=session.reference(OUT/'source-price-event-audit.json')
 for item in ['EMN56-03','EMN56-04']:cards[item]['history_refs'].append(ref)
 freeze(OUT/'feasibility_v3.json',cards)
 freeze(REPORT/'receipts/source-event-unit-correction.json',{'previous':session.reference(OUT/'feasibility_v2.json'),'corrected':session.reference(OUT/'feasibility_v3.json'),'proof':ref,'prior_counts_were_company_formation_paths':True,'accounts_before_correction':0,'formulas_cohort_controls_and_stops_unchanged':True})
 print({k:{n:v for n,v in x.items() if n!='components'} for k,x in proof.items()})
