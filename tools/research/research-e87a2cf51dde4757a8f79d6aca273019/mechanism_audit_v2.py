"""Separate real state, target events, signed fills, holdings and power."""
from common import *
import sys,json,ast,numpy as np,pandas as pd
from quant_research.adapters.storage import RunStore
D=read_json(ART/(sys.argv[2] if len(sys.argv)>2 else 'metadata-designs-v2.json'))['definitions'][int(sys.argv[1])-1];f=ART/'candidates'/D['item_id'];out=f/'evaluation';report=REPORT/'candidates'/D['item_id'];P=load('aer248_mechanism',CODE/D['provider_file']) if D.get('provider_file') else provider()
l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('native_mechanism_audit'):
 review=read_json(out/'development-review.json');accounts=read_json(out/'accounts.json');probe=read_json(f/'target-probe.json');store=RunStore(out/'run');roles=read_json(f/'providers-final.json');raw={};native={}
 for role in P.ROLES[D['kind']]:
  rr=pd.read_parquet((f/D.get('target_directory',''))/('target-receipt-'+role+'.parquet'));v=rr.loc[rr.risk_ready];state={'ready_days':len(v),'fallback_days':int(rr.base_fallback.sum()),'selected':{str(k):int(x) for k,x in v.selected.value_counts().items()}}
  for c in ('state_action','adjusted','selection_updated','scheduled_reset','pending_init','pending_selection'):
   if c in rr:state[c]={str(k):int(x) for k,x in rr[c].value_counts(dropna=False).items()}
  for c in ('internal_cn_weight','virtual_wealth','virtual_peak','virtual_share','erc_same_date_relative_residual','risk_scale','target_gross','raw_gross','one_lot_nominal_buffer','market_bad_days','base_variance','final_variance'):
   if c in v:state[c]={'min':float(v[c].min()),'mean':float(v[c].mean()),'max':float(v[c].max())}
  targets=pd.read_parquet((f/D.get('target_directory',''))/('targets-'+role+'.parquet'));state['target_positive_days']={c:int(targets.loc[probe['signal_start']:][c].gt(1e-12).sum()) for c in P.SOURCE_CODES[D['kind']]};raw[role]=state
 for key,a in accounts.items():
  role,scenario=key.split(':');tables,_=store.load_account(a['account_id'],a['identity'],required=True);p=tables['holding_ledger'].copy();o=tables['order_ledger'].copy();p.trade_date=pd.to_datetime(p.trade_date);o.signal_date=pd.to_datetime(o.signal_date)
  start=pd.Timestamp(review['account_summary']['roles'][key]['periods']['new_rule']['start']);signal=pd.Timestamp(probe['signal_start']);p=p.loc[(p.trade_date>=start)&p.market_value_cny.gt(1e-8)&p.shares.gt(0)];o=o.loc[o.signal_date>=signal]
  buys=o.loc[o.filled_shares.gt(0)];sells=o.loc[o.filled_shares.lt(0)];group=list(P.SOURCE_CODES[D['kind']]);g=p.loc[p.ts_code.isin(group)]
  def dominant(x):
   if x.empty:return {'positive_dates':0,'switches_between_positive_dates':0,'dominant_days':{}}
   rank=x.sort_values(['trade_date','market_value_cny','ts_code'],ascending=[True,False,True]).drop_duplicates('trade_date').set_index('trade_date').ts_code
   return {'positive_dates':len(rank),'switches_between_positive_dates':int(max(0,rank.ne(rank.shift()).sum()-1)),'dominant_days':{str(k):int(v) for k,v in rank.value_counts().items()}}
  codes={}
  for c in group:
   cp=p.loc[p.ts_code.eq(c)];cb=buys.loc[buys.ts_code.eq(c)];cs=sells.loc[sells.ts_code.eq(c)];codes[c]={'new_signal_buy_orders':len(cb),'new_signal_sell_orders':len(cs),'positive_holding_days':int(cp.trade_date.nunique()),'first_buy_signal_date':str(cb.signal_date.min().date()) if len(cb) else None,'first_positive_holding_date':str(cp.trade_date.min().date()) if len(cp) else None}
  focus=P.SECTORS if D['kind'] in P.KINDS[1:3] else group
  focus_hold=p.loc[p.ts_code.isin(focus)];baskets=focus_hold.groupby('trade_date').ts_code.apply(lambda z:'|'.join(sorted(set(z))))
  basket_check={'distinct_positive_baskets':int(baskets.nunique()),'switches_between_positive_dates':int(max(0,baskets.ne(baskets.shift()).sum()-1)),'positive_dates':len(baskets)}
  focusdom=dominant(focus_hold);focusbuys=int(buys.ts_code.isin(focus).sum());focusholding=int(p.loc[p.ts_code.isin(focus)].trade_date.nunique());dynamic=D['kind'] in P.KINDS[1:3] and role in ('information','matched')
  native[key]={'sources':codes,'buy_orders':len(buys),'sell_orders':len(sells),'filled_orders':int(o.filled_shares.ne(0).sum()),'all_asset_dominant':dominant(p),'mechanism_dominant':focusdom,'mechanism_basket':basket_check,'dynamic_group_check':{'applicable':dynamic,'new_signal_buys':focusbuys,'positive_holding_dates':focusholding,'implemented':bool(focusbuys and focusholding) if dynamic else None,'switches_required':False,'actual_switches':focusdom['switches_between_positive_dates']},'period_start':str(start.date())}
  # A failed implemented flag must stay in completed economic review, not erase an accounted attempt.
 write_json(report/'mechanism-audit.json',{'raw_formation':{'role_states':raw,'target_activity':probe['target_activity']},'native_scenarios':native,'account_ref':ref(out/'accounts.json'),'target_probe_ref':ref(f/'target-probe.json'),'note':'Proxy return reinvestment does not represent actual share buy-and-hold. Fills signed; basket/dominant switches and event_blocks_v2 units separate. Dynamic participation failure remains M/R.'})
 print(json.dumps({'item_id':D['item_id'],'states':raw,'native':native},ensure_ascii=False))