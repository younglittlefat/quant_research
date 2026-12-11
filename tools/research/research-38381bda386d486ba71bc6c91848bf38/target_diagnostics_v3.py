"""Final FIRE65-04 age/depth tie audit from frozen targets and source; no returns."""
from pathlib import Path
import hashlib
import importlib.util
import json
import pandas as pd

from quant_research.adapters.storage import read_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
RUN='research-38381bda386d486ba71bc6c91848bf38'
OUT=ROOT/'artifacts/research-sessions'/RUN
POLICY_PATH=Path(__file__).with_name('policy_v3.py')
spec=importlib.util.spec_from_file_location('fire65_v3_tie_source',POLICY_PATH)
policy=importlib.util.module_from_spec(spec);spec.loader.exec_module(policy)

def main():
    a=FIRERound6(Context(policy.f64.SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(a.market);frame=policy.source_frame(a,events)
    prices,sampled=policy.adjusted_prices(a)
    receipt=read_json(OUT/'target-preflight-v3.json')['FIRE65-04']['formation_states']
    rows=[]
    for idx,state in enumerate(receipt['candidate']):
        day=pd.Timestamp(state['formation'])
        p=policy.pool('underwater_age',frame,day,prices,sampled,a.market,events)
        selected=state['selected'];control=receipt['control'][idx]['selected']
        assert policy.choose(p,'underwater_age','candidate')==selected
        assert policy.choose(p,'underwater_age','control')==control
        if bool(p.warmup.iloc[0]):
            rows.append({'formation':str(day.date()),'warmup':True,
                         'candidate_control_identical':selected==control})
            continue
        x=p.set_index('ts_code').loc[selected]
        pair_counts=p.groupby(['grid_age','grid_current_depth']).ts_code.size()
        pair=[int(pair_counts.loc[(r.grid_age,r.grid_current_depth)]) for r in x.itertuples()]
        rows.append({'formation':str(day.date()),'warmup':False,
                     'candidate_control_overlap':len(set(selected)&set(control)),
                     'candidate_age_values':[int(v) for v in x.grid_age],
                     'candidate_depth_values':[float(v) for v in x.grid_current_depth],
                     'candidate_age_and_depth_exact_tie_count':int(sum(v>1 for v in pair)),
                     'candidate_age_one_count':int(x.grid_age.eq(1).sum()),
                     'candidate_age_two_count':int(x.grid_age.eq(2).sum()),
                     'candidate_age_other_count':int(x.grid_age.gt(2).sum())})
    result={'schema':'fire65_04_final_v3_target_tie_diagnostic','run_id':RUN,
            'policy_sha256':hashlib.sha256(POLICY_PATH.read_bytes()).hexdigest(),
            'target_ref':str(OUT/'target-preflight-v3.json'),
            'returns_observed':False,'accounts_loaded':False,
            'source_only_conclusion':'Age remains coarse; current-depth secondary rank separates names within the integer-age group, but cannot prove age contributes beyond depth-only control.',
            'rows':rows,
            'summary':{'active_formations':sum(not r['warmup'] for r in rows),
                       'selected_age_one':sum(r.get('candidate_age_one_count',0) for r in rows),
                       'selected_age_two':sum(r.get('candidate_age_two_count',0) for r in rows),
                       'selected_age_other':sum(r.get('candidate_age_other_count',0) for r in rows),
                       'selected_exact_age_and_depth_ties':sum(r.get('candidate_age_and_depth_exact_tie_count',0) for r in rows),
                       'mean_candidate_control_overlap':sum(r.get('candidate_control_overlap',0) for r in rows)/15}}
    path=OUT/'target-only-diagnostics-v3.json'
    assert not path.exists();path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result['summary'],ensure_ascii=False),flush=True)

if __name__=='__main__':main()
