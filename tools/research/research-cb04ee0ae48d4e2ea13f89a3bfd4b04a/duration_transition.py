from common import *
import json,pandas as pd
from quant_research.adapters.storage import RunStore
D=read_json(ART/'active-designs.json')['definitions'][4];assert D['item_id']=='AER247-07'
f=ART/'candidates'/D['item_id'];out=f/'evaluation';report=REPORT/'candidates'/D['item_id'];l=MySQLResearchLedger(LANE,workspace=ROOT)
with session.session_scope(l) as timer,timer.stage('native_duration_transition_audit'):
 accounts=read_json(out/'accounts.json');review=read_json(out/'development-review.json');probe=read_json(f/'target-probe.json');store=RunStore(out/'run');rows={}
 for role in ('information','matched'):
  for scenario in ('normal','cost','delay'):
   key=role+':'+scenario;a=accounts[key];tables,_=store.load_account(a['account_id'],a['identity'],required=True);p=tables['holding_ledger'].copy();p.trade_date=pd.to_datetime(p.trade_date);start=pd.Timestamp(review['account_summary']['roles'][key]['periods']['new_rule']['start']);p=p.loc[(p.trade_date>=start)&p.market_value_cny.gt(1e-8)&p.shares.gt(0)&p.ts_code.isin(('511010.SH','511260.SH'))]
   rank=p.sort_values(['trade_date','market_value_cny','ts_code'],ascending=[True,False,True]).drop_duplicates('trade_date').set_index('trade_date').ts_code;events=[];previous=None
   for date,code in rank.items():
    if previous is not None and code!=previous:events.append({'date':str(date.date()),'from':previous,'to':code})
    previous=code
   directions={z:sum(x['from']+'->'+x['to']==z for x in events) for z in ('511260.SH->511010.SH','511010.SH->511260.SH')};o=tables['order_ledger'].copy();o.signal_date=pd.to_datetime(o.signal_date);o=o.loc[o.signal_date>=pd.Timestamp(probe['signal_start'])];sources={c:{'new_signal_buy_orders':int((o.ts_code.eq(c)&o.filled_shares.gt(0)).sum()),'positive_holding_days':int(p.loc[p.ts_code.eq(c)].trade_date.nunique())} for c in ('511010.SH','511260.SH')}
   assert all(x['new_signal_buy_orders']>0 and x['positive_holding_days']>0 for x in sources.values()),key
   rows[key]={'sources':sources,'positive_dates':len(rank),'direction_counts':directions,'transitions':events,'two_direction_switches_observed':all(directions.values()),'period_start':str(start.date())}
 write_json(report/'duration-transition-audit.json',{'accounts_ref':ref(out/'accounts.json'),'target_probe_ref':ref(f/'target-probe.json'),'rows':rows,'note':'Only actual positive holdings after the original signal-start execution; initial warmup holdings do not satisfy new_trade. Dominant changes are not event_blocks_v2 counts.'});print(json.dumps(rows,ensure_ascii=False))