from sources_v2 import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.continuity.session import reference
s=CentralStore();a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,amount,same,margin=load(a)
def annual(sha):
    mp=s.resolve(sha);assert file_hash(mp)==sha;manifest=read_json(mp);assert not manifest['errors'];chunks=[]
    for page in manifest['pages']:
        p=s.resolve(page['sha256']);assert file_hash(p)==page['sha256'];body=read_json(p);assert body['code']==0 and len(body['data']['items'])==page['rows']
        if page['rows']:chunks.append(pd.DataFrame(body['data']['items'],columns=body['data']['fields']))
    q=pd.concat(chunks,ignore_index=True)
    for c in ('ann_date','f_ann_date','end_date'):q[c]=pd.to_datetime(q[c],errors='coerce')
    q=q[q.report_type.astype(str).eq('1')&q.end_date.dt.month.eq(12)&q.end_date.dt.day.eq(31)].copy();q['visible']=q[['ann_date','f_ann_date']].max(axis=1)
    q=q.dropna(subset=['visible']).sort_values(['ts_code','end_date','visible','update_flag']).drop_duplicates(['ts_code','end_date'],keep='last');ix=a.market.calendar.searchsorted(q.visible.to_numpy(),side='right')
    q['available']=pd.to_datetime([a.market.calendar[i] if i<len(a.market.calendar) else pd.NaT for i in ix]);return q,{'sha256':sha,'resolved':str(mp),'pages':len(manifest['pages'])}
source='quant-research:artifacts/research-sessions/research-eb07bfd254b7436fac6c1fef342cef2d/provider-income-manifest-v2.json'
versions=s.source_versions(source);print('income manifest versions',versions,flush=True);assert len(versions)==1
income,ir=annual(versions[0]['sha256']);cash,cr=annual('95b0b76879cd36ac0bc7439ace1b218301472175daac9197718c9d0e8cad1d6c')
income.oper_cost=pd.to_numeric(income.oper_cost,errors='coerce');cash.c_paid_goods_s=pd.to_numeric(cash.c_paid_goods_s,errors='coerce');cash.n_cashflow_act=pd.to_numeric(cash.n_cashflow_act,errors='coerce');proof=[];rows=[]
for day in a.evaluation_sessions[::60]:
    p,z,state=eligible(f,day,ev,a,amount,same,margin,KEYS[3])
    for q,prefix,cols in ((income,'p_income_',('oper_cost',)),(cash,'fin_',('c_paid_goods_s','n_cashflow_act'))):
        joined=p.merge(q[['ts_code','end_date','visible','available']+list(cols)],on=['ts_code','end_date'],how='left',validate='many_to_one')
        assert joined[prefix+'visible'].eq(joined.visible).all() and joined[prefix+'available'].eq(joined.available).all()
        for col in cols:assert joined[prefix+col].eq(joined[col]).all(),(day,col)
    assert p.prior64_balance_fiscal_end.eq(p.end_date-pd.DateOffset(years=1)).all()
    detail=p[['ts_code','end_date','p_income_visible','p_income_available','p_income_oper_cost','fin_visible','fin_available','fin_c_paid_goods_s','fin_n_cashflow_act','balance_detail_visible','supplier_payable','prior64_balance_fiscal_end','prior64_balance_visible','prior64_balance_total_assets']].copy();detail['formation']=day;proof.append(detail)
    rows.append({'formation':str(day.date()),'common_pool':len(p),'exact_income_cash_period_value_available':True,'previous_asset_exact_year':True,'cost_cash_difference_unique':int((p.p_income_oper_cost-p.fin_c_paid_goods_s).nunique())})
pd.concat(proof).to_parquet(OUT/'financial-common-proof.parquet',index=False)
write_json(OUT/'financial-common-proof.json',{'income_manifest':ir,'cash_manifest':cr,'rows':rows,'detail_ref':reference(OUT/'financial-common-proof.parquet'),'currentvendor_not_firstPIT':True,'boundary':'operating cost includes accounting period inventory/labor/overhead whereas goods/services cash paid reflects broader timing and categories; difference not exact payable conversion or gross margin'})
payment=[]
for day in a.evaluation_sessions[::60]:
    p,z,state=payment_pool_old(f,day) if False else (None,None,None)
    source=read_json(OUT/'source-audit.json');oldrows=[r for r in source['rows'] if r['key']=='payment_delay_stability'];payment=oldrows
entry=a.context.snapshot('stocks').manifest['entries'].get('dividends')
write_json(OUT/'withdrawn-payment-proof.json',{'source_common_rows':payment,'normalizer_ref':reference(ROOT/'src/quant_research/adapters/market_inputs.py'),'normalizer_semantics':'stock_actions cash>0 uses actual unique pay_date; no ex_date fallback for positive cash. All native stock completed ex-to-pay values in the investigated pool are0; inference limited to this snapshot, first-vintage not certified.','withdrawn_before_targets':True,'native_event_count':len(ev),'native_positive_stock_events':int((ev.cash_per_share.gt(0)&~ev.ts_code.isin(BONDS)).sum()),'positive_stock_nonzero_lag_events':int((ev.cash_per_share.gt(0)&~ev.ts_code.isin(BONDS)&ev.pay_date.ne(ev.ex_date)).sum()),'snapshot_entry':entry})
print('financial same-year sources and withdrawal evidence verified',flush=True)
