"""Target-only diagnostics for frozen FIRE65 v1/v2; never loads account returns."""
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
POLICY=Path(__file__).with_name('policy_v2.py')
P1=Path(__file__).with_name('policy.py')

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod

policy=load('fire65_target_diagnostic_v2',POLICY)
old=load('fire65_target_diagnostic_v1',P1)

def summary():
    a=FIRERound6(Context(policy.f64.SNAPSHOTS,initial_cash=1e6))
    events=policy.actions(a.market)
    frame=policy.source_frame(a,events)
    prices,sampled=policy.adjusted_prices(a)
    base,_=policy.stocks.targets(frame,a.lane,'paid_price_common',direction=1,end=a.end)
    forms=pd.DatetimeIndex(sorted(base.formation_date.unique()))
    p1=read_json(OUT/'target-preflight.json')
    p2=read_json(OUT/'target-preflight-v2.json')
    rows=[]
    for idx,day in enumerate(forms):
        day=pd.Timestamp(day)
        s1=p1['FIRE65-01']['formation_states']['candidate'][idx]['selected']
        p=policy.pool('season_capital',frame,day,prices,sampled,a.market,events)
        selected=p.set_index('ts_code').loc[s1]
        score_count=p.groupby('candidate_score').ts_code.size()
        season_row={'formation':str(day.date()),'key':'FIRE65-01',
                    'warmup':bool(p.warmup.iloc[0]),
                    'selected_zero_historical_season':int(selected.season_raw.eq(0).sum()),
                    'selected_with_minrank_score_tie':int(selected.candidate_score.map(score_count).gt(1).sum()),
                    'selected_unique_candidate_scores':int(selected.candidate_score.nunique()),
                    'candidate_order_matches_frozen':policy.choose(p,'season_capital','candidate')==s1}
        assert season_row['candidate_order_matches_frozen']
        rows.append(season_row)
        now=p2['FIRE65-04']['formation_states']['candidate'][idx]['selected']
        before=p1['FIRE65-04']['formation_states']['candidate'][idx]['selected']
        prior=old.pool('underwater_age',frame,day,prices,sampled,a.market,events)
        v2=policy.pool('underwater_age',frame,day,prices,sampled,a.market,events)
        if bool(v2.warmup.iloc[0]):
            age={'formation':str(day.date()),'key':'FIRE65-04','warmup':True,
                 'v1_v2_selected_identical':before==now,'active_age_pool':None}
        else:
            old_sel=prior.set_index('ts_code').loc[before]
            sel=v2.set_index('ts_code').loc[now]
            counts=v2.groupby('grid_age').ts_code.size()
            age={'formation':str(day.date()),'key':'FIRE65-04','warmup':False,
                 'v1_selected_zero_age':int(old_sel.grid_age.eq(0).sum()),
                 'v2_selected_zero_age':int(sel.grid_age.eq(0).sum()),
                 'v2_selected_age_values':[int(x) for x in sel.grid_age],
                 'v2_selected_with_age_tie':int(sel.grid_age.map(counts).gt(1).sum()),
                 'active_age_pool':int(len(v2)),
                 'candidate_order_matches_frozen':policy.choose(v2,'underwater_age','candidate')==now}
            assert age['candidate_order_matches_frozen'] and age['v2_selected_zero_age']==0
        rows.append(age)
        quarter=p2['FIRE65-05']['formation_states']['candidate'][idx]['selected']
        qpool=policy.pool('quarter_complement',frame,day,prices,sampled,a.market,events)
        assert policy.choose(qpool,'quarter_complement','candidate')==quarter
        by=qpool.set_index('ts_code')
        slots={q:quarter[j] for j,q in enumerate(('q1','q4','q3','q2'))}
        assert all(float(by.loc[code,q])>0 for q,code in slots.items())
        rows.append({'formation':str(day.date()),'key':'FIRE65-05',
                     'quarter_slots':slots,'six_full_year_cash_fills':quarter[4:],
                     'four_distinct_slot_names':len(set(slots.values()))==4})
    assert len(rows)==51
    result={'schema':'fire65_target_only_diagnostics_v1','run_id':RUN,
            'v1_policy_sha256':hashlib.sha256(P1.read_bytes()).hexdigest(),
            'v2_policy_sha256':hashlib.sha256(POLICY.read_bytes()).hexdigest(),
            'v1_target_preflight_ref':str(OUT/'target-preflight.json'),
            'v2_target_preflight_ref':str(OUT/'target-preflight-v2.json'),
            'returns_observed':False,'account_results_loaded':False,
            'limitations':'Formation selections and source-score ties only; source dates are not independent trials, and actual yearly cash timing requires native accounts.',
            'rows':rows}
    dest=OUT/'target-only-diagnostics-v1.json'
    assert not dest.exists()
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'path':str(dest),'active_v1_zero_age_selected':sum(r.get('v1_selected_zero_age',0) for r in rows),
                      'active_v2_age_tied_selected':sum(r.get('v2_selected_with_age_tie',0) for r in rows),
                      'quarter_slot_formations':sum(r.get('four_distinct_slot_names',False) for r in rows)},ensure_ascii=False),flush=True)

if __name__=='__main__':
    summary()
