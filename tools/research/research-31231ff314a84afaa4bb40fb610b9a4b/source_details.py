from sources import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[];summaries=[]
for key in KEYS[1:]:
 for day in a.evaluation_sessions[::60]:
  p,_,_=eligible(f,day,ev,a,A,same,C,key)
  cols=['ts_code','industry','industry_name','end_date','available_at','cash76_ann_date','cash76_f_ann_date','cash76_visible','cash76_available','cash76_comp_type','prior64_balance_total_assets','prior64_balance_visible','prior64_balance_fiscal_end',*['cash76_'+c for c in FIELD_SETS[key]],'cash76_n_cashflow_act','cash76_im_net_cashflow_oper_act','cash75_n_cashflow_act','cash75_visible','fin_n_cashflow_act','fin_visible']
  x=p[list(dict.fromkeys(cols))].copy();x['key']=key;x['formation_date']=day;rows.append(x)
  eq=(p.cash76_n_cashflow_act==p.cash75_n_cashflow_act);samevis=p.cash76_visible.eq(p.cash75_visible)
  nz=p.cash75_n_cashflow_act.ne(0)&p.cash75_n_cashflow_act.notna()&p.cash76_n_cashflow_act.notna()
  ratios=(p.loc[nz,'cash76_n_cashflow_act']/p.loc[nz,'cash75_n_cashflow_act'])
  summaries.append({'key':key,'formation':str(day.date()),'rows':len(p),'capture_CFO_equal':int(eq.sum()),'capture_visible_equal':int(samevis.sum()),'capture_CFO_scale_median':float(ratios.median()),'current_direct_indirect_differences':int((p.cash76_n_cashflow_act-p.cash76_im_net_cashflow_oper_act).abs().gt(.01).sum())})
pd.concat(rows,ignore_index=True).to_parquet(OUT/'source-common-pool-v1.parquet',index=False)
write_json(OUT/'source-detail-audit.json',{'source_pool_ref':reference(OUT/'source-common-pool-v1.parquet'),'rows':sum(len(x) for x in rows),'actual_current_source_vintage':'20261003cash76 vs20261002cash75 both latestvendor; newownavailabilityused notassumedmatchingold','summaries':summaries,'CNY_unit_anchor':'newdirectCFO againstpriorcapturedCFO inexisting CNYsource allnonzero medianratios 1.0, native capital/orders CNY; fields samecashflowstatement unit pervendor','prices_amount_unit_anchor':'rawquotes amount*1000 against native daily matching rawcentclose/volume;dailyfield windows actual120sessions','targets_generated':False,'rankings_generated':False,'returns_observed':False})
print('financial sourcecompanyformationrows',sum(len(x) for x in rows),'CFOdifferences',sum(x['rows']-x['capture_CFO_equal'] for x in summaries),flush=True)
