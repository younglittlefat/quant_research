from common import *
from quant_research.adapters.storage import RunStore
import json
f=ART/'candidates/AER250-01/evaluation';a=read_json(f/'accounts.json');store=RunStore(f/'run');ta,_=store.load_account(a['matched:normal']['account_id'],a['matched:normal']['identity'],required=True);tb,_=store.load_account(a['deployed:normal']['account_id'],a['deployed:normal']['identity'],required=True);out={}
for k in ta:
 if k in tb:
  common=set(ta[k])&set(tb[k]);out[k]={'shapes':[list(ta[k].shape),list(tb[k].shape)],'non_equal_columns':[c for c in sorted(common) if not ta[k][c].equals(tb[k][c])],'columns_a_only':sorted(set(ta[k])-set(tb[k])),'columns_b_only':sorted(set(tb[k])-set(ta[k]))}
write_json(ART/'01-existing-book-field-differences.json',out);print(json.dumps(out))
