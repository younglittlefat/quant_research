from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();folder=OUT/'analysis'/x.item;m=read_json(folder/'metrics.json')
by={r['role']:r for r in m['roles']};report={k:m[k] for k in ('comparisons','cash_bridges','exposures','attribution','contribution_differences','yearly','drawdown_window','cash_concentration','capital_concentration')}
report['roles']=[{k:v for k,v in r.items() if k not in ('account_id','cache_origin')} for r in m['roles']]
for name in ('active-window.json','source-diagnostic.json','reserve-semantics.json','company-action-note.json'):
    if not (folder/name).exists():continue
    v=read_json(folder/name)
    if name=='source-diagnostic.json':v={r:{k:z[k] for k in ('max_positive_quantity_slots','zero_mark_positive_quantity_days','zero_mark_codes','zero_mark_code_net_contributions')} for r,z in v['roles'].items()}
    if name=='active-window.json':v={'roles':{r:{k:z[k] for k in ('first_execution','new_rule_sessions','warmup_sessions','new_rule_metrics','new_rule_net_pnl_cny','mean_cash_fraction')} for r,z in v['roles'].items()},'comparisons':v['comparisons']}
    if name=='reserve-semantics.json':v={r:{k:z[k] for k in ('native_flag_days','literal_80000_cash_days','minimum_cash_cny')} for r,z in v['roles'].items()}
    if name=='company-action-note.json':v={r:{code:{k:z[k] for k in ('zero_code_session_rows','zero_distinct_sessions','first_zero_date','last_zero_date','net_contribution_cny')} for code,z in row['by_code'].items()} for r,row in v['affected_native_roles'].items()}
    report[name]=v
print(json.dumps(report,ensure_ascii=False),flush=True)
