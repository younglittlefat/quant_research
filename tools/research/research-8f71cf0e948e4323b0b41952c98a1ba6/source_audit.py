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
        if key==KEYS[2]:fields+=['prior77_cash76_loss_fv_chg']
        stat={c:{'nonnull':int(p[c].notna().sum()),'zero':int(p[c].eq(0).sum()),'negative':int(p[c].lt(0).sum()),'positive':int(p[c].gt(0).sum())}for c in fields}
        if key==KEYS[1]:
            c=p.cash76_c_recp_return_invest;s=p.cash76_invest_loss
            st['investment_semantics']={'bothzero':int((c.eq(0)&s.eq(0)).sum()),'oppositesign':int((c*s<0).sum()),'exactnonzero_cancellation':int((c.add(s).eq(0)&c.abs().add(s.abs()).gt(0)).sum()),'gross_nonzero':int(c.abs().add(s.abs()).gt(0).sum())}
        if key==KEYS[2]:
            c=p.cash76_loss_fv_chg;pr=p.prior77_cash76_loss_fv_chg
            st['fairvalue_semantics']={'bothzero':int((c.eq(0)&pr.eq(0)).sum()),'either_nonzero':int((c.ne(0)|pr.ne(0)).sum()),'exact_nochange':int(c.eq(pr).sum()),'changed':int(c.ne(pr).sum()),'oppositesign':int(c.mul(pr).lt(0).sum())}
        if key==KEYS[0] and not st['warmup']:
            v=z['valid'];y=np.where(v,z['return'],np.nan);b=np.where(v,z['broad'],np.nan);qy=np.nanquantile(y,.25,axis=0,method='linear');qb=np.nanquantile(b,.25,axis=0,method='linear');iy=v&(y<qy);ib=v&(b<qb)
            st['tail_source']={'quantile_algorithm':'numpy linear25% commonownvalidmask strict<;exacttiesexcluded','own_tail_count_minmax':[int(iy.sum(0).min()),int(iy.sum(0).max())],'peer_tail_count_minmax':[int(ib.sum(0).min()),int(ib.sum(0).max())],'own_at_quantile':int((v&(y==qy)).sum()),'peer_at_quantile':int((v&(b==qb)).sum()),'joint_count_minmax':[int((iy&ib).sum(0).min()),int((iy&ib).sum(0).max())],'peer_min':int(z['peer_counts'][v].min())}
        if key==KEYS[4]:
            x=p[[f'annual{i}'for i in range(3)]].to_numpy(float)
            st['annual_source']={'weakyear_counts':{str(i):int((x.argmin(1)==i).sum())for i in range(3)},'pool_min_of_sum':float(x.sum(0).min()),'pool_sum_of_min':float(x.min(1).sum()),'complement_gap':float(x.sum(0).min()-x.min(1).sum()),'scope':'unrankedfullsourcepool;notselectedtarget/expectedfuturecash'}
        row={'key':key,'formation':str(day.date()),'pool':len(p),'industry_capacity':int(p.groupby('industry').size().clip(upper=2).sum()),'industry_labels':p.industry_name.value_counts().to_dict(),**st,'field_stats':stat};rows.append(row)
        parts.append(p.assign(source_key=key))
    rs=[r for r in rows if r['key']==key];print(key,'pool',min(r['pool']for r in rs),max(r['pool']for r in rs),'capacity',min(r['industry_capacity']for r in rs),flush=True)
    if key==KEYS[2]:print('fairvalue states',[(r['formation'],r['fairvalue_semantics'])for r in rs],flush=True)
pd.concat(parts).to_parquet(OUT/'source-common-pool-v2.parquet',index=False)
write_json(OUT/'source-audit-v2.json',{'run':RUN,'source_ref':reference(OUT/'source-frame-v4.parquet'),'rows':rows,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'coverage':'sourcecompanyformation/publication coverage notstatisticalpower orfills'})
sem=read_json(OUT/'source-semantics.json');raw=CentralStore().resolve(sem['raw_ref']['sha256']);assert file_hash(raw)==sem['raw_ref']['sha256'];dest=OUT/'documentation/cashflow44.html';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw.read_bytes());body=re.sub('<[^>]+>',' ',raw.read_text(encoding='utf-8'))
fields=sorted(set(sum(FIELD_SETS.values(),[])+['c_paid_for_taxes']));contexts={c:body[max(0,body.find(c)-25):body.find(c)+210]for c in fields};assert all(body.find(c)>=0 for c in fields)
write_json(OUT/'source-semantics77-v2.json',{'official_url':'https://tushare.pro/document/2?doc_id=44','raw_ref':reference(dest),'exact_official_rows':read_json(OUT/'source-supplement-v1.json')['exact_official_rows'],'unit':'cashflow amount CNY; noncashFVloss supplemental indirectadjustment notmarketvolatility/tax','investment_gap':'invest_loss signed indirectadjustment; negative typicallyprofit; cashreturn receivedinvestmentincome scope/timing notidentical','cash_tax':'various taxes paid not exclusively corporateincometax; absoluteannualchange nottaxuncertaintyproof','source_calls':0,'vintage':'reused20261003currentvendor annualtype1 firstPITuncertified','targets_generated':False,'returns_observed':False})
for c,x in contexts.items():print(c,x,flush=True)
