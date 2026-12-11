from common import *
from quant_research.adapters.storage import read_json,write_json
import pandas as pd
a=read_json(OUT/'source-audit-v2.json');b=read_json(OUT/'source-components.json');rows=[]
for key in sorted({x['key']for x in a['rows']}):
    aa=[x for x in a['rows']if x['key']==key];bb=[x for x in b['rows']if x['key']==key]
    row={'key':key,'commonpool_min_max':[min(x['common_pool']for x in aa),max(x['common_pool']for x in aa)],'active_formations':len(bb),'raw_unique_min_max':{role:[min(x['exact_unique_raw'][role]for x in bb),max(x['exact_unique_raw'][role]for x in bb)]for role in bb[0]['exact_unique_raw']}}
    if key=='noncash_reconciliation_residual':row['direct_indirect_CFO_difference_count']=sum(x['direct_vs_indirect_CFO_different']for x in aa);row['signed_provision_negative_count']=sum(x['common_negative']['prov_depr_assets']for x in aa)
    rows.append(row)
f=pd.read_parquet(OUT/'source-common-pool-v2.parquet');z=f[f.key.eq('noncash_reconciliation_residual')&f.cash75_n_cashflow_act.ne(f.cash75_im_net_cashflow_oper_act)]
write_json(OUT/'source-compact-v2.json',{'rows':rows,'CFO_differences':z[['ts_code','formation','end_date','cash75_visible','cash75_available','cash75_n_cashflow_act','cash75_im_net_cashflow_oper_act']].to_dict('records'),'correction':'Original source-compact.json mislabeled the count key as nondifference; actual eight unequal values preserved, no source/definition change.','targets_generated':False,'returns_observed':False});print(rows,flush=True)
