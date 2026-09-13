"""Restore remaining original price/learning/global control intentions, without NAV."""
from pathlib import Path
import argparse
import importlib
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'
MODULES={'I20':'trend_iter20_path_dependence_features','I30':'trend_iter30_conditional_payoff_features',
    'I31':'trend_iter31_absolute_utility_features'}


def main(family):
    started=time.perf_counter();folder=PREP/'remaining-original-control-targets-v1'/family
    require(not folder.exists(),'Original control target preparation already exists');folder.mkdir(parents=True)
    shutil.copyfile(__file__,folder/Path(__file__).name);source_refs=[]
    try:
        if family=='I33':
            boundary_ref=ref(PREP/'global-control-horizon-boundary-v1/boundary.json')
            boundary=read_json(verify_ref(boundary_ref,ROOT))
            native_ref=boundary['code_refs'][-1];verify_ref(native_ref,ROOT)
            native=importlib.import_module('scripts.research.trend_following.'+Path(native_ref['path']).stem)
            require(boundary['status']=='original_and_extended_control_formula_identities_verified_not_account_admission','Original global control boundary failed')
            weights={r['definition_id']:target_frame(r['targets_ref']) for r in boundary['original_targets']}
            source_refs=[boundary_ref,*[r['targets_ref'] for r in boundary['original_targets']]]
        else:native=importlib.import_module('scripts.research.trend_following.'+MODULES[family])
        contract=native._contract()
        gate_ref=read_json(OUT/'corrected-admission37-latest.json')['admission_ref'];gate=read_json(verify_ref(gate_ref,ROOT))
        manifest_ref=gate['policy_manifest_ref'];manifest=read_json(verify_ref(manifest_ref,ROOT))
        selected=[r for r in manifest['records'] if r['role']=='candidate' and r['definition_id'].startswith(family+'-')]
        require(selected,'No selected original candidate')
        if family!='I33':
            input_ref=ref(OUT/'input-preparation/extended-inputs-v2/extension.json');input_extension=read_json(verify_ref(input_ref,ROOT))
            inputs=pd.read_pickle(verify_ref(input_extension['old_input_ref'],ROOT))
            target_ref=next(r for r in selected[0]['source_refs'] if r['path'].endswith('target_positions.csv'))
            original=pd.read_csv(verify_ref(target_ref,ROOT),parse_dates=['formation_date'])
            parent_rows=original[original.item_id.eq('I09-A01-frozen-reference')]
            require(len(parent_rows)>0,'Original consumed parent absent')
            parent=parent_rows.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.).sort_index().reindex(columns=inputs['symbols'])
            parent.rename_axis('formation_date').reset_index().to_parquet(folder/'original-parent.parquet',index=False)
            source_refs=[input_ref,input_extension['old_input_ref'],target_ref]
            if family=='I20':
                scores=native.build_candidate_score_panel(inputs,parent.index)
            elif family=='I30':
                score_ref=CentralStore().legacy_document(contract.RUN_ID,'artifact_paths/candidate_score_panel')
                score_path=verify_ref(score_ref,ROOT);shutil.copyfile(score_path,folder/'original-candidate-scores.csv')
                scores=pd.read_csv(folder/'original-candidate-scores.csv',parse_dates=['formation_date']);source_refs.append(score_ref)
            else:
                score_ref=ref(PREP/'extended-broad-utility-targets-v2/original-candidate-scores.csv')
                scores=pd.read_csv(verify_ref(score_ref,ROOT),parse_dates=['formation_date']);source_refs.append(score_ref)
            scores.to_parquet(folder/'consumed-original-scores.parquet',index=False)
            weights,allocation=native.build_candidate_weights(scores,parent,inputs)
            allocation.to_parquet(folder/'original-allocation.parquet',index=False)
        candidate_differences={}
        for row in selected:
            old=target_frame(row['targets_ref']);current=weights[row['definition_id']]
            require(old.index.equals(current.index),'Original candidate formation grid differs')
            values=np.abs(current.reindex(columns=old.columns).to_numpy()-old.to_numpy())
            require(np.isfinite(values).all() and values.max()<=1e-10,'Original candidate anchor differs: '+row['definition_id'])
            candidate_differences[row['definition_id']]=float(values.max())
        mapping={}
        for did in candidate_differences:
            for name in contract.MATCHED_CONTROLS[did]:mapping.setdefault(name,[]).append(did)
        records=[]
        for name in sorted(set(candidate_differences)|set(mapping)):
            require(name in weights,'Original declared control target is absent: '+name)
            path=folder/(name+'.parquet');weights[name].rename_axis('formation_date').reset_index().to_parquet(path,index=False)
            records.append(dict(definition_id=name,targets_ref=ref(path),status='original_formula_reconstruction_with_passing_candidate_anchor'))
        write_json(folder/'prefix.json',dict(status='original_candidate_anchors_passed_with_declared_control_reconstruction',
            family=family,targets=records,candidate_differences=candidate_differences,control_parent_map=mapping,
            source_refs=[gate_ref,manifest_ref,*source_refs],code_refs=[ref(folder/Path(__file__).name),ref(native.__file__),ref(contract.__file__)],
            seconds=time.perf_counter()-started,candidate_returns_computed=0,mysql_queries=0,provider_calls=0,
            boundary='Control associations come from the original MATCHED_CONTROLS map, including shared learning-family permutation seeds. Original source scores or native price formulas feed original calendars and parents. Every selected archived candidate anchor passes before saving its declared controls. These reconstructed controls do not establish historical first-vintage or original control target byte equality. Source/execution-contract admission and separately registered funded control execution remain required.'))
        print(dict(family=family,candidate_anchors=len(candidate_differences),unique_declared_controls=len(mapping),max_candidate_difference=max(candidate_differences.values())),flush=True)
    except BaseException as exc:
        write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),seconds=time.perf_counter()-started,
            source_refs=source_refs,candidate_returns_computed=0,mysql_queries=0,provider_calls=0));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--family',choices=['I20','I30','I31','I33'],required=True)
    main(parser.parse_args().family)
