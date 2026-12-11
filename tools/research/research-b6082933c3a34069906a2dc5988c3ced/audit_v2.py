"""Read every native book, verify fees and new-signal participation, print compact evidence."""
from operations import *
import numpy as np,pandas as pd
from quant_research.adapters.storage import RunStore
from provider_v2 import REQUIRED

def main(index):
 d=read_json(ART/'frozen-designs.json')['definitions'][int(index)-1];out=ART/'candidates'/d['item_id']/'evaluation';store=RunStore(out/'run');result=read_json(out/'result.json');review=read_json(out/'development-review.json')
 rows={};start=pd.Timestamp(read_json(ART/'candidates'/d['item_id']/'target-probe.json')['signal_start'])
 for key,a in read_json(out/'accounts.json').items():
  t,m=store.load_account(a['account_id'],required=True);o=t['order_ledger'];e=t['daily_equity'];h=t['holding_ledger'];filled=o[o.filled_shares.ne(0)]
  notional=(filled.filled_shares*filled.execution_price).abs();prop=.0003*notional;comm=np.maximum(5,prop);slip=(.0017 if key.endswith(':cost') else .0002)*notional
  assert abs(float(e.commission_cny.sum())-float((comm+slip).sum()))<.02
  cal=pd.DatetimeIndex(e.trade_date);delay=2 if key.endswith(':delay') else 1;first=cal[cal.get_loc(start)+delay]
  new_h=h[pd.to_datetime(h.trade_date)>=first];new_o=o[pd.to_datetime(o.signal_date)>=start];carriers={}
  for c in ['159915.SZ','159919.SZ','511010.SH','511260.SH','518880.SH']:
   held=new_h[new_h.ts_code.eq(c)&new_h.shares.gt(0)];buys=new_o[new_o.ts_code.eq(c)&new_o.filled_shares.gt(0)]
   carriers[c]={'new_rule_holding_days':int(held.trade_date.nunique()),'new_signal_buy_fills':len(buys),'new_rule_mean_weight':float(held.weight.sum()/len(cal[cal>=first]))}
  required=[] if key.startswith('deployed') else (['511260.SH'] if d['kind']=='duration_rotation' and key.startswith('matched') else REQUIRED[d['kind']])
  implemented=all(carriers[c]['new_rule_holding_days']>0 and carriers[c]['new_signal_buy_fills']>0 for c in required)
  held_required=all(carriers[c]['new_rule_holding_days']>0 for c in required)
  assert implemented if key.startswith('information:') else held_required,(key,required,carriers)
  rows[key]={'first_signal':str(start.date()),'first_execution':str(first.date()),'required':required,'implemented':implemented if key.startswith('information:') else held_required,'all_required_new_buys':implemented,'control_inherited_holdings_allowed':key.startswith('matched:'),'carriers':carriers,'proportional_commission_cny':float(prop.sum()),'minimum_fee_premium_cny':float((comm-prop).sum()),'adverse_slippage_cny':float(slip.sum()),'total_cost_cny':float(e.commission_cny.sum()),'manifest_ref':ref(out/'run/accounts'/a['account_id']/'manifest.json')}
  if key.endswith(':normal'):print(key,json.dumps({**review['roles'][key], 'actual':rows[key]},ensure_ascii=False))
  else:print(key,review['roles'][key]['metrics'])
 write_json(REPORT/'candidates'/d['item_id']/'mechanism-audit.json',{'rows':rows,'provider_ref':ref(CODE/'provider_v2.py'),'returns_from_native_books':True,'scope':'Post-new-rule execution holdings and buys by new-signal date; no Base warmup participation credit; fee closure exact to rounding.'})
 print('comparisons',json.dumps(review['comparisons']));print('bad',json.dumps(review['bad_windows']));print('gates',json.dumps({k:{'checks':v['checks'],'evidence':v['evidence']} for k,v in result['gates'].items()}));print('stop',result['stop_stage'])
if __name__=='__main__':main(sys.argv[1])
