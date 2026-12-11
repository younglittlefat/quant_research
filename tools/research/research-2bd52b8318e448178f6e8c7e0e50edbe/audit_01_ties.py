"""Source-only attribution check for FIRE64-01 selected-name score ties."""
import json
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
import study


def main():
    a=FIRERound6(Context(study.SNAPSHOTS,initial_cash=1e6))
    actions=study._actions(a.market)
    frame=study._feature_frame(a,actions)
    raw=a.context.snapshot('stocks').table('formation_features')
    raw=raw[['ts_code','formation_date','adjusted_close']].copy()
    raw.formation_date=pd.to_datetime(raw.formation_date)
    adjusted=raw.pivot(index='formation_date',columns='ts_code',values='adjusted_close')
    formation_days=pd.DatetimeIndex(sorted(adjusted.index))
    proof=read_json(study.OUT/'target-preflight.json')['FIRE64-01']['formation_states']['candidate']
    rows=[]
    for item in proof:
        day=pd.Timestamp(item['formation'])
        names=item['selected']
        if item['warmup']:
            rows.append({'formation':str(day.date()),'warmup':True,'selected':names,
                         'conditional_zero_count':None,'largest_tie_group':None,
                         'all_tied':None,'score_distinct_exact':None})
            continue
        pool=study._policy_pool('conditional_loss_weight',frame,day,adjusted,
                                formation_days,a.market,actions)
        scores=pool.set_index('ts_code').loc[names,'candidate_raw'].to_numpy(dtype=float)
        assert np.isfinite(scores).all() and len(scores)==10
        unique,counts=np.unique(scores,return_counts=True)
        rows.append({'formation':str(day.date()),'warmup':False,'selected':names,
                     'candidate_scores':scores.tolist(),
                     'conditional_zero_count':int(np.isclose(scores,0,rtol=0,atol=1e-12).sum()),
                     'largest_tie_group':int(counts.max()),
                     'all_tied':bool(np.max(scores)-np.min(scores)<1e-12),
                     'score_distinct_exact':int(len(unique))})
    active=[x for x in rows if not x['warmup']]
    result={'item_id':'FIRE64-01','returns_observed':False,'accounts_rerun':False,
            'target_preflight_ref':study.reference(study.OUT/'target-preflight.json'),
            'study_ref':study.reference(study.Path(study.__file__)),
            'active_formations':len(active),'zero_score_formations':sum(x['conditional_zero_count']>0 for x in active),
            'tie_formations':sum(x['largest_tie_group']>1 for x in active),
            'all_tied_formations':sum(x['all_tied'] for x in active),'formations':rows,
            'interpretation':'Exact source score ties break by ts_code, then assign unequal rank weights; tied ranks do not identify lower conditional risk.'}
    folder=study.OUT/'analysis'/'FIRE64-01';folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'source-tie-audit.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='formations'},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
