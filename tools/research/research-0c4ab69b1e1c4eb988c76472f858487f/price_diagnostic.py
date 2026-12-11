"""Describe selected frozen price/amount features, no alternate targets or accounts."""
import argparse
import numpy as np
import pandas as pd
from quant_research.adapters.storage import read_json,write_json
from study import adapter,OUT,policy

def main(item):
    key=policy.KEYS[int(item[-2:])-1];assert key in policy.KEYS[2:]
    a=adapter();f,ev,amount,same=policy.load(a);q=pd.read_parquet(OUT/'quarter-source.parquet')
    states=read_json(OUT/'target-preflight.json')[item]['formation_states']['candidate'];rows=[]
    for state in states:
        if state['warmup']:continue
        day=pd.Timestamp(state['formation']);p,_=policy.pool(key,f,day,ev,a,amount,same,q)
        p=p.set_index('ts_code').loc[state['selected']].reset_index()
        z,idx,v,r,A,pairs=policy.price_pool(p,day,a,ev,amount,same,amount_needed=key!=policy.KEYS[3])
        for j,src in z.iterrows():
            valid=v[:,j];rr=r[valid,j];aa=A[valid,j]
            rec={'formation':state['formation'],'ts_code':src.ts_code,'native_window_sessions':len(idx),'valid_sessions':int(valid.sum()),'actual_adjacent_pairs':int(pairs[:,j].sum()),
              'window_start':str(a.market.calendar[idx[0]].date()),'window_end':str(a.market.calendar[idx[-1]].date()),
              'frozen_raw_features':{n:float(src[n+'_raw']) for n in ('candidate','control','parent','extra')}}
            if key!=policy.KEYS[3]:
                rec.update({'minimum_amount_cny':float(aa.min()),'maximum_amount_cny':float(aa.max()),'mean_amount_cny':float(aa.mean()),'maximum_amount_share':float(aa.max()/aa.sum()),'absolute_log_return_max':float(np.abs(rr).max())})
            if key==policy.KEYS[4]:
                x=np.log(aa);y=np.abs(rr);largest=int(y.argmax());keep=np.arange(len(y))!=largest
                rec.update({'frozen_pearson':float(np.corrcoef(x,y)[0,1]),'largest_abs_move_date':str(a.market.calendar[idx[valid][largest]].date()),
                  'source_only_pearson_without_largest_abs_move':float(np.corrcoef(x[keep],y[keep])[0,1])})
                assert abs(rec['frozen_pearson']-rec['frozen_raw_features']['candidate'])<1e-10
            rows.append(rec)
    detail={'scope':'Repeated selected formation records; original source windows/raw features. Largest-move removal only describes outlier sensitivity, never reranks, forms targets, earns returns or counts a candidate.', 'item_id':item,'formed_stock_records':len(rows),'records':rows}
    if key==policy.KEYS[4]:
        gaps=[r['frozen_pearson']-r['source_only_pearson_without_largest_abs_move'] for r in rows]
        detail['outlier_sensitivity']={'mean_signed_pearson_difference':float(np.mean(gaps)),'mean_absolute_pearson_difference':float(np.mean(np.abs(gaps))),'maximum_absolute_pearson_difference':float(np.max(np.abs(gaps)))}
    write_json(OUT/'analysis'/item/'price-source-diagnostic.json',detail)
    print(item,len(rows),'frozen selected price/amount source records verified',detail.get('outlier_sensitivity',''),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('item');main(p.parse_args().item)
