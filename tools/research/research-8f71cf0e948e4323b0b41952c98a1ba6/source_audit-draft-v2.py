from sources import *
from quant_research.adapters.storage import write_json,read_json,file_hash
from quant_research.continuity.session import reference
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
from quant_research.adapters.central import CentralStore
import re
a=FIRERound6(Context(SNAPSHOTS,initial_cash=1e6));f,ev,A,same,C=load(a);rows=[];parts=[]
for key in KEYS:
    for day in a.evaluation_sessions[::60]:
        p,z,st=eligible(f,day,ev,a,A,same,C,key)
        fields=['cash76_'+c for c in FIELD_SETS.get(key,[])] if key in FIELD_SETS else (['p_cash_c_paid_for_taxes','prior_p_cash_c_paid_for_taxes','p_cash_n_cashflow_act','prior_p_cash_n_cashflow_act'] if key==KEYS[3] else [f'annual{i}' for i in range(3)] if key==KEYS[4] else [])
        stat={c:{'nonnull':int(p[c].notna().sum()),'zero':int(p[c].eq(0).sum()),'negative':int(p[c].lt(0).sum()),'positive':int(p[c].gt(0).sum())}for c in fields}
        row={'key':key,'formation':str(day.date()),'pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'industry_labels':p.industry_name.value_counts().to_dict(),**st,'field_stats':stat};rows.append(row)
        parts.append(p.assign(source_key=key))
    rs=[r for r in rows if r['key']==key];print(key,'pool',min(r['pool']for r in rs),max(r['pool']for r in rs),'capacity',min(r['industry_capacity']for r in rs),flush=True)
    if key==KEYS[2]:print('lease positive',[(r['formation'],r['field_stats']['cash76_fa_fnc_leases']['positive'])for r in rs],flush=True)
pd.concat(parts).to_parquet(OUT/'source-common-pool-v1.parquet',index=False)
write_json(OUT/'source-audit-v1.json',{'run':RUN,'source_ref':reference(OUT/'source-frame-v3.parquet'),'rows':rows,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'coverage':'sourcecompanyformation/publication coverage notstatisticalpower orfills'})
sem=read_json(OUT/'source-semantics.json');raw=CentralStore().resolve(sem['raw_ref']['sha256']);assert file_hash(raw)==sem['raw_ref']['sha256'];dest=OUT/'documentation/cashflow44.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());body=re.sub('<[^>]+>',' ',raw.read_text(encoding='utf-8'))
fields=sorted(set(sum(FIELD_SETS.values(),[])+['c_paid_for_taxes']));contexts={c:body[max(0,body.find(c)-25):body.find(c)+210]for c in fields};assert all(body.find(c)>=0 for c in fields)
write_json(OUT/'source-semantics77.json',{'official_url':'https://tushare.pro/document/2?doc_id=44','raw_ref':reference(dest),'contexts':contexts,'unit':'cashflow amount CNY; declared fa_fnc_leases financinglease fixedassets supplemental noncashitem not cashpayment/liabilitytotal','investment_gap':'invest_loss signed indirectadjustment; negative typicallyprofit; cashreturn receivedinvestmentincome scope/timing notidentical','cash_tax':'various taxes paid not exclusively corporateincometax; absoluteannualchange nottaxuncertaintyproof','source_calls':0,'vintage':'reused20261003currentvendor annualtype1 firstPITuncertified','targets_generated':False,'returns_observed':False})
for c,x in contexts.items():print(c,x,flush=True)
