"""FIRE65 frozen-policy source pool and targets; source audit calls pool directly."""
from pathlib import Path
import importlib.util
import numpy as np
import pandas as pd

from quant_research.lanes import stocks

ROOT = Path(__file__).resolve().parents[3]
BONDS = ('511010.SH', '511260.SH')
KEYS = ('season_capital', 'annual_cash_floor', 'net_liquidity_change',
        'underwater_age', 'quarter_complement')
PRIOR64 = ROOT / 'tools/research/research-2bd52b8318e448178f6e8c7e0e50edbe/study.py'
PRIOR63 = ROOT / 'tools/research/research-dd28aba637c04ff3916e44ec7d44b92c/study.py'

def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

f64 = _load('fire64_source_helper', PRIOR64)
f63 = _load('fire63_season_helper', PRIOR63)

def actions(market):
    return f64._actions(market)

def source_frame(adapter, event_frame):
    return f64._feature_frame(adapter, event_frame)

def adjusted_prices(adapter):
    raw = adapter.context.snapshot('stocks').table('formation_features')
    raw = raw[['ts_code', 'formation_date', 'adjusted_close', 'close_price']].copy()
    raw.formation_date = pd.to_datetime(raw.formation_date)
    adjusted = raw.pivot(index='formation_date', columns='ts_code', values='adjusted_close')
    actual = raw.pivot(index='formation_date', columns='ts_code', values='close_price')
    return (adjusted, actual), pd.DatetimeIndex(sorted(adjusted.index))

def _annual_cash(pool, day, event_frame):
    """Only three complete calendar years with observed positive settled events."""
    years = (day.year-3, day.year-2, day.year-1)
    positive = event_frame[
        event_frame.cash_per_share.gt(0) & event_frame.pay_date.lt(day)
        & event_frame.pay_date.dt.year.isin(years)
        & event_frame.record_date.notna() & event_frame.record_date.lt(day)
        & event_frame.ex_date.notna() & event_frame.ex_date.lt(day)
        & event_frame.record_date.le(event_frame.ex_date)
        & event_frame.ex_date.le(event_frame.pay_date)]
    shares = event_frame[
        event_frame.share_ratio.ne(0) & event_frame.ex_date.notna()
        & event_frame.ex_date.lt(day)]
    by_paid = {c:g for c,g in positive.groupby('ts_code', sort=False)}
    by_share = {c:g for c,g in shares.groupby('ts_code', sort=False)}
    records = []
    for r in pool.itertuples():
        ev = by_paid.get(r.ts_code)
        if ev is None or set(ev.pay_date.dt.year) != set(years) or not np.isfinite(r.close_price) or r.close_price <= 0:
            continue
        sh = by_share.get(r.ts_code)
        annual = {y:0. for y in years}
        quarter = {q:0. for q in (1,2,3,4)}
        season = 0.
        valid = True
        for e in ev.itertuples():
            later = sh[sh.ex_date.gt(e.record_date)] if sh is not None else None
            if later is not None and (
                later.share_ratio.le(-1).any() or later.share_ratio.isna().any()
                or later.share_available_date.isna().any()
                or later.share_available_date.gt(day).any()):
                valid = False
                break
            divisor = float((1.+later.share_ratio).prod()) if later is not None else 1.
            if not np.isfinite(divisor) or divisor <= 0:
                valid = False
                break
            cash = float(e.cash_per_share)/divisor
            annual[e.pay_date.year] += cash
            quarter[e.pay_date.quarter] += cash
            if f63._next_anniversary(e.pay_date,day) <= day + pd.Timedelta(days=90):
                season += cash
        if not valid or any(v<=0 for v in annual.values()):
            continue
        a = np.array([annual[y] for y in years], dtype=float)
        q = np.array([quarter[k] for k in (1,2,3,4)], dtype=float)
        dates = sorted(pd.Timestamp(v) for v in ev.pay_date)
        boundaries = [pd.Timestamp(year=years[0],month=1,day=1), *dates,
                      pd.Timestamp(year=years[-1],month=12,day=31)]
        gaps = np.diff(np.array(boundaries,dtype='datetime64[D]')).astype('timedelta64[D]').astype(int)
        records.append({'ts_code':r.ts_code,'cash_min':float(a.min()/r.close_price),
                        'cash_mean':float(a.mean()/r.close_price),
                        'cash_unpriced_min':float(a.min()),
                        'cash_season':float(season/(3*r.close_price)),
                        'q1':float(q[0]/(3*r.close_price)),
                        'q2':float(q[1]/(3*r.close_price)),
                        'q3':float(q[2]/(3*r.close_price)),
                        'q4':float(q[3]/(3*r.close_price)),
                        'quarter_types':int((q>0).sum()),
                        'max_no_cash_days':int(gaps.max())})
    return pool.merge(pd.DataFrame.from_records(records), on='ts_code', how='inner', validate='one_to_one')

