from sources import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=load(a)
preserved=Path('D:/quant-research-cleanup/20261001/fire-ten-rounds/quant-research-fire-ten-20261001-10/artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider-manifest.json')
sha=file_hash(preserved);mp=s.resolve(sha);assert file_hash(mp)==sha;manifest=read_json(mp);assert not manifest['errors']
def annual_from_pages(manifest,endpoint=None):
    chunks=[]
    for page in manifest['pages']:
        if endpoint and page.get('endpoint')!=endpoint:continue
        path=s.resolve(page['sha256']) if endpoint else Path(page['path']);assert file_hash(path)==page['sha256'];body=read_json(path)
        assert body['code']==0 and len(body['data']['items'])==page['rows']
        if page['rows']:chunks.append(pd.DataFrame(body['data']['items'],columns=body['data']['fields']))
    q=pd.concat(chunks,ignore_index=True)
    for c in ('ann_date','f_ann_date','end_date'):q[c]=pd.to_datetime(q[c],errors='coerce')
    q=q[q.report_type.astype(str).eq('1')&q.end_date.dt.month.eq(12)&q.end_date.dt.day.eq(31)].copy();q['visible']=q[['ann_date','f_ann_date']].max(axis=1)
    q=q.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last');ix=a.market.calendar.searchsorted(q.visible.to_numpy(),side='right')
    q['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix]);return q
balance=annual_from_pages(manifest,'balancesheet_vip');cash_manifest_sha='95b0b76879cd36ac0bc7439ace1b218301472175daac9197718c9d0e8cad1d6c';cm=read_json(s.resolve(cash_manifest_sha));cash=annual_from_pages({**cm,'pages':[{**p,'endpoint':'cashflow_vip'} for p in cm['pages']]},'cashflow_vip')
newcash=annual_from_pages(read_json(OUT/'provider-cashcomponents-manifest.json'))
asset=stocks.annual_source(a.context.snapshot('stocks'),'balance_detail',['total_assets']).copy();asset['prior_year']=asset.end_date;asset.end_date=asset.end_date+pd.DateOffset(years=1)
records=[];proof=[]
for day in a.evaluation_sessions[::60]:
    for key in KEYS[1:4]:
        p,_,_=eligible(f,day,ev,a,A,same,m,key)
        q=newcash if key==KEYS[1] else cash
        prefix='cash74_' if key==KEYS[1] else 'fin_';fields=['n_cashflow_act','recp_tax_rends'] if key==KEYS[1] else ['c_cash_equ_end_period'] if key==KEYS[2] else ['n_cashflow_act','c_recp_cap_contrib']
        raw=q[['ts_code','end_date','visible','available',*fields]].rename(columns={c:'raw_'+c for c in ['visible','available',*fields]})
        joined=p.merge(raw,on=['ts_code','end_date'],how='left',validate='many_to_one')
        for c in fields:assert joined[prefix+c].eq(pd.to_numeric(joined['raw_'+c],errors='coerce')).all(),(key,day,c)
        assert joined[prefix+'visible'].eq(joined.raw_visible).all() and joined[prefix+'available'].eq(joined.raw_available).all()
        if key==KEYS[2]:
            raw=balance[['ts_code','end_date','visible','available','money_cap']].rename(columns={c:'raw_'+c for c in ['visible','available','money_cap']})
            j=p.merge(raw,on=['ts_code','end_date'],how='left',validate='many_to_one')
            assert j.p_balance_money_cap.eq(pd.to_numeric(j.raw_money_cap,errors='coerce')).all() and j.p_balance_visible.eq(j.raw_visible).all() and j.p_balance_available.eq(j.raw_available).all()
        j=p.merge(asset[['ts_code','end_date','prior_year','balance_detail_visible','total_assets']],on=['ts_code','end_date'],how='left',validate='many_to_one',suffixes=('_current','_asset'))
        assert j.prior64_balance_total_assets.eq(j.total_assets_asset).all() and j.prior64_balance_fiscal_end.eq(j.prior_year).all() and j.prior64_balance_visible.eq(j.balance_detail_visible_asset).all()
        basep=base(f,day,ev);column={KEYS[1]:'cash74_recp_tax_rends',KEYS[2]:'fin_c_cash_equ_end_period',KEYS[3]:'fin_c_recp_cap_contrib'}[key]
        records.append({'key':key,'formation':str(day.date()),'base_legal_pool':len(basep),'primary_field_nonmissing_in_base':int(basep[column].notna().sum()),'primary_field_missing_in_base':int(basep[column].isna().sum()),'common_pool':len(p),'positive_in_common':int(p[column].gt(0).sum()),'zero_in_common':int(p[column].eq(0).sum()),'actual_raw_value_and_own_dates_match':True,'previous_assets_rawvalue_exactyear_match':True,'units':'financial CNY fields reproduced withoutconversion; previous rawasset CNY same scale as mapped nativeCFO; circ_mv notused'})
        detail=p[['ts_code','end_date','available_at','prior64_balance_fiscal_end','prior64_balance_visible','prior64_balance_total_assets',*[prefix+c for c in fields],prefix+'visible',prefix+'available']].copy();detail['key']=key;detail['formation']=day;proof.append(detail)
pd.concat(proof,ignore_index=True).to_parquet(OUT/'financial-raw-mapping.parquet',index=False)
write_json(OUT/'financial-raw-mapping.json',{'source_balance_manifest':{'sha256':sha,'NAS':str(mp),'mapped_preserved_path':str(preserved),'path_mapping_evidence':reference(ROOT/'reports/fire-ten-rounds-20261001/receipts/round-10/retirement.json')},'old_cash_manifest':{'sha256':cash_manifest_sha},'new_cash_manifest':reference(OUT/'provider-cashcomponents-manifest.json'),'asset_snapshot':a.context.snapshot('stocks').manifest['entries']['balance_detail'],'rows':records,'detail_ref':reference(OUT/'financial-raw-mapping.parquet'),'sourceversion_exactpath_query_empty_preserved':reference(OUT/'provenance-locate.json'),'ranking_generated':False,'targets_generated':False,'returns_observed':False,'limitation':'currentvendor only; monetary/CEscope difference notrestrictions; reportedsources commonpool notpopulationabsence'})
print('FIRE74 eachfinancial rawvalue/currentfiscal/owndates andpreviousasset mapping passed',len(records),flush=True)
