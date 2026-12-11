from sources import *
from quant_research.adapters.storage import read_json,write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f=pd.read_parquet(OUT/'source-frame-v5.parquet');ev=pd.read_parquet(OUT/'source-actions-v1.parquet');units=[]
for day in a.evaluation_sessions[::60]:
 p=old.prior._base_pool(f,day,ev);ratio=p.balance78_total_assets/p.total_assets
 units.append({'formation':str(day.date()),'valid':int(ratio.notna().sum()),'median':float(ratio.median()),'min':float(ratio.min()),'max':float(ratio.max())})
 print(str(day.date()),'base',len(p),'goodwillnonnull',int(p.balance78_goodwill.notna().sum()),'goodwillpositive',int(p.balance78_goodwill.gt(0).sum()),'types',p.balance78_comp_type.value_counts().to_dict(),p.cash76_comp_type.value_counts().to_dict(),'asset_ratios',units[-1],flush=True)
for r in read_json(OUT/'source-audit-v2.json')['rows']:
 if r['key']=='basket_covariance_selection':print('BASKETv2',r['formation'],r['pool'],r['industry_capacity'],r['warmup'],flush=True)
write_json(OUT/'asset-unit-ratios.json',{'rows':units,'scope':'sameprovider/currentnativeannualassets scales corroborated, remaining differences revisions; goodwill/assets samepage ratio; inheritedCFO/priorassets ownsourceCNY contract'})