def _price_grid(pool, day, adjusted, sampled_days, event_frame, split_only=False):
    dates = sampled_days[sampled_days <= day][-25:]
    if len(dates) < 25:
        return None
    grid = adjusted[1 if split_only else 0].reindex(index=dates, columns=pool.ts_code).copy()
    if split_only:
        shares = event_frame[event_frame.share_ratio.ne(0) & event_frame.ex_date.gt(dates[0])
                             & event_frame.ex_date.le(day)]
        for code, group in shares.groupby('ts_code',sort=False):
            if code not in grid:
                continue
            if (group.share_ratio.isna().any() or group.share_ratio.le(-1).any()
                    or group.share_available_date.isna().any()
                    or group.share_available_date.gt(day).any()):
                grid[code] = np.nan
                continue
            for e in group.itertuples():
                grid.loc[grid.index < e.ex_date,code] /= 1.+float(e.share_ratio)
    codes = grid.columns[(grid.notna() & grid.gt(0)).all(axis=0)]
    p = pool[pool.ts_code.isin(codes)].copy()
    assert len(p)>=40, (day, len(p), 'priced pool')
    v = grid.loc[:, p.ts_code].to_numpy(dtype=float)
    peak = np.maximum.accumulate(v,axis=0)
    under = v < peak - 1e-12
    current_age = np.zeros(len(p),dtype=int)
    active = np.ones(len(p),dtype=bool)
    for row in under[::-1]:
        active &= row
        current_age += active.astype(int)
    log_returns = np.diff(np.log(v),axis=0)
    p['grid_max_drawdown'] = (v/peak-1).min(axis=0)
    p['grid_current_depth'] = v[-1]/peak[-1]-1
    p['grid_age'] = current_age
    p['grid_momentum'] = v[-1]/v[0]-1
    p['grid_vol'] = np.std(log_returns,axis=0,ddof=1)
    return p

