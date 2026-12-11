"""Return-blind actual allocation validation after formula freeze."""
from pathlib import Path
import json
import pandas as pd
import numpy as np
from quant_research.adapters.storage import read_json,write_json,Snapshot
from quant_research.continuity import session
from quant_research.continuity.central_ledger import MySQLResearchLedger
from quant_research.lanes import aer_actual
from provider import generate,CARRIERS
ROOT=Path.cwd();RUN='research-64b679907d8e4af49b0eaa4af5e28a16';ART=ROOT/'artifacts/research-sessions'/RUN
l=MySQLResearchLedger('adaptive_etf_rotation',workspace=ROOT);m=l.mandate(l.status()['state'])
with session.session_scope(l) as timer,timer.stage('return_blind_actual_target_audit'),Snapshot.reuse_scope():
    l.preflight();d=read_json(ART/'frozen-designs.json');s=read_json(ART/'source-check.json')
    r=pd.read_parquet(s['returns']['path']).set_index('trade_date');r.index=pd.to_datetime(r.index)
    seen=pd.read_parquet(s['observed']['path']).set_index('trade_date');seen.index=pd.to_datetime(seen.index)
    p=aer_actual.prepare({'workspace':ROOT,'config':m['benchmarks']['deployed']['config'],'window':d['window'],'constraints':m['constraints'],'execution':m['execution']})
    base=p['targets'];rows=[]
    for x in d['definitions']:
        outputs,receipt=generate(base,r,seen,{},x['kind']);details={}
        for role,t in outputs.items():
            assert np.isfinite(t.to_numpy()).all() and t.ge(0).all().all() and t.sum(axis=1).le(base.sum(axis=1)+1e-10).all()
            held=t.columns[t.gt(0).any()].tolist();assert set(held)<=set(m['constraints']['assets'])
            if x['kind'] not in ('diversify_lowvol','target_ensemble'):assert outputs[role].iloc[63:][[c for c in base if c not in CARRIERS]].eq(0).all().all()
            eligible=receipt.dropna(subset=[role+'_variance']);assert eligible[role+'_variance'].le(eligible.base_variance+1e-12).all()
            delta=(t-base).abs().sum(axis=1);details[role]={'active_assets':held,'max_gross':float(t.sum(axis=1).max()),'mean_target_gross':float(t.sum(axis=1).mean()),'days_different_from_base':int(delta.gt(1e-12).sum()),'first_different_date':str(delta[delta>1e-12].index[0].date()),'risk_ceiling_passed':True}
        assert not outputs['information'].equals(outputs['matched'])
        rows.append({'candidate':x['item_id'],'kind':x['kind'],'allocation':x['allocation'],'roles':details,'formation_rebalances':int(receipt.rebalance.sum()),'fallback_days':int(receipt.base_fallback.sum()),'candidate_returns_computed':False})
    write_json(ROOT/'reports'/RUN/'receipts/actual-target-audit.json',{'run_id':RUN,'round_number':220,'round_key':'task:'+RUN,'input_audit_ref':session.reference(ART/'input-window-audit.json'),'frozen_design_ref':session.reference(ART/'frozen-designs.json'),'rows':rows,'source_preflight':p['source_preflight'],'interpretation':'target coordinates/formation dates are not actual fill interventions or independent power units'})
    print(json.dumps(rows,ensure_ascii=False))
