"""Verify exact previous native asset rows and derive their actual next-session clock."""
from sources import *
from quant_research.adapters.storage import write_json,read_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a)
q=stocks.annual_source(a.context.snapshot('stocks'),'balance_detail',['total_assets']).set_index(['ts_code','end_date']);rows=[];summary=[]
for key in KEYS[1:4]:
 for day in a.evaluation_sessions[::60]:
  p,_,_=eligible(f,day,ev,a,A,same,C,key)
  for r in p.itertuples():
   raw=q.loc[(r.ts_code,r.prior64_balance_fiscal_end)];assert raw.total_assets==r.prior64_balance_total_assets and raw.balance_detail_visible==r.prior64_balance_visible
   i=a.market.calendar.searchsorted(raw.balance_detail_visible,side='right');av=a.market.calendar[i];assert av<=day
   rows.append({'key':key,'formation':day,'ts_code':r.ts_code,'period':r.prior64_balance_fiscal_end,'assets_CNY':raw.total_assets,'visible':raw.balance_detail_visible,'actual_next_session_available':av})
  summary.append({'key':key,'formation':str(day.date()),'matched':len(p),'clock_comparison':'strict visible< actualformation session implies nextactualsession<=formation; explicit derived here'})
dest=OUT/'previous-assets-row-matches-v1.parquet';pd.DataFrame(rows).to_parquet(dest,index=False)
manifest=read_json(SNAPSHOTS/'stocks/manifest.json')
write_json(OUT/'previous-assets-audit-v1.json',{'row_match_ref':reference(dest),'row_count':len(rows),'summaries':summary,'raw_table_identity':manifest['entries']['balance_detail'],'native_table_ref':reference(SNAPSHOTS/'stocks/balance_detail.parquet'),'source_selection_ref':reference(ROOT/'src/quant_research/lanes/stocks.py'),'unit':'CNY native balance statement, positive exact previous fiscal year','targets_generated':False,'returns_observed':False})
print('previous exactassets native matched',len(rows),'actualnextsession availability passed',flush=True)
