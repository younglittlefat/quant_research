"""Read actual saved target tables, without recalculating targets or accounts."""
import argparse,json
from paths import result_path,account_cache
from study import OUT
from quant_research.adapters.storage import read_json,write_json
from quant_research.continuity.session import reference
p=argparse.ArgumentParser();p.add_argument('item');x=p.parse_args()
r=read_json(result_path(x.item));cache=account_cache(x.item);rows={}
for role,ref in {**r['accounts'],**r['base_accounts']}.items():
    t,_=cache.load_account(ref['account_id'],ref['identity'],required=True)
    formations=[]
    for day,f in t['frozen_targets'].groupby('formation_date'):
        sums=f.groupby('ts_code').target_weight.sum()
        row={'formation':str(day.date()),'total':float(sums.sum()),'511010':float(sums.get('511010.SH',0)),
             '511260':float(sums.get('511260.SH',0)),
             'stocks':float(sums.drop(index=['511010.SH','511260.SH','518880.SH'],errors='ignore').sum()),
             'gold':float(sums.get('518880.SH',0)),'positive_codes':int(sums.gt(0).sum())}
        if not role.startswith('base:'):
            assert all(abs(row[k]-v)<1e-12 for k,v in [('total',.90),('stocks',.40),('511010',.35),('511260',.15)])
            assert row['positive_codes']==12 and row['gold']==0
        formations.append(row)
    rows[role]={'account_id':ref['account_id'],'base_original_targets':role.startswith('base:'),'formations':formations}
out={'item':x.item,'comparison_ref':reference(result_path(x.item)),'all_nonbase_passed':True,'roles':rows,
     'meaning':'Actual saved frozen target rows: 90% total leaves about 10% of formation NAV as target cash. Whole lots, fills, returns and withdrawals can change actual cash; the dynamic fixed-CNY reserve is independently evaluated.'}
write_json(OUT/'analysis'/x.item/'target-weight-audit.json',out)
print(x.item,'actual saved targets verified',len(rows),'roles; nonBase 40/35/15/10%',flush=True)
