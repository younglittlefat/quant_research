"""Freeze source-qualified historical flow scopes and retain blocked horizons."""
from pathlib import Path
import argparse
import json
import shutil

import pandas as pd

from trend_early_definitions import file_ref,read_reference


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',required=True);args=parser.parse_args()
    out=Path(args.out);assert not out.exists();out.mkdir(parents=True);shutil.copyfile(__file__,out/Path(__file__).name)
    root=Path(__file__).resolve().parents[1]/'artifacts/trend-history-capital-v1'
    preparation_ref=file_ref(root/'input-preparation/northbound-source-v2/preparation.json')
    audit_ref=file_ref(root/'input-preparation/northbound-calendar-audit-v2/audit.json')
    preparation=read_reference(preparation_ref);audit=read_reference(audit_ref)
    selection=read_reference(preparation['selection_ref'])
    runtime=read_reference(read_reference(file_ref(root/'corrected-admission37-latest.json'))['runtime_ref'])
    calendar=pd.DatetimeIndex(runtime['dates']);cohorts={c['window_id']:c for c in selection['cohorts']}
    references={c['cohort_id']:c for c in preparation['cohorts']}
    closed={r['source_row']['trade_date']:r for r in audit['numeric_on_planned_closed']}
    for row in closed.values():
        assert row['source_row']['north_money']==0. and row['source_row']['hgt'] is None and row['source_row']['sgt'] is None
        assert row['calendar']['planned_open'] is False
        assert file_ref(row['calendar']['source_ref']['path'])==row['calendar']['source_ref']
    records=[]
    for check in audit['cohorts']:
        cid=check['cohort_id'];cohort=cohorts[cid];record=dict(cohort=cohort,source_audit=check)
        reasons=[]
        if check['disclosure_change_in_query']:reasons.append('Net-flow meaning is not valid across2024-08-19 disclosure change; current field contains turnover.')
        if check['nonadditive_dates']:reasons.append('Total does not reconcile with original channel components on'+','.join(check['nonadditive_dates'])+'.')
        if check['unexplained_open_dates']:reasons.append('Missing observations on unexplained planned trading dates.')
        assert all(day in closed for day in check['numeric_closed_dates'])
        record['closed_day_zero_convention']=dict(dates=check['numeric_closed_dates'],
            interpretation='Retain actual stored zeros on exchange-confirmed closed Northbound days as the original observation convention. No source values are inserted, removed or changed; later missing closed-day rows remain omitted before the original rolling formula.')
        if reasons:
            record.update(status='blocked_source_semantics',reasons=reasons,state_ref=None)
        else:
            original_ref=references[cid]['original_state_ref'];assert file_ref(original_ref['path'])==original_ref
            original=pd.read_parquet(original_ref['path']).set_index('trade_date')
            assert original.index.is_unique and original.index.is_monotonic_increasing
            dates=calendar[(calendar>=pd.Timestamp(cohort['formation_start']))&(calendar<=pd.Timestamp(cohort['end_date']))]
            frame=original[['state_raw']].reindex(dates,method='ffill')
            assert frame.state_raw.notna().all()
            source_date=pd.Series(original.index,index=original.index).reindex(dates,method='ffill')
            assert (source_date.to_numpy()<=dates.to_numpy()).all()
            frame['source_observation_date']=source_date
            frame['source_admitted']=True
            frame.rename_axis('trade_date').reset_index().to_parquet(out/(cid+'.parquet'),index=False)
            record.update(status='prepared_for_scoped_admission',reasons=[],original_state_ref=original_ref,
                state_ref=file_ref(out/(cid+'.parquet')),
                clock='Original 20/120-observation state formed after its latest completed Northbound record; China-session T+1/T+2 execution follows. Prior observed-state lag differences remain in the source audit.')
        records.append(record)
    body=dict(schema='native_family_flow_scopes.v1',records=records,source_refs=[preparation_ref,audit_ref],
        source_admitted=False,candidate_returns_computed=0,network_calls=0,code_ref=file_ref(__file__),
        prepared_cohorts=sum(r['status']=='prepared_for_scoped_admission' for r in records),
        blocked_cohorts=sum(r['status']=='blocked_source_semantics' for r in records),
        boundary='The dated calendar resolves closed-day availability but does not certify first-release vintages or repair post-change net-flow semantics. Original zero-versus-missing observation conventions remain visible. This file prepares scoped inputs; the registered funded-interface gate is still required.')
    (out/'preparation.json').write_text(json.dumps(body,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(prepared_cohorts=body['prepared_cohorts'],blocked_cohorts=body['blocked_cohorts'])))


if __name__=='__main__':main()
