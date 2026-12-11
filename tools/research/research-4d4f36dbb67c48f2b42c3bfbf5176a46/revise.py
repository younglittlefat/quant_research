from common import *
from quant_research.adapters.storage import write_json,file_hash
dst=Path(__file__).parent
t=(dst/'sources.py').read_text(encoding='utf8').replace("'payment_delay_stability'","'supplier_cost_cash_gap'")
a=t.index('def payment_pool(');b=t.index('def history(',a)
t=t[:a]+'''def financial_pool(p,day):
    cols=['fin_c_paid_goods_s','p_income_oper_cost','prior64_balance_total_assets','acct_payable','accounts_pay']
    payable=p.acct_payable.combine_first(p.accounts_pay)
    previous=p.end_date-pd.DateOffset(years=1)
    v=(p.f57_source_nonfinancial&~p.industry_name.fillna('').str.contains('银行|证券|保险|多元金融')&p.fin_c_paid_goods_s.ge(0)&p.p_income_oper_cost.ge(0)&p.prior64_balance_total_assets.gt(0)&payable.notna()&payable.ge(0)&p.fin_available.le(day)&p.p_income_available.le(day)&p.balance_detail_visible.lt(day)&p.prior64_balance_visible.lt(day)&p.prior64_balance_fiscal_end.eq(previous)&p.available_at.le(day)&(day-p.end_date).dt.days.between(0,550))
    p=p[v].copy();p['supplier_payable']=payable.loc[p.index]
    return p,{}, {'warmup':False,'financial_fields':['fin_c_paid_goods_s','p_income_oper_cost','supplier_payable','prior64_balance_total_assets'],'fiscal_join':'exact current end_date, previous-year assets; own visible/available dates checked'}
''' +t[b:]
t=t.replace('return payment_pool(p,day,ev)','return financial_pool(p,day)')
# Source peer panel keeps the final eligible name set. Assert no second-pass exclusion
# before declaring it final, rather than silently changing peer membership.
t=t.replace("p=p.iloc[np.flatnonzero(keep2)].copy();fields=", "assert keep2.all(), 'peer final-panel requires recomputation after source-mask removal';p=p.iloc[np.flatnonzero(keep2)].copy();fields=")
(dst/'sources_v2.py').write_text(t,encoding='utf8')
t=(dst/'policy.py').read_text(encoding='utf8').replace('from sources import *','from sources_v2 import *')
t=t.replace("p['candidate_raw']=-p.payment_lag_std;p['control_raw']=-p.payment_lag_mean;p['parent_raw']=p.paid_yield_1y;p['extra_raw']=-p.payment_lag_max", "asset=p.prior64_balance_total_assets;p['candidate_raw']=(p.p_income_oper_cost-p.fin_c_paid_goods_s)/asset;p['control_raw']=-p.fin_c_paid_goods_s/asset;p['parent_raw']=-p.p_income_oper_cost/asset;p['extra_raw']=p.supplier_payable/asset")
t=t.replace("p['control_raw']=-np.nanmean(np.where(v,np.abs(delta),np.nan),axis=0)","p['control_raw']=np.nansum(np.where(v,np.log1p(delta),np.nan),axis=0)")
t=t.replace("if key==KEYS[3]:used.update({'payment_years':state['historical_years'],'known_payment_events':r.payment_dates})", "if key==KEYS[3]:used.update({'current_fiscal_end':r.end_date,'income_visible':r.p_income_visible,'income_available':r.p_income_available,'cash_visible':r.fin_visible,'cash_available':r.fin_available,'balance_visible':r.balance_detail_visible,'previous_asset_fiscal_end':r.prior64_balance_fiscal_end,'previous_asset_visible':r.prior64_balance_visible})")
(dst/'policy_v2.py').write_text(t,encoding='utf8')
t=(dst/'source_audit.py').read_text(encoding='utf8').replace('from sources import *','from sources_v2 import *')
t=t.replace("if key==KEYS[3]:row.update({'payment_events_min':int(p.payment_events.min()),'payment_lag_std_range':[float(p.payment_lag_std.min()),float(p.payment_lag_std.max())],'payment_lag_mean_range':[float(p.payment_lag_mean.min()),float(p.payment_lag_mean.max())]})", "if key==KEYS[3]:row.update({'cash_paid_range':[float(p.fin_c_paid_goods_s.min()),float(p.fin_c_paid_goods_s.max())],'accounting_cost_range':[float(p.p_income_oper_cost.min()),float(p.p_income_oper_cost.max())],'prior_assets_positive':bool(p.prior64_balance_total_assets.gt(0).all())})")
t=t.replace("OUT/'source-audit.json'","OUT/'source-audit-v2.json'")
(dst/'source_audit_v2.py').write_text(t,encoding='utf8')
write_json(OUT/'pretarget-revision.json',{'removed':'payment_delay_stability','reason':'all ex-to-pay mean/std lags exactly0 in all17 common pools; source gating rather than code-tie targets; no accounts or targets generated','retained_v1_refs':[{'path':str(dst/n),'sha256':file_hash(dst/n)} for n in ('sources.py','policy.py','source_audit.py')],'replaced_with':'supplier_cost_cash_gap','economic_change':'same-fiscal operating accounting cost versus purchasing goods/services cash paid; not exact cash cost reconciliation, distinct from receipt-goods spread and income margin','credit_control_change':'necessary cumulative report balance change instead of mean absolute delta; continuous path longest run vs decline frequency and cumulative trend'})
print('v1 kept; v2 supplier-accounting/cash mismatch replaces source-degenerate04 before targets',flush=True)
