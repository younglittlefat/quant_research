"""Prepare the extended I35 source union and unchanged feature/target formulas."""
from hashlib import sha256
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
from trend_history_constituent_score_prefix import RAW

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter();folder=PREP/'extended-cyq-targets-v3';loaded=[]
    require(not folder.exists(),'CYQ extension already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name)
    try:
        from scripts.research.trend_following import trend_iter35_cyq_migration_features as native
        monthly_ref=ref(PREP/'monthly-index-context-v1/preparation.json');monthly=read_json(verify_ref(monthly_ref,ROOT))
        require(len(monthly['monthly_query_coverage'])==30 and not monthly['new_constituents'],'Monthly scope changed')
        context=pd.read_pickle(verify_ref(monthly['context_ref'],ROOT));coverage=pd.read_parquet(verify_ref(monthly['mapping_coverage_ref'],ROOT))
        official=pd.DatetimeIndex(context['formations'])
        context,coverage=native._restrict_constituent_context(context,coverage,native._contract().INDEX_CODES)
        calendar_ref=ref(PREP/'constituent-source-snapshot-v1/001-calendar.parquet')
        calendar=pd.DatetimeIndex(pd.to_datetime(pd.read_parquet(verify_ref(calendar_ref,ROOT)).trade_date.astype(str),format='%Y%m%d'))
        calendar=calendar[calendar>=native.SOURCE_START]
        context=native._extend_constituent_context(context,native._previous_formation_grid(official,calendar))
        context,coverage=native._neutralize_pure_structural_non_a_etfs(context,coverage)
        context_path=folder/'context.pkl';pd.to_pickle(context,context_path);coverage.to_parquet(folder/'mapping-coverage.parquet',index=False)
        required=sorted(c for c in context['constituents'] if pd.Series([c]).str.fullmatch(r'\d{6}\.(SH|SZ|BJ)').iloc[0])
        scopes_ref=ref(PREP/'constituent-scopes-v1/preparation.json');scopes=read_json(verify_ref(scopes_ref,ROOT))
        old_universe_ref=scopes['universe_refs']['I35']['copied_ref']
        old_universe=set(pd.read_parquet(verify_ref(old_universe_ref,ROOT)).ts_code.astype(str))
        universe=sorted(old_universe|set(required));added=sorted(set(required)-old_universe)
        pd.DataFrame(dict(ts_code=universe)).to_parquet(folder/'proposed-extended-universe.parquet',index=False)
        overlay_ref=ref(PREP/'constituent-capture-overlay-v2/preparation.json');overlay=read_json(verify_ref(overlay_ref,ROOT))['records']['cyq']
        require(overlay['status']=='original_ingestion_projection_prepared_not_formula_admission','CYQ source overlay failed')
        cyq_ref=overlay['output_ref'];cyq=pd.read_parquet(verify_ref(cyq_ref,ROOT))
        cyq=cyq[cyq.ts_code.isin(required)].copy()
        cyq=cyq[pd.to_datetime(cyq.trade_date.astype(str)).between(native.SOURCE_START,calendar[-1])]
        loaded.append(dict(label='cyq',reference=cyq_ref,consumed_rows=len(cyq)))
        snapshot_ref=ref(PREP/'constituent-source-snapshot-v1/snapshot.json');snapshot=read_json(verify_ref(snapshot_ref,ROOT))
        frames=[]
        for row in snapshot['records']+scopes['supplement_records']:
            if row['label']!='market':continue
            frame=pd.read_parquet(verify_ref(row['source_ref'],ROOT),columns=['ts_code','trade_date','adjusted_close','turnover_ma20'])
            frame=frame[frame.ts_code.isin(required)].copy()
            dates=pd.to_datetime(frame.trade_date.astype(str),format='%Y%m%d')
            frame=frame[dates.between(native.SOURCE_START,calendar[-1])]
            frames.append(frame);loaded.append(dict(label='market',reference=row['source_ref'],consumed_rows=len(frame)))
        market=pd.concat(frames,ignore_index=True).sort_values(['ts_code','trade_date'],kind='stable')
        require(not market.duplicated(['ts_code','trade_date']).any() and not cyq.duplicated(['ts_code','trade_date']).any(),'Duplicate CYQ source keys')
        source_coverage=[]
        cyq_counts=cyq.groupby('ts_code',sort=False).size()
        market_counts=market.groupby('ts_code',sort=False).size()
        for code in required:
            source_coverage.append(dict(symbol=code,new_to_frozen_universe=code in added,
                cyq_rows=int(cyq_counts.get(code,0)),market_rows=int(market_counts.get(code,0))))
        write_json(folder/'source-union-proposal.json',dict(status='expanded_source_union_prepared_not_admitted',
            old_universe_ref=old_universe_ref,proposed_universe_ref=ref(folder/'proposed-extended-universe.parquet'),
            proposed_code_sha256=sha256(('\n'.join(universe)+'\n').encode('ascii')).hexdigest(),added_codes=added,source_coverage=source_coverage,
            boundary='Newly required constituents are explicitly added to a separate source-union proposal; the original3049-code contract remains unchanged. Full original feature/score/target prefixes must still reproduce. Row presence is not complete source or publication-time admission.'))
        # The original loader/gate requires nonempty aggregate sources and a
        # complete frozen code union, not observations for every old symbol.
        # Preserve its existing missing-data states instead of inventing a
        # stricter per-symbol gate or replacing missing data with zero values.
        empty=[r for r in source_coverage if not r['cyq_rows'] or not r['market_rows']]
        old_required=set(scopes['records']['I35-original']['required_codes'])
        require(len(cyq)>0 and len(market)>0 and all(r['symbol'] in old_required and not r['new_to_frozen_universe'] for r in empty),
            'Newly required source code has no observations')
        original_prefix_ref=ref(PREP/'constituent-raw-prefix-v1/I35/prefix.json')
        require(read_json(verify_ref(original_prefix_ref,ROOT))['status']=='passed_original_raw_to_score_prefix',
            'Original missing-source states were not reproduced')
        first_ref=ref(PREP/'extended-cyq-targets-v1/source-union-proposal.json')
        second_ref=ref(PREP/'extended-cyq-targets-v2/source-union-proposal.json')
        require(read_json(verify_ref(first_ref,ROOT))['source_coverage']==source_coverage==read_json(verify_ref(second_ref,ROOT))['source_coverage'],
            'Optimized source coverage counts differ')
        write_json(folder/'source-missingness-boundary.json',dict(original_raw_prefix_ref=original_prefix_ref,
            existing_empty_source_states=empty,newly_required_empty_source_states=[],
            prior_preparation_refs=[first_ref,second_ref],coverage_counts_exactly_reproduced=True,
            original_gate='native.build_source_gate requires aggregate cyq_row_count>0 and market_row_count>0; the original loader requires the frozen universe to cover required codes. All69 empty states are in the already-reproduced original scope. Native missingness and coverage fallbacks are retained without synthetic observations.'))
        print(dict(cyq_rows=len(cyq),market_rows=len(market),new_union_codes=len(added)),flush=True)
        daily=native._prepare_daily_features(cyq,market)
        stock=native.build_stock_feature_panel(daily,context['formations'],universe);stock.to_pickle(folder/'stock-features.pkl')
        raw,feature_coverage=native.aggregate_etf_raw_scores(stock,context,official)
        raw.to_parquet(folder/'rebuilt-etf-features.parquet',index=False);feature_coverage.to_parquet(folder/'feature-coverage.parquet',index=False)
        scores=native.build_candidate_score_panel(raw,calendar,official);scores.to_parquet(folder/'raw-candidate-scores.parquet',index=False)
        sources_ref=ref(PREP/'constituent-original-sources-v1/sources.json')
        old_raw_ref=read_json(verify_ref(sources_ref,ROOT))['families']['I35']['records'][RAW['I35']]['copied_ref']
        old_raw=pd.read_csv(verify_ref(old_raw_ref,ROOT),parse_dates=['formation_date'])
        old_folder=PREP/'constituent-formula-prefix-v2/I35';old_scores_ref=ref(old_folder/'original-candidate-scores.csv')
        old_scores=pd.read_csv(verify_ref(old_scores_ref,ROOT),parse_dates=['formation_date'])
        feature_check=compare(old_raw,raw[raw.formation_date.isin(old_raw.formation_date)])
        score_check=compare(old_scores,scores[scores.formation_date.isin(old_scores.formation_date)])
        write_json(folder/'source-prefix-check.json',dict(feature_comparison=feature_check,score_comparison=score_check))
        require(feature_check['passed'] and score_check['passed'],'Extended CYQ source changes original feature/score prefix')
        indexed=scores.set_index(['formation_date','etf_code']);original=old_scores.set_index(['formation_date','etf_code'])
        for column in original:indexed.loc[original.index,column]=original[column]
        scores=indexed.reset_index();scores.to_parquet(folder/'consumed-candidate-scores.parquet',index=False)
        inputs_ref=ref(OUT/'input-preparation/extended-inputs-v2/extension.json');inputs=read_json(verify_ref(inputs_ref,ROOT))
        data=pd.read_pickle(verify_ref(inputs['new_input_ref'],ROOT))
        parent_ref=ref(PREP/'extended-learning-targets-v2/consumed-parent-targets.parquet');parent=target_frame(parent_ref)
        old_parent=target_frame(ref(old_folder/'original-parent.parquet'));parent.loc[old_parent.index,old_parent.columns]=old_parent
        require(parent.index.equals(official),'CYQ official parent grid differs')
        parent.rename_axis('formation_date').reset_index().to_parquet(folder/'consumed-parent.parquet',index=False)
        weights,allocation=native.build_candidate_weights(scores,parent,data);allocation.to_parquet(folder/'allocation.parquet',index=False)
        prefix_ref=ref(old_folder/'prefix.json');prefix=read_json(verify_ref(prefix_ref,ROOT))
        old_targets={r['definition_id']:r for r in prefix['targets']};records=[];controls=[]
        for item,frame in weights.items():
            old=target_frame(old_targets[item]['targets_ref']);delta=np.abs(frame.reindex(index=old.index,columns=old.columns).to_numpy()-old.to_numpy())
            require(np.isfinite(delta).all() and delta.max()<=1e-10,'Original CYQ target differs: '+item)
            path=folder/(item+'.parquet');frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
            row=dict(definition_id=item,targets_ref=ref(path),original_targets_ref=old_targets[item]['targets_ref'],historical_max_difference=float(delta.max()),status='prepared_not_admitted')
            (records if item in prefix['candidate_differences'] else controls).append(row)
        require(len(records)==15 and len(controls)==75,'CYQ policy inventory differs')
        write_json(folder/'extension.json',dict(status='original_cyq_formula_extension_prepared_not_admitted',records=records,controls=controls,
            source_prefix_check_ref=ref(folder/'source-prefix-check.json'),source_union_proposal_ref=ref(folder/'source-union-proposal.json'),
            source_refs=[monthly_ref,calendar_ref,scopes_ref,overlay_ref,snapshot_ref,sources_ref,old_raw_ref,old_scores_ref,inputs_ref,parent_ref,prefix_ref],
            consumed_sources=loaded,code_refs=[ref(folder/Path(__file__).name),ref(native.__file__),ref(native._contract().__file__)],
            seconds=time.perf_counter()-started,candidate_returns_computed=0,provider_calls=0,mysql_queries=0,
            boundary='The original native daily/stock/ETF/score and90 policy formulas are unchanged. The separately proposed expanded source union does not overwrite the original contract. Original prefixes pass before retaining their verified score doubles. Recent source/account admission, full daily calendar parity and first-release timing remain separate.'))
        print(dict(candidates=len(records),controls=len(controls),new_union_codes=len(added),full_original_prefix_passed=True),flush=True)
    except BaseException as exc:
        write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),seconds=time.perf_counter()-started,consumed_sources=loaded,
            candidate_returns_computed=0,mysql_queries=0,provider_calls=0));raise


if __name__=='__main__':main()
