"""FIRE66 frozen-direction policy. Historical descriptive research only."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd
from quant_research.lanes import stocks

ROOT=Path(__file__).resolve().parents[3]
RUN='research-c3e3d6140d88438691572b9ac79dea23'
BONDS=('511010.SH','511260.SH')
KEYS=('season_due_budget','paid_phase','ex_price_recovery','bond_coloss','overnight_downside')
PRIOR=ROOT/'tools/research/research-38381bda386d486ba71bc6c91848bf38/policy_v3.py'
spec=importlib.util.spec_from_file_location('fire65_source_for_fire66',PRIOR)
f65=importlib.util.module_from_spec(spec);spec.loader.exec_module(f65)
f64=f65.f64

def actions(market): return f65.actions(market)
def source_frame(adapter,event_frame):return f65.source_frame(adapter,event_frame)
def adjusted_prices(adapter):return f65.adjusted_prices(adapter)

def _base_pool(frame,day,events,lot_cap=49000.):
    p=f64._common_pool(frame,day)
    undated=events[events.share_ratio.ne(0)&events.ex_date.isna()&
                   (events.record_date.lt(day)|events.pay_date.lt(day)|events.share_available_date.le(day))]
    split_today=events[events.share_ratio.ne(0)&events.ex_date.eq(day)]
    p=p[~p.ts_code.isin(set(undated.ts_code)|set(split_today.ts_code))].copy()
    p=p[p.close_price.gt(0)&p.close_price.mul(100).le(lot_cap)].copy()
    return p

def _season_pool(frame,day,adjusted,sampled,events,lot_cap):
    p=f65._annual_cash(_base_pool(frame,day,events,lot_cap),day,events)
    priced=f65._price_grid(p,day,adjusted,sampled,events,split_only=True)
    if priced is None:
        p['warmup']=True
        p['joint_score']=p.cash_season
    else:
        p=priced
        p['warmup']=False
        p['joint_score']=np.minimum(p.cash_season.rank(method='average',pct=True),
                                    p.grid_max_drawdown.rank(method='average',pct=True))
    assert len(p)>=40,(day,'season pool',len(p))
    return p

def _bond_source_pool(frame,day,adjusted,sampled,events):
    p=_season_pool(frame,day,adjusted,sampled,events,49000.)
    if bool(p.warmup.iloc[0]):return p
    dates=sampled[sampled<=day][-25:]
    assert len(dates)==25
    grid=adjusted[0].reindex(index=dates,columns=p.ts_code)
    keep=(grid.notna()&grid.gt(0)).all(axis=0)
    p=p[p.ts_code.isin(grid.columns[keep])].copy()
    assert len(p)>=40,(day,'bond total-adjusted grid intersection')
    # Rebuild the F65 joint ranking on the actual all-role source intersection.
    p['joint_score']=np.minimum(p.cash_season.rank(method='average',pct=True),
                                p.grid_max_drawdown.rank(method='average',pct=True))
    return p

def _phase_pool(frame,day,events):
    p=f65._annual_cash(_base_pool(frame,day,events),day,events)
    years=(day.year-3,day.year-2,day.year-1)
    valid=events[events.cash_per_share.gt(0)&events.pay_date.lt(day)&
                 events.record_date.notna()&events.ex_date.notna()&
                 events.record_date.le(events.ex_date)&events.ex_date.le(events.pay_date)]
    by_code={c:g for c,g in valid.groupby('ts_code')}
    scores=[]
    for r in p.itertuples():
        group=by_code.get(r.ts_code)
        if group is None:
            scores.append((np.nan,)*3);continue
        full=pd.DatetimeIndex(sorted(group[group.pay_date.dt.year.isin(years)].pay_date.unique()))
        recent=pd.DatetimeIndex(sorted(group.pay_date.unique()))
        if (len(full)<3 or not all((full.year==y).any() for y in years) or not len(recent)):
            scores.append((np.nan,)*3);continue
        gaps=np.diff(full.to_numpy(dtype='datetime64[D]')).astype('timedelta64[D]').astype(int)
        gaps=gaps[gaps>0]
        if len(gaps)<2:
            scores.append((np.nan,)*3);continue
        g=float(np.median(gaps)); a=float((day-recent[-1]).days)
        if not (g>0 and a>0):
            scores.append((np.nan,)*3);continue
        # F65/F51 parent includes fixed three-year window endpoints by contract.
        boundaries=[pd.Timestamp(year=years[0],month=1,day=1),*full,
                    pd.Timestamp(year=years[-1],month=12,day=31)]
        full_gaps=np.diff(np.array(boundaries,dtype='datetime64[D]')).astype('timedelta64[D]').astype(int)
        scores.append((-abs(a/g-1.),-a,-float(full_gaps.max())))
    p[['candidate_raw','control_raw','parent_raw']]=np.asarray(scores,dtype=float)
    p['extra_raw']=p.paid_yield_1y
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw','extra_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(day,'phase pool',len(p))
    return p

def _recent_adjusted_20(adjusted,sampled,day,market,p):
    # The source table is sampled on five-session intervals. Five endpoints
    # span exactly 20 native sessions; if absent all roles share paid warmup.
    dates=sampled[sampled<=day][-5:]
    if len(dates)<5 or dates[-1]!=day or market.day_index.get(dates[-1],-1)-market.day_index.get(dates[0],-1)!=20:
        return None
    grid=adjusted[0].reindex(index=dates,columns=p.ts_code)
    good=(grid.notna()&grid.gt(0)).all(axis=0)
    result=pd.Series(np.nan,index=p.ts_code,dtype=float)
    result.loc[grid.columns[good]]=np.log(grid.iloc[-1].loc[good]/grid.iloc[0].loc[good])
    return result

def _episode_pool(frame,day,adjusted,sampled,market,events):
    p=_base_pool(frame,day,events)
    years=(day.year-3,day.year-2,day.year-1)
    paid=events[events.cash_per_share.gt(0)&events.pay_date.lt(day)&
                events.pay_date.dt.year.isin(years)&events.record_date.notna()&
                events.ex_date.notna()&events.record_date.le(events.ex_date)&
                events.ex_date.le(events.pay_date)]
    by_paid={c:g for c,g in paid.groupby('ts_code')}
    by_action={c:g for c,g in events.groupby('ts_code')}
    values=[]
    for r in p.itertuples():
        group=by_paid.get(r.ts_code)
        if group is None:
            values.append((np.nan,np.nan,0));continue
        all_actions=by_action[r.ts_code]
        pre=[];post=[]
        for ex,ex_group in group.groupby('ex_date'):
            # Same issuer/same ex date is one episode; a simultaneous split or
            # unqualified cash row contaminates pure cash-price recovery.
            same=all_actions[all_actions.ex_date.eq(ex)]
            if (same.share_ratio.ne(0).any() or len(same)!=len(ex_group)):
                continue
            i=market.day_index.get(ex)
            if i is None or i<21 or i+20>=len(market.calendar) or market.calendar[i+20]>=day:
                continue
            lo=market.calendar[i-21];hi=market.calendar[i+20]
            other=all_actions[all_actions.ex_date.ne(ex)]
            if (other.ex_date.gt(lo)&other.ex_date.le(hi)&
                (other.cash_per_share.gt(0)|other.share_ratio.ne(0))).any():
                continue
            j=market.code_index.get(r.ts_code)
            if j is None:continue
            window=np.arange(i-21,i+21)
            prices=market.arrays['close'][window,j]
            volumes=market.arrays['volume'][window,j]
            if not (np.isfinite(prices).all() and (prices>0).all() and
                    np.isfinite(volumes).all() and (volumes>0).all()):
                continue
            if any((market.calendar[k],r.ts_code) in market.suspensions for k in window):
                continue
            pre.append(float(np.log(prices[20]/prices[0])))  # ex-1 / ex-21
            post.append(float(np.log(prices[-1]/prices[21]))) # ex+20 / ex
        values.append((float(np.median(post)) if len(post)>=2 else np.nan,
                       float(np.median(pre)) if len(pre)>=2 else np.nan,len(post)))
    p[['candidate_raw','control_raw','episode_count']]=np.asarray(values,dtype=float)
    p['extra_raw']=p.paid_yield_1y
    recent=_recent_adjusted_20(adjusted,sampled,day,market,p)
    if recent is None:
        p['parent_raw']=p.paid_yield_1y
        p['candidate_raw']=p.paid_yield_1y
        p['control_raw']=p.paid_yield_1y
        p['extra_raw']=p.paid_yield_1y
        p['warmup']=True
    else:
        p['parent_raw']=p.ts_code.map(recent)
        p['warmup']=False
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw','extra_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(day,'episode pool',len(p))
    return p

def _opening_pool(frame,day,market,events):
    p=_base_pool(frame,day,events)
    end=market.day_index[day];idx=np.arange(end-59,end+1)
    assert len(idx)==60 and idx.min()>=1,(day,'opening source')
    exclusions={(pd.Timestamp(r.ex_date),r.ts_code) for r in events.itertuples()
                if pd.notna(r.ex_date) and (r.cash_per_share>0 or r.share_ratio!=0)}
    scores=[]
    for r in p.itertuples():
        code=r.ts_code;j=market.code_index.get(code)
        if j is None:
            scores.append((np.nan,)*4);continue
        op=market.arrays['open'][idx,j];cl=market.arrays['close'][idx,j]
        prev_op=market.arrays['open'][idx-1,j];prev_cl=market.arrays['close'][idx-1,j]
        vo=market.arrays['volume'][idx,j];prev_vo=market.arrays['volume'][idx-1,j]
        valid=(np.isfinite(op)&np.isfinite(cl)&np.isfinite(prev_op)&np.isfinite(prev_cl)&
               np.isfinite(vo)&np.isfinite(prev_vo)&(op>0)&(cl>0)&
               (prev_op>0)&(prev_cl>0)&(vo>0)&(prev_vo>0))
        valid &= np.array([(market.calendar[i],code) not in market.suspensions and
                           (market.calendar[i-1],code) not in market.suspensions and
                           (market.calendar[i],code) not in exclusions for i in idx],dtype=bool)
        n=int(valid.sum())
        if n<45:
            scores.append((np.nan,np.nan,np.nan,n));continue
        g=np.log(op[valid]/prev_cl[valid]);h=np.log(cl[valid]/op[valid])
        d=np.log(cl[valid]/prev_cl[valid])
        scores.append((-float(np.sqrt(np.mean(np.minimum(g,0)**2))),
                       -float(np.sqrt(np.mean(np.minimum(h,0)**2))),
                       -float(np.std(d,ddof=1)),n))
    p[['candidate_raw','control_raw','parent_raw','valid_pairs']]=np.asarray(scores,dtype=float)
    p['extra_raw']=p.paid_yield_1y
    p=p.replace([np.inf,-np.inf],np.nan)
    p=p[p[['candidate_raw','control_raw','parent_raw','extra_raw']].notna().all(axis=1)].copy()
    assert len(p)>=40,(day,'opening pool',len(p))
    return p

def _bond_segment_returns(market,events,dates):
    output={}
    for code in BONDS:
        calendar=market.calendar[(market.calendar>=dates[0])&(market.calendar<=dates[-1])]
        raw=np.array([market.quote(d,code)['close'] for d in calendar],dtype=float)
        assert np.isfinite(raw).all() and (raw>0).all()
        cash=np.zeros(len(calendar)-1)
        acts=events[events.ts_code.eq(code)&events.ex_date.isin(calendar[1:])&
                    events.cash_per_share.gt(0)&events.record_date.notna()]
        for e in acts.itertuples():
            k=int(np.searchsorted(calendar.values,np.datetime64(e.ex_date)))-1
            assert 0<=k<len(cash)
            cash[k]+=float(e.cash_per_share)
        daily=np.log((raw[1:]+cash)/raw[:-1])
        index={d:i for i,d in enumerate(calendar)}
        output[code]=np.array([daily[index[dates[k-1]]:index[dates[k]]].sum()
                               for k in range(1,len(dates))])
        assert len(output[code])==24 and np.isfinite(output[code]).all()
    return output

def pool(key,frame,day,adjusted,sampled,market,events):
    if key=='season_due_budget':return _season_pool(frame,day,adjusted,sampled,events,39000.)
    if key=='paid_phase':return _phase_pool(frame,day,events)
    if key=='ex_price_recovery':return _episode_pool(frame,day,adjusted,sampled,market,events)
    if key=='bond_coloss':return _bond_source_pool(frame,day,adjusted,sampled,events)
    if key=='overnight_downside':return _opening_pool(frame,day,market,events)
    raise KeyError(key)

def _next_90_due(day,market,initial=1e6):
    end=day+pd.Timedelta(days=90)
    if end>market.calendar[-1]:return None
    calendar=market.calendar[(market.calendar>day)&(market.calendar<=end)]
    first=calendar.to_series().groupby([calendar.year,calendar.month]).min()
    total=0.
    for due in first:
        if due>day and due<=end and not market.calendar[(market.calendar.year==due.year)&
                                                        (market.calendar.month==due.month)&
                                                        (market.calendar<due)].size:
            total+=initial*.04*(1.02**(due.year-2022))/12.
    return float(total)

def _bond_decision(names,day,adjusted,sampled,market,events):
    dates=sampled[sampled<=day][-25:]
    if len(dates)<25:return None
    grid=adjusted[0].reindex(index=dates,columns=names)
    assert (grid.notna()&grid.gt(0)).all().all(),(day,'bond stock grid')
    stock=np.diff(np.log(grid.to_numpy(dtype=float)),axis=0).mean(axis=1)
    bond=_bond_segment_returns(market,events,dates)
    loss={c:float(np.mean(np.maximum(-stock,0)*np.maximum(-b,0))) for c,b in bond.items()}
    own={c:float(np.mean(np.maximum(-b,0))) for c,b in bond.items()}
    best=min(BONDS,key=lambda c:(loss[c],c))
    worst=max(BONDS,key=lambda c:(loss[c],c))
    own_best=min(BONDS,key=lambda c:(own[c],c))
    return {'loss':loss,'own_loss':own,'best':best,'worst':worst,'own_best':own_best}

def choose(p,key,role):
    if key in ('season_due_budget','bond_coloss'):
        return f64._choose(p,'joint_score',tie_score='cash_mean')
    if key=='ex_price_recovery' and bool(p.warmup.iloc[0]):
        return f64._choose(p,'candidate_raw')
    field={'candidate':'candidate_raw','control':'control_raw',
           'parent':'parent_raw','extra':'extra_raw','reverse':'candidate_raw'}[role]
    return f64._choose(p,field,reverse=(role=='reverse'))

def targets(adapter,key,direction,frame,adjusted,sampled,events,cache):
    role={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}[direction]
    base,receipt=stocks.targets(frame,adapter.lane,'paid_price_common',direction=1,end=adapter.end)
    pieces=[];states=[]
    for day,template in base.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:
            cache[key,day]=pool(key,frame,day,adjusted,sampled,adapter.market,events)
        p=cache[key,day]
        names=choose(p,key,role)
        weights=None;bond_weights=(.35,.15);state={}
        if key=='season_due_budget':
            W=_next_90_due(day,adapter.market)
            if not bool(p.warmup.iloc[0]) and W is not None:
                s=dict(zip(p.ts_code,p.cash_season))
                Q=1e6*sum(.05*s[c] for c in names)
                short=Q<W
                low={'candidate':short,'control':False,'parent':True,
                     'extra':False,'reverse':not short}[role]
                if role=='extra':
                    weights={c:.045 for c in names};bond_weights=(.385,.165)
                elif low:
                    weights={c:.04 for c in names};bond_weights=(.42,.18)
                state={'historical_nominal_gross_cash_cny':float(Q),'next_90_due_cny':W,
                       'shortfall_signal':bool(short),
                       'stock_budget':.45 if role=='extra' else (.4 if low else .5)}
            else:state={'warmup':True,'tail_no_full_90_calendar':W is None,
                        'stock_budget':.5}
        elif key=='bond_coloss':
            if not bool(p.warmup.iloc[0]):
                decision=_bond_decision(names,day,adjusted,sampled,adapter.market,events)
                assert decision is not None
                chosen=({'candidate':decision['best'],'control':BONDS[0],
                         'parent':BONDS[1],'extra':decision['own_best'],
                         'reverse':decision['worst']}[role])
                bond_weights=(.40,.10) if chosen==BONDS[0] else (.10,.40)
                state={**decision,'chosen_bond':chosen}
            else:state={'warmup':True,'bond_weights':bond_weights}
        elif key=='ex_price_recovery':
            state={'warmup':bool(p.warmup.iloc[0]),
                   'median_episode_count':float(p.set_index('ts_code').loc[names,'episode_count'].median())}
        elif key=='overnight_downside':
            state={'valid_pairs_min_selected':int(p.set_index('ts_code').loc[names,'valid_pairs'].min())}
        source_field=('joint_score' if key in ('season_due_budget','bond_coloss')
                      else ('candidate_raw' if role=='reverse' else role+'_raw'))
        rows=f64._stock_rows(p,day,names,template,source_field,weights=weights)
        for code,w in zip(BONDS,bond_weights):
            rows.loc[rows.ts_code.eq(code),'target_weight']=w
        pieces.append(rows)
        states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),
                       'selected':names,**state})
    table=pd.concat(pieces,ignore_index=True).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    # Actual warmup/new-rule boundary is independently checked from states and
    # native account orders before campaign. The source calendar is formation60.
    signal_start=('2022-07-06' if key in ('season_due_budget','bond_coloss') else
                  next((s['formation'] for s in states if not s.get('warmup',False)),states[0]['formation']))
    details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),
             'mode':'formation60',
             'implementation':{'version':2,'signal_start':signal_start,
                               'required_instruments':list(BONDS),
                               'participation':{c:'holding' for c in BONDS}}}
    return table,details,states
