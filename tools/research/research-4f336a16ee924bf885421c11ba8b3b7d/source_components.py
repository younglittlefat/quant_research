from policy import *
from quant_research.adapters.storage import write_json
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[];details=[]
asset=stocks.annual_source(a.context.snapshot('stocks'),'balance_detail',['total_assets']).copy();asset['previous_fiscal']=asset.end_date;asset.end_date+=pd.DateOffset(years=1)
for day in a.evaluation_sessions[::60]:
    for key in KEYS:
        p,state=pool(key,f,day,ev,a,A,same,C)
        if state['warmup']:continue
        roles=['candidate',*CONTROLS[key]];row={'key':key,'formation':str(day.date()),'pool':len(p),'finite_roles':{r:int(p[r+'_raw'].notna().sum())for r in roles},'exact_unique_raw':{r:int(p[r+'_raw'].nunique())for r in roles}}
        if key in(KEYS[1],KEYS[4]):
            j=p.merge(asset[['ts_code','end_date','previous_fiscal','balance_detail_visible','total_assets']],on=['ts_code','end_date'],how='left',validate='many_to_one',suffixes=('','_raw'))
            assert j.prior64_balance_total_assets.eq(j.total_assets_raw).all() and j.prior64_balance_fiscal_end.eq(j.previous_fiscal).all() and j.prior64_balance_visible.eq(j.balance_detail_visible_raw).all()
            row['previous_asset_raw_exact_value_year_visible']=True
        if key==KEYS[0]:
            assert np.all(p.conditional_entropy<=p.unconditional_entropy+1e-12)
            row['conditional_entropy_bits_range']=[float(p.conditional_entropy.min()),float(p.conditional_entropy.max())];row['gap_Hminus_Hconditional_range']=[float((p.unconditional_entropy-p.conditional_entropy).min()),float((p.unconditional_entropy-p.conditional_entropy).max())];row['whole_sign_inversion_invariant']=True;row['sign_zero_handling']=state['zero_sign_policy']
        if key==KEYS[2]:
            pp,z,_=eligible(f,day,ev,a,A,same,C,key);assert pp.ts_code.tolist()==p.ts_code.tolist();err=[]
            for j in range(len(p)):
                v=z['valid'][:,j];x=np.column_stack([np.ones(v.sum()),z['sector'][v,j],z['broad'][v,j]]);coef=np.linalg.lstsq(x,z['return'][v,j],rcond=None)[0]
                err.append(abs(coef[1]+float(p.candidate_raw.iloc[j])))
            assert max(err)<1e-9,(day,max(err));row['closedform_vs_jointOLS_max_error']=max(err);row['tolerance']=1e-9;row['max_standardized_condition']=state['max_standardized_factor_condition']
        if key==KEYS[3]:row['zero_fraction_range']=[float(p.zero_return_fraction.min()),float(p.zero_return_fraction.max())]
        df=p[['ts_code','industry_name',*[r+'_raw'for r in roles]]].copy();df['key']=key;df['formation']=day;details.append(df);rows.append(row)
pd.concat(details).to_parquet(OUT/'source-components.parquet',index=False)
write_json(OUT/'source-components.json',{'rows':rows,'detail_ref':reference(OUT/'source-components.parquet'),'source_rules_ref':reference(Path(__file__).with_name('sources.py')),'policy_ref':reference(Path(__file__).with_name('policy.py')),'source_audit_ref':reference(OUT/'source-audit-v2.json'),'rankings_generated':False,'targets_generated':False,'returns_observed':False,'scope':'Feature/algebra/sourceidentification check only; no portfolioselection or candidateeconomicreturn inspected. OLSfloat diagnostic tolerance not bit identity.'})
print('FIRE75 source component proof',len(rows),flush=True)
