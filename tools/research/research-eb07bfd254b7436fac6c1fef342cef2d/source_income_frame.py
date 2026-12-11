"""Complete FIRE58 source-only frame with same-provider income statement fields."""
from pathlib import Path
import hashlib
import json
import importlib.util

import pandas as pd

from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d'
OLD=ROOT/'tools/research/research-a2b3ce51afa64d5fb07862f1c71af783/study.py'
BASE=OUT/'source-frame.parquet'
MANIFEST=OUT/'provider-income-manifest-v2.json'

def main():
    manifest=json.loads(MANIFEST.read_text(encoding='utf-8'))
    assert not manifest['errors']
    chunks=[]
    for page in manifest['pages']:
        if not page['rows']:continue
        raw=Path(page['path']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==page['sha256']
        payload=json.loads(raw)
        assert payload['code']==0 and payload['data']['fields']==page['fields']
        chunks.append(pd.DataFrame(payload['data']['items'],columns=page['fields']))
    income=pd.concat(chunks,ignore_index=True)
    for c in ['ann_date','f_ann_date','end_date']:
        income[c]=pd.to_datetime(income[c],errors='coerce')
    income=income[income.report_type.astype(str).eq('1') & income.end_date.dt.month.eq(12) & income.end_date.dt.day.eq(31)].copy()
    income['visible']=income[['ann_date','f_ann_date']].max(axis=1)
    income=income.dropna(subset=['visible'])
    cols=[c for c in income if c not in ('ts_code','ann_date','f_ann_date','end_date','report_type','update_flag','visible')]
    for c in cols:income[c]=pd.to_numeric(income[c],errors='coerce')
    raw_rows=len(income);duplicates=int(income.duplicated().sum())
    income=income.sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
    spec=importlib.util.spec_from_file_location('fire55_source_dependency',OLD)
    prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
    adapter=FIRERound6(Context(prior.SNAPSHOTS,initial_cash=1e6))
    calendar=adapter.market.calendar
    idx=calendar.searchsorted(income.visible.to_numpy(),side='right')
    income['available']=pd.to_datetime([calendar[i] if i<len(calendar) else pd.NaT for i in idx])
    income=income[['ts_code','end_date','visible','available']+cols].rename(columns={'visible':'p_income_visible','available':'p_income_available',**{c:'p_income_'+c for c in cols}})
    frame=pd.read_parquet(BASE)
    frame=frame.merge(income,on=['ts_code','end_date'],how='left',validate='many_to_one')
    previous=income.copy();previous['p_income_fiscal_end']=previous.end_date
    previous.end_date=previous.end_date+pd.DateOffset(years=1)
    previous=previous.rename(columns={c:'prior_'+c for c in previous if c not in ('ts_code','end_date')})
    frame=frame.merge(previous,on=['ts_code','end_date'],how='left',validate='many_to_one')
    assert frame[['ts_code','formation_date']].duplicated().sum()==0
    days=pd.DatetimeIndex(sorted(frame.formation_date.unique()))[::12]
    g=frame[frame.formation_date.isin(days)]
    base=g.f57_source_liquid&g.f57_source_nonfinancial&g.p_income_available.le(g.formation_date)
    previous_ok=base&g.prior_p_income_available.le(g.formation_date)
    same=base&g.p_income_visible.eq(g.income_detail_visible)
    old_revenue=g.revenue.combine_first(g.total_revenue)
    new_revenue=g.p_income_revenue.combine_first(g.p_income_total_revenue)
    paired=base&old_revenue.notna()&new_revenue.notna()
    diff=(old_revenue-new_revenue).abs()/new_revenue.abs().clip(lower=1)
    audit={'kind':'source_only','target_generation_called':False,'returns_observed':False,
       'input_frame_sha256':hashlib.sha256(BASE.read_bytes()).hexdigest(),
       'income_manifest_sha256':hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
       'raw_rows':raw_rows,'exact_duplicate_rows':duplicates,'distinct_company_years':len(income),
       'field_nonnull':{c:int(income['p_income_'+c].notna().sum()) for c in cols},
       'decision_days':len(days),'current_income_visible_rows':int(base.sum()),
       'two_year_income_visible_rows':int(previous_ok.sum()),
       'current_same_visible_as_snapshot':int(same.sum()),
       'current_visible_mismatch':int((base&~same).sum()),
       'provider_vs_snapshot_revenue_paired':int(paired.sum()),
       'provider_vs_snapshot_revenue_diff_gt_1e_8':int((paired&diff.gt(1e-8)).sum()),
       'provider_vs_snapshot_revenue_max_rel_diff':float(diff[paired].max()),
       'source_limitations':['Same visible date and numeric equality support source alignment but not first-publication PIT.',
                             'Current provider revision may be a correction after original publication.']}
    dest=OUT/'source-frame-v2.parquet';report=OUT/'source-audit-income.json'
    assert not dest.exists() and not report.exists()
    frame.to_parquet(dest,index=False)
    audit['source_frame_v2_sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
    report.write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(audit,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
