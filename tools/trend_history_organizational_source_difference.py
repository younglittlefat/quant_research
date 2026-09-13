"""Separate added organization observations from expanded ranking-universe effects."""
from pathlib import Path
import shutil
import time

import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_constituent_raw_prefix import compare
from trend_history_inventory import ref

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'artifacts/trend-history-capital-v1/input-preparation-final'


def main():
    started=time.perf_counter();out=PREP/'organizational-source-difference-v1'
    require(not out.exists(),'Organization difference already exists');out.mkdir()
    shutil.copyfile(__file__,out/Path(__file__).name)
    from scripts.research.trend_following import trend_iter36_organizational_capital_features as native
    before=PREP/'constituent-raw-prefix-v1/I36';after=PREP/'extended-organizational-targets-v1'
    prefix_ref=ref(before/'prefix.json');prefix=read_json(verify_ref(prefix_ref,ROOT))
    require(prefix['status']=='passed_original_raw_to_score_prefix','Original scope reconstruction did not pass')
    scopes_ref=ref(PREP/'constituent-scopes-v1/preparation.json');scopes=read_json(verify_ref(scopes_ref,ROOT))
    scope=scopes['records']['I36-original'];codes=set(scope['required_codes'])
    forms=pd.DatetimeIndex(scope['official_formations']);calendar=pd.DatetimeIndex(scope['source_calendar'])
    context=pd.read_pickle(verify_ref(scope['context_ref'],ROOT));positions=calendar.get_indexer(forms)
    require((positions>0).all(),'Original source calendar changed');days=calendar[positions-1]
    snapshots={};checks=[];keys=['formation_date','ts_code']
    for name in ['manager-snapshots','reward-snapshots']:
        old_ref=ref(before/(name+'.pkl'));new_ref=ref(after/(name+'.pkl'))
        old=pd.read_pickle(verify_ref(old_ref,ROOT)).set_index(keys)
        full=pd.read_pickle(verify_ref(new_ref,ROOT));new=full.set_index(keys)
        pd.testing.assert_frame_equal(new.reindex(old.index),old,check_exact=True)
        scoped=full[full.ts_code.isin(codes)&full.formation_date.isin(forms)].copy()
        added=scoped.set_index(keys).loc[lambda f:~f.index.isin(old.index)].reset_index()
        path=out/(name+'-additional-original-scope-records.parquet');added.to_parquet(path,index=False)
        snapshots[name]=scoped
        checks.append(dict(name=name,old_ref=old_ref,new_ref=new_ref,original_intersection_exact=True,
            additional_original_scope_rows=len(added),additional_original_scope_ref=ref(path),
            expanded_universe_codes=sorted(set(full.ts_code)-codes)))
    snapshot_ref=ref(PREP/'constituent-source-snapshot-v1/snapshot.json');snapshot=read_json(verify_ref(snapshot_ref,ROOT))
    def load(label,columns=None,source_days=None):
        frames=[]
        for row in snapshot['records']+scopes['supplement_records']:
            if row['label']!=label:continue
            frame=pd.read_parquet(verify_ref(row['source_ref'],ROOT),columns=columns)
            frame=frame[frame.ts_code.isin(codes)]
            if source_days is not None:
                observed=pd.to_datetime(frame.trade_date.astype(str),format='%Y%m%d');frame=frame[observed.isin(source_days)]
            frames.append(frame)
        return pd.concat(frames,ignore_index=True)
    stock=native.build_stock_feature_panel(snapshots['manager-snapshots'],snapshots['reward-snapshots'],
        load('daily_basic',source_days=days),load('market',['ts_code','trade_date','ret_20','ret_60','volatility_20'],days),
        load('industry'),dict(zip(forms,days)))
    stock.to_pickle(out/'new-observations-original-universe-stock-features.pkl')
    raw,_=native.aggregate_etf_scores(stock,context,forms)
    scores=native.build_candidate_score_panel(raw,calendar,forms)
    raw.to_parquet(out/'new-observations-original-universe-etf-features.parquet',index=False)
    scores.to_parquet(out/'new-observations-original-universe-scores.parquet',index=False)
    old_raw=pd.read_parquet(before/'rebuilt-etf-features.parquet');old_scores=pd.read_parquet(before/'rebuilt-candidate-scores.parquet')
    new_raw=pd.read_parquet(after/'rebuilt-etf-features.parquet');new_scores=pd.read_parquet(after/'raw-candidate-scores.parquet')
    changes=dict(added_observations_original_universe_features=compare(old_raw,raw),
        added_observations_original_universe_scores=compare(old_scores,scores),
        subsequent_expanded_universe_features=compare(raw,new_raw[new_raw.formation_date.isin(forms)]),
        subsequent_expanded_universe_scores=compare(scores,new_scores[new_scores.formation_date.isin(forms)]))
    write_json(out/'difference.json',dict(status='source_and_universe_effects_measured_not_admitted',snapshot_checks=checks,changes=changes,
        source_refs=[prefix_ref,scopes_ref,snapshot_ref,ref(after/'failure.json'),ref(after/'source-prefix-check.json')],
        code_refs=[ref(out/Path(__file__).name),ref(native.__file__)],seconds=time.perf_counter()-started,
        source_queries=0,provider_calls=0,candidate_returns_computed=0,
        boundary='Existing organization snapshot keys are exactly unchanged. Additional real snapshot keys and the expanded constituent-union ranking population are separated by an unchanged native recomputation on the original universe/calendar. Full extension prefix failure is retained; no fitting, threshold change, old result overwrite or recent account admission.'))
    print(dict(snapshot_additions={r['name']:r['additional_original_scope_rows'] for r in checks},
        original_universe_new_source_scores_match=changes['added_observations_original_universe_scores']['passed']),flush=True)


if __name__=='__main__':main()
