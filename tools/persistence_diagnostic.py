"""Run with python -S. Execute the pre-frozen two-control diagnostic only."""
from frozen_runtime import activate,ROOT
wheel,package=activate()
import time
import argparse
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,read_json,write_json,file_hash
from quant_research.lanes.adapters import Context,StockResearch
from quant_research.lanes.stocks import residual_score
from quant_research.core.evaluation import paired_metrics
from quant_research.runner import frame_identity
from closeout import exposure_review,lifecycle_summary

p=argparse.ArgumentParser();p.add_argument('--output-dir',type=type(ROOT),default=ROOT/'artifacts/review/second-pass-v1/persistence')
out=p.parse_args().output_dir
store=RunStore(out)
contract_path=ROOT/'reports/second-pass-v1/diagnostic_contract.json'
contract=read_json(contract_path)
store.freeze('contract.json',{'contract':contract,'sha256':file_hash(contract_path),'wheel_sha256':file_hash(wheel),'script_sha256':file_hash(__file__)})
context=Context(ROOT/'artifacts/snapshots-v3')
adapter=StockResearch('equity_market_neutral',context)
cache=RunStore(ROOT/'artifacts/runs/initial-v2/_accounts')
summaries=[]
for item in contract['items']:
    r=read_json(ROOT/'artifacts/runs/initial-v2/equity_market_neutral/items'/item/'result.json')
    key=adapter.keys[int(item.split('-')[1])-1]
    candidate,details=adapter.targets(key,1)
    assert frame_identity(candidate)==r['accounts']['candidate']['identity']['targets']
    previous={};rows=[];matches=[]
    for day,g in adapter.features[adapter.features.formation_date.isin(details['decisions'])].groupby('formation_date'):
        valid=g[key].notna()&g[['circ_mv','adv20','beta120','vol120']].notna().all(axis=1)&g.circ_mv.gt(0)&g.adv20.gt(1e7)
        pool=g[valid].copy();pool=pool[pool.groupby('industry').ts_code.transform('size').ge(4)].copy()
        pool['selection']=residual_score(pool,pool[key]);pool=pool.sort_values(['selection','ts_code'],ascending=[False,True])
        wanted=set(candidate.loc[candidate.formation_date.eq(day),'ts_code'])
        chosen=pool[pool.ts_code.isin(wanted)]
        x=pd.DataFrame({'size':np.log(pool.circ_mv),'liquidity':np.log(pool.adv20),'beta':pool.beta120})
        x=(x-x.mean())/x.std().clip(lower=1e-9)
        bycode=pool.set_index('ts_code',drop=False);used=set(wanted);current={}
        for c in chosen.itertuples():
            allowed=pool[pool.industry.eq(c.industry)&~pool.ts_code.isin(used)]
            assert len(allowed)
            dist=(x.loc[allowed.index]-x.loc[c.Index]).pow(2).sum(axis=1)
            retained=previous.get(c.ts_code) in set(allowed.ts_code)
            if retained:index=allowed[allowed.ts_code.eq(previous[c.ts_code])].index[0]
            else:index=dist.sort_values(kind='stable').index[0]
            m=pool.loc[index];current[c.ts_code]=m.ts_code;used.add(m.ts_code)
            rows.append({'formation_date':day,'ts_code':m.ts_code,'target_weight':.1,'available_at':m.available_at,'industry':m.industry,'feature':m[key],'beta120':m.beta120,'circ_mv':m.circ_mv,'adv20':m.adv20})
            matches.append({'formation_date':day,'candidate':c.ts_code,'control':m.ts_code,'retained':retained,'squared_distance':float(dist.loc[index]),'nearest_distance':float(dist.min())})
        previous=current
    targets=pd.DataFrame(rows)
    result,audit=adapter.replay(targets,details,cost=1.,delay=1,withdrawal=False,account_id=item+'-persistent-control')
    identity={'contract_sha256':file_hash(contract_path),'sources':adapter.sources,'wheel_sha256':file_hash(wheel),'targets':frame_identity(targets),'diagnostic':item}
    store.save_account(item,result,identity,audit)
    restored,_=store.load_account(item,identity)
    for name,f in result.items():pd.testing.assert_frame_equal(f,restored[name])
    ca,_=cache.load_account(r['accounts']['candidate']['account_id'])
    old,_=cache.load_account(r['accounts']['control']['account_id'])
    exposures={};ages={}
    for role,t in [('candidate',ca),('original_control',old),('persistent_control',result)]:
        ex,pnl=exposure_review(t,adapter.features)
        exposures[role]=ex
        ages[role]=float(lifecycle_summary(pnl).observed_sessions.median())
    summary={'item':item,'comparison':paired_metrics(ca['daily_equity'],result['daily_equity']),'original_comparison':r['comparison'],'exposures':exposures,'median_holding_observed_sessions':ages,
             'retained_fraction':float(pd.DataFrame(matches).retained.mean()),'median_distance':float(pd.DataFrame(matches).squared_distance.median()),'median_nearest_distance':float(pd.DataFrame(matches).nearest_distance.median()),
             'identity':identity,'deployment_allowed':False,'scope':'one ex-post diagnostic; persistent matching may drift in risk distance; no new OOS'}
    pd.DataFrame(matches).to_parquet(out/(item+'-matches.parquet'),index=False)
    summaries.append(summary)
    write_json(ROOT/'reports/second-pass-v1/persistence_diagnostic.json',summaries)
    print(item,'persistent control gap',summary['comparison']['annual_return_gap'],flush=True)