def pool(key, frame, day, adjusted, sampled_days, market, event_frame):
    """Actual source and all-control common pool; never selects targets."""
    p = f64._common_pool(frame, day)
    # Formation closes are observed after that session's ex-date processing,
    # while orders are executed later. Neither paid-cash nor price controls may
    # mix pre- and post-split share units on the formation day. An undated
    # historical share action is likewise unverifiable on this source vintage.
    undated = event_frame[
        event_frame.share_ratio.ne(0) & event_frame.ex_date.isna()
        & (event_frame.record_date.lt(day) | event_frame.pay_date.lt(day)
           | event_frame.share_available_date.le(day))]
    split_today = event_frame[event_frame.share_ratio.ne(0) & event_frame.ex_date.eq(day)]
    p = p[~p.ts_code.isin(set(undated.ts_code) | set(split_today.ts_code))].copy()
    # Each stock is a 5% sleeve of the CNY1m initial account. A board lot and
    # fee reserve must be available in the observed formation-price proxy.
    p = p[p.close_price.gt(0) & p.close_price.mul(100).le(49000.)].copy()
    if key == 'season_capital':
        p = _annual_cash(p,day,event_frame)
        p['season_raw'] = p.cash_season
        p['yearmean_raw'] = p.cash_mean
        priced = _price_grid(p,day,adjusted,sampled_days,event_frame,split_only=True)
        if priced is None:
            p['candidate_raw'] = p.season_raw
            p['control_raw'] = p.season_raw
            p['parent_raw'] = p.season_raw
            p['extra_raw'] = p.season_raw
            p['warmup'] = True
        else:
            p = priced
            season_pct = p.season_raw.rank(method='average',pct=True)
            guard_pct = p.grid_max_drawdown.rank(method='average',pct=True)
            p['candidate_raw'] = np.minimum(season_pct,guard_pct)
            p['control_raw'] = p.grid_max_drawdown
            p['parent_raw'] = p.season_raw
            p['extra_raw'] = p.yearmean_raw
            p['warmup'] = False
    elif key in ('annual_cash_floor','quarter_complement'):
        p = _annual_cash(p,day,event_frame)
        if key == 'annual_cash_floor':
            p['candidate_raw'] = p.cash_min
            p['control_raw'] = p.cash_mean
            p['parent_raw'] = p.paid_yield_1y
            p['extra_raw'] = p.cash_unpriced_min
        else:
            p['candidate_raw'] = p.cash_mean # quartet assignment uses q1..q4
            p['control_raw'] = p.cash_mean
            p['parent_raw'] = p.quarter_types.astype(float)
            p['extra_raw'] = -p.max_no_cash_days.astype(float)
        p['warmup'] = False
    elif key == 'net_liquidity_change':
        p = f64._nonfinancial(p)
        old = p.end_date-pd.DateOffset(years=1)
        due = p.p_balance_st_borr + p.p_balance_non_cur_liab_due_1y
        prior_due = p.prior_p_balance_st_borr + p.prior_p_balance_non_cur_liab_due_1y
        cols = ['p_balance_money_cap','p_balance_st_borr','p_balance_non_cur_liab_due_1y',
                'p_balance_total_assets','prior_p_balance_money_cap','prior_p_balance_st_borr',
                'prior_p_balance_non_cur_liab_due_1y','prior_p_balance_total_assets']
        valid = (
            p.end_date.dt.month.eq(12) & p.end_date.dt.day.eq(31)
            & p.prior_p_balance_fiscal_end.eq(old)
            & p.p_balance_available.le(day) & p.prior_p_balance_available.lt(day)
            & p[cols].notna().all(axis=1)
            & p[cols].ge(0).all(axis=1)
            & p.p_balance_total_assets.gt(0) & p.prior_p_balance_total_assets.gt(0)
            & p.p_balance_money_cap.gt(0) & due.gt(.01*p.p_balance_total_assets))
        p = p[valid].copy()
        due = due.loc[p.index]
        prior_due = prior_due.loc[p.index]
        d_cash = p.p_balance_money_cap-p.prior_p_balance_money_cap
        d_due = due-prior_due
        assets = p.prior_p_balance_total_assets
        p['candidate_raw'] = (d_cash-d_due)/assets
        p['control_raw'] = d_cash/assets
        p['parent_raw'] = p.p_balance_money_cap/due
        p['extra_raw'] = -d_due/assets
        p['warmup'] = False
    elif key == 'underwater_age':
        priced = _price_grid(p,day,adjusted,sampled_days,event_frame)
        if priced is None:
            for role in ('candidate','control','parent','extra'):
                p[role+'_raw'] = p.paid_yield_1y
            p['warmup'] = True
        else:
            # v1 target-only preflight showed zero candidate/depth interventions:
            # both ranked freshly peaked zero-age names by code. Study the
            # stipulated underwater state on a matched strictly-underwater
            # source pool for every role; preserve v1 files and receipts.
            p = priced[priced.grid_age.gt(0)].copy()
            assert len(p)>=40,(key,day,len(p),'underwater-only pool')
            p['candidate_raw'] = -p.grid_age.astype(float)
            p['control_raw'] = p.grid_current_depth
            p['parent_raw'] = p.grid_momentum
            p['extra_raw'] = -p.grid_vol
            p['warmup'] = False
    else:
        raise KeyError(key)
    cols = [role+'_raw' for role in ('candidate','control','parent','extra')]
    p = p.replace([np.inf,-np.inf],np.nan)
    p = p[p[cols].notna().all(axis=1)].copy()
    assert len(p)>=40, (key,day,len(p))
    for role in ('candidate','control','parent','extra'):
        p[role+'_score'] = stocks.residual_score(p,p[role+'_raw']) if key=='net_liquidity_change' else p[role+'_raw']
    return p

