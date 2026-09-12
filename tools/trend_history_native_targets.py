"""Recover the fifteen native feature policies on the fixed extended grid.

Only intentions and source coverage are calculated. Missing features remain
missing; no account or candidate return is run by this preparation tool.
"""
from pathlib import Path
import argparse
import json
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import Snapshot, write_json
from quant_research.lanes import etf
from trend_early_definitions import file_ref


def targets_on_grid(inputs, key, decisions, direction):
    feature=inputs['features'][key].replace([np.inf,-np.inf],np.nan)
    out=pd.DataFrame(np.nan,index=decisions,columns=inputs['codes'])
    receipt=[]
    for day in decisions:
        eligible=inputs['eligible'].loc[day]&feature.loc[day].notna()
        values=feature.loc[day,eligible]
        if len(values)<4:
            receipt.append(dict(formation_date=day,status='missing_qualified_carriers',source_qualified=int(eligible.sum())))
            continue
        z=(values-values.mean())/max(values.std(),1e-9)
        score=inputs['score'].loc[day,eligible].copy()
        score=score[(inputs['mom'].loc[day,eligible]>0)&(inputs['mom126'].loc[day,eligible]>0)]
        ranked=score.sort_values(ascending=False,kind='stable')
        selected=[]
        for code in ranked.index:
            if inputs['family'][code] not in [inputs['family'][x] for x in selected]:
                selected.append(code)
            if len(selected)==4:
                break
        out.loc[day]=0.
        for code in selected:
            weight=.25
            if direction:
                weight*=float(np.clip(1+direction*.5*np.tanh(z[code]),.5,1.))
            out.at[day,code]=weight
        receipt.append(dict(formation_date=day,status='ready',source_qualified=int(eligible.sum()),
            feature_std=float(values.std()),target_count=len(selected),gross=float(out.loc[day].sum())))
    return out,pd.DataFrame(receipt)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',required=True)
    parser.add_argument('--selection',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    root=Path(args.out);assert not root.exists();root.mkdir(parents=True)
    selection=json.loads(Path(args.selection).read_text(encoding='utf-8'))
    definitions=[d for d in selection['definitions'] if d['selected'] and d['category']=='native_framework_feature_policy']
    assert len(definitions)==15
    snapshot=Snapshot(args.snapshot)
    assert all(d['original_decision']['source_identities']['etf']==snapshot.identity for d in definitions)
    inputs=etf.build(snapshot)
    calendar=inputs['calendar']
    anchor=calendar.get_loc(pd.Timestamp('2021-07-01'))
    start=min(c['formation_start'] for c in selection['cohorts'])
    end=max(c['end_date'] for c in selection['cohorts'])
    # Retain the original phase in both directions; add the preceding known
    # formation so every independent cohort can establish its initial target.
    decisions=calendar[(np.arange(len(calendar))-anchor)%5==0]
    preceding=decisions[decisions<=pd.Timestamp(start)][-1]
    decisions=decisions[(decisions>=preceding)&(decisions<=end)]
    records=[]
    for definition in definitions:
        name=definition['definition_id']
        key=definition['original_decision']['formula_key'].split(':')[1]
        for role,direction in [('candidate',1),('no_confirmation',0),('inverse_confirmation',-1)]:
            frame,coverage=targets_on_grid(inputs,key,decisions,direction)
            prior,prior_decisions,prior_receipt=etf.targets(inputs,'trend_following',key,direction=direction)
            overlap=prior_decisions.intersection(frame.index)
            assert len(overlap)==len(prior_decisions)
            old=prior.loc[overlap];now=frame.loc[overlap]
            pd.testing.assert_frame_equal(now,old,check_exact=True,check_freq=False)
            gap_days=set(coverage.loc[coverage.status.ne('ready'),'formation_date'])
            cohorts=[]
            for cohort in selection['cohorts']:
                begin=pd.Timestamp(cohort['formation_start']);finish=pd.Timestamp(cohort['end_date'])
                first=frame.index[frame.index<=begin][-1]
                required=frame.index[(frame.index>=first)&(frame.index<finish)]
                missing=sorted(gap_days.intersection(required))
                cohorts.append(dict(window_id=cohort['window_id'],status='blocked_source' if missing else 'targets_prepared',
                    preceding_formation=str(first.date()),missing_formation_dates=[str(d.date()) for d in missing]))
            folder=root/name/role;folder.mkdir(parents=True)
            frame.rename_axis('formation_date').reset_index().to_parquet(folder/'targets.parquet',index=False)
            coverage.to_parquet(folder/'coverage.parquet',index=False)
            records.append(dict(definition_id=name,role=role,formula_key=key,direction=direction,
                targets_ref=file_ref(folder/'targets.parquet'),coverage_ref=file_ref(folder/'coverage.parquet'),
                original_refs=definition['original_refs'],original_decision=definition['original_decision'],
                historical_max_target_difference=0.,original_formation_count=len(overlap),cohorts=cohorts))
        print(f'{name}: all three directions preserve original targets; source gaps recorded',flush=True)
    report=dict(schema='native_feature_target_extension.v1',status='prepared_not_admitted',
        snapshot_identity=snapshot.identity,snapshot_manifest_ref=file_ref(snapshot.root/'manifest.json'),
        selection_ref=file_ref(args.selection),code_refs=[file_ref(__file__),file_ref(etf.__file__)],
        source_start=start,source_end=end,formation_phase_anchor='2021-07-01',formation_step=5,records=records,
        candidate_returns_computed=0,market_data_calls=0,seconds=time.perf_counter()-started,
        boundary='Original formula/source identity and original-grid intentions preserved exactly. Earlier and later diagnostic cohorts use the same global five-session phase; source gaps are explicit NaN and block the whole affected cohort. Earlier windows are extensions of the original study, not newly independent samples. Original account used CNY50000 with cost5/20bps and its daily execution policy; funded CNY100000 and common cost normalization still require a separate execution admission.')
    write_json(root/'extension.json',report)
    print(json.dumps(dict(records=len(records),cohort_targets_ready=sum(c['status']=='targets_prepared' for r in records for c in r['cohorts']),
        cohort_targets_blocked=sum(c['status']=='blocked_source' for r in records for c in r['cohorts']),seconds=report['seconds']),indent=2))


if __name__=='__main__':
    main()
