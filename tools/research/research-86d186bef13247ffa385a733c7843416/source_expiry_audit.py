"""Read-only audit of original FIRE47 source expiry, before corrected returns."""
from pathlib import Path
import json
import pandas as pd
from quant_research.adapters.storage import read_json,write_json,file_hash
from study import ROOT,OUT,REPORT,RUN,MODELS,adapter

oldroot=OUT/'campaign/bank_fire_cashflow'
a=adapter()
f=a.feature_frame().copy()
f['age_days']=(f.formation_date-f.end_date).dt.days
f=f[f.formation_date.between(pd.Timestamp(a.start),pd.Timestamp(a.end))]
days=sorted(f.formation_date.unique())[::12]
f=f[f.formation_date.isin(days)].copy()
base=f[['circ_mv','adv20','beta120','vol120','payout']].notna().all(axis=1)&f.circ_mv.gt(0)&f.adv20.gt(1e7)&f.payout.gt(0)
source_keys={'FIRE47-02':['n_cashflow_act','total_assets'],'FIRE47-03':['accounts_receiv','inventories','acct_payable','accounts_pay','total_assets'],
 'FIRE47-04':['operate_profit','revenue','total_revenue'],'FIRE47-05':['profit_dedt','circ_mv','total_assets']}
rows=[];selected=[];originals={}
for item,fields in source_keys.items():
 key=list(MODELS)[int(item[-2:])-1]
 result=read_json(oldroot/'items'/item/'result.json')
 olds={}
 for role in ['candidate','control','reverse','parent']:
  ref=result['accounts'][role]
  from quant_research.adapters.storage import RunStore
  tables,_=RunStore(OUT/'campaign/_accounts').load_account(ref['account_id'],ref['identity'],required=True)
  t=tables['frozen_targets'];t=t[~t.ts_code.isin(['511010.SH','511260.SH'])]
  age=t[['formation_date','ts_code']].merge(f[['formation_date','ts_code','end_date','available_at','age_days']],on=['formation_date','ts_code'],how='left',validate='one_to_one')
  stale=age[age.age_days.gt(550)]
  older=stale[['formation_date','ts_code','end_date','available_at','age_days']].copy()
  for col in ['formation_date','end_date','available_at']:older[col]=older[col].astype(str)
  olds[role]={'stock_targets':len(age),'stale_stock_targets':len(stale),'max_age_days':int(age.age_days.max()),'stale_rows':older.to_dict('records')}
  selected.append({'item':item,'role':role,**olds[role]})
 # Raw value availability and source expiry on the entire base-eligible pool, before top-ten choice.
 eligible=f[base].copy()
 for col in fields:
  present=eligible[col].notna()
  rows.append({'item':item,'field':col,'base_pool_rows':len(eligible),'available_any_age':int(present.sum()),
   'stale_available':int((present&eligible.age_days.gt(550)).sum()),'future_available':int((present&eligible.available_at.gt(eligible.formation_date)).sum()),
   'valid_0_to_550_days':int((present&eligible.age_days.between(0,550)).sum())})
 originals[item]={'result_ref':str((oldroot/'items'/item/'result.json').resolve()),'result_sha256':file_hash(oldroot/'items'/item/'result.json'),
  'workload_sha256':file_hash(oldroot/'items'/item/'workload.json'),
  'review_sha256':file_hash(REPORT/'candidates'/item/'review.md'),
  'economic_review_sha256':file_hash(REPORT/'candidates'/item/'economic-review.json'),
  'roles':olds}
oldstudy=ROOT/'tools/research'/RUN/'study.py'
manifest={'run_id':RUN,'status':'four completed comparisons are source-expiry-invalid implementation attempts, not legitimate economic findings',
 'original_provider_sha256':file_hash(oldstudy),'original_plan_sha256':file_hash(oldroot/'plan.json'),
 'original_frozen_research_plan_sha256':file_hash(REPORT/'plan.md'),
 'raw_feature_rows_on_17_decisions':len(f),'base_pool_rows':int(base.sum()),
 'base_pool_age_max_days':int(f.loc[base,'age_days'].max()),
 'age_rule':'0 <= formation_date-end_date <= 550 calendar days and available_at <= formation_date; mask raw annual custom values before any cross-sectional rank',
 'field_counts':rows,'original_attempts':originals,
 'original_first_progress_sha256':file_hash(REPORT/'receipts/task-progress-reference-failure.json')}
write_json(REPORT/'receipts/source-expiry-original-audit.json',manifest)
print(json.dumps({'original_provider_sha256':manifest['original_provider_sha256'],'pool_rows':manifest['base_pool_rows'],
 'stale_selected':{i:{r:x['stale_stock_targets'] for r,x in d['roles'].items()} for i,d in originals.items()},'field_counts':rows},ensure_ascii=False))
