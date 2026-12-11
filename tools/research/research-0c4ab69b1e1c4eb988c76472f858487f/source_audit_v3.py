from pathlib import Path
import pandas as pd
import numpy as np
from source_rules import ROOT,RUN,OUT,old,load,floor,quarterly,quarter_pool,price_pool
from quant_research.adapters.storage import write_json
from quant_research.lanes.adapters import Context
from quant_research.lanes.fire_complements import FIRERound6
a=FIRERound6(Context(Path('D:/bt_shared_data/quant_research/round5-fire-snapshots-v3'),initial_cash=1e6))
f,ev,amount,same=load(a);q=quarterly(a);q.to_parquet(OUT/'quarter-source.parquet',index=False)
days=pd.DatetimeIndex(sorted(f.formation_date.unique()));days=days[(days>=a.start)&(days<=a.end)][::12]
rows=[]
for day in days:
    p=old.prior._base_pool(f,day,ev);fin=floor(p,day);small=fin[fin.close_price*100<=23000.]
    native,idx,nv,nr,_,npairs=price_pool(p,day,a,ev,amount,same)
    risk=small[small.ts_code.isin(native.ts_code)]
    am,_,av,ar,aa,apairs=price_pool(p,day,a,ev,amount,same,amount_needed=True)
    qp=quarter_pool(p,day,q)
    def size(x):return {'stocks':len(x),'capacity2':int(x.groupby('industry').size().clip(upper=2).sum())}
    rows.append({'formation':str(day.date()),'annual_floor':size(fin),'minimum_lot_fcf':size(small),'fcf_native120_common':size(risk),'serial_native120_common':size(native),'amount120_common':size(am),'quarter_common':size(qp),'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(day.date()),'actual_native_valid_min':int(nv.sum(axis=0).min()) if len(native) else None,'actual_native_pair_min':int(npairs.sum(axis=0).min()) if len(native) else None,'amount_valid_min':int(av.sum(axis=0).min()) if len(am) else None,'quarter_latest_ends':sorted(set(qp.quarter_latest.dt.strftime('%Y-%m-%d'))),'quarter_latest_age_max':int((day-qp.quarter_latest).dt.days.max()),'quarter_asset_report_ends':sorted(set(qp.end_date.dt.strftime('%Y-%m-%d'))),'quarter_annual_asset_source_available':bool(qp.available_at.le(day).all()&qp.balance_detail_visible.le(day).all()),'negative_four_quarter_sum_count':int(qp.quarter_sum.lt(0).sum()),'four_quarter_allnonnegative_count':int(qp.quarter_negative_sum.eq(0).sum())})
    assert len(small)>=40 and len(qp)>=40 and size(qp)['capacity2']>=10
    if day>=pd.Timestamp('2022-07-06'):assert min(len(native),len(risk),len(am))>=40
    print(rows[-1],flush=True)
write_json(OUT/'source-audit-v3.json',{'run_id':RUN,'targets_generated':False,'rankings_generated':False,'returns_observed':False,'rows':rows,'source_identities':a.sources,'minimum_weight_lot':'2.5% of1m nominal times92%=23000 CNY formation-mark limit; native actual next open and later holdings still checked','quarter_rule':'report_type1 annual/YTD current-vintage latest row perissuer/end selected by visible/update flag; no older revision fallback; max(ann,f_ann) next native session; Q1 itself Q2/Q3/Q4 minus immediate same-year preceding cumulative; all4 consecutive derived quarters have allinput available<=formation; negative capex differences conservatively excluded as potential scope/revision issue, negative CFO/FCF retained; most recent visible end at most200 natural days old','quarter_asset_denominator':'current valid original annual balance total_assets at p.end_date, visible/available<=formation and age<=550; controls same divisor; no assertion newest quarterly assets','amount_rule':'actual source amount*1000 CNY on same close/volume native cells; first2 formations insufficient actual120-session source, common paid-yield warmup only for amount models','native_close_rule':'01/04 use native close independently of amount; perissuer90valid/60adjacent pairs;01 actual ten-name common-date matrix checked afterdirection approval; no high/low requirement','pit':'current vendor revisions uncertified firstPIT; exposed2022—2025; no2019 admission/independent confirmation','withdrawn':['capital cash subtraction cannot identify financing dependence','high/low absent'], 'input_refs':['source-frame-v1.parquet','source-actions-v1.parquet','quarter-source.parquet']})
