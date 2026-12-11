"""Match every FIRE77 cash-tax common-pool row to original FIRE58 provider pages."""
from sources import *
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.adapters.central import CentralStore
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();prior=Path('D:/quant-research-cleanup/20261001/fire-ten-rounds/quant-research-fire-ten-20261001-10/artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d')
def original(hint,label):
 sha=file_hash(hint);raw=s.resolve(sha);assert file_hash(raw)==sha
 dest=OUT/'history/tax-source'/sha/label;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes())
 return dest
mp=original(prior/'provider-manifest.json','provider-manifest.json');manifest=read_json(mp);assert not manifest['errors'];chunks=[];refs=[]
for page in manifest['pages']:
 if page['endpoint']!='cashflow_vip':continue
 raw=s.resolve(page['sha256']);assert file_hash(raw)==page['sha256'];body=read_json(raw)
 assert body['code']==0 and body['data']['fields']==page['fields'] and len(body['data']['items'])==page['rows']
 p=OUT/'history/tax-source'/page['sha256']/Path(page['path']).name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw.read_bytes());refs.append({**page,'restored':str(p)})
 if page['rows']:
  x=pd.DataFrame(body['data']['items'],columns=body['data']['fields']);x['page_sha']=page['sha256'];x['page_row']=np.arange(len(x));chunks.append(x)
q=pd.concat(chunks,ignore_index=True)
for col in ('ann_date','f_ann_date','end_date'):q[col]=pd.to_datetime(q[col],errors='coerce')
q=q[q.end_date.dt.month.eq(12)&q.end_date.dt.day.eq(31)&q.report_type.astype(str).eq('1')].copy()
q['visible']=q[['ann_date','f_ann_date']].max(axis=1);q=q.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);cal=a.market.calendar
ix=cal.searchsorted(q.visible.to_numpy(),side='right');q['available']=pd.to_datetime([cal[i]if i<len(cal)else pd.NaT for i in ix])
for c in ('c_paid_for_taxes','n_cashflow_act'):q[c]=pd.to_numeric(q[c],errors='coerce')
q=q.set_index(['ts_code','end_date']);out=[];stats=[]
for day in a.evaluation_sessions[::60]:
 p,_,_=eligible(f,day,ev,a,A,same,C,KEYS[3]);match=0
 for r in p.itertuples():
  current=q.loc[r.ts_code,r.end_date];previous=q.loc[r.ts_code,r.prior_p_cash_fiscal_end]
  for row,prefix in [(current,'p_cash'),(previous,'prior_p_cash')]:
   assert row.visible==getattr(r,prefix+'_visible') and row.available==getattr(r,prefix+'_available')
   for c in ('c_paid_for_taxes','n_cashflow_act'):assert row[c]==getattr(r,prefix+'_'+c)
   assert row.visible<day and row.available<=day
  assert r.prior_p_cash_fiscal_end==r.end_date-pd.DateOffset(years=1)
  out.append({'formation':day,'ts_code':r.ts_code,'industry':r.industry_name,'current_period':r.end_date,'previous_period':r.prior_p_cash_fiscal_end,**{prefix+'_'+c:row[c]for prefix,row in [('current',current),('previous',previous)]for c in ('ann_date','f_ann_date','visible','available','c_paid_for_taxes','n_cashflow_act','page_sha','page_row')},'assets':r.prior64_balance_total_assets,'assets_period':r.prior64_balance_fiscal_end,'assets_visible':r.prior64_balance_visible});match+=1
 stats.append({'formation':str(day.date()),'pool':len(p),'original_matches':match,'current_zero':int(p.p_cash_c_paid_for_taxes.eq(0).sum()),'previous_zero':int(p.prior_p_cash_c_paid_for_taxes.eq(0).sum()),'unchanged':int(p.p_cash_c_paid_for_taxes.eq(p.prior_p_cash_c_paid_for_taxes).sum())})
dest=OUT/'tax-source-row-matches-v1.parquet';pd.DataFrame(out).to_parquet(dest,index=False)
code=ROOT/'tools/research/research-eb07bfd254b7436fac6c1fef342cef2d/source_frame.py';cp=original(code,'source_frame.py')
write_json(OUT/'tax-source-audit-v1.json',{'original_manifest':reference(mp),'source_join_code':reference(cp),'pages':refs,'row_matches':reference(dest),'rows':len(out),'formations':stats,'source_batch':'FIRE58 actual provider capture date from original manifest, not20261003cash76','comp_type':'not captured in source request and notasserted type1','currency_unit':'CNY same cashflow_vip monetary statement, no scale transform','targets_generated':False,'rankings_generated':False,'returns_observed':False})
print('TAX ORIGINAL matches',len(out),'40cashflowpages',len(refs),'source code',reference(cp),flush=True)
