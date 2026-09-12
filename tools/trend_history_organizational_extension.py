"""Extend I36 from captured raw sources through its unchanged native formulas."""
from pathlib import Path
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame
from trend_history_constituent_raw_prefix import compare

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter();folder=PREP/'extended-organizational-targets-v1'
    require(not folder.exists(),'I36 extension already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name);loaded=[]
    try:
        from scripts.research.trend_following import trend_iter36_organizational_capital_features as native
        from scripts.research.trend_following import trend_iter35_cyq_migration_features as context_native
        monthly_ref=ref(PREP/'monthly-index-context-v1/preparation.json')
        monthly=read_json(verify_ref(monthly_ref,ROOT))
        require(len(monthly['monthly_query_coverage'])==30 and not monthly['new_constituents'],'Monthly source coverage changed')
        context=pd.read_pickle(verify_ref(monthly['context_ref'],ROOT))
        coverage=pd.read_parquet(verify_ref(monthly['mapping_coverage_ref'],ROOT))
        context,coverage=context_native._restrict_constituent_context(context,coverage,native._contract().INDEX_CODES)
        context,coverage=context_native._neutralize_pure_structural_non_a_etfs(context,coverage)
        context_path=folder/'context.pkl';pd.to_pickle(context,context_path)
        coverage.to_parquet(folder/'mapping-coverage.parquet',index=False)
        formations=pd.DatetimeIndex(context['formations'])
        calendar_ref=ref(PREP/'constituent-source-snapshot-v1/001-calendar.parquet')
        calendar=pd.DatetimeIndex(pd.to_datetime(pd.read_parquet(verify_ref(calendar_ref,ROOT)).trade_date.astype(str),format='%Y%m%d'))
        calendar=calendar[calendar>='2018-01-01']
        positions=calendar.get_indexer(formations);require((positions>0).all(),'Strict previous source session unavailable')
        source_dates=calendar[positions-1];formation_to_source=dict(zip(formations,source_dates))
        codes=set(context['constituents'])
        snapshot_ref=ref(PREP/'constituent-source-snapshot-v1/snapshot.json')
        snapshot=read_json(verify_ref(snapshot_ref,ROOT))
        scopes_ref=ref(PREP/'constituent-scopes-v1/preparation.json')
        scopes=read_json(verify_ref(scopes_ref,ROOT))
        overlay_ref=ref(PREP/'constituent-capture-overlay-v2/preparation.json')
        overlays=read_json(verify_ref(overlay_ref,ROOT))
        def load(label,columns=None,dates=None):
            if label in ['managers','rewards']:
                row=overlays['records'][label]
                require(row['status']=='original_ingestion_projection_prepared_not_formula_admission','Organization overlay failed')
                references=[row['output_ref']]
            else:
                references=[r['source_ref'] for r in snapshot['records']+scopes['supplement_records'] if r['label']==label]
            frames=[]
            for reference in references:
                frame=pd.read_parquet(verify_ref(reference,ROOT),columns=columns)
                frame=frame[frame.ts_code.isin(codes)].copy()
                if dates is not None:
                    observed=pd.to_datetime(frame.trade_date.astype(str),format='%Y%m%d')
                    frame=frame[observed.isin(dates)]
                frames.append(frame);loaded.append(dict(label=label,reference=reference,consumed_rows=len(frame)))
            require(frames,'Source missing: '+label)
            result=pd.concat(frames,ignore_index=True)
            if 'trade_date' in result:
                result=result.sort_values(['ts_code','trade_date'],kind='stable')
                require(not result.duplicated(['ts_code','trade_date']).any(),'Duplicate scoped source key')
            print(dict(label=label,consumed_rows=len(result)),flush=True)
            return result
        managers,manager_audit=native.build_manager_snapshots(load('managers'),formations,calendar)
        managers.to_pickle(folder/'manager-snapshots.pkl');write_json(folder/'manager-audit.json',manager_audit)
        rewards,reward_audit=native.build_reward_snapshots(load('rewards'),formations,calendar)
        rewards.to_pickle(folder/'reward-snapshots.pkl');write_json(folder/'reward-audit.json',reward_audit)
        stock=native.build_stock_feature_panel(managers,rewards,load('daily_basic',dates=source_dates),
            load('market',['ts_code','trade_date','ret_20','ret_60','volatility_20'],source_dates),load('industry'),formation_to_source)
        stock.to_pickle(folder/'stock-features.pkl')
        raw,feature_coverage=native.aggregate_etf_scores(stock,context,formations)
        raw.to_parquet(folder/'rebuilt-etf-features.parquet',index=False)
        feature_coverage.to_parquet(folder/'feature-coverage.parquet',index=False)
        scores=native.build_candidate_score_panel(raw,calendar,formations)
        scores.to_parquet(folder/'raw-candidate-scores.parquet',index=False)
        original_source_ref=ref(PREP/'constituent-original-sources-v1/sources.json')
        original_sources=read_json(verify_ref(original_source_ref,ROOT))
        from trend_history_constituent_score_prefix import RAW
        old_raw_ref=original_sources['families']['I36']['records'][RAW['I36']]['copied_ref']
        old_raw=pd.read_csv(verify_ref(old_raw_ref,ROOT),parse_dates=['formation_date'])
        old_folder=PREP/'constituent-formula-prefix-v2/I36'
        old_scores_ref=ref(old_folder/'original-candidate-scores.csv')
        old_scores=pd.read_csv(verify_ref(old_scores_ref,ROOT),parse_dates=['formation_date'])
        feature_comparison=compare(old_raw,raw[raw.formation_date.isin(old_raw.formation_date)])
        score_comparison=compare(old_scores,scores[scores.formation_date.isin(old_scores.formation_date)])
        write_json(folder/'source-prefix-check.json',dict(feature_comparison=feature_comparison,score_comparison=score_comparison))
        require(feature_comparison['passed'] and score_comparison['passed'],'Recent raw source/grid changes original I36 features or scores')
        indexed=scores.set_index(['formation_date','etf_code']);original=old_scores.set_index(['formation_date','etf_code'])
        for column in original:indexed.loc[original.index,column]=original[column]
        scores=indexed.reset_index();scores.to_parquet(folder/'consumed-candidate-scores.parquet',index=False)
        input_ref=ref(OUT/'input-preparation/extended-inputs-v2/extension.json')
        inputs=read_json(verify_ref(input_ref,ROOT));data=pd.read_pickle(verify_ref(inputs['new_input_ref'],ROOT))
        parent_ref=ref(PREP/'extended-learning-targets-v2/consumed-parent-targets.parquet')
        parent=target_frame(parent_ref);old_parent=target_frame(ref(old_folder/'original-parent.parquet'))
        require(parent.index.equals(formations),'Native official formations and extended parent differ')
        parent.loc[old_parent.index,old_parent.columns]=old_parent
        parent.rename_axis('formation_date').reset_index().to_parquet(folder/'consumed-parent.parquet',index=False)
        weights,allocation=native.build_candidate_weights(scores,parent,data)
        allocation.to_parquet(folder/'allocation.parquet',index=False)
        prefix_ref=ref(old_folder/'prefix.json');prefix=read_json(verify_ref(prefix_ref,ROOT))
        originals={r['definition_id']:r for r in prefix['targets']};records=[];controls=[]
        for item,frame in weights.items():
            prior=target_frame(originals[item]['targets_ref'])
            delta=np.abs(frame.reindex(index=prior.index,columns=prior.columns).to_numpy()-prior.to_numpy())
            require(np.isfinite(delta).all() and delta.max()<=1e-10,'Original I36 target prefix differs: '+item)
            path=folder/(item+'.parquet');frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
            row=dict(definition_id=item,targets_ref=ref(path),original_targets_ref=originals[item]['targets_ref'],
                historical_max_difference=float(delta.max()),status='prepared_not_admitted')
            (records if item in prefix['candidate_differences'] else controls).append(row)
        require(len(records)==15 and len(controls)==75,'I36 policies differ')
        write_json(folder/'extension.json',dict(status='original_organizational_formula_extension_prepared_not_admitted',
            records=records,controls=controls,source_prefix_check_ref=ref(folder/'source-prefix-check.json'),
            source_refs=[monthly_ref,calendar_ref,snapshot_ref,scopes_ref,overlay_ref,original_source_ref,old_raw_ref,old_scores_ref,input_ref,parent_ref,prefix_ref],
            consumed_sources=loaded,context_ref=ref(context_path),code_refs=[ref(folder/Path(__file__).name),ref(native.__file__),ref(context_native.__file__),ref(native._contract().__file__)],
            candidate_returns_computed=0,provider_calls=0,mysql_queries=0,seconds=time.perf_counter()-started,
            boundary='Original manager/reward snapshots, previous-session market/basic observations, domestic/structural mapping rules, stock/ETF features, scores and all90 policy formulas retained. Full original source-feature-score-target prefixes pass. Old observed formation scores retain their verified original doubles. Recent account/source and first-release qualifications remain separate;15 original cohorts keep original frozen account calendars.'))
        print(dict(candidates=len(records),controls=len(controls),full_original_prefix_passed=True),flush=True)
    except BaseException as exc:
        write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),consumed_sources=loaded,
            candidate_returns_computed=0,provider_calls=0,mysql_queries=0,seconds=time.perf_counter()-started))
        raise


if __name__=='__main__':main()
