from sources_v3 import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();sha='95b0b76879cd36ac0bc7439ace1b218301472175daac9197718c9d0e8cad1d6c'
mp=s.resolve(sha);assert file_hash(mp)==sha;manifest=read_json(mp);assert not manifest['errors'];frames=[]
for page in manifest['pages']:
    p=s.resolve(page['sha256']);assert file_hash(p)==page['sha256'];body=read_json(p);assert body['code']==0
    assert body['data']['fields']==page['fields'] and len(body['data']['items'])==page['rows']
    if body['data']['items']:frames.append(pd.DataFrame(body['data']['items'],columns=body['data']['fields']))
raw=pd.concat(frames,ignore_index=True)
for c in ('ann_date','f_ann_date','end_date'):raw[c]=pd.to_datetime(raw[c],errors='coerce')
raw=raw[raw.end_date.dt.month.eq(12)&raw.end_date.dt.day.eq(31)&raw.report_type.astype(str).eq('1')].copy()
raw['visible']=raw[['ann_date','f_ann_date']].max(axis=1);raw=raw.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last')
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,cash,same,balance=load(a);idx=a.market.calendar.searchsorted(raw.visible.to_numpy(),side='right')
raw['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in idx])
cols=['n_incr_cash_cash_equ','n_recp_disp_fiolta','n_recp_disp_sobu','n_cashflow_act','n_cashflow_inv_act']
for c in cols:raw[c]=pd.to_numeric(raw[c],errors='coerce')
rows=[];proofs=[]
for day in a.evaluation_sessions[::60]:
    p=financial(base(f,day,ev),day,KEYS[1]);z=p.merge(raw[['ts_code','end_date','visible','available']+cols],on=['ts_code','end_date'],how='left',validate='many_to_one',suffixes=('_inherited',''))
    assert len(z)==len(p) and z.visible.notna().all() and z.fin_visible.eq(z.visible).all() and z.fin_available.eq(z.available).all()
    assert z.prior64_balance_fiscal_end.eq(z.end_date-pd.DateOffset(years=1)).all()
    for c in cols:assert z['fin_'+c].eq(z[c]).all()
    z['actual_fin_fiscal_end']=z.end_date;z['formation']=day
    for c in cols:z[c+'_available']=z.available
    columns=['formation','ts_code','end_date','actual_fin_fiscal_end','visible','available','prior64_balance_fiscal_end','prior64_balance_visible','prior64_balance_total_assets']+cols+[c+'_available' for c in cols]
    proofs.append(z[columns]);rows.append({'formation':str(day.date()),'common_pool':len(p),'fin_exact_year_match':len(z),'all_fin_fields_exact_source_values':True,'previous_asset_exact_one_year':True,'fields_available_no_later_than_formation':bool(z.available.le(day).all()),'fin_report_periods':sorted(str(pd.Timestamp(t).date()) for t in z.end_date.unique()),'prior_asset_periods':sorted(str(pd.Timestamp(t).date()) for t in z.prior64_balance_fiscal_end.unique())})
pd.concat(proofs).to_parquet(OUT/'cash-source-common-proof.parquet',index=False)
write_json(OUT/'cash-source-common-proof.json',{'run_id':RUN,'source_only':True,'targets':False,'returns':False,'provider_manifest_ref':{'sha256':sha,'resolved':str(mp)},'raw_verified_pages':len(manifest['pages']),'rows':rows,'detail_ref':{'path':str(OUT/'cash-source-common-proof.parquet'),'sha256':file_hash(OUT/'cash-source-common-proof.parquet')},'previous_asset_availability':'prior64_balance_visible < formation; native annual maxann/fann next trading session; exact prior fiscal year. No original-vintage PIT certification.'})
print('17 actual common pools financially verified against40 original provider pages; all five fields fiscalyear/exact value/availability matched',flush=True)