def _quarter_names(p, reverse=False):
    """Lexicographic rare-quarter assignment, with backtracking for industry cap."""
    order = ('q1','q4','q3','q2')
    records = {r.ts_code:r for r in p.itertuples()}
    def search(slots, chosen, counts):
        if not slots:
            return chosen
        col = slots[0]
        eligible = p[p[col].gt(0)].sort_values([col,'cash_mean','ts_code'],
                                              ascending=[bool(reverse),bool(reverse),True])
        for r in eligible.itertuples():
            if r.ts_code in chosen or counts.get(r.industry,0)>=2:
                continue
            next_counts=dict(counts);next_counts[r.industry]=next_counts.get(r.industry,0)+1
            result=search(slots[1:],chosen+[r.ts_code],next_counts)
            if result is not None:
                return result
        return None
    chosen=search(order,[],{})
    assert chosen is not None,(p.formation_date.iloc[0],'quarter assignment infeasible')
    counts={}
    for code in chosen:
        ind=records[code].industry
        counts[ind]=counts.get(ind,0)+1
    for r in p.sort_values(['cash_mean','ts_code'],ascending=[bool(reverse),True]).itertuples():
        if r.ts_code in chosen or counts.get(r.industry,0)>=2:continue
        chosen.append(r.ts_code);counts[r.industry]=counts.get(r.industry,0)+1
        if len(chosen)==10:break
    assert len(chosen)==10
    return chosen

def choose(p,key,role):
    if key=='quarter_complement' and role=='candidate':
        return _quarter_names(p)
    if key=='quarter_complement' and role=='reverse':
        return _quarter_names(p,reverse=True)
    if key=='season_capital' and bool(p.warmup.iloc[0]):
        return f64._choose(p,'parent_score',tie_score='yearmean_raw')
    if key=='underwater_age' and bool(p.warmup.iloc[0]):
        return f64._choose(p,'candidate_score')
    if key=='underwater_age' and role in ('candidate','reverse'):
        # v2 target-only audit: all 150 active selections tie on integer age.
        # Keep age primary; shallower current depth resolves same-age names
        # before stable code. Depth-only remains an independent common-pool
        # control, and v1/v2 files/receipts remain immutable.
        return f64._choose(p,'candidate_score',reverse=(role=='reverse'),
                           tie_score='grid_current_depth')
    if key=='season_capital' and role in ('candidate','parent','reverse'):
        return f64._choose(p,('candidate_score' if role=='reverse' else role+'_score'),
                           reverse=(role=='reverse'),tie_score='yearmean_raw')
    if key=='quarter_complement' and role=='parent':
        return f64._choose(p,'parent_score',tie_score='cash_mean')
    return f64._choose(p,('candidate_score' if role=='reverse' else role+'_score'),
                       reverse=(role=='reverse'))

def targets(adapter, key, direction, frame, adjusted, sampled_days, event_frame, cache):
    role={1:'candidate',0:'control',2:'parent',3:'extra',-1:'reverse'}[direction]
    base, receipt=stocks.targets(frame,adapter.lane,'paid_price_common',direction=1,end=adapter.end)
    pieces=[];states=[]
    for day, template in base.groupby('formation_date',sort=True):
        day=pd.Timestamp(day)
        if (key,day) not in cache:
            cache[key,day] = pool(key,frame,day,adjusted,sampled_days,adapter.market,event_frame)
        p=cache[key,day]
        names=choose(p,key,role)
        selected_col=('cash_mean' if key=='quarter_complement' and role=='candidate'
                      else ('candidate_raw' if role=='reverse' else role+'_raw'))
        pieces.append(f64._stock_rows(p,day,names,template,selected_col))
        states.append({'formation':str(day.date()),'role':role,'source_pool':len(p),
                       'selected':names,'warmup':bool(p.warmup.iloc[0])})
    table=pd.concat(pieces,ignore_index=True).sort_values(['formation_date','ts_code']).reset_index(drop=True)
    signal_start='2022-07-06' if key in ('season_capital','underwater_age') else str(pd.Timestamp(receipt.formation_date.min()).date())
    details={'receipt':receipt,'decisions':pd.DatetimeIndex(receipt.formation_date),'mode':'formation60',
             'implementation':{'version':2,'signal_start':signal_start,'required_instruments':list(BONDS),
                               'participation':{code:'holding' for code in BONDS}}}
    return table,details,states
