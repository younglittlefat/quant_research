from common import *
from paths import result_path,account_cache
from quant_research.adapters.storage import read_json,write_json,file_hash
r=read_json(result_path('FIRE76-01'));ref=r['accounts']['candidate_delay'];t,m=account_cache('FIRE76-01').load_account(ref['account_id'],ref['identity'],required=True)
p=t['positions'];held=p[p.position_after.gt(0)];counts=held.groupby('trade_date').ts_code.nunique();days=counts[counts.eq(counts.max())].index;rows=held[held.trade_date.isin(days)]
b={'role':'candidate_delay','account_id':ref['account_id'],'manifest_sha256':ref['manifest_sha256'],'positions_sha256':m['tables']['positions']['sha256'],'actual_max_positive_quantity_slots':int(counts.max()),'max_day_count':len(days),'max_dates':[str(d.date())for d in days],'max_day_positions':rows[['trade_date','ts_code','position_after','market_value']].to_dict('records'),'source_diagnostic_value':read_json(OUT/'analysis/FIRE76-01/source-diagnostic.json')['roles']['candidate_delay']['max_positive_quantity_slots'],'scope':'Direct immutable completed original positions read only, positivequantity/nunique perday; no markfilter/account replay'}
write_json(OUT/'analysis/FIRE76-01/positive-slot-direct-probe.json',b);print(b,flush=True)
