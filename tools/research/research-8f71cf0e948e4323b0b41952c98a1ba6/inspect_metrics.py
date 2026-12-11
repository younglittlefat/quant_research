from common import *
from quant_research.adapters.storage import read_json
import argparse,json
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args();d=OUT/'analysis'/x.item;m=read_json(d/'metrics.json')
print(json.dumps({k:m[k]for k in ('roles','comparisons','cash_bridges','exposures','attribution','contribution_differences','yearly','drawdown_window')},ensure_ascii=False),flush=True)
diag=read_json(d/'source-diagnostic.json');print('SLOTS/ZERO',{r:{k:z[k]for k in ('max_positive_quantity_slots','zero_mark_positive_quantity_days','zero_mark_codes')}for r,z in diag['roles'].items()},flush=True)
active=read_json(d/'active-window.json');print('ACTIVE',{r:{k:z[k]for k in ('first_execution','new_rule_sessions','new_rule_metrics','new_rule_net_pnl_cny')}for r,z in active['roles'].items()if r in ('candidate','control','parent','extra','gross','reverse','base:candidate')},flush=True)
