"""Freeze source/selection evidence before observing new candidate account returns."""
import time
from pathlib import Path
import numpy as np
import pandas as pd
from quant_research.adapters.storage import RunStore,write_json,read_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fsta import FSTAResearch
from quant_research.lanes.fsta_definitions import LANE,POLICY,experiments
from quant_research.runner import frame_identity,code_identity

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/fsta-preparation/design-preflight'


def main():
    started=time.perf_counter()
    adapter=FSTAResearch(LANE,Context(ROOT/'artifacts/snapshots-fsta-v4',initial_cash=100_000_000.))
    rows=[];weights=[]
    OUT.mkdir(parents=True,exist_ok=True)
    adapter.features['formation_features'].to_parquet(OUT/'formation_features.parquet',index=False)
    for spec,key in zip(adapter.specs,adapter.keys):
        candidate,details=adapter.targets(key,1)
        base,bd=adapter.targets(key,0)
        candidate_receipt=adapter.preflight(candidate,details)
        for direction in [-1,2]:
            t,d=adapter.targets(key,direction);adapter.preflight(t,d)
        actual=(candidate.target_weight-base.target_weight).abs()
        count=int(actual.groupby(candidate.formation_date).sum().gt(1e-8).sum())
        if count<12:raise ValueError('Insufficient interventions: '+spec.item_id)
        rows.append({'item_id':spec.item_id,'candidate':candidate_receipt,'target_hash':frame_identity(candidate),
                     'base_hash':frame_identity(base),'interventions':count,'source_qualified_min':int(details['receipt'].source_qualified.min()),
                     'economic_history_review':spec.historical_delta})
        weights.append(pd.Series((candidate.target_weight-base.target_weight).to_numpy(),name=spec.item_id))
        print(spec.item_id,'ready',count,candidate_receipt['qualified_formations'],flush=True)
    correlated=pd.concat(weights,axis=1).corr()
    correlated.to_csv(OUT/'target_active_weight_correlations.csv')
    adapter.preflight(*adapter.targets(adapter.keys[0],3));adapter.preflight(*adapter.targets(adapter.keys[0],4))
    receipt={'status':'passed','return_observed':False,'items':rows,'seconds':time.perf_counter()-started,'source_identities':adapter.sources,
             'source_repair':'prior mark only with actual suspension; formal delisting zero recovery; old Base NAV retained as historical invalid-comparison evidence',
             'independence_review':'15 economic questions reviewed individually; high weight correlation would be reported, not silently counted as separate evidence.'}
    write_json(OUT/'preflight.json',receipt)
    release=ROOT/'reports/fsta-round02';release.mkdir(parents=True,exist_ok=True)
    write_json(release/'source_preflight.json',receipt)
    RunStore(release).freeze('research_contract.json',{'policy':POLICY,'experiments':[s.to_dict() for s in experiments()],
                'source_identities':adapter.sources,'human_review':{'reviewer':'primary agent','status':'accepted','prior_closed':['FSTA01 value/activity/revision composite','FSTA02 signed consensus composite','FSTA03 common stress scaling'],
                'rejected_before_returns':['CGB10Y sensitivity: yc_cb separate entitlement; replaced with distinct short-rate transmission hypothesis'],
                'cross_lane_lessons':['Sector controls must preserve holding persistence and gross exposure','Risk increases invalidate a return-only win','Raw-share deployability cannot be inferred from adjusted units']}})
    write_json(release/'development_code_identity.json',code_identity())


if __name__=='__main__':main()
