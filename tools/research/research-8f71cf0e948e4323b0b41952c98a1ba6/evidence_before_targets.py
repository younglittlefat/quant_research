"""Read actual predecessor campaign originals and unranked input diagnostics."""
from sources import *
from quant_research.adapters.central import CentralStore
from quant_research.adapters.storage import read_json,write_json,file_hash
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
s=CentralStore();refs=[]
prior=Path('D:/quant-research-cleanup/20261002/fire-ten-rounds/quant-research-fire-ten-20261002-08/artifacts/research-sessions/research-31231ff314a84afaa4bb40fb610b9a4b/campaign')
for i in range(1,6):
    item=f'FIRE76-{i:02}';p=prior/item/'bank_fire_cashflow'
    for hint in [p/'plan.json',p/'items'/item/'result.json']:
        sha=file_hash(hint);raw=s.resolve(sha);assert file_hash(raw)==sha
        d=OUT/'history/previous-campaign'/item/hint.name;d.parent.mkdir(parents=True,exist_ok=True);d.write_bytes(raw.read_bytes())
        v=read_json(d);refs.append({'original':str(hint),'sha256':sha,'restored':str(d),'keys':list(v)})
        print(item,hint.name,sha,list(v),flush=True)
write_json(OUT/'history-previous-campaign-originals.json',{'previous_run':'research-31231ff314a84afaa4bb40fb610b9a4b','actual_campaigns':refs,'trial_count':0,'reason':'latest completed comparison records are five native campaigns, no independently registered trials'})
l=ledger();status=l.status();mandate=l.mandate(status['state']);write_json(OUT/'mandate-before-targets.json',mandate)
print('ACTUAL MANDATE',mandate,flush=True)
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[]
for key in KEYS[1:]:
 for day in a.evaluation_sessions[::60]:
    p,_,st=eligible(f,day,ev,a,A,same,C,key)
    z={'key':key,'formation':str(day.date()),'pool':len(p),'targets_generated':False}
    if key==KEYS[1]:
        net=p.cash76_c_recp_return_invest+p.cash76_invest_loss;zero=p[net.eq(0)]
        z['zero_net_platform']={'rows':len(zero),'industry_capacity':int(zero.groupby('industry').size().clip(upper=2).sum()),'industries':zero.industry_name.value_counts().to_dict(),'selection_rule':'pure equal primary scores use code ascending and industry max2; no cash realization priority'}
    if key!=KEYS[4]:
        z['assets']={'unit':'CNY','positive':bool(p.prior64_balance_total_assets.gt(0).all()),'exact_previous':bool(p.prior64_balance_fiscal_end.eq(p.end_date-pd.DateOffset(years=1)).all()),'visible_max':str(p.prior64_balance_visible.max())}
        cols=['available_at','end_date','prior64_balance_fiscal_end','prior64_balance_total_assets','prior64_balance_visible','industry_name','ts_code']
        if key==KEYS[3]:cols+=['p_cash_visible','p_cash_available','prior_p_cash_visible','prior_p_cash_available','prior_p_cash_fiscal_end','p_cash_c_paid_for_taxes','prior_p_cash_c_paid_for_taxes','p_cash_n_cashflow_act','prior_p_cash_n_cashflow_act']
        else:
            cols+=['cash76_ann_date','cash76_f_ann_date','cash76_visible','cash76_available','cash76_comp_type',*['cash76_'+c for c in FIELD_SETS[key]]]
            if key==KEYS[2]:cols+=['prior77_cash76_ann_date','prior77_cash76_f_ann_date','prior77_cash76_visible','prior77_cash76_available','prior77_fiscal_end','prior77_cash76_loss_fv_chg']
        z['code_ascending_source_samples']=p.sort_values('ts_code').head(3)[cols].to_dict('records')
        if key in (KEYS[1],KEYS[2]):
            nz=p.cash75_n_cashflow_act.ne(0)&p.cash75_n_cashflow_act.notna()
            z['CNY_anchor']={'prior_current_CFO_equal':int(p.cash76_n_cashflow_act.eq(p.cash75_n_cashflow_act).sum()),'nonzero_ratios_median':float((p.loc[nz,'cash76_n_cashflow_act']/p.loc[nz,'cash75_n_cashflow_act']).median()),'field_units':'same monetary cashflow statement CNY'}
    rows.append(z)
write_json(OUT/'input-detail-v1.json',{'source_frame':reference(OUT/'source-frame-v4.parquet'),'rows':rows,'rankings_generated':False,'returns_observed':False})
print('ZERO PLATFORMS',[(r['formation'],r.get('zero_net_platform'))for r in rows if r['key']==KEYS[1]],flush=True)
