"""Read existing frozen sources and form targets; no account/returns calculation."""
import json
import pandas as pd
from quant_research.adapters.storage import write_json
from study import adapter,OUT

a=adapter();s=a.context.snapshot('stocks')
print('MANIFEST',json.dumps({k:v for k,v in s.manifest.items() if k!='entries'},ensure_ascii=False)[:5000],flush=True)
print('ENTRY',s.manifest['entries']['formation_features'],flush=True)
checks={}
raw=s.table('formation_features').copy();raw.formation_date=pd.to_datetime(raw.formation_date)
for k in a.keys:
    p={r:a.targets(k,d) for r,d in a.target_directions.items()}
    wi={r:t.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0) for r,(t,_) in p.items()}
    n=int(wi['candidate'].sub(wi['control'],fill_value=0).abs().sum(axis=1).gt(1e-8).sum())
    checks[k]={'target_diff':n,'preflight':{r:a.preflight(*v) for r,v in p.items()},'formation_count':len(p['candidate'][1]['decisions'])}
    rolechecks={}
    for role,(t,d) in p.items():
        sel=t[~t.ts_code.isin(['511010.SH','511260.SH'])].merge(raw,on=['formation_date','ts_code'],validate='one_to_one',suffixes=('_target',''))
        rolechecks[role]={'rows':len(sel),'obs_min':int(sel.obs_count_to_date.min()),'price_positive':bool(sel.close_price.gt(0).all()),'adv_min_cny':float(sel.adv20.min()),
          'input_missing':{c:int(sel[c].isna().sum()) for c in ['momentum','lottery','liquidity_premium','sue','sue_visible']},
          'source_visible_before_formation':bool((pd.to_datetime(sel.sue_visible)<sel.formation_date).all()) if k=='earnings_change' else None}
        t.to_parquet(OUT/(k+'-'+role+'-targets.parquet'),index=False)
    checks[k]['selected']=rolechecks
    print(k,json.dumps(checks[k],default=str,ensure_ascii=False),flush=True)
write_json(OUT/'input-probe.json',{'checks':checks,'target_checks':a.input_checks,'sources':a.sources,'returns_observed':False})
