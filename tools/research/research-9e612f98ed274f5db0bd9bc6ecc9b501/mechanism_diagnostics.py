"""Read frozen target states and native holdings; do not select or replay."""
from common import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
from paths import result_path,account_cache
import argparse,pandas as pd,numpy as np

def main(item):
 proof=read_json(OUT/'target-preflight.json')[item];result=read_json(result_path(item));rows={}
 for role,states in proof['formation_states'].items():
  selected=[dict(x,formation=s['formation']) for s in states if not s['warmup'] for x in s['selected_source']]
  f=pd.DataFrame(selected);raw={'formation_count':len([s for s in states if not s['warmup']]),'selected_seats':len(f),'unique_selected_codes':int(f.ts_code.nunique()),'source_pool_min':min(s['source_pool'] for s in states if not s['warmup']),'industry_max_selected':int(f.groupby(['formation','industry']).size().max()),'repeated_code_max_seats':int(f.ts_code.value_counts().max())}
  for column in ['conditional_events','eligible_pairs','negative_state_variance','positive_state_variance','negative_pairs','positive_pairs','fourth_moment','population_variance','valid_count','balance78_goodwill','balance78_total_assets','balance78_intan_assets','cash76_n_cashflow_act']:
   if column in f:raw[column]={'min':float(f[column].min()),'median':float(f[column].median()),'max':float(f[column].max())}
  if 'negative_state_variance' in f:
   total=f.negative_state_variance+f.positive_state_variance
   raw['signed_asymmetry']={'positive_component_exceeds_negative_seats':int(f.positive_state_variance.gt(f.negative_state_variance).sum()),'median_absolute_diff_over_sum':float(((f.negative_state_variance-f.positive_state_variance).abs()/total).median())}
  if 'fourth_moment' in f:
   ratio=f.fourth_moment/f.population_variance.pow(2)
   raw['central_kurtosis']={'min':float(ratio.min()),'median':float(ratio.median()),'max':float(ratio.max())}
  if 'balance78_goodwill' in f:
   ratio=f.balance78_goodwill/f.balance78_total_assets
   raw['goodwill_fraction']={'min':float(ratio.min()),'median':float(ratio.median()),'max':float(ratio.max())}
   raw['CFO_over_exact_prior_assets']={'min':float((f.cash76_n_cashflow_act/f.prior64_balance_total_assets).min()),'median':float((f.cash76_n_cashflow_act/f.prior64_balance_total_assets).median()),'max':float((f.cash76_n_cashflow_act/f.prior64_balance_total_assets).max())}
  greedy=[s for s in states if not s['warmup'] and s['greedy_trace']]
  if greedy:raw['greedy_past_objective']=[{'formation':s['formation'],'initial_variance':s['greedy_trace'][0]['variance_before'],'final_variance':s['greedy_trace'][-1]['variance_after'],'code_tied_slots':sum(x['equal_primary']>1 for x in s['greedy_trace'])} for s in greedy]
  rows[role]=raw
 actual={}
 for role,ref in {**result['accounts'],**result['base_accounts']}.items():
  t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);po=t['positions'];o=t['orders'];h=po[po.position_after.gt(0)];filled=o[o.fill_quantity.ne(0)]
  slots=h.groupby('trade_date').ts_code.nunique();assert slots.max()<=14
  actual[role]={'account_id':ref['account_id'],'positive_quantity_active_sessions':int(h.trade_date.nunique()),'actual_trade_sessions':int(filled.trade_date.nunique()),'filled_buy_orders':int(filled.fill_quantity.gt(0).sum()),'filled_sell_orders':int(filled.fill_quantity.lt(0).sum()),'max_positive_quantity_slots':int(slots.max()),'zero_mark_positive_quantity_session_rows':int((h.market_value.eq(0)).sum()),'mean_receivable_cny':float(t['daily_equity'].receivable_cny.mean()),'terminal_receivable_cny':float(t['daily_equity'].receivable_cny.iloc[-1])}
 folder=OUT/'analysis'/item
 write_json(folder/'mechanism-diagnostics.json',{'item':item,'frozen_selected_source_by_role':rows,'actual_execution_by_role':actual,'target_difference_counts':proof['target_interventions'],'source_preflight_ref':reference(OUT/'target-preflight.json'),'limits':'Selected seats and repeated labels are descriptive counts, neither releases nor independent trials. No outcome-based rescore, target change or fresh account. Original source revisions remain uncertified first-release PIT.'})
 print(item,'source-selected seats and actual activity separately counted',flush=True)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
