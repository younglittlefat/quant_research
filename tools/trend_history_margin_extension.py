"""Freeze and extend the original I06 margin inputs and targets; no NAV."""
from pathlib import Path
from types import SimpleNamespace
import argparse
import json
import shutil
import time

import numpy as np
import pandas as pd

from quant_research.adapters.central import CentralStore
from trend_early_definitions import file_ref,read_reference
from trend_history_extended_event_targets import target_frame


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter06_constituent_expectation_leverage_replacement as engine
    parser=argparse.ArgumentParser()
    parser.add_argument('--extension',required=True)
    parser.add_argument('--admission',required=True)
    parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True)
    shutil.copyfile(__file__,out/Path(__file__).name)
    extension=read_reference(file_ref(args.extension));assert file_ref(extension['new_input_ref']['path'])==extension['new_input_ref']
    inputs=pd.read_pickle(extension['new_input_ref']['path'])
    latest=read_reference(file_ref(args.admission));gate=read_reference(latest['admission_ref'])
    originals={r['definition_id']:r for r in read_reference(gate['policy_manifest_ref'])['records']}
    store=CentralStore()
    original=store.legacy_document(engine.iter04.ARCHIVAL_BASE_ROUND_ID,'linked_pool_run.json')
    pool_file=out/'linked_pool_run.json'
    if 'body' in original:
        pool=original['body'];assert isinstance(pool,dict)
        pool_file.write_text(json.dumps(pool,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    else:
        assert file_ref(original['path'])['sha256']==original['sha256']
        shutil.copyfile(original['path'],pool_file)
        pool=json.loads(pool_file.read_text(encoding='utf-8'))
    (out/'original-pool-retrieval.json').write_text(json.dumps(original,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def read_pool(run_id,name):
        assert run_id==engine.iter04.ARCHIVAL_BASE_ROUND_ID and name=='linked_pool_run.json'
        return pool
    engine.ResearchArtifactRepository=lambda:None
    engine.ResearchArtifactReader=lambda unused:SimpleNamespace(read_json=read_pool)
    engine.OFFICIAL_END=inputs['calendar'][-1].strftime('%Y-%m-%d')
    manager=MySQLManager(initialize_schema=False);receipts=[]
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            def query(sql,params=()):
                assert sql.lstrip().upper().startswith('SELECT')
                t=time.perf_counter();cursor.execute(sql,params)
                result=pd.DataFrame(list(cursor.fetchall()),columns=[c[0] for c in cursor.description])
                path=out/f'query-{len(receipts)+1:03d}.parquet';result.to_parquet(path,index=False)
                receipts.append(dict(sql=sql,params=list(params),rows=len(result),result_ref=file_ref(path),seconds=time.perf_counter()-t))
                (out/'query-receipts.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                print(json.dumps(dict(query=len(receipts),rows=len(result),seconds=time.perf_counter()-t)),flush=True)
                return result
            engine.iter04.query_frame=query
            context,coverage=engine.load_constituent_context(inputs)
            coverage.to_parquet(out/'constituent-coverage.parquet',index=False)
            context['constituent_rows'].to_parquet(out/'constituent-mapping.parquet',index=False)
            raw,audit,source_gate=engine.build_margin_features(inputs,context)
        connection.rollback()
    audit.to_parquet(out/'margin-coverage-audit.parquet',index=False)
    targets,overlay_audit=engine.build_candidate_weights(raw,inputs)
    targets['I06-C05-frozen-reference']=targets['I06-C05'].copy()
    overlay_audit.to_parquet(out/'overlay-audit.parquet',index=False)
    records=[]
    for name,weights in targets.items():
        if name not in originals or not name.startswith('I06-C'):continue
        assert np.isfinite(weights.to_numpy()).all()
        prior=target_frame(originals[name]['targets_ref']);assert prior.index.difference(weights.index).empty
        differences=np.abs(weights.reindex_like(prior).to_numpy()-prior.to_numpy())
        path=out/(name+'.parquet');weights.rename_axis('formation_date').reset_index().to_parquet(path,index=False)
        maximum=float(differences.max())
        records.append(dict(definition_id=name,targets_ref=file_ref(path),original_targets_ref=originals[name]['targets_ref'],
            historical_max_difference=maximum,historical_cells_above_1e_10=int((differences>1e-10).sum()),
            status='prepared_not_admitted' if maximum<=1e-10 else 'original_target_overlap_differs',
            original_formations=len(prior),extended_formations=len(weights)))
        print(f'{name}: historical target maximum difference {maximum:.3g}',flush=True)
    for name,frame in raw.items():frame.to_parquet(out/(name+'-raw-overlay.parquet'))
    body=dict(status='margin_source_and_target_preparation_not_admitted',records=records,source_gate=source_gate,
        original_pool_ref=file_ref(pool_file),original_pool_source_sha256=original['sha256'],
        source_refs=[file_ref(args.extension),file_ref(args.admission),file_ref(out/'query-receipts.json')],
        code_refs=[file_ref(__file__),file_ref(engine.__file__),file_ref(engine.iter04.__file__)],
        queries=len(receipts),returned_rows=sum(r['rows'] for r in receipts),seconds=time.perf_counter()-started,
        candidate_returns_computed=0,provider_calls=0,
        boundary='Original constituent-age filters, cross-sectional aggregation, missing-feature fallback and next-open mask retained. This extends only the C margin family; earnings and analyst families require their own source coverage. Original first-release and causality restrictions remain.')
    (out/'extension.json').write_text(json.dumps(body,ensure_ascii=False,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps(dict(records=len(records),queries=len(receipts),seconds=body['seconds'])),flush=True)


if __name__=='__main__':main()
