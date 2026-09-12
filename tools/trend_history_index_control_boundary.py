"""Verify original and extended I22 annual event-date placebo identities."""
from pathlib import Path
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame
from trend_history_macro_control_boundary import difference

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter();folder=PREP/'index-control-boundary-v1'
    require(not folder.exists(),'Index boundary already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name)
    try:
        from scripts.research.trend_following import trend_iter22_index_reconstitution_features as native
        prepared=PREP/'extended-index-targets-v2';old_folder=PREP/'mapped-feature-formula-prefix-v5/I22'
        extension_ref=ref(prepared/'extension.json');extension=read_json(verify_ref(extension_ref,ROOT))
        input_ref=ref(OUT/'input-preparation/extended-inputs-v2/extension.json')
        inputs=read_json(verify_ref(input_ref,ROOT))
        old_inputs=pd.read_pickle(verify_ref(inputs['old_input_ref'],ROOT))
        new_inputs=pd.read_pickle(verify_ref(inputs['new_input_ref'],ROOT))
        sources_ref=ref(PREP/'index-reconstitution-original-sources-v1/sources.json')
        old_event_ref=read_json(verify_ref(sources_ref,ROOT))['records']['index_event_score_panel']['copied_ref']
        old_events=pd.read_csv(verify_ref(old_event_ref,ROOT),parse_dates=['event_date'])
        new_event_ref=ref(prepared/'consumed-event-scores.parquet')
        new_events=pd.read_parquet(verify_ref(new_event_ref,ROOT))
        shifts=[]
        for name,events,calendar in [('original',old_events,old_inputs['calendar']),('extended',new_events,new_inputs['calendar'])]:
            calendar=pd.DatetimeIndex(calendar).sort_values().unique()
            shifted=native._shift_event_dates_within_year(events,calendar)
            expected={}
            for year in calendar.year.unique():
                dates=calendar[calendar.year==year]
                for i,day in enumerate(dates):expected[day]=dates[(i+native.DATE_SHIFT_SESSIONS)%len(dates)]
            direct=events.copy();direct.event_date=direct.event_date.map(expected);direct=direct.dropna(subset=['event_date'])
            pd.testing.assert_frame_equal(shifted,direct,check_exact=True)
            path=folder/(name+'-shifted-events.parquet');shifted.to_parquet(path,index=False)
            shifts.append(dict(scope=name,events=len(shifted),ref=ref(path)))
        mapping_ref=ref(old_folder/'original-mapping.csv');mapping=pd.read_csv(verify_ref(mapping_ref,ROOT))
        old_parent=target_frame(ref(old_folder/'original-parent.parquet'))
        new_parent=target_frame(ref(prepared/'consumed-parent.parquet'))
        before=native.build_candidate_score_panel(mapping,old_events,old_parent.index,old_inputs['calendar']).set_index(['formation_date','etf_code']).sort_index()
        after=native.build_candidate_score_panel(mapping,new_events,new_parent.index,new_inputs['calendar']).set_index(['formation_date','etf_code']).sort_index()
        old_score_ref=ref(old_folder/'original-candidate-scores.csv')
        old_scores=pd.read_csv(verify_ref(old_score_ref,ROOT),parse_dates=['formation_date']).set_index(['formation_date','etf_code']).sort_index()
        new_score_ref=ref(prepared/'consumed-candidate-scores.parquet')
        new_scores=pd.read_parquet(verify_ref(new_score_ref,ROOT)).set_index(['formation_date','etf_code']).sort_index()
        records=[]
        for control in [r for r in extension['controls'] if r['definition_id'].startswith('DATECTRL-')]:
            key=control['definition_id'];a=difference(before[key],old_scores[key]);b=difference(after[key],new_scores[key])
            require(max(a,b)<=1e-10,'Original or extended index date-control differs')
            records.append(dict(definition_id=key,original_score_difference=a,extended_score_difference=b,
                original_targets_ref=control['original_targets_ref'],extended_targets_ref=control['targets_ref'],
                target_prefix_difference=control['historical_max_difference']))
        require(len(records)==15,'Index placebo inventory changed')
        write_json(folder/'boundary.json',dict(status='original_and_extended_annual_control_identities_verified_not_account_admission',
            records=records,shift_checks=shifts,extension_ref=extension_ref,
            source_refs=[input_ref,sources_ref,old_event_ref,new_event_ref,mapping_ref,old_score_ref,new_score_ref],
            code_refs=[ref(folder/Path(__file__).name),ref(native.__file__)],seconds=time.perf_counter()-started,
            provider_calls=0,mysql_queries=0,candidate_returns_computed=0,
            boundary='The original within-year23-session circular event-date permutation changes when the observed annual calendar expands. Original controls retain original calendars for15 historical cohorts; recent controls use the original formula on separately registered expanded calendars. These retrospective placebos are not deployable timing or independent future evidence.'))
        print(dict(date_controls=15,original_and_extended_formula_verified=True),flush=True)
    except BaseException as exc:
        write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),seconds=time.perf_counter()-started,candidate_returns_computed=0))
        raise


if __name__=='__main__':main()
