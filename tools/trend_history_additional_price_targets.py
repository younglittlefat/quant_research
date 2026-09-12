"""Extend original I28/I30 price formulas on exact historical inputs; no NAV."""
from pathlib import Path
import argparse
import json
import shutil
import sys
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref,read_reference
from trend_history_extended_event_targets import target_frame


def main():
    root=Path(__file__).resolve().parents[1]/'artifacts/trend-history-capital-v1'
    sys.path.insert(0,str(root/'input-preparation/extended-inputs-v2/native_runtime'))
    parser=argparse.ArgumentParser();parser.add_argument('--mode',choices=['leadlag','learning'],required=True)
    parser.add_argument('--out',required=True);args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True);shutil.copyfile(__file__,out/Path(__file__).name)
    started=time.perf_counter()
    extension_path=('input-preparation/extended-inputs-v2/extension.json' if args.mode=='learning'
        else 'input-preparation-final/exact-price-inputs-v2/extension.json')
    extension_ref=file_ref(root/extension_path);extension=read_reference(extension_ref)
    assert file_ref(extension['new_input_ref']['path'])==extension['new_input_ref']
    inputs=pd.read_pickle(extension['new_input_ref']['path'])
    precision_proof=[]
    if args.mode=='learning':
        original_fingerprint_ref=file_ref(root/'input-preparation-final/learning-source-diagnostic-v1/input_fingerprint.json')
        original_fingerprint=read_reference(original_fingerprint_ref)
        original_fingerprint=original_fingerprint.get('body') or json.loads(Path(original_fingerprint['path']).read_text(encoding='utf-8-sig'))
        assert file_ref(extension['old_input_ref']['path'])==extension['old_input_ref']
        historical=pd.read_pickle(extension['old_input_ref']['path'])
        assert historical['input_fingerprint']['price_panel_hash']==original_fingerprint['price_panel_hash']
        precision_proof=[original_fingerprint_ref,extension['old_input_ref']]
    gate=read_reference(read_reference(file_ref(root/'corrected-admission37-latest.json'))['admission_ref'])
    originals={r['definition_id']:r for r in read_reference(gate['policy_manifest_ref'])['records']}
    parent_ref=file_ref(root/'input-preparation-final/extended-event-targets-v2/extension.json')
    parent_records={r['definition_id']:r for r in read_reference(parent_ref)['records']}
    parent=target_frame(parent_records['I09-A01-frozen-reference']['targets_ref'])
    old_ref=read_reference(file_ref(root/'input-preparation-final/covariance-source-diagnostic-v1/source-26.json'))
    assert file_ref(old_ref['path'])['sha256']==old_ref['sha256']
    rows=pd.read_csv(old_ref['path'],parse_dates=['formation_date'])
    old=rows[rows.item_id.eq('I09-A01-frozen-reference')].pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.).sort_index()
    parent.loc[old.index,old.columns]=old
    parent.rename_axis('formation_date').reset_index().to_parquet(out/'consumed-parent-targets.parquet',index=False)
    if args.mode=='leadlag':
        from scripts.research.trend_following import trend_iter28_causal_lead_lag_cash_activation as engine
        result=engine.build_candidate_and_control_weights(parent,inputs)
        weights=result[0];prefix='I28-'
        for i,frame in enumerate(result[1:],start=1):frame.to_parquet(out/f'diagnostic-{i}.parquet',index=False)
        code=[engine,engine.features]
    else:
        from scripts.research.trend_following import trend_iter30_conditional_payoff_features as engine
        scores,features,visibility=engine.build_candidate_score_panel(inputs,parent.index)
        scores.to_parquet(out/'candidate-scores.parquet',index=False)
        features.to_parquet(out/'feature-panel.parquet',index=False)
        visibility.to_parquet(out/'label-visibility.parquet',index=False)
        weights,allocation=engine.build_candidate_weights(scores,parent,inputs)
        allocation.to_parquet(out/'allocation-audit.parquet',index=False)
        prefix='I30-';code=[engine,engine._contract()]
    records=[];controls=[]
    for name,frame in weights.items():
        assert np.isfinite(frame.to_numpy()).all() and frame.ge(-1e-12).all().all() and frame.sum(axis=1).le(1.+1e-9).all()
        path=out/(name+'.parquet');frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
        if name not in originals or not name.startswith(prefix):
            controls.append(dict(definition_id=name,targets_ref=file_ref(path)));continue
        previous=target_frame(originals[name]['targets_ref']);assert previous.index.difference(frame.index).empty
        difference=np.abs(frame.reindex(index=previous.index,columns=previous.columns).to_numpy()-previous.to_numpy())
        maximum=float(difference.max())
        records.append(dict(definition_id=name,targets_ref=file_ref(path),original_targets_ref=originals[name]['targets_ref'],
            status='prepared_not_admitted' if maximum<=1e-10 else 'original_target_overlap_differs',historical_max_difference=maximum,
            historical_cells_above_1e_10=int((difference>1e-10).sum()),original_formations=len(previous),extended_formations=len(frame)))
        print(name,maximum,flush=True)
    body=dict(status='prepared_not_admitted',mode=args.mode,records=records,controls=controls,
        source_refs=[extension_ref,parent_ref,old_ref,file_ref(out/'consumed-parent-targets.parquet'),*precision_proof],
        code_refs=[file_ref(__file__),*[file_ref(m.__file__) for m in code]],
        candidate_returns_computed=0,network_calls=0,seconds=time.perf_counter()-started,
        boundary='Original formula and its own recorded historical price-input fingerprint: I28 exact MySQL doubles; I30 original default-CSV doubles. Parent CSV retains original parsing. Historical targets, fitting/selection exposure and future-open availability defects remain; recent targets require explicit admission.')
    (out/'extension.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(mode=args.mode,records=len(records),passed=sum(r['status']=='prepared_not_admitted' for r in records),seconds=body['seconds'])),flush=True)


if __name__=='__main__':main()
