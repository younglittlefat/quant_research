"""Recover native derivative inputs from one existing-database read snapshot.

No API calls, account execution, new signal calibration or lane mutation.
"""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import argparse
import json
import time

import pandas as pd

from trend_early_definitions import file_ref


def main():
    from common.mysql_manager import MySQLManager
    from scripts.research.trend_following import trend_iter11_common_beta_convexity_crisis_alpha_replacement as i11
    from scripts.research.trend_following import trend_iter12_report_narrative_beta_polarity_replacement as i12
    from scripts.research.trend_following import trend_iter13_option_parity_style_spread_replacement as i13
    parser=argparse.ArgumentParser();parser.add_argument('--extension',required=True);parser.add_argument('--out',required=True)
    args=parser.parse_args();started=time.perf_counter();root=Path(args.out)
    assert not root.exists();root.mkdir(parents=True);(root/'raw-queries').mkdir()
    extension=json.loads(Path(args.extension).read_text(encoding='utf-8'))
    source_ref=extension['new_input_ref'];assert file_ref(source_ref['path'])==source_ref
    inputs=pd.read_pickle(source_ref['path']);calendar=inputs['calendar'];symbols=inputs['symbols']
    manager=MySQLManager(initialize_schema=False);queries={};saved={}
    module_refs=[file_ref(m.__file__) for m in [i11,i12,i13]]
    with manager.get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute('START TRANSACTION WITH CONSISTENT SNAPSHOT, READ ONLY')
            def read(_manager,sql,params=()):
                assert sql.lstrip().upper().startswith('SELECT')
                key=sha256(json.dumps([sql,list(params)],sort_keys=True,default=str).encode()).hexdigest()
                path=root/'raw-queries'/(key+'.parquet')
                if key in queries:return pd.read_parquet(path)
                cursor.execute(sql,params);rows=list(cursor.fetchall())
                frame=pd.DataFrame(rows,columns=[c[0] for c in cursor.description])
                # Nullable SQL strings and numbers remain source values; the native
                # loaders perform their own original conversions after this copy.
                frame.to_parquet(path,index=False)
                queries[key]=dict(sql=sql,params=list(params),rows=len(frame),ref=file_ref(path))
                print(f'Native source query {len(queries)}: {len(frame)} rows',flush=True)
                assert sum(p.stat().st_size for p in root.rglob('*.parquet'))<1_500_000_000,'preparation byte limit reached'
                return frame
            for module in [i11,i12,i13]:
                module.OFFICIAL_END=str(calendar[-1].date());module._mysql_frame=read
            for name,loader,kwargs in [
                ('I11',i11.load_derivative_sources,dict(calendar=calendar)),
                ('I13',i13.load_sources,dict(calendar=calendar)),
                ('I12',i12.load_report_and_futures_sources,dict(official_calendar=calendar)),
            ]:
                sources=loader(manager,symbols=symbols,**kwargs)
                folder=root/name;folder.mkdir();records={}
                for key,frame in sources.items():
                    if isinstance(frame,pd.DatetimeIndex):frame=pd.DataFrame({'trade_date':frame})
                    elif isinstance(frame,pd.Series):frame=frame.rename(key).rename_axis('trade_date').reset_index()
                    assert isinstance(frame,pd.DataFrame),(name,key,type(frame))
                    path=folder/(key+'.parquet');frame.to_parquet(path,index=False)
                    dates=pd.to_datetime(frame['trade_date'],errors='coerce') if 'trade_date' in frame else pd.Series(dtype='datetime64[ns]')
                    records[key]=dict(ref=file_ref(path),rows=len(frame),columns=list(frame.columns),
                        first_date=str(dates.min()) if len(dates) else None,last_date=str(dates.max()) if len(dates) else None,
                        original_frame_hash=i11.frame_hash(frame))
                saved[name]=records
                print(f'{name}: {len(records)} source tables recovered; no candidate account executed',flush=True)
        connection.rollback()
    body=dict(status='raw_source_preparation_not_admitted',input_ref=source_ref,code_refs=[file_ref(__file__),*module_refs],
        original_end='2025-12-01',requested_end=str(calendar[-1].date()),read_at=datetime.now(timezone.utc).isoformat(),
        sources=saved,query_receipts=queries,provider_api_calls=0,candidate_returns_computed=0,
        seconds=time.perf_counter()-started,
        boundary='Original native SELECTs on one existing MySQL read-only snapshot. Current revisions and original filtering/conversion are preserved, including missing multipliers, nonpositive option quotes, incomplete source horizons and unverified first publication. This does not certify market execution, reconstruct missing values, execute an overlay or replace the frozen historical intentions.')
    (root/'sources.json').write_text(json.dumps(body,ensure_ascii=False,sort_keys=True,indent=2,default=str)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=body['status'],queries=len(queries),sources={k:len(v) for k,v in saved.items()},seconds=body['seconds']),indent=2))


if __name__=='__main__':main()
