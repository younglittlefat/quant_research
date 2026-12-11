"""FIRE66 executable source coverage; computes no selections, targets or returns."""
from pathlib import Path
import hashlib
import importlib.util
import json
import pandas as pd
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3e3d6140d88438691572b9ac79dea23'
OUT=ROOT/'artifacts/research-sessions'/RUN
POLICY=Path(__file__).with_name('policy.py')
spec=importlib.util.spec_from_file_location('fire66_policy_source',POLICY)
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

def main():
    adapter=FIRERound6(Context(policy.f64.SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(adapter.market)
    frame=policy.source_frame(adapter,events)
    adjusted,sampled=policy.adjusted_prices(adapter)
    dates=pd.DatetimeIndex(sorted(frame.formation_date.unique()))
    dates=dates[(dates>='2022-01-04')&(dates<='2025-12-31')][::12]
    assert len(dates)==17
    rows={}
    for key in policy.KEYS:
        formations=[]
        for day in dates:
            p=policy.pool(key,frame,day,adjusted,sampled,adapter.market,events)
            capacity=int(p.groupby('industry').size().clip(upper=2).sum())
            entry={'formation':str(day.date()),'pool':int(len(p)),
                   'industry_capacity':capacity,
                   'warmup':bool(p.warmup.iloc[0]) if 'warmup' in p else False,
                   'source_columns':list(p.columns)}
            if 'episode_count' in p:
                entry['min_episode_count']=float(p.episode_count.min())
                entry['max_episode_count']=float(p.episode_count.max())
            if 'valid_pairs' in p:
                entry['min_valid_pairs']=int(p.valid_pairs.min())
            assert capacity>=10,(key,day,capacity)
            formations.append(entry)
            print(key,day.date(),len(p),capacity,entry['warmup'],flush=True)
        rows[key]={'min_pool':min(x['pool'] for x in formations),
                   'min_industry_capacity':min(x['industry_capacity'] for x in formations),
                   'warmup_formations':[x['formation'] for x in formations if x['warmup']],
                   'formations':formations}
    result={'schema':'fire66_executable_source_audit_v1','run_id':RUN,
            'policy_sha256':hashlib.sha256(POLICY.read_bytes()).hexdigest(),
            'prior_policy_sha256':hashlib.sha256(policy.PRIOR.read_bytes()).hexdigest(),
            'frame_sha256':policy.f64.FRAME_SHA,'formations':17,'by_key':rows,
            'returns_observed':False,'targets_generated':False,
            'source_limitation':'Current vendor revision of statements/actions/prices is not certified first-publication PIT. At-formation settled cash cannot guarantee later payment.'}
    path=OUT/'source-audit-executable-v1.json';assert not path.exists()
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(path,flush=True)

if __name__=='__main__':main()
