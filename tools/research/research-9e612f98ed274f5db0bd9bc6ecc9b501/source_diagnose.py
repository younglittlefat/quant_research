from sources import *
from quant_research.adapters.storage import read_json
f=pd.read_parquet(OUT/'source-frame-v5.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet')
for day,g in f.groupby('formation_date'):
 p=old.prior._base_pool(f,day,ev)
 print(str(day.date()),'base',len(p),'goodwillnonnull',int(p.balance78_goodwill.notna().sum()),'goodwillpositive',int(p.balance78_goodwill.gt(0).sum()),'types',p.balance78_comp_type.value_counts().to_dict(),p.cash76_comp_type.value_counts().to_dict(),flush=True)
for r in read_json(OUT/'source-audit-v2.json')['rows']:
 if r['key']==KEYS[0]:print('BASKET',r['formation'],r['pool'],r['industry_capacity'],r['warmup'],flush=True)
print(f[['formation_date','balance78_ann_date','balance78_f_ann_date','balance78_visible','balance78_goodwill','balance78_total_assets','balance78_comp_type','cash76_comp_type']].dropna().head(10).to_dict('records'),flush=True)
