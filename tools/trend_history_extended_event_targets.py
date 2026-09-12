"""Rebuild original event and dependent price-only targets without accounts."""
from pathlib import Path
import argparse
import json
import shutil
import time

import numpy as np
import pandas as pd

from trend_early_definitions import file_ref, read_reference


def target_frame(reference):
    assert file_ref(reference['path'])['sha256']==reference['sha256']
    frame=pd.read_parquet(reference['path']).set_index('formation_date')
    frame.index=pd.to_datetime(frame.index)
    return frame


def main():
    from scripts.research.trend_following import trend_iter03_cleanroom_base_candidate_replay as i03
    parser=argparse.ArgumentParser()
    parser.add_argument('--mode',choices=['event','path','covariance'],required=True)
    parser.add_argument('--extension',required=True)
    parser.add_argument('--admission',required=True)
    parser.add_argument('--parent-extension',required=True)
    parser.add_argument('--features')
    parser.add_argument('--archived-parent-csv')
    parser.add_argument('--precision-audit')
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True)
    shutil.copyfile(__file__,out/Path(__file__).name)
    extension=read_reference(file_ref(args.extension))
    assert file_ref(extension['new_input_ref']['path'])==extension['new_input_ref']
    inputs=pd.read_pickle(extension['new_input_ref']['path'])
    latest=read_reference(file_ref(args.admission));gate=read_reference(latest['admission_ref'])
    originals={r['definition_id']:r for r in read_reference(gate['policy_manifest_ref'])['records']}
    parent_bundle=read_reference(file_ref(args.parent_extension))
    parent_records={r['definition_id']:r for r in parent_bundle['records']}
    source_refs=[file_ref(args.extension),file_ref(args.admission),file_ref(args.parent_extension)]
    modules=[i03]
    if args.mode=='event':
        from scripts.research.trend_following import trend_iter09_constituent_event_absorption_state_transition as engine
        modules.append(engine)
        parity=read_reference(file_ref(args.features))
        assert parity['status']=='passed_original_feature_overlap' and parity['original_benchmarks_frozen']
        assert file_ref(parity['rebuilt_ref']['path'])==parity['rebuilt_ref']
        feature_panel=pd.read_parquet(parity['rebuilt_ref']['path'])
        assert file_ref(parity['original_ref']['path'])==parity['original_ref']
        archived=pd.read_csv(parity['original_ref']['path'],parse_dates=['formation_date'],float_precision='round_trip')
        # Original cached feature doubles are recoverable from their CSV. Near
        # strict quantile equality, replacing them with a numerically close SQL
        # rebuild can change a boolean signal. Preserve the actual old input
        # prefix and append only unseen formation rows from the reconciled tail.
        tail=feature_panel[feature_panel.formation_date>archived.formation_date.max()].copy()
        feature_panel=pd.concat([archived,tail],ignore_index=True).sort_values(['ts_code','formation_date'])
        assert not feature_panel.duplicated(['ts_code','formation_date']).any()
        feature_panel.to_parquet(out/'consumed-feature-panel.parquet',index=False)
        formations=i03.formation_dates(inputs['calendar'])
        parent=target_frame(parent_records['CleanRoomBaseV1-comparable-score-replay']['targets_ref'])
        assert parent.index.equals(formations)
        signals,feature_panel=engine.build_candidate_signals(feature_panel,formations,inputs['symbols'])
        available=inputs['open_prices'].shift(-1).notna().reindex(index=formations,columns=inputs['symbols']).fillna(False)
        signals={key:(positive&available,negative&available) for key,(positive,negative) in signals.items()}
        targets,factors,diagnostics=engine.build_event_candidate_weights(parent,signals,feature_panel)
        targets={key:value.where(available,0.) for key,value in targets.items()}
        targets['I09-A01-frozen-reference']=targets['I09-A01'].copy()
        factors.to_parquet(out/'candidate-factors.parquet')
        diagnostics.to_parquet(out/'candidate-intervention-audit.parquet',index=False)
        source_refs.extend([file_ref(args.features),parity['original_ref'],file_ref(out/'consumed-feature-panel.parquet')])
        prefix='I09-'
    else:
        parent=target_frame(parent_records['I09-A01-frozen-reference']['targets_ref'])
        archived_parent=target_frame(originals['I09-A01-frozen-reference']['targets_ref'])
        if args.archived_parent_csv:
            assert args.mode=='covariance'
            original_source=read_reference(file_ref(args.archived_parent_csv))
            assert file_ref(original_source['path'])['sha256']==original_source['sha256']
            original_rows=pd.read_csv(original_source['path'],encoding='utf-8-sig',
                usecols=['item_id','formation_date','ts_code','target_weight'])
            original_rows=original_rows[original_rows.item_id.eq('I09-A01-frozen-reference')].copy()
            original_rows['formation_date']=pd.to_datetime(original_rows.formation_date)
            archived_parent=original_rows.pivot(index='formation_date',columns='ts_code',values='target_weight').fillna(0.).sort_index()
            source_refs.extend([file_ref(args.archived_parent_csv),original_source])
        assert archived_parent.index.difference(parent.index).empty
        parent.loc[archived_parent.index,archived_parent.columns]=archived_parent
        source_refs.append(originals['I09-A01-frozen-reference']['targets_ref'])
        parent.rename_axis('formation_date').reset_index().to_parquet(out/'consumed-parent-targets.parquet',index=False)
        if args.mode=='path':
            from scripts.research.trend_following import trend_iter20_path_dependence_features as engine
            modules.extend([engine,engine._contract()])
            scores=engine.build_candidate_score_panel(inputs,parent.index)
            scores.to_parquet(out/'candidate-score-panel.parquet',index=False)
            targets,diagnostics=engine.build_candidate_weights(scores,parent,inputs)
            diagnostics.to_parquet(out/'allocation-audit.parquet',index=False)
            prefix='I20-'
        else:
            from scripts.research.trend_following import trend_iter27_regularized_covariance_live_carrier_full_capital_replacement as engine
            modules.extend([engine,engine.features])
            if args.precision_audit:
                precision=read_reference(file_ref(args.precision_audit))
                matched=next(r for r in precision['results'] if r['mode']=='round_trip_csv')
                assert matched['original_matrix_matches']==matched['matrices']
                assert matched['price_panel_hash']==matched['original_price_panel_hash']
                assert file_ref(matched['inputs_ref']['path'])==matched['inputs_ref']
                exact=pd.read_pickle(matched['inputs_ref']['path'])
                assert exact['symbols']==inputs['symbols']
                for symbol,old in exact['data_dict'].items():
                    extended=inputs['data_dict'][symbol]
                    bridge=old.index[-1]
                    ratio=float(old.loc[bridge,'adj_close'])/float(extended.loc[bridge,'adj_close'])
                    tail=extended[extended.index>bridge].copy()
                    for column in ['open','high','low','close','adj_close']:tail[column]*=ratio
                    inputs['data_dict'][symbol]=pd.concat([old,tail]).sort_index()
                    assert not inputs['data_dict'][symbol].index.duplicated().any()
                pd.to_pickle(inputs['data_dict'],out/'consumed-exact-price-frames.pkl')
                source_refs.extend([file_ref(args.precision_audit),matched['inputs_ref'],file_ref(out/'consumed-exact-price-frames.pkl')])
            output=engine.build_candidate_and_control_weights(parent,inputs)
            targets=output[0]
            for number,frame in enumerate(output[1:],start=1):
                frame.to_parquet(out/f'diagnostic-{number}.parquet',index=False)
            prefix='I27-'
    records=[]
    for name,frame in targets.items():
        if name not in originals or not name.startswith(prefix):continue
        assert np.isfinite(frame.to_numpy()).all() and frame.ge(-1e-12).all().all() and frame.sum(axis=1).le(1.+1e-9).all()
        previous=target_frame(originals[name]['targets_ref'])
        missing=previous.index.difference(frame.index)
        assert missing.empty
        aligned=frame.reindex(index=previous.index,columns=previous.columns)
        difference=np.abs(aligned.to_numpy()-previous.to_numpy())
        maximum=float(difference.max());passed=maximum<=1e-10
        path=out/(name+'.parquet');frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
        records.append(dict(definition_id=name,targets_ref=file_ref(path),original_targets_ref=originals[name]['targets_ref'],
            status='prepared_not_admitted' if passed else 'original_target_overlap_differs',historical_max_difference=maximum,
            historical_cells_above_1e_10=int((difference>1e-10).sum()),original_formations=len(previous),extended_formations=len(frame),
            added_formations=frame.index.difference(previous.index).strftime('%Y-%m-%d').tolist()))
        print(f'{name}: historical target maximum difference {maximum:.3g}',flush=True)
    assert records
    body=dict(schema='original_event_price_target_extension.v1',mode=args.mode,records=records,
        source_refs=source_refs,code_refs=[file_ref(__file__),*[file_ref(m.__file__) for m in modules]],
        candidate_returns_computed=0,source_admitted=False,network_calls=0,seconds=time.perf_counter()-started,
        boundary='Exact original formulas and original benchmark choices. Current source revisions, original next-open availability masks, historical selection and calibration exposure retain their limitations. Only recent cohorts may consume the extension after explicit admission; original historical targets remain unchanged.')
    (out/'extension.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(mode=args.mode,records=len(records),parity_passed=sum(r['status']=='prepared_not_admitted' for r in records),seconds=body['seconds'])),flush=True)


if __name__=='__main__':main()
