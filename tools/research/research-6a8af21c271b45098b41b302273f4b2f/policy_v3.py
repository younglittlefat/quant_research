"""FIRE69 declarative policy. Target entry remains uncalled before parent review."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
from quant_research.lanes import stocks
from source_audit import financial_pool

ROOT=Path(__file__).resolve().parents[3]
RUN='research-6a8af21c271b45098b41b302273f4b2f'
OUT=ROOT/'artifacts/research-sessions'/RUN
spec=importlib.util.spec_from_file_location('fire68_parent_for_fire69',ROOT/'tools/research/research-c5ede6d6e26342ce89d883fe4368189f/policy.py')
old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
BONDS=old.BONDS
KEYS=('filing_refresh','capital_cash_sleeves','negative_amount_impact','signed_amount','payroll_increment')
ROLES={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}

def sources(adapter):
    return pd.read_parquet(OUT/'source-frame-v1.parquet'),pd.read_parquet(OUT/'source-actions-v1.parquet')

def amount_source(adapter):
    q=adapter.context.snapshot('stocks').table('quotes').copy();q.trade_date=pd.to_datetime(q.trade_date)
    def matrix(name):return q.pivot(index='trade_date',columns='ts_code',values=name).reindex(index=adapter.market.calendar,columns=adapter.market.codes).to_numpy(float)
    amount=matrix('amount')*1000.
    same=np.isclose(matrix('close'),adapter.market.arrays['close'],atol=1e-6,rtol=1e-6)&np.isclose(matrix('volume'),adapter.market.arrays['volume'],atol=1e-5,rtol=1e-6)
    assert not np.any(np.isfinite(amount)&(amount>0)&~same),'available raw turnover must match native quotes'
    return amount,same

def _rank(p,cols,score):
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[cols].notna().all(axis=1)].copy()
    assert len(p)>=40 and int(p.groupby('industry').size().clip(upper=2).sum())>=10
    if score:
        for c in cols:p[c.replace('_raw','_score')]=stocks.residual_score(p,p[c])
    return p

def floor_pool(frame,day,events,score=True):
    p=financial_pool(old.prior._base_pool(frame,day,events),day)
    p['current_fcf']=(p.fin_n_cashflow_act-p.fin_c_pay_acq_const_fiolta)/p.total_assets
    p['prior_fcf']=(p.prior_fin_n_cashflow_act-p.prior_fin_c_pay_acq_const_fiolta)/p.prior64_balance_total_assets
    p['floor_raw']=np.minimum(p.current_fcf,p.prior_fcf)
    return _rank(p,['floor_raw'],score)

def pool(key,frame,day,events,market,amount,same,score=True):
    if key==KEYS[0]:
        p=floor_pool(frame,day,events,score)
        return p,{'warmup':False}
    if key==KEYS[1]:
        wide=floor_pool(frame,day,events,score=False)
        cash=old.f65._annual_cash(old.prior._base_pool(frame,day,events),day,events)
        p=wide.merge(cash[['ts_code','cash_season','cash_mean']],on='ts_code',how='inner',validate='one_to_one')
        p=p[p.close_price*100<=23000.].copy()
        p=_rank(p,['floor_raw'],score)
        return p,{'warmup':False,'lot_cap_cny':23000.}
    if key in (KEYS[2],KEYS[3]):
        p=old.prior._base_pool(frame,day,events)
        if day<pd.Timestamp('2022-07-06'):
            p['candidate_raw']=p.paid_yield_1y
            for role in ('control','parent','extra'):p[role+'_raw']=p.paid_yield_1y
            return _rank(p,[r+'_raw' for r in ('candidate','control','parent','extra')],False),{'warmup':True}
        idx,js,valid,gap,intra,daily=old.prior._history(market,p,day,120,old.prior._exclusions(events))
        amo=amount[np.ix_(idx,js)]
        valid=valid&np.isfinite(amo)&(amo>0)&same[np.ix_(idx,js)]
        negative=valid&(daily<0);positive=valid&(daily>0)
        count=valid.sum(axis=0);neg=negative.sum(axis=0);pos=positive.sum(axis=0)
        keep=(count>=90)&(neg>=20)&(pos>=20)
        p=p[keep].copy();valid=valid[:,keep];daily=daily[:,keep];amo=amo[:,keep]
        negative=negative[:,keep];count=count[keep];neg=neg[keep];pos=pos[keep]
        raw=np.where(valid,daily,np.nan);cash=np.where(valid,amo,np.nan)
        if key==KEYS[2]:
            p['candidate_raw']=-np.nansum(np.where(negative,abs(raw)/cash,0),axis=0)/neg
            p['control_raw']=-np.nanmean(abs(raw)/cash,axis=0)
            p['parent_raw']=-np.nansum(np.where(negative,abs(raw),0),axis=0)/neg
            p['extra_raw']=np.nanmean(cash,axis=0)
        else:
            p['candidate_raw']=np.nansum(np.sign(raw)*cash,axis=0)/np.nansum(cash,axis=0)
            p['control_raw']=np.nansum(raw,axis=0)
            p['parent_raw']=np.nanmean(cash,axis=0)
            p['extra_raw']=(pos-neg)/count
        p=_rank(p,[r+'_raw' for r in ('candidate','control','parent','extra')],score)
        return p,{'warmup':False,'calendar_start':str(market.calendar[idx[0]].date()),'calendar_end':str(day.date()),'window_sessions':120,'min_valid_gate':90,'negative_and_positive_gate':20}
    if key==KEYS[4]:
        p=floor_pool(frame,day,events,score=False)
        cols=['fin_c_fr_sale_sg','prior_fin_c_fr_sale_sg','fin_c_paid_to_for_empl','prior_fin_c_paid_to_for_empl']
        p=p[p[cols].notna().all(axis=1)&p.fin_c_fr_sale_sg.gt(0)&p.prior_fin_c_fr_sale_sg.gt(0)&p.fin_c_paid_to_for_empl.ge(0)&p.prior_fin_c_paid_to_for_empl.ge(0)].copy()
        receipts=p.fin_c_fr_sale_sg-p.prior_fin_c_fr_sale_sg
        payroll=p.fin_c_paid_to_for_empl-p.prior_fin_c_paid_to_for_empl
        p['candidate_raw']=(receipts-payroll)/p.prior64_balance_total_assets
        p['control_raw']=receipts/p.prior64_balance_total_assets
        p['parent_raw']=-payroll/p.prior64_balance_total_assets
        p['extra_raw']=(p.fin_n_cashflow_act-p.prior_fin_n_cashflow_act)/p.prior64_balance_total_assets
        p=_rank(p,[r+'_raw' for r in ('candidate','control','parent','extra')],score)
        return p,{'warmup':False,'negative_receipts_increment_count':int((receipts<0).sum()),'negative_payroll_increment_count':int((payroll<0).sum())}
    raise KeyError(key)

def info(row):
    return {'economic':(str(row.end_date.date()),str(row.prior_fin_fiscal_end.date()),str(row.prior64_balance_fiscal_end.date()),float(row.fin_n_cashflow_act),float(row.fin_c_pay_acq_const_fiolta),float(row.total_assets),float(row.prior_fin_n_cashflow_act),float(row.prior_fin_c_pay_acq_const_fiolta),float(row.prior64_balance_total_assets)),
            'source_visible':(str(row.fin_visible),str(row.fin_available),str(row.balance_detail_visible),str(row.prior_fin_visible),str(row.prior_fin_available),str(row.prior64_balance_visible))}

def retain_choose(p,previous,mode,reverse=False):
    score='floor_score';retained=[];industries={};released=[];mapping={r.ts_code:r for r in p.itertuples()}
    if previous:
        for code in previous['names']:
            row=mapping.get(code)
            if row is None:released.append({'code':code,'reason':'source_or_universe_invalid'});continue
            new=info(row);oldinfo=previous['info'][code]
            changed=new['economic']!=oldinfo['economic']
            if mode=='event' and changed:
                released.append({'code':code,'reason':'new_fiscal_report' if new['economic'][:3]!=oldinfo['economic'][:3] else 'same_fiscal_value_revision'});continue
            if industries.get(row.industry,0)>=2:released.append({'code':code,'reason':'industry_changed_cap_conflict'});continue
            retained.append(code);industries[row.industry]=industries.get(row.industry,0)+1
    filled=[]
    for row in p.sort_values([score,'ts_code'],ascending=[reverse,True]).itertuples():
        if len(retained)+len(filled)==10:break
        if row.ts_code in retained or industries.get(row.industry,0)>=2:continue
        filled.append(row.ts_code);industries[row.industry]=industries.get(row.industry,0)+1
    names=retained+filled;assert len(names)==10
    return names,{'retained':retained,'released':released,'filled':filled,'information':{c:info(mapping[c]) for c in names}}

def choose_six(p,score,reverse=False,tie_score=None):
    sort=[score]+([tie_score] if tie_score else [])+['ts_code']
    asc=[reverse]+([reverse] if tie_score else [])+[True]
    names=[];industries={}
    for row in p.sort_values(sort,ascending=asc).itertuples():
        if industries.get(row.industry,0)>=2:continue
        names.append(row.ts_code);industries[row.industry]=industries.get(row.industry,0)+1
        if len(names)==6:break
    assert len(names)==6
    return names

def targets(adapter,key,direction,frame,events,amount,same,cache):
    role=ROLES[direction]
    base,receipt=stocks.targets(frame,adapter.lane,'paid_price_common',direction=1,end=adapter.end)
    pieces=[];states=[];previous=None
    for day,template in base.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:cache[key,day]=pool(key,frame,day,events,adapter.market,amount,same)
        p,state=cache[key,day];state=dict(state);weights=None;used=p
        if key==KEYS[0]:
            if role in ('candidate','control','reverse'):
                names,event=retain_choose(p,previous,'legal' if role=='control' else 'event',reverse=role=='reverse')
                previous={'names':names,'info':event['information']};state.update(event)
            else:names=old.f64._choose(p,'floor_score' if role=='parent' else 'floor_raw')
            field='floor_raw'
        elif key==KEYS[1]:
            if role=='parent':
                used=floor_pool(frame,day,events);names=old.f64._choose(used,'floor_score')
            elif role in ('candidate','reverse'):
                fcf=choose_six(p,'floor_score',reverse=role=='reverse')
                paid=choose_six(p,'cash_season',reverse=role=='reverse',tie_score='cash_mean')
                names=list(dict.fromkeys(fcf+paid));weights={c:(1./24.)*((c in fcf)+(c in paid)) for c in names}
                assert max(weights.values())<=1./12.+1e-12 and abs(sum(weights.values())-.5)<1e-12
                industry={c:p.set_index('ts_code').loc[c,'industry'] for c in names}
                iw={i:sum(weights[c] for c in names if industry[c]==i) for i in set(industry.values())}
                assert max(iw.values())<=1./6.+1e-12
                state.update({'floor_names':fcf,'cash_names':paid,'overlap_names':sorted(set(fcf)&set(paid)),'combined_stock_count':len(names),'industry_target_weights':iw})
            else:names=choose_six(p,'floor_score' if role=='control' else 'cash_season',tie_score='cash_mean' if role=='extra' else None)
            if role in ('control','extra'):weights={c:1./12. for c in names}
            field='floor_raw'
        elif state['warmup']:
            names=old.f64._choose(p,'candidate_raw');field='candidate_raw'
        else:
            field='candidate_score' if role=='reverse' else role+'_score'
            names=old.f64._choose(p,field,reverse=role=='reverse')
        rows=old.f64._stock_rows(used,day,names,template,field,weights=weights)
        pieces.append(rows);states.append({'formation':str(day.date()),'role':role,'source_pool':len(used),'selected':names,'stock_weights':{c:float(rows.loc[rows.ts_code.eq(c),'target_weight'].iloc[0]) for c in names},**state})
    table=pd.concat(pieces,ignore_index=True).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    signal_start='2022-07-06' if key in (KEYS[2],KEYS[3]) else '2022-01-04'
    details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60','implementation':{'version':2,'signal_start':signal_start,'required_instruments':list(BONDS),'participation':{c:'holding' for c in BONDS}}}
    return table,details,states
