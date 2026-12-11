from sources import *
from quant_research.adapters.storage import write_json,file_hash
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,m=load(a);rows=[];details=[]
for day in a.evaluation_sessions[::60]:
    for k in KEYS:
        p,z,state=eligible(f,day,ev,a,A,same,m,k);row={'key':k,'formation':str(day.date()),'common_pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),**state}
        assert len(p)>=40 and row['industry_capacity']>=10,(k,day,row)
        if k in KEYS[1:4]:
            fields={KEYS[1]:['cash74_n_cashflow_act','cash74_recp_tax_rends','cash74_visible','cash74_available'],KEYS[2]:['fin_c_cash_equ_end_period','p_balance_money_cap','fin_visible','fin_available','p_balance_visible','p_balance_available'],KEYS[3]:['fin_n_cashflow_act','fin_c_recp_cap_contrib','fin_visible','fin_available']}[k]
            d=p[['ts_code','end_date','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible','available_at',*fields]].copy();d['formation']=day;d['key']=k;details.append(d)
            if k==KEYS[1]:row.update({'positive_tax_rows':int(p.cash74_recp_tax_rends.gt(0).sum()),'zero_tax_rows':int(p.cash74_recp_tax_rends.eq(0).sum())})
            if k==KEYS[2]:row.update({'CE_below_M':int((p.fin_c_cash_equ_end_period<p.p_balance_money_cap).sum()),'CE_above_M':int((p.fin_c_cash_equ_end_period>p.p_balance_money_cap).sum()),'CE_equals_M':int(p.fin_c_cash_equ_end_period.eq(p.p_balance_money_cap).sum())})
            if k==KEYS[3]:row.update({'positive_capital_rows':int(p.fin_c_recp_cap_contrib.gt(0).sum()),'zero_capital_rows':int(p.fin_c_recp_cap_contrib.eq(0).sum())})
        elif not state['warmup']:
            if k==KEYS[0]:
                d=np.maximum(-z['margin_logchange'],0);s=np.nansum(d,axis=0);conc=np.nansum(d*d,axis=0)/s**2
                row.update({'decline_days_min':int((z['valid']&(z['margin_logchange']<0)).sum(0).min()),'HHI_min':float(conc.min()),'HHI_max':float(conc.max()),'exact_unique_HHI':int(len(np.unique(conc)))})
            else:row.update({'positive_peer_min':int((z['valid']&(z['peer']>0)).sum(0).min()),'negative_peer_min':int((z['valid']&(z['peer']<0)).sum(0).min())})
        rows.append(row);print(k,day.date(),len(p),row.get('positive_tax_rows'),row.get('positive_capital_rows'),flush=True)
pd.concat(details,ignore_index=True).to_parquet(OUT/'financial-common-proof.parquet',index=False)
write_json(OUT/'source-audit-v1.json',{'rows':rows,'financial_proof_ref':{'path':str(OUT/'financial-common-proof.parquet'),'sha256':file_hash(OUT/'financial-common-proof.parquet')},'cashcomponents_audit_ref':{'path':str(OUT/'cashcomponents-frame-audit.json'),'sha256':file_hash(OUT/'cashcomponents-frame-audit.json')},'ranking_generated':False,'targets_generated':False,'returns_observed':False,'source_only':True})
print('allfive actualcommon source masks pass beforetargets',flush=True)
