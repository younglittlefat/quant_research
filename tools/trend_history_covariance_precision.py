"""Trace I27 matrix differences to original CSV/provider consumption; no NAV."""
from hashlib import sha256
from pathlib import Path
import argparse
import json
import shutil
import sys
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref,read_reference


def main():
    root=Path(__file__).resolve().parents[1]/'artifacts/trend-history-capital-v1'
    sys.path.insert(0,str(root/'input-preparation/extended-inputs-v2/native_runtime'))
    from scripts.research.trend_following import trend_iter27_regularized_covariance_live_carrier_full_capital_replacement as engine
    from scripts.research.trend_following.smoke import trend_daily_signal_execution_hygiene_wf_replay_core as core
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True);shutil.copyfile(__file__,out/Path(__file__).name)
    old_audit=read_reference(file_ref(root/'input-preparation/existing-inputs-audit.json'))
    cached=pd.read_pickle(old_audit['input_ref']['path'])
    source=Path(old_audit['offline_input_audit']['cache_root'])
    diag=root/'input-preparation-final/covariance-source-diagnostic-v1'
    parent_ref=read_reference(file_ref(diag/'source-26.json'));assert file_ref(parent_ref['path'])['sha256']==parent_ref['sha256']
    parent_rows=pd.read_csv(parent_ref['path'],parse_dates=['formation_date'])
    parent=parent_rows[parent_rows.item_id.eq(engine.PARENT_ID)].pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.).sort_index()
    risk_ref=read_reference(file_ref(diag/'risk_matrix_audit-source.json'));assert file_ref(risk_ref['path'])['sha256']==risk_ref['sha256']
    keys=['formation_date','covariance_model','matrix_role']
    risk=pd.read_csv(risk_ref['path'],parse_dates=['formation_date']).set_index(keys)
    results=[];refs=[]
    for mode in ['default_csv','round_trip_csv','raw_multiplication']:
        started=time.perf_counter();frames={};rows=[]
        for symbol in cached['symbols']:
            path=source/'etf'/(symbol+'.csv');refs.append(file_ref(path))
            raw=pd.read_csv(path,float_precision='round_trip' if mode!='default_csv' else None)
            raw=raw[raw.trade_date.between(20170101,20251201)].copy()
            if mode=='raw_multiplication':
                raw['adj_factor']=raw.adj_factor.ffill().fillna(1.)
                for column in ['open','high','low','close']:raw['adj_'+column]=raw[column]*raw.adj_factor
            frame=core._normalize_ohlcv(raw);frames[symbol]=frame
            subset=frame.loc[frame.index.intersection(cached['calendar'])]
            rows.append(pd.DataFrame(dict(trade_date=subset.index,ts_code=symbol,open=subset.raw_open.to_numpy(),
                close=subset.raw_close.to_numpy(),adj_close=subset.adj_close.to_numpy())))
        panel=pd.concat(rows,ignore_index=True)
        price_hash=engine.iter03.frame_hash(panel,['trade_date','ts_code','open','close','adj_close'])
        returns=engine.extended_log_returns(dict(data_dict=frames,symbols=cached['symbols']))
        differences=[];matched=0
        for formation,row in parent.reindex(columns=cached['symbols']).iterrows():
            support=[s for s in cached['symbols'] if row[s]>1e-12]
            if not support:continue
            for role,lag in [('current',0),('lag20',20)]:
                window=engine._return_window(returns,formation,support,lag_sessions=lag)
                for model in engine.features.COVARIANCE_MODELS:
                    covariance,_=engine.features.estimate_covariance(window,model)
                    digest=sha256(np.ascontiguousarray(covariance,dtype=np.float64).tobytes()).hexdigest()
                    expected=risk.loc[(formation,model,role),'matrix_hash']
                    matched+=digest==expected
                    if digest!=expected:differences.append(dict(formation_date=str(formation.date()),model=model,role=role,original=expected,actual=digest))
        pd.to_pickle(dict(data_dict=frames,symbols=cached['symbols']),out/(mode+'-inputs.pkl'))
        (out/(mode+'-matrix-differences.json')).write_text(json.dumps(differences,indent=2)+'\n',encoding='utf-8')
        result=dict(mode=mode,price_panel_hash=price_hash,original_price_panel_hash=old_audit['original_fingerprint']['price_panel_hash'],
            original_matrix_matches=int(matched),matrices=len(risk),seconds=time.perf_counter()-started,
            inputs_ref=file_ref(out/(mode+'-inputs.pkl')))
        results.append(result);print(json.dumps(result),flush=True)
    body=dict(status='precision_diagnostic_no_accounts',results=results,parent_ref=parent_ref,risk_ref=risk_ref,
        cache_manifest_ref=file_ref(source/'manifest.json'),source_refs=list({r['path']:r for r in refs}.values()),
        code_refs=[file_ref(__file__),file_ref(engine.__file__),file_ref(engine.features.__file__),file_ref(core.__file__)],
        candidate_returns_computed=0,network_calls=0)
    (out/'diagnostic.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
