from common import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json
for i in (2,3,4):
    item=f'FIRE74-{i:02}';z=read_json(OUT/'analysis'/item/'classification-gap.json')
    print(item,'sources',z['source_code_formation_counts'],'ordinary actual',{r:v for r,v in z['roles'].items() if r in ('candidate','control','parent','reverse')},flush=True)
    if i==4:
        result=read_json(result_path(item));ref=result['accounts']['candidate_withdrawal'];t,_=account_cache(item).load_account(ref['account_id'],ref['identity'],required=True);d=t['daily_equity'];q=d[d.forced_sale_count.gt(0)];dates=q.trade_date;orders=t['orders'];proof={'forced_dates':q.to_dict('records'),'orders_on_forced_dates':orders[orders.trade_date.isin(dates)].to_dict('records'),'interpretation':'Ending cash and reserveflag do not count forcedsale itself; ordinary/doublefee realized quantities and orderpaths differ. No inference of highercost benefit.'};write_json(OUT/'analysis'/item/'forced-sale-detail.json',proof);print('forceddates',q.to_dict('records'),flush=True)
