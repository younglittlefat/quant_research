"""Refresh I06 margin formulas using completed monthly weights and frozen queries."""
from pathlib import Path
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.storage import read_json, write_json
from quant_research.continuity.contracts import require, verify_ref
from trend_history_inventory import ref
from trend_history_extended_event_targets import target_frame

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'artifacts/trend-history-capital-v1'
PREP=OUT/'input-preparation-final'


def main():
    started=time.perf_counter();folder=PREP/'extended-margin-targets-v3'
    require(not folder.exists(),'Monthly margin refresh already exists');folder.mkdir()
    shutil.copyfile(__file__,folder/Path(__file__).name);used=[]
    try:
        from scripts.research.trend_following import trend_iter06_constituent_expectation_leverage_replacement as native
        monthly_ref=ref(PREP/'monthly-index-context-v1/preparation.json');monthly=read_json(verify_ref(monthly_ref,ROOT))
        require(len(monthly['monthly_query_coverage'])==30 and not monthly['new_constituents'],'Monthly index scope differs')
        context=pd.read_pickle(verify_ref(monthly['context_ref'],ROOT))
        input_ref=ref(OUT/'input-preparation/extended-inputs-v2/extension.json')
        inputs=read_json(verify_ref(input_ref,ROOT));data=pd.read_pickle(verify_ref(inputs['new_input_ref'],ROOT))
        prior_ref=ref(PREP/'extended-margin-targets-v2/extension.json');prior=read_json(verify_ref(prior_ref,ROOT))
        queries_ref=ref(PREP/'extended-margin-targets-v2/query-receipts.json');queries=read_json(verify_ref(queries_ref,ROOT))
        native.OFFICIAL_END=str(data['calendar'][-1].date())
        def query(sql,params=()):
            normalized=' '.join(sql.split())
            matches=[r for r in queries if ' '.join(r['sql'].split())==normalized and r['params']==list(params)]
            require(len(matches)==1,'Margin query differs from frozen source declaration')
            record=matches[0];used.append(record['result_ref'])
            return pd.read_parquet(verify_ref(record['result_ref'],ROOT))
        native.iter04.query_frame=query
        raw,audit,source_gate=native.build_margin_features(data,context)
        targets,allocation=native.build_candidate_weights(raw,data)
        targets['I06-C05-frozen-reference']=targets['I06-C05'].copy()
        audit.to_parquet(folder/'margin-coverage-audit.parquet',index=False)
        allocation.to_parquet(folder/'allocation.parquet',index=False)
        gate=read_json(verify_ref(read_json(OUT/'corrected-admission37-latest.json')['admission_ref'],ROOT))
        originals={r['definition_id']:r for r in read_json(verify_ref(gate['policy_manifest_ref'],ROOT))['records']}
        records=[]
        for previous in prior['records']:
            name=previous['definition_id'];frame=targets[name];old=target_frame(originals[name]['targets_ref'])
            delta=np.abs(frame.reindex(index=old.index,columns=old.columns).to_numpy()-old.to_numpy())
            require(np.isfinite(delta).all() and delta.max()<=1e-10,'Original margin candidate prefix changed')
            path=folder/(name+'.parquet');frame.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
            prior_extended=target_frame(previous['targets_ref'])
            change=(frame.reindex_like(prior_extended)-prior_extended).abs().gt(1e-10).any(axis=1)
            records.append(dict(definition_id=name,targets_ref=ref(path),original_targets_ref=originals[name]['targets_ref'],
                historical_max_difference=float(delta.max()),status='prepared_not_admitted',prior_extended_ref=previous['targets_ref'],
                changed_tail_formations=frame.index[change].strftime('%Y-%m-%d').tolist()))
        for name,frame in raw.items():frame.to_parquet(folder/(name+'-raw-overlay.parquet'))
        write_json(folder/'extension.json',dict(status='margin_source_and_target_preparation_not_admitted',records=records,source_gate=source_gate,
            source_refs=[monthly_ref,input_ref,prior_ref,queries_ref,*used],code_refs=[ref(folder/Path(__file__).name),ref(native.__file__),ref(native.iter04.__file__)],
            original_pool_ref=prior['original_pool_ref'],mysql_queries=0,provider_calls=0,candidate_returns_computed=0,seconds=time.perf_counter()-started,
            boundary='Completed August/September index weights feed the unchanged I06 margin formulas. Every other native query must match an already-frozen SQL/parameter declaration. Original historical candidate prefixes remain exact within1e-10; changes to recent target formations are explicit. Earnings/analyst families and first-publication/source/account admission remain separate.'))
        print(dict(records=len(records),changed_tail_formations={r['definition_id']:r['changed_tail_formations'] for r in records},new_queries=0),flush=True)
    except BaseException as exc:
        write_json(folder/'failure.json',dict(type=type(exc).__name__,reason=str(exc),seconds=time.perf_counter()-started,
            reused_queries=used,mysql_queries=0,provider_calls=0,candidate_returns_computed=0));raise


if __name__=='__main__':main()
